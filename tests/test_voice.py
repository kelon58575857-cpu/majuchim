import ast
import pathlib

import pytest

from engine.orchestrator import Orchestrator
from engine.scenario import load_scenarios
from voice import build_voice_engine
from voice.contract import UnsupportedAudio, VoiceConfigError
from voice.fake import FakeStt, FakeTts, make_wav
from voice.service import VoiceEngine, load_voice_config

CFG = load_voice_config("config/voice.yaml")
ROOT = pathlib.Path(__file__).resolve().parent.parent
TOL = 60  # 20ms 프레임 단위 오차 허용


def engine(texts=None, confidence=None):
    return VoiceEngine(FakeStt(texts, confidence), FakeTts(), CFG)


# 1초 무음 → 0.6초 말 → 0.8초 멈춤 → 0.6초 말
SPEECH = make_wav([(1000, 0), (600, 8000), (800, 0), (600, 8000)])


def test_measures_rate_pause_and_lead():
    h = engine(["등본 떼러 왔어요"]).listen(SPEECH, "audio/wav")
    m = h.metrics
    assert m.voiced and h.action == "send"
    assert m.leading_silence_ms == pytest.approx(1000, abs=TOL)
    assert m.speech_span_ms == pytest.approx(2000, abs=TOL)
    assert m.pause_count == 1
    assert m.longest_pause_ms == pytest.approx(800, abs=TOL)
    assert m.syllable_count == 7
    assert m.speech_rate == pytest.approx(3.5, abs=0.3)  # 멈춤 포함
    assert m.articulation_rate > m.speech_rate  # 멈춤 제외가 더 빠르다


def test_response_latency_and_barge_in():
    e = engine(["네"])
    m = e.listen(
        SPEECH, "audio/wav", npc_output_end=10_000, record_start=10_500
    ).metrics
    assert m.response_latency_ms == pytest.approx(1500, abs=TOL)
    m = e.listen(
        SPEECH, "audio/wav", npc_output_end=12_000, record_start=10_500
    ).metrics
    assert m.response_latency_ms < 0  # NPC가 끝나기 전에 말함
    assert e.listen(SPEECH, "audio/wav").metrics.response_latency_ms is None


def test_flags_are_for_researchers():
    slow = make_wav([(3500, 0), (600, 8000)])
    m = (
        engine(["네"])
        .listen(slow, "audio/wav", npc_output_end=0, record_start=0)
        .metrics
    )
    assert "slow_response" in m.flags
    m = (
        engine(["등본이요"])
        .listen(make_wav([(300, 8000), (1800, 0), (300, 8000)]), "audio/wav")
        .metrics
    )
    assert "long_pause" in m.flags


def test_silence_is_sent_as_blank_utterance():
    h = engine([""]).listen(make_wav([(2000, 0)]), "audio/wav")
    assert (h.action, h.text, h.reason) == ("send", "", "silence")
    assert h.metrics.flags == ["no_speech"]


def test_quiet_answer_is_kept_when_stt_heard_it():
    """작게 말해 측정이 '무음'이어도 STT가 글자를 돌려줬으면 버리지 않는다."""
    quiet = make_wav([(1000, 150)])  # min_rms(300)보다 작은 소리
    h = engine(["네"]).listen(quiet, "audio/wav")
    assert h.metrics is not None and not h.metrics.voiced  # 측정은 무음
    assert (h.action, h.text, h.reason) == ("send", "네", None)
    assert h.metrics.flags == ["no_speech"]  # 연구자용 표시는 남는다


def test_sound_but_unintelligible_asks_again():
    h = engine([""]).listen(SPEECH, "audio/wav")
    assert (h.action, h.reason) == ("retry", "empty_transcript")
    h = engine(["등본이요"], confidence=0.1).listen(SPEECH, "audio/wav")
    assert (h.action, h.reason) == ("retry", "low_confidence")
    assert (
        engine(["등본이요"], confidence=0.9).listen(SPEECH, "audio/wav").action
        == "send"
    )


def test_non_wav_still_transcribes_without_metrics():
    h = engine().listen("등본이요".encode(), "audio/m4a")
    assert h.text == "등본이요" and h.action == "send"
    assert h.metrics is None and h.metrics_error


def test_bad_wav_and_provider():
    from voice.metrics import measure

    with pytest.raises(UnsupportedAudio):
        measure(b"not a wav", "", CFG.audio, CFG.metrics)
    import os

    os.environ["VOICE_STT_PROVIDER"] = "nope"
    try:
        with pytest.raises(VoiceConfigError):
            build_voice_engine()
    finally:
        del os.environ["VOICE_STT_PROVIDER"]
    assert build_voice_engine().speak("안녕하세요").audio


def test_full_loop_record_stt_dialogue_tts():
    """녹음 → STT → 대화 엔진 → TTS. 이어 붙이는 쪽(서버 API 역할)만 두 모듈을 안다."""
    voice = engine(["등본이요", "여기요"])
    dialogue = Orchestrator(load_scenarios("scenarios"))
    s = dialogue.start("community_center_certificate")
    for _ in range(2):
        heard = voice.listen(SPEECH, "audio/wav")
        assert heard.action == "send"
        r = dialogue.turn(s.session_id, heard.text)
        spoken = voice.speak(r.npc_text)
        assert spoken.mime_type == "audio/wav" and spoken.duration_ms >= 300
    assert r.node_id == "detail"


def _imports(path: pathlib.Path) -> set[str]:
    names: set[str] = set()
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Import):
            names |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            names.add(n.module.split(".")[0])
    return names


def test_voice_and_dialogue_know_nothing_of_each_other():
    for p in (ROOT / "voice").glob("*.py"):
        assert not _imports(p) & {"engine", "api"}, p.name
    for p in (ROOT / "engine").rglob("*.py"):  # 이어 붙이는 api/는 둘 다 알아도 된다
        assert "voice" not in _imports(p), p


def test_fake_text_env_for_the_lab(monkeypatch):
    monkeypatch.setenv("VOICE_FAKE_TEXT", "등본이요")
    assert build_voice_engine().listen(SPEECH, "audio/wav").text == "등본이요"


def test_google_tts_needs_a_key(monkeypatch):
    monkeypatch.delenv("GOOGLE_TTS_API_KEY", raising=False)
    monkeypatch.setenv("VOICE_TTS_PROVIDER", "google")
    with pytest.raises(VoiceConfigError):
        build_voice_engine()
