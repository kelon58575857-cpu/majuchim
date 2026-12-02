"""키 없이 쓰는 가짜 STT · TTS와 시험용 WAV 생성기. CI와 앱 개발용."""

import io
import itertools
import math
import wave

from voice.contract import SpeechAudio, Transcript

RATE = 16000


def make_wav(pattern: list[tuple[int, int]], rate: int = RATE) -> bytes:
    """pattern = [(길이ms, 진폭), ...]. 진폭 0이면 무음, 아니면 220Hz 소리."""
    out = bytearray()
    for ms, amp in pattern:
        n = rate * ms // 1000
        for i in range(n):
            v = int(amp * math.sin(2 * math.pi * 220 * i / rate)) if amp else 0
            out += v.to_bytes(2, "little", signed=True)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(out))
    return buf.getvalue()


class FakeStt:
    """미리 정한 문장을 차례로 돌려준다. WAV가 아닌 바이트는 UTF-8 글자로 읽는다."""

    name = "fake"

    def __init__(self, texts: list[str] | None = None, confidence: float | None = None):
        self._texts = itertools.cycle(texts) if texts else None
        self._confidence = confidence

    def transcribe(
        self, audio: bytes, mime_type: str, language: str = "ko"
    ) -> Transcript:
        if self._texts is not None:
            text = next(self._texts)
        elif audio[:4] == b"RIFF":
            text = ""
        else:
            text = audio.decode("utf-8", errors="ignore")
        return Transcript(text=text, confidence=self._confidence)


class FakeTts:
    """글자 수에 비례하는 길이의 WAV를 만든다 (앱 재생 시험용)."""

    name = "fake"

    def synthesize(
        self, text: str, voice: str | None = None, speed: float = 1.0
    ) -> SpeechAudio:
        ms = max(300, int(120 * len(text) / max(speed, 0.1)))
        return SpeechAudio(
            audio=make_wav([(ms, 2000)]), mime_type="audio/wav", duration_ms=ms
        )
