"""STT 앞 잡음제거 (수업 W10: noisereduce 스펙트럴 게이팅).

- 기본은 꺼져 있다. 환경 변수 VOICE_DENOISE=nr 일 때만 켠다. 설치: uv sync --extra audio
- **글자 변환(STT)에만** 쓴다. 말 속도·뜸들임 지표는 원본 오디오로 잰다 — 잡음제거가 무음·말소리 경계를
  바꾸면 연구 지표가 달라지기 때문이다 (VoiceEngine.listen이 원본으로 measure한다).
- 효과는 검증되지 않았다. 소음 환경에서 켠 것과 끈 것의 글자 오류율을 tools/noise_eval.py로 비교한 뒤 결정한다.
- 잡음제거가 실패해도 인식은 원본으로 계속한다 (전처리 실패가 대화 실패가 되면 안 된다).
"""

import io
import wave

from voice.audio import read_wav
from voice.contract import SttEngine, Transcript, UnsupportedAudio, VoiceConfigError


def require_noisereduce():
    try:
        import noisereduce
    except ImportError as e:
        raise VoiceConfigError("noisereduce가 없습니다: uv sync --extra audio") from e
    return noisereduce


def denoise_wav(data: bytes) -> bytes:
    """16비트 PCM/float32 WAV → 잡음을 줄인 16비트 모노 WAV."""
    import numpy as np

    nr = require_noisereduce()
    samples, rate = read_wav(data)
    x = np.asarray(samples, dtype=np.float32) / 32768.0
    y = nr.reduce_noise(y=x, sr=rate, prop_decrease=0.8)
    pcm = (np.clip(y, -1.0, 1.0) * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


class DenoisingStt:
    """STT 엔진 앞에 잡음제거를 끼운다. WAV가 아니거나 제거에 실패하면 원본 그대로 인식한다."""

    def __init__(self, inner: SttEngine, fn=denoise_wav):
        self._inner, self._fn = inner, fn
        self.name = f"{inner.name}+denoise"

    def transcribe(
        self, audio: bytes, mime_type: str, language: str = "ko"
    ) -> Transcript:
        if audio[:4] == b"RIFF":
            try:
                audio = self._fn(audio)
            except (UnsupportedAudio, VoiceConfigError, ValueError, wave.Error):
                pass  # 원본으로 계속
        return self._inner.transcribe(audio, mime_type, language)
