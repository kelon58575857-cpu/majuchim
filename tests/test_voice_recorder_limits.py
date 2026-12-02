"""기록 · 상한."""

import pytest
from sqlmodel import Session, select

from voice.contract import LimitExceeded
from voice.fake import FakeStt, FakeTts, make_wav
from voice.recorder import VoiceEvent, VoiceRecorder, make_voice_db
from voice.service import VoiceEngine, load_voice_config

CFG = load_voice_config("config/voice.yaml")
SPEECH = make_wav([(800, 0), (500, 8000), (700, 0), (500, 8000)])


def make(recorder=None, texts=("등본이요",)):
    return VoiceEngine(FakeStt(list(texts)), FakeTts(), CFG, recorder)


def test_recorder_stores_text_and_metrics_but_no_audio():
    db = make_voice_db("sqlite://")
    h = make(VoiceRecorder(db)).listen(
        SPEECH, "audio/wav", npc_output_end=0, record_start=0, session_id="s1"
    )
    with Session(db) as s:
        row = s.exec(select(VoiceEvent)).one()
    assert (row.session_id, row.text, row.action) == ("s1", "등본이요", "send")
    assert row.stt_provider == "fake" and row.pause_count == 1
    assert row.response_latency_ms == h.metrics.response_latency_ms
    assert not any(isinstance(v, bytes) for v in row.model_dump().values())


def test_recorder_failure_does_not_stop_the_turn():
    broken = VoiceRecorder(object())  # 잘못된 DB여도 삼킨다
    assert make(broken).listen(SPEECH, "audio/wav").action == "send"


def test_limits():
    eng = make()
    with pytest.raises(LimitExceeded):
        eng.listen(b"0" * (CFG.limits.max_audio_bytes + 1), "audio/wav")
    with pytest.raises(LimitExceeded):
        eng.speak("가" * (CFG.limits.max_tts_chars + 1))
