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


def test_old_voice_table_is_kept_aside_and_replaced(tmp_path):
    """칸이 빠진 예전 표는 지우지 않고 이름을 바꿔 두고, 새 표로 기록이 저장된다.

    대화 기록과 같은 DB 파일을 쓰므로 파일 전체가 아니라 voice_event 표만 옮긴다.
    """
    import sqlalchemy as sa

    url = f"sqlite:///{tmp_path / 'm.db'}"
    raw = sa.create_engine(url)
    with raw.begin() as c:
        c.execute(
            sa.text(
                "CREATE TABLE voice_event (id INTEGER PRIMARY KEY, session_id TEXT, text TEXT)"
            )
        )
        c.execute(
            sa.text(
                "INSERT INTO voice_event (session_id, text) VALUES ('old', '예전 기록')"
            )
        )
        c.execute(
            sa.text("CREATE TABLE turn_event (id INTEGER PRIMARY KEY)")
        )  # 같은 파일의 다른 표
        c.execute(sa.text("INSERT INTO turn_event (id) VALUES (1)"))
    raw.dispose()

    db = make_voice_db(url)
    names = sa.inspect(db).get_table_names()
    old = [n for n in names if n.startswith("voice_event_old_")]
    assert len(old) == 1 and "voice_event" in names
    with db.connect() as c:
        assert c.execute(sa.text(f"SELECT text FROM {old[0]}")).scalar() == "예전 기록"
        assert (
            c.execute(sa.text("SELECT COUNT(*) FROM turn_event")).scalar() == 1
        )  # 건드리지 않음
    with Session(db) as s:  # 새 표에는 저장이 된다
        s.add(
            VoiceEvent(
                session_id="s1",
                stt_provider="fake",
                text="새 기록",
                action="send",
                stt_latency_ms=1,
                flags=[],
            )
        )
        s.commit()
        assert s.exec(sa.text("SELECT COUNT(*) FROM voice_event")).scalar() == 1
