"""Google Cloud TTS (REST). 키는 GOOGLE_TTS_API_KEY 환경 변수에서만 읽고 헤더로 보낸다.

음성은 VOICE_TTS_VOICE(기본 ko-KR-Neural2-A). Chirp 3 HD 음성은 속도 조절을 지원하지 않는다.
"""

import base64
import io
import json
import os
import urllib.error
import urllib.request
import wave

from voice.contract import SpeechAudio, TtsError, VoiceConfigError

ENDPOINT = "https://texttospeech.googleapis.com/v1/text:synthesize"
DEFAULT_VOICE = "ko-KR-Neural2-A"


class GoogleTts:
    name = "google"

    def __init__(
        self,
        api_key: str | None = None,
        *,
        endpoint: str = ENDPOINT,
        timeout: float = 10.0,
    ):
        self._key = api_key or os.environ.get("GOOGLE_TTS_API_KEY", "")
        if not self._key:
            raise VoiceConfigError("GOOGLE_TTS_API_KEY가 설정되지 않았습니다")
        self._endpoint, self._timeout = endpoint, timeout

    def synthesize(
        self, text: str, voice: str | None = None, speed: float = 1.0
    ) -> SpeechAudio:
        name = voice or os.environ.get("VOICE_TTS_VOICE", DEFAULT_VOICE)
        body = {
            "input": {"text": text},
            "voice": {"languageCode": "ko-KR", "name": name},
            "audioConfig": {
                "audioEncoding": "LINEAR16",
                "speakingRate": speed,
            },
        }
        req = urllib.request.Request(
            self._endpoint,
            data=json.dumps(body).encode(),
            headers={
                "content-type": "application/json",
                "x-goog-api-key": self._key,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as r:
                audio = base64.b64decode(json.load(r)["audioContent"])
        except urllib.error.HTTPError as e:
            raise TtsError(f"Google TTS 오류 (HTTP {e.code})") from None
        except (
            OSError,
            ValueError,
            KeyError,
        ) as e:  # 네트워크 · 응답 형식. 키가 섞이지 않게 종류만 적는다
            raise TtsError(f"Google TTS 호출 실패: {type(e).__name__}") from None
        try:
            with wave.open(io.BytesIO(audio), "rb") as w:
                ms = w.getnframes() * 1000 // w.getframerate()
        except (wave.Error, EOFError) as e:
            raise TtsError(f"Google TTS 응답이 WAV가 아닙니다: {e}") from None
        return SpeechAudio(audio=audio, mime_type="audio/wav", duration_ms=ms)
