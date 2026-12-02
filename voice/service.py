"""음성 엔진 본체. 오디오 ↔ 글자 변환과 발화 지표 측정만 한다.
시나리오·채점·대화 엔진을 모른다. 이어 붙이는 일은 서버 API가 한다.
"""

import os
import time
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict

from voice.audio import AudioConfig
from voice.cache import CachedTts
from voice.contract import (
    LimitExceeded,
    SpeechAudio,
    SttEngine,
    TtsEngine,
    UnsupportedAudio,
    VoiceConfigError,
)
from voice.denoise import DenoisingStt, require_noisereduce
from voice.fake import FakeStt, FakeTts
from voice.google_stt import GoogleStt
from voice.google_tts import GoogleTts
from voice.gtts_tts import GttsTts
from voice.metrics import MetricsConfig, SpeechMetrics, measure
from voice.recorder import VoiceRecorder, make_voice_db
from voice.safety import SafetyConfig, detect_alerts
from voice.soundmind_stt import SoundmindStt
from voice.whisper import WhisperConfig, WhisperStt


class RecognitionConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    min_confidence: float


class LimitsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_audio_bytes: int
    max_tts_chars: int


class VoiceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    audio: AudioConfig
    metrics: MetricsConfig
    recognition: RecognitionConfig
    whisper: WhisperConfig
    limits: LimitsConfig
    safety: SafetyConfig


def load_voice_config(path: str = "config/voice.yaml") -> VoiceConfig:
    with open(path, encoding="utf-8") as f:
        return VoiceConfig.model_validate(yaml.safe_load(f))


class HeardUtterance(BaseModel):
    text: str
    confidence: float | None
    # send: 대화 엔진에 보낸다 (말이 없었던 경우 text=""로 보내 실패+힌트 규칙을 따른다, 4-4)
    # retry: 소리는 났는데 알아듣지 못함 — 사용자 실패가 아니므로 보내지 말고 다시 말하게 한다
    action: Literal["send", "retry"]
    reason: str | None
    metrics: SpeechMetrics | None
    metrics_error: str | None
    stt_latency_ms: int
    # 위기 발화 감지 신호(self_harm 등). 감지만 한다 — 대응은 앱·대화 엔진이 정한다. 사용자 화면에 그대로 보이지 않는다
    alerts: list[str] = []


class VoiceEngine:
    def __init__(
        self,
        stt: SttEngine,
        tts: TtsEngine,
        config: VoiceConfig,
        recorder: VoiceRecorder | None = None,
    ):
        self._stt, self._tts, self._cfg, self._recorder = stt, tts, config, recorder

    def listen(
        self,
        audio: bytes,
        mime_type: str,
        *,
        npc_output_end: int | None = None,
        record_start: int | None = None,
        session_id: str | None = None,
    ) -> HeardUtterance:
        """npc_output_end: NPC 음성 재생이 끝난 시각, record_start: 녹음 시작 시각 (앱 Date.now())."""
        if len(audio) > self._cfg.limits.max_audio_bytes:
            raise LimitExceeded("녹음이 너무 큽니다")
        t0 = time.monotonic()
        transcript = self._stt.transcribe(audio, mime_type)
        stt_ms = int((time.monotonic() - t0) * 1000)
        text = transcript.text.strip()

        metrics, metrics_error = None, None
        try:
            metrics = measure(
                audio, text, self._cfg.audio, self._cfg.metrics,
                npc_output_end=npc_output_end, record_start=record_start,
            )  # fmt: skip
        except UnsupportedAudio as e:
            metrics_error = str(e)  # 지표만 비고, 대화는 계속된다

        action, reason = "send", None
        # STT가 글자를 돌려줬으면 그것이 먼저다. 작게 말한 대답을 측정이 '무음'이라고 해서 버리지 않는다.
        # (무음에서 나오는 환각 문장은 STT 쪽에서 거른다: whisper의 no_speech 처리)
        if not text:
            if metrics is not None and not metrics.voiced:
                reason = "silence"  # 아무 소리도 없었다: 빈 발화로 보낸다 (4-4 빈 발화)
            else:
                action, reason = "retry", "empty_transcript"
        elif (
            transcript.confidence is not None
            and transcript.confidence < self._cfg.recognition.min_confidence
        ):
            action, reason = "retry", "low_confidence"

        heard = HeardUtterance(
            text=text, confidence=transcript.confidence, action=action,
            reason=reason, metrics=metrics, metrics_error=metrics_error,
            stt_latency_ms=stt_ms,
            alerts=detect_alerts(text, self._cfg.safety) if text else [],
        )  # fmt: skip
        if self._recorder:
            self._recorder.record(session_id, self._stt.name, heard)
        return heard

    def speak(
        self, text: str, voice: str | None = None, speed: float = 1.0
    ) -> SpeechAudio:
        if len(text) > self._cfg.limits.max_tts_chars:
            raise LimitExceeded("대사가 너무 깁니다")
        return self._tts.synthesize(text, voice=voice, speed=speed)


def _fake_texts() -> list[str] | None:
    """VOICE_FAKE_TEXT가 있으면 가짜 STT가 그 문장을 돌려준다 (모델 없이 화면 시험용)."""
    text = os.environ.get("VOICE_FAKE_TEXT")
    return [text] if text else None


_STT = {
    "fake": lambda cfg: FakeStt(_fake_texts()),
    "whisper": lambda cfg: WhisperStt(cfg.whisper),
    "google": lambda cfg: GoogleStt(),
    "soundmind": lambda cfg: SoundmindStt(),
}
_TTS = {
    "fake": lambda cfg: FakeTts(),
    "google": lambda cfg: GoogleTts(),
    "gtts": lambda cfg: GttsTts(),
}


def build_voice_engine(config_path: str = "config/voice.yaml") -> VoiceEngine:
    """VOICE_STT_PROVIDER(fake|whisper|google|soundmind) · VOICE_TTS_PROVIDER(fake|google|gtts)로 제공사를 고른다. 기본 fake.
    VOICE_DENOISE=nr이면 STT 앞에 잡음제거를 끼운다(지표는 원본으로 측정)."""
    stt_name = os.environ.get("VOICE_STT_PROVIDER", "fake")
    tts_name = os.environ.get("VOICE_TTS_PROVIDER", "fake")
    if stt_name not in _STT or tts_name not in _TTS:
        raise VoiceConfigError(f"지원하지 않는 제공사: stt={stt_name}, tts={tts_name}")
    cfg = load_voice_config(config_path)
    tts = _TTS[tts_name](cfg)
    cache_dir = os.environ.get("VOICE_TTS_CACHE_DIR", ".cache/tts")
    if tts_name != "fake" and cache_dir:  # 가짜는 즉시 만들어지므로 저장하지 않는다
        tts = CachedTts(tts, cache_dir)
    stt = _STT[stt_name](cfg)
    if os.environ.get("VOICE_DENOISE") == "nr":  # W10 잡음제거. 기본 꺼짐
        require_noisereduce()
        stt = DenoisingStt(stt)
    return VoiceEngine(stt, tts, cfg, VoiceRecorder(make_voice_db()))
