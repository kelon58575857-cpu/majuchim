"""수업 서버 STT (수업 15번 STT API 가이드). 키 모양으로 호출 방식을 고른다.

- `sk_...` 키  → VoiceAI Runtime REST `POST {:9000}/runtime/v1/luxops/stt` (Bearer, 한 번에 결과)
- 그 외 키(수업 공유 키)  → 벤더 서버 `POST {:9010}/v1/transcribe` (X-API-Key, 작업 제출 후 결과 조회).
  가이드 7장은 고객 연동에 쓰지 말라고 하지만, 수업 환경에서 교수님이 공유한 키가 이쪽에서만 통했다.
- 키는 SOUNDMIND_STT_API_KEY 환경 변수로만 받는다 (코드·저장소·채팅에 두지 않는다).
- 주소는 SOUNDMIND_STT_URL로 바꿀 수 있다. 내부 CA 인증서라 CA 파일이 있으면 SOUNDMIND_STT_CA에 경로를 준다.
  CA 파일이 없을 때만 SOUNDMIND_STT_VERIFY=0으로 검증을 끌 수 있다 (시험용, 기본은 켜짐).
- WAV·MP3·FLAC·OGG만 받는다 (webm/opus는 422). 앱이 16kHz WAV로 바꿔 보내므로 해당 없음.
- **오디오가 수업 서버로 전송된다** (Whisper는 밖으로 나가지 않는다).
- 신뢰도는 segments에만 있다. 값이 없거나 0.0이면 '값 없음'으로 보고 평균에서 뺀다.
"""

import os
import time
from typing import Any

import httpx

from voice.contract import SttError, Transcript, VoiceConfigError

RUNTIME_URL = "https://work.soundmind.life:9000"
RUNTIME_PATH = "/runtime/v1/luxops/stt"
VENDOR_URL = "https://work.soundmind.life:9010"
POLL_INTERVAL_S = 0.2
POLL_TIMEOUT_S = 20.0


def parse_response(body: dict[str, Any]) -> tuple[str, float | None]:
    text = str(body.get("text") or "").strip()
    confs = [
        s["confidence"]
        for s in body.get("segments") or []
        if isinstance(s, dict) and s.get("confidence")
    ]
    return text, (sum(confs) / len(confs) if confs else None)


def parse_vendor_result(body: dict[str, Any]) -> tuple[str, float | None]:
    results = (body.get("result") or {}).get("results") or []
    if not results:
        raise ValueError("결과 없음")
    return parse_response(results[0])


class SoundmindStt:
    name = "soundmind"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        ca_file: str | None = None,
        client: httpx.Client | None = None,
        timeout: float = 30.0,
        poll_interval: float = POLL_INTERVAL_S,
        poll_timeout: float = POLL_TIMEOUT_S,
    ):
        self._key = api_key or os.environ.get("SOUNDMIND_STT_API_KEY", "")
        if not self._key:
            raise VoiceConfigError("SOUNDMIND_STT_API_KEY가 설정되지 않았습니다")
        self._runtime = self._key.startswith("sk_")
        default = RUNTIME_URL if self._runtime else VENDOR_URL
        self._base = (
            base_url or os.environ.get("SOUNDMIND_STT_URL") or default
        ).rstrip("/")
        verify: bool | str = (
            ca_file
            or os.environ.get("SOUNDMIND_STT_CA")
            or os.environ.get("SOUNDMIND_STT_VERIFY", "1") != "0"
        )
        self._client = client or httpx.Client(verify=verify, timeout=timeout)
        self._poll_interval, self._poll_timeout = poll_interval, poll_timeout

    def transcribe(
        self, audio: bytes, mime_type: str, language: str = "ko"
    ) -> Transcript:
        t0 = time.monotonic()
        try:
            text, conf = (
                self._runtime_call(audio, mime_type, language)
                if self._runtime
                else self._vendor_call(audio, mime_type, language)
            )
        except httpx.HTTPStatusError as e:  # 키 문자열은 메시지에 넣지 않는다
            raise SttError(
                f"soundmind stt 실패: HTTP {e.response.status_code}"
            ) from None
        except SttError:
            raise
        except Exception as e:  # noqa: BLE001 네트워크·형식 오류를 STT 실패로 통일
            raise SttError(f"soundmind stt 실패: {type(e).__name__}") from None
        return Transcript(
            text=text, confidence=conf, latency_ms=int((time.monotonic() - t0) * 1000)
        )

    def _runtime_call(
        self, audio: bytes, mime_type: str, language: str
    ) -> tuple[str, float | None]:
        r = self._client.post(
            self._base + RUNTIME_PATH,
            params={"language": language},
            headers={"Authorization": f"Bearer {self._key}"},
            files={"file": ("audio.wav", audio, mime_type or "audio/wav")},
        )
        r.raise_for_status()
        return parse_response(r.json())

    def _vendor_call(
        self, audio: bytes, mime_type: str, language: str
    ) -> tuple[str, float | None]:
        headers = {"X-API-Key": self._key}
        r = self._client.post(
            self._base + "/v1/transcribe",
            headers=headers,
            data={"language": language, "silence_threshold": "800"},
            files={"files": ("audio.wav", audio, mime_type or "audio/wav")},
        )
        r.raise_for_status()
        job_id = r.json()["job_id"]
        deadline = time.monotonic() + self._poll_timeout
        while True:
            res = self._client.get(
                f"{self._base}/v1/jobs/{job_id}/result", headers=headers
            )
            res.raise_for_status()
            body = res.json()
            status = body.get("status")
            if res.status_code == 200 and status == "completed":
                return parse_vendor_result(body)
            if status in ("failed", "cancelled"):
                raise SttError(f"soundmind stt 작업 {status}")
            if time.monotonic() > deadline:
                raise SttError("soundmind stt 시간 초과")
            time.sleep(self._poll_interval)
