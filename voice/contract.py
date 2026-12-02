"""음성 엔진 약속. 대화 엔진(engine/)을 import하지 않는다 — 글자만 주고받는다."""

from typing import Protocol

from pydantic import BaseModel


class VoiceError(Exception): ...


class SttError(VoiceError): ...


class TtsError(VoiceError): ...


class UnsupportedAudio(VoiceError): ...


class VoiceConfigError(VoiceError): ...


class LimitExceeded(VoiceError): ...


class WordTiming(BaseModel):
    word: str
    start_ms: int
    end_ms: int


class Transcript(BaseModel):
    text: str
    confidence: float | None = None  # 제공사가 주지 않으면 None
    words: list[
        WordTiming
    ] = []  # 제공사가 주면 채운다 (현재 지표 계산은 오디오만 사용)
    latency_ms: int = 0  # 변환에 걸린 시간


class SpeechAudio(BaseModel):
    audio: bytes
    mime_type: str
    duration_ms: int | None = None


class SttEngine(Protocol):
    name: str

    def transcribe(
        self, audio: bytes, mime_type: str, language: str = "ko"
    ) -> Transcript: ...


class TtsEngine(Protocol):
    name: str

    def synthesize(
        self, text: str, voice: str | None = None, speed: float = 1.0
    ) -> SpeechAudio: ...
