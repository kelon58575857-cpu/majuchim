"""음성 기록 저장소 — 저장이 실패해도 이용자 발화가 오류 메시지에 남지 않는다."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from voice.recorder import VoiceEvent, make_voice_db

SECRET = "비밀스러운 발화"


def test_failed_save_does_not_leak_the_utterance():
    db = make_voice_db("sqlite://")
    with Session(db) as s:  # 예전 모양의 표로 바꿔 저장을 실패시킨다
        s.exec(text("DROP TABLE voice_event"))
        s.exec(
            text("CREATE TABLE voice_event (id INTEGER PRIMARY KEY, session_id TEXT)")
        )
        s.commit()
    with Session(db) as s:
        s.add(
            VoiceEvent(
                session_id="s1",
                stt_provider="fake",
                text=SECRET,
                action="send",
                stt_latency_ms=1,
                flags=[],
            )
        )
        with pytest.raises(SQLAlchemyError) as e:
            s.commit()
    assert SECRET not in str(e.value)
