"""음성 핵심 조각 — 계약 · 가짜 제공자 · WAV 읽기 · 말하기 측정. 외부 호출 없음."""

import array
import pathlib
import struct

import pytest
import yaml

from voice.audio import AudioConfig, read_wav
from voice.contract import UnsupportedAudio
from voice.fake import FakeTts, make_wav
from voice.metrics import MetricsConfig, count_syllables, find_fillers, measure

_RAW = yaml.safe_load(
    (pathlib.Path(__file__).resolve().parent.parent / "config/voice.yaml").read_text(
        encoding="utf-8"
    )
)
AUDIO = AudioConfig(**_RAW["audio"])
METRICS = MetricsConfig(**_RAW["metrics"])
TOL = 60  # 20ms 프레임 단위 오차 허용

# 1초 무음 → 0.6초 말 → 0.8초 멈춤 → 0.6초 말
SPEECH = make_wav([(1000, 0), (600, 8000), (800, 0), (600, 8000)])


def test_fillers_and_syllables():
    assert find_fillers("음, 등본이요 어...", METRICS.fillers) == ["음", "어"]
    assert find_fillers("어제 갔어요", METRICS.fillers) == []
    assert count_syllables("등본 1통 abc") == 3  # 숫자·영문은 세지 않는다


def test_fake_tts_length_scales_and_speed():
    tts = FakeTts()
    short, long = (
        tts.synthesize("네"),
        tts.synthesize("등본을 떼러 왔어요 잘 부탁드려요"),
    )
    assert long.duration_ms > short.duration_ms
    assert (
        tts.synthesize("등본을 떼러 왔어요", speed=0.5).duration_ms
        > tts.synthesize("등본을 떼러 왔어요").duration_ms
    )


def _wav(tag, channels, rate, bits, payload, size=None, ext=False):
    fmt = struct.pack(
        "<HHIIHH",
        tag,
        channels,
        rate,
        rate * channels * bits // 8,
        channels * bits // 8,
        bits,
    )
    if ext:  # WAVE_FORMAT_EXTENSIBLE: 실제 형식은 SubFormat 앞 2바이트
        fmt = struct.pack(
            "<HHIIHH",
            0xFFFE,
            channels,
            rate,
            rate * channels * bits // 8,
            channels * bits // 8,
            bits,
        )
        fmt += struct.pack("<HHI", 22, bits, 0) + struct.pack("<H", tag) + b"\x00" * 14
    n = len(payload) if size is None else size
    return (
        b"RIFF"
        + struct.pack("<I", 4 + 8 + len(fmt) + 8 + len(payload))
        + b"WAVE"
        + b"fmt "
        + struct.pack("<I", len(fmt))
        + fmt
        + b"data"
        + struct.pack("<I", n)
        + payload
    )


def _as_float32(pcm16_wav: bytes) -> bytes:
    samples, rate = read_wav(pcm16_wav)
    return _wav(
        3, 1, rate, 32, array.array("f", [x / 32767 for x in samples]).tobytes()
    )


def test_float32_wav_gives_same_metrics_as_pcm16():
    """sounddevice 기본 저장 형식(float32)도 읽는다. 파이썬 wave 모듈은 이 형식을 못 읽는다."""
    a = measure(SPEECH, "", AUDIO, METRICS)
    b = measure(_as_float32(SPEECH), "", AUDIO, METRICS)
    assert a == b and b.voiced and b.pause_count == 1


def test_wav_edge_cases():
    pcm = array.array("h", [1000, -1000, 2000, -2000]).tobytes()
    assert read_wav(_wav(1, 1, 16000, 16, pcm))[0] == [1000, -1000, 2000, -2000]
    assert read_wav(_wav(1, 2, 16000, 16, pcm))[0] == [1000, 2000]  # 첫 채널만
    assert read_wav(_wav(1, 1, 16000, 16, pcm, size=0))[0] == [
        1000,
        -1000,
        2000,
        -2000,
    ]  # 스트리밍 파일
    assert read_wav(_wav(1, 1, 16000, 16, pcm, size=0xFFFFFFFF))[1] == 16000
    assert read_wav(_wav(1, 1, 16000, 16, pcm, ext=True))[0] == [
        1000,
        -1000,
        2000,
        -2000,
    ]
    f = array.array("f", [2.0, -2.0, 0.5]).tobytes()  # 범위를 넘으면 잘라 낸다
    assert read_wav(_wav(3, 1, 16000, 32, f))[0] == [32767, -32768, 16383]
    for bad in (
        _wav(1, 1, 16000, 8, b"\x00" * 4),
        _wav(1, 1, 16000, 24, b"\x00" * 6),
        b"RIFFxxxxWAVE",
        b"hello",
        b"",
    ):
        with pytest.raises(UnsupportedAudio):
            read_wav(bad)


def test_measure_rate_pause_and_lead():
    m = measure(SPEECH, "등본 떼러 왔어요", AUDIO, METRICS)
    assert m.voiced
    assert m.leading_silence_ms == pytest.approx(1000, abs=TOL)
    assert m.speech_span_ms == pytest.approx(2000, abs=TOL)
    assert m.pause_count == 1
    assert m.longest_pause_ms == pytest.approx(800, abs=TOL)


def test_measure_silence_and_bad_audio():
    m = measure(make_wav([(2000, 0)]), "", AUDIO, METRICS)
    assert not m.voiced and m.flags == ["no_speech"]
    with pytest.raises(UnsupportedAudio):
        measure(b"not a wav", "", AUDIO, METRICS)


def test_float_wav_with_nan_or_inf_is_unsupported_audio():
    """NaN · 무한대가 든 float WAV는 500이 아니라 UnsupportedAudio가 된다."""
    for bad in (float("nan"), float("inf"), float("-inf")):
        payload = array.array("f", [0.1, bad, 0.2]).tobytes()
        with pytest.raises(UnsupportedAudio):
            read_wav(_wav(3, 1, 16000, 32, payload))
        with pytest.raises(UnsupportedAudio):
            measure(_wav(3, 1, 16000, 32, payload), "", AUDIO, METRICS)
