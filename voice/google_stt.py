"""Google Cloud Speech-to-Text v2 (수업 W4). 팀 서버(1GB)에서는 로컬 Whisper를 돌릴 수 없어 쓴다.

- 키 파일 경로는 GOOGLE_APPLICATION_CREDENTIALS 환경 변수로만 받는다 (코드·저장소에 키를 두지 않는다).
- **오디오가 Google 서버로 전송된다.** 발표·시연용 가짜 참가자 말에만 쓰고, 실제 참가자 녹음에는 동의 절차를
  정한 뒤에 쓴다 (Whisper는 음성이 밖으로 나가지 않는다).
- 동기 호출은 오디오가 약 60초·10MB를 넘으면 실패한다 (마주침 발화는 짧아 해당 없음). 요금·무료 한도는 확인하지 못했다.
설치: uv sync --extra cloud
"""

import os
import time
from typing import Any

from voice.contract import SttError, Transcript, VoiceConfigError

LANGS = {"ko": "ko-KR", "en": "en-US"}


def _speech() -> Any:
    try:
        from google.cloud.speech_v2.types import cloud_speech
    except ImportError as e:
        raise VoiceConfigError(
            "google-cloud-speech가 없습니다: uv sync --extra cloud"
        ) from e
    return cloud_speech


def _default_client() -> tuple[Any, str]:
    path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "")
    if not path:
        raise VoiceConfigError("GOOGLE_APPLICATION_CREDENTIALS가 설정되지 않았습니다")
    try:
        from google.cloud.speech_v2 import SpeechClient
        from google.oauth2 import service_account
    except ImportError as e:
        raise VoiceConfigError(
            "google-cloud-speech가 없습니다: uv sync --extra cloud"
        ) from e
    creds = service_account.Credentials.from_service_account_file(path)
    return SpeechClient(credentials=creds), creds.project_id


def join_results(response: Any) -> tuple[str, float | None]:
    """결과 조각을 이어 붙이고 신뢰도는 평균한다. 0.0은 '값 없음'일 수 있어 평균에서 뺀다(Google 동작 미확인)."""
    parts, confs = [], []
    for r in response.results:
        if not r.alternatives:
            continue
        alt = r.alternatives[0]
        if alt.transcript.strip():
            parts.append(alt.transcript.strip())
            if alt.confidence:
                confs.append(alt.confidence)
    return " ".join(parts), (sum(confs) / len(confs) if confs else None)


class GoogleStt:
    name = "google"

    def __init__(
        self, client: Any = None, project_id: str | None = None, model: str = "long"
    ):
        if client is None:
            client, project_id = _default_client()
        if not project_id:
            raise VoiceConfigError("project_id가 필요합니다")
        self._client, self._project, self._model = client, project_id, model

    def transcribe(
        self, audio: bytes, mime_type: str, language: str = "ko"
    ) -> Transcript:
        speech = _speech()
        t0 = time.monotonic()
        request = speech.RecognizeRequest(
            recognizer=f"projects/{self._project}/locations/global/recognizers/_",
            config=speech.RecognitionConfig(
                auto_decoding_config=speech.AutoDetectDecodingConfig(),
                language_codes=[LANGS.get(language, language)],
                model=self._model,
            ),
            content=audio,
        )
        try:
            response = self._client.recognize(request=request)
        except Exception as e:  # noqa: BLE001 네트워크·인증·형식 오류를 STT 실패로 통일
            raise SttError(f"google stt 실패: {type(e).__name__}") from None
        text, conf = join_results(response)
        return Transcript(
            text=text, confidence=conf, latency_ms=int((time.monotonic() - t0) * 1000)
        )
