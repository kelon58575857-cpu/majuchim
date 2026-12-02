from voice.fake import FakeStt, FakeTts, make_wav
from voice.safety import detect_alerts
from voice.service import VoiceEngine, load_voice_config

CFG = load_voice_config("config/voice.yaml")
SPEECH = make_wav([(500, 0), (600, 8000)])


def alerts(text):
    return detect_alerts(text, CFG.safety)


def test_detects_self_harm_and_abuse():
    assert alerts("너무 힘들어서 죽고 싶어요") == ["self_harm"]
    assert alerts("요즘 자해를 했어요") == ["self_harm"]
    assert alerts("집에서 계속 맞고 있어요") == ["abuse"]
    assert alerts("죽고싶다 그리고 맞고 있어") == ["self_harm", "abuse"]


def test_ordinary_speech_is_not_flagged():
    # 수업 코드는 "맞았"만으로 학대로 잡았다 — 일상 발화는 걸리면 안 된다
    for t in [
        "문제를 맞았어요",
        "정답을 맞혔어요",
        "배고파 죽겠어요",
        "등본 떼러 왔어요",
        "사진이 사라졌어요",
        "",
    ]:
        assert alerts(t) == [], t


def test_alert_reaches_heard_utterance_but_not_flow():
    e = VoiceEngine(FakeStt(["죽고 싶어요"]), FakeTts(), CFG)
    h = e.listen(SPEECH, "audio/wav")
    assert h.alerts == ["self_harm"]
    assert (
        h.action == "send" and h.text == "죽고 싶어요"
    )  # 감지해도 흐름(대화 진행)은 바꾸지 않는다
    assert (
        VoiceEngine(FakeStt(["안녕하세요"]), FakeTts(), CFG)
        .listen(SPEECH, "audio/wav")
        .alerts
        == []
    )


def _saved_alerts(text_):
    from sqlmodel import Session, select

    from voice.recorder import VoiceEvent, VoiceRecorder, make_voice_db

    db = make_voice_db("sqlite://")
    h = VoiceEngine(FakeStt([text_]), FakeTts(), CFG).listen(SPEECH, "audio/wav")
    VoiceRecorder(db).record("s1", "fake", h)
    with Session(db) as s:
        return s.exec(select(VoiceEvent)).one().alerts


def test_detected_alert_is_saved_with_the_event():
    assert _saved_alerts("죽고 싶어요") == ["self_harm"]
    assert _saved_alerts("죽고싶다 그리고 맞고 있어") == ["self_harm", "abuse"]


def test_no_alert_saves_empty_list():
    assert _saved_alerts("안녕하세요") == []


def test_alert_save_keeps_no_audio_column():
    from voice.recorder import VoiceEvent

    cols = {c.name for c in VoiceEvent.__table__.columns}
    assert not {c for c in cols if "audio" in c or "wav" in c}
    assert "alerts" in cols
