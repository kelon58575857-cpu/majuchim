"""WAV(16비트 PCM · 32비트 float)에서 말소리 구간을 찾는다. 표준 라이브러리만 사용."""

import array
import math
import struct
import sys
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict

from voice.contract import UnsupportedAudio


class AudioConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    frame_ms: int
    min_rms: float
    noise_factor: float
    min_speech_ms: int
    merge_gap_ms: int


@dataclass(frozen=True)
class Segment:
    start_ms: int
    end_ms: int


_PCM, _FLOAT, _EXTENSIBLE = 1, 3, 0xFFFE


def _parse_riff(data: bytes) -> tuple[tuple[int, int, int, int], bytes]:
    """((형식, 채널, 속도, 비트), 소리 바이트). 표준 wave 모듈이 못 읽는 float WAV도 다룬다."""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise UnsupportedAudio("WAV를 읽을 수 없습니다: RIFF 헤더가 아닙니다")
    fmt = None
    pos = 12
    while pos + 8 <= len(data):
        chunk, size = data[pos : pos + 4], struct.unpack_from("<I", data, pos + 4)[0]
        body = pos + 8
        if chunk == b"fmt ":
            if size < 16 or body + 16 > len(data):
                raise UnsupportedAudio("WAV를 읽을 수 없습니다: fmt 조각이 잘렸습니다")
            tag, channels, rate, _, _, bits = struct.unpack_from("<HHIIHH", data, body)
            if tag == _EXTENSIBLE and size >= 26:
                tag = struct.unpack_from("<H", data, body + 24)[0]
            fmt = (tag, channels, rate, bits)
        elif chunk == b"data":
            if fmt is None:
                raise UnsupportedAudio(
                    "WAV를 읽을 수 없습니다: fmt가 data보다 뒤에 있습니다"
                )
            # 스트리밍으로 만든 파일은 크기가 0이거나 실제보다 크다 — 있는 만큼만 읽는다
            end = body + size if 0 < size and body + size <= len(data) else len(data)
            return fmt, data[body:end]
        pos = body + size + (size & 1)
    raise UnsupportedAudio("WAV를 읽을 수 없습니다: 소리 조각이 없습니다")


def read_wav(data: bytes) -> tuple[list[int], int]:
    """(16비트 범위 샘플 목록, 샘플링 속도). 16비트 PCM과 32비트 float WAV를 받는다.
    여러 채널이면 첫 채널만 쓴다.
    """
    (tag, channels, rate, bits), raw = _parse_riff(data)
    if channels < 1 or rate < 1:
        raise UnsupportedAudio("WAV를 읽을 수 없습니다: 채널 또는 속도가 잘못됐습니다")
    if tag == _PCM and bits == 16:
        samples = array.array("h")
        width = 2
    elif tag == _FLOAT and bits == 32:
        samples = array.array("f")
        width = 4
    else:
        raise UnsupportedAudio("16비트 PCM 또는 32비트 float WAV만 지원합니다")
    samples.frombytes(raw[: len(raw) // width * width])
    if sys.byteorder == "big":
        samples.byteswap()
    values = samples[::channels]
    if tag == _FLOAT:
        if not all(
            math.isfinite(x) for x in values
        ):  # NaN · 무한대는 정수로 바꿀 수 없다
            raise UnsupportedAudio(
                "WAV를 읽을 수 없습니다: 샘플에 NaN 또는 무한대가 있습니다"
            )
        return [max(-32768, min(32767, int(x * 32767))) for x in values], rate
    return list(values), rate


def _rms(frame: list[int]) -> float:
    return (sum(x * x for x in frame) / len(frame)) ** 0.5 if frame else 0.0


def voiced_segments(samples: list[int], rate: int, cfg: AudioConfig) -> list[Segment]:
    size = max(1, rate * cfg.frame_ms // 1000)
    levels = [_rms(samples[i : i + size]) for i in range(0, len(samples), size)]
    if not levels:
        return []
    ordered = sorted(levels)
    floor = ordered[len(ordered) // 10]  # 하위 10%를 배경 소음으로 본다
    loud = ordered[len(ordered) * 9 // 10]
    threshold = max(cfg.min_rms, min(floor * cfg.noise_factor, loud * 0.5))

    spans: list[list[int]] = []
    for i, level in enumerate(levels):
        if level < threshold:
            continue
        start, end = i * cfg.frame_ms, (i + 1) * cfg.frame_ms
        if spans and start - spans[-1][1] < cfg.merge_gap_ms:
            spans[-1][1] = end
        else:
            spans.append([start, end])
    total_ms = len(samples) * 1000 // rate
    return [
        Segment(s, min(e, total_ms)) for s, e in spans if e - s >= cfg.min_speech_ms
    ]


def duration_ms(samples: list[int], rate: int) -> int:
    return len(samples) * 1000 // rate
