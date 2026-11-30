"""gTTS 음성 합성 (수업 W5). API 키가 필요 없다 — 인터넷만 있으면 된다.

- **합성할 글자가 Google로 전송된다.** 마주침 직원 대사는 시나리오에 미리 쓴 문장이라 사용자 음성은 나가지 않는다.
  LLM이 만든 대사도 같은 경로로 나간다.
- 속도 조절은 보통/느리게 두 단계뿐이다 (speed < 0.8이면 느리게). 길이를 알 수 없어 duration_ms는 None이다.
- 출력은 mp3(audio/mpeg)다. 앱·브라우저는 재생이 끝난 순간(npc_output_end)을 직접 잰다.
설치: uv sync --extra cloud
"""

import io

from voice.contract import SpeechAudio, TtsError, VoiceConfigError


class GttsTts:
    name = "gtts"

    def synthesize(
        self, text: str, voice: str | None = None, speed: float = 1.0
    ) -> SpeechAudio:
        try:
            from gtts import gTTS
        except ImportError as e:
            raise VoiceConfigError("gTTS가 없습니다: uv sync --extra cloud") from e
        buf = io.BytesIO()
        try:
            gTTS(text, lang=voice or "ko", slow=speed < 0.8).write_to_fp(buf)
        except Exception as e:  # noqa: BLE001 네트워크·서비스 오류
            raise TtsError(f"gTTS 실패: {type(e).__name__}") from None
        return SpeechAudio(
            audio=buf.getvalue(), mime_type="audio/mpeg", duration_ms=None
        )
