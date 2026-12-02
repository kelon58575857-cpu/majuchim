"""로컬 Whisper(faster-whisper) STT. 무료이며 음성이 외부로 나가지 않는다.

모델 파일은 처음 실행할 때 내려받는다. 크기·장치는 환경 변수로 고른다:
WHISPER_MODEL(기본 small) · WHISPER_DEVICE(기본 cpu) · WHISPER_COMPUTE_TYPE(기본 int8)
"""

import io
import math
import os
import time
from typing import Any

from pydantic import BaseModel, ConfigDict

from voice.contract import SttError, Transcript, VoiceConfigError


class WhisperConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    initial_prompt: str  # 어휘 힌트. 비워 두면 쓰지 않는다
    max_no_speech_prob: float  # 이보다 무음 확률이 높고
    min_avg_logprob: float  # 이보다 확신이 낮은 조각은 환각으로 보고 버린다


def load_model(size: str, device: str, compute_type: str) -> Any:
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise VoiceConfigError(
            "faster-whisper가 설치되지 않았습니다: uv sync --extra voice"
        ) from e
    return WhisperModel(size, device=device, compute_type=compute_type)


class WhisperStt:
    name = "whisper"

    def __init__(self, cfg: WhisperConfig, model: Any = None):
        self._cfg = cfg
        self._model = model or load_model(
            os.environ.get("WHISPER_MODEL", "small"),
            os.environ.get("WHISPER_DEVICE", "cpu"),
            os.environ.get("WHISPER_COMPUTE_TYPE", "int8"),
        )

    def transcribe(
        self, audio: bytes, mime_type: str, language: str = "ko"
    ) -> Transcript:
        t0 = time.monotonic()
        try:
            segments, _info = self._model.transcribe(
                io.BytesIO(audio),
                language=language,
                initial_prompt=self._cfg.initial_prompt or None,
                condition_on_previous_text=False,
            )
            parts = list(segments)  # 실제 변환은 여기서 일어난다
        except Exception as e:  # 디코딩 · 모델 오류
            raise SttError(f"Whisper 변환 실패: {type(e).__name__}") from e
        kept = [
            s
            for s in parts
            if not (
                s.no_speech_prob > self._cfg.max_no_speech_prob
                and s.avg_logprob < self._cfg.min_avg_logprob
            )
        ]
        text = " ".join(s.text.strip() for s in kept).strip()
        confidence = (
            round(math.exp(sum(s.avg_logprob for s in kept) / len(kept)), 3)
            if kept
            else None
        )
        return Transcript(
            text=text,
            confidence=confidence,
            latency_ms=int((time.monotonic() - t0) * 1000),
        )
