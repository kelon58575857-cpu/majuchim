"""발화 속도 · 반응 시간 · 뜸들임 측정. 연구자용 원자료이며 사용자에게 보이지 않는다(P6).

한계: STT는 군말(어, 음)을 지워 버리는 경우가 많다. 멈춤 길이는 오디오에서 직접 재므로
군말 수보다 멈춤 지표가 더 믿을 만하다. 모든 임계값은 임시이며 데이터로 보정한다.
"""

import re
from itertools import pairwise

from pydantic import BaseModel, ConfigDict

from voice.audio import AudioConfig, Segment, duration_ms, read_wav, voiced_segments


class FlagConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slow_response_ms: int
    long_pause_ms: int
    slow_rate_syllables_per_sec: float


class MetricsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pause_ms: int
    fillers: list[str]
    flags: FlagConfig


class SpeechMetrics(BaseModel):
    recording_ms: int
    voiced: bool  # 말소리가 있었는가
    leading_silence_ms: int | None  # 녹음 시작 후 첫 소리까지
    speech_span_ms: int | None  # 첫 소리 ~ 마지막 소리
    voiced_ms: int | None  # 소리가 난 시간의 합
    pause_count: int  # 말 도중 pause_ms 이상 멈춘 횟수
    total_pause_ms: int
    longest_pause_ms: int
    syllable_count: int
    speech_rate: float | None  # 음절/초, 멈춤 포함 (first~last 소리)
    articulation_rate: float | None  # 음절/초, 멈춤 제외 (소리 난 시간만)
    filler_count: int
    fillers: list[str]
    response_latency_ms: int | None  # NPC 말 끝 → 사용자 첫 소리. 음수면 끼어들기
    flags: list[str]


_HANGUL = re.compile(r"[가-힣]")
_STRIP = re.compile(r"[^\w가-힣]+")


def count_syllables(text: str) -> int:
    return len(_HANGUL.findall(text))


def find_fillers(text: str, fillers: list[str]) -> list[str]:
    known = set(fillers)
    tokens = (_STRIP.sub("", t) for t in text.split())
    return [t for t in tokens if t in known]


def measure(
    audio: bytes,
    text: str,
    audio_cfg: AudioConfig,
    cfg: MetricsConfig,
    *,
    npc_output_end: int | None = None,
    record_start: int | None = None,
) -> SpeechMetrics:
    """audio는 16비트 PCM WAV. npc_output_end·record_start는 앱의 Date.now()(ms)."""
    samples, rate = read_wav(audio)
    total = duration_ms(samples, rate)
    segs: list[Segment] = voiced_segments(samples, rate, audio_cfg)

    syllables = count_syllables(text)
    filler_list = find_fillers(text, cfg.fillers)

    if not segs:
        return SpeechMetrics(
            recording_ms=total, voiced=False, leading_silence_ms=None,
            speech_span_ms=None, voiced_ms=None, pause_count=0, total_pause_ms=0,
            longest_pause_ms=0, syllable_count=syllables, speech_rate=None,
            articulation_rate=None, filler_count=len(filler_list),
            fillers=filler_list, response_latency_ms=None, flags=["no_speech"],
        )  # fmt: skip

    lead = segs[0].start_ms
    span = segs[-1].end_ms - lead
    voiced = sum(s.end_ms - s.start_ms for s in segs)
    gaps = [b.start_ms - a.end_ms for a, b in pairwise(segs)]
    pauses = [g for g in gaps if g >= cfg.pause_ms]

    latency = None
    if npc_output_end is not None and record_start is not None:
        latency = record_start - npc_output_end + lead

    rate_all = syllables / (span / 1000) if syllables and span else None
    rate_art = syllables / (voiced / 1000) if syllables and voiced else None

    flags: list[str] = []
    f = cfg.flags
    if latency is not None and latency >= f.slow_response_ms:
        flags.append("slow_response")
    if pauses and max(pauses) >= f.long_pause_ms:
        flags.append("long_pause")
    if rate_all is not None and rate_all < f.slow_rate_syllables_per_sec:
        flags.append("slow_rate")

    return SpeechMetrics(
        recording_ms=total, voiced=True, leading_silence_ms=lead,
        speech_span_ms=span, voiced_ms=voiced, pause_count=len(pauses),
        total_pause_ms=sum(pauses), longest_pause_ms=max(pauses, default=0),
        syllable_count=syllables,
        speech_rate=round(rate_all, 2) if rate_all is not None else None,
        articulation_rate=round(rate_art, 2) if rate_art is not None else None,
        filler_count=len(filler_list), fillers=filler_list,
        response_latency_ms=latency, flags=flags,
    )  # fmt: skip
