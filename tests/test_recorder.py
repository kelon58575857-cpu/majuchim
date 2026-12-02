import pathlib
import re
import sqlite3

import pytest
from conftest import TEST_SEED as SEED
from sqlmodel import Session, select

from engine.contract import ClientTimestamps
from engine.db import (
    HintChoiceRow,
    OutdatedDatabase,
    TurnEvent,
    archive_outdated_file,
    make_engine,
)
from engine.orchestrator import Orchestrator
from engine.recorder import SqlChoiceStore, SqlRecorder
from engine.scenario import load_scenarios
from engine.scoring.base import ScoreResult

SID = "community_center_certificate"
INPUTS = ["등본이요", "여기요", "한 통이요", "회사에 낼 거예요", "안 나오게 해 주세요"]
# plan.md 4-6의 칸 (이름 · 순서까지 같아야 한다: 바꾸려면 8장 절차)
COLUMNS = [
    "id", "session_id", "participant_code", "turn_index", "scenario_id", "scenario_version",
    "node_id", "curveball_intent", "user_text", "npc_text", "used_fallback", "passed",
    "filled_slots", "scorer_used", "hint_level", "retry_count", "client_npc_output_end",
    "client_user_input_start", "prompt_version", "model_name", "latency_ms",
    "outcome", "clarified", "prior_tries", "npc_style", "retry_step", "question_key",
    "session_seed", "session_mode", "created_at",
]  # fmt: skip


def engine_with_db(db):
    return Orchestrator(load_scenarios("scenarios"), recorder=SqlRecorder(db))


def rows(db):
    with Session(db) as s:
        return list(s.exec(select(TurnEvent).order_by(TurnEvent.id)))


def test_table_columns_match_the_agreed_structure():
    assert [c.name for c in TurnEvent.__table__.columns] == COLUMNS


def test_every_turn_is_recorded_with_graded_node_and_curveball(db_engine):
    eng = engine_with_db(db_engine)
    s = eng.start(SID, seed=SEED)
    assert rows(db_engine) == []  # start는 기록을 남기지 않는다
    for text in INPUTS:
        eng.turn(s.session_id, text)
    got = rows(db_engine)
    assert [r.turn_index for r in got] == [0, 1, 2, 3, 4]
    # 기록의 node_id는 '채점한' 장면: TurnResult.node_id(다음 장면)와 다르다
    assert [r.node_id for r in got] == [
        "greeting",
        "id_check",
        "detail",
        "detail",
        "detail",
    ]
    assert [r.curveball_intent for r in got] == [
        None, None, None,
        "등본을 어디에 낼 건지 묻는다",
        "주민등록번호 뒷자리를 나오게 할지 안 나오게 할지 묻는다",
    ]  # fmt: skip
    first = got[0]
    assert (first.scenario_id, first.scenario_version, first.scorer_used) == (
        SID,
        "0.2",
        "rule",
    )
    assert (first.passed, first.filled_slots, first.retry_count, first.hint_level) == (
        True, ["서류종류"], 0, 3,
    )  # fmt: skip
    # hint_level은 답할 때 보고 있던 힌트 단계. 고른 단계가 없는 첫 연습은 모두 모범 문장(3)
    assert [r.hint_level for r in got] == [3, 3, 3, 3, 3]
    assert (first.used_fallback, first.prompt_version, first.model_name) == (
        True,
        "fallback",
        "none",
    )
    assert first.npc_text == "신분증 보여주시겠어요?"  # 사용자에게 실제로 나간 대사
    assert first.latency_ms >= 0 and first.created_at is not None
    # 채점한 질문 키: 기본 질문은 node_id, 돌발질문은 node_id#돌발질문 id
    assert [r.question_key for r in got] == [
        "greeting", "id_check", "detail", "detail#submit_to", "detail#rrn_back",
    ]  # fmt: skip
    # 회기의 seed · 종류를 턴마다 남겨, 같은 seed로 같은 회기를 다시 볼 수 있다
    assert {(r.session_seed, r.session_mode) for r in got} == {(25, "practice")}
    assert {(r.outcome, r.clarified, r.npc_style, r.retry_step) for r in got} == {
        ("pass", False, "counter", 0)
    }


def test_prior_tries_tells_a_first_try_pass_from_a_pass_after_re_asks(db_engine):
    # 통과 줄 하나만 보고 '한 번에 통과'인지 가린다 (4-6, ADR-004 6장)
    eng = engine_with_db(db_engine)
    s = eng.start(SID, seed=SEED, hint_choice=0)
    for t in ["음", "음", "음", "등본이요", "여기요"]:
        eng.turn(s.session_id, t)
    got = rows(db_engine)
    assert [(r.question_key, r.outcome, r.prior_tries) for r in got] == [
        ("greeting", "fail", 0),
        ("greeting", "fail", 1),
        ("greeting", "fail", 2),
        ("greeting", "pass", 3),  # 직원이 세 번 다시 묻고 쉬운 말로 푼 뒤 통과
        ("id_check", "pass", 0),  # 한 번에 통과 (힌트 없음 → 혼자 통과)
    ]
    assert (
        got[3].retry_count == 0
    )  # retry_count는 통과하면 0이라 이것만으로는 못 가린다


def test_failed_turn_records_retry_and_hint_level(db_engine):
    eng = engine_with_db(db_engine)
    s = eng.start(SID, seed=SEED)
    eng.turn(s.session_id, "음")
    eng.turn(s.session_id, "   ")
    eng.turn(s.session_id, "등본이요")
    a, b, c = rows(db_engine)
    # 첫 연습이라 모범 문장(3)을 보고 답했고, 실패해도 힌트 단계는 바뀌지 않는다
    assert (a.passed, a.retry_count, a.hint_level, a.filled_slots) == (False, 1, 3, [])
    assert (a.outcome, a.npc_style, a.retry_step) == ("fail", "counter", 1)
    # 말 없음은 되묻기: 실패 횟수는 그대로, 직원은 쉬운 말
    assert (b.passed, b.retry_count, b.hint_level, b.user_text) == (False, 1, 3, "   ")
    assert (b.outcome, b.clarified, b.npc_style, b.retry_step) == (
        "clarify",
        True,
        "easy",
        3,
    )
    # 되묻고 나서 통과: clarified로 '혼자 통과'와 가른다
    assert (c.outcome, c.clarified, c.question_key) == ("pass", True, "greeting")
    assert not a.clarified


def test_client_timestamps_and_participant_code_are_stored(db_engine):
    eng = engine_with_db(db_engine)
    s = eng.start(SID, participant_code="P-001")
    ts = ClientTimestamps(npc_output_end=1759370000000, user_input_start=1759370004200)
    eng.turn(s.session_id, "등본", client_ts=ts)
    eng.turn(s.session_id, "여기요")
    a, b = rows(db_engine)
    assert (a.client_npc_output_end, a.client_user_input_start) == (
        1759370000000,
        1759370004200,
    )
    assert (b.client_npc_output_end, b.client_user_input_start) == (None, None)
    assert a.participant_code == b.participant_code == "P-001"


def test_client_timestamps_fit_postgres_columns():
    # 앱 측정 시각은 Date.now() 밀리초(약 1.7조)라 Postgres integer(약 21억까지)에 들어가지 않는다.
    # 12월 Supabase 전환 때 앱 턴 기록이 조용히 빠지지 않게 BIGINT여야 한다 (SQLite는 원래 64비트)
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateTable

    ddl = str(CreateTable(TurnEvent.__table__).compile(dialect=postgresql.dialect()))
    lines = [line.strip().rstrip(",") for line in ddl.splitlines()]
    cols = dict(line.split(" ", 1) for line in lines if line.startswith("client_"))
    assert cols == {
        "client_npc_output_end": "BIGINT",
        "client_user_input_start": "BIGINT",
    }


class ExplodingRecorder:
    def record(self, event):
        raise RuntimeError("DB 장애")


def test_conversation_continues_when_recording_fails():
    eng = Orchestrator(load_scenarios("scenarios"), recorder=ExplodingRecorder())
    s = eng.start(SID, seed=SEED)
    results = [eng.turn(s.session_id, t) for t in INPUTS]
    assert results[-1].finished


def test_sql_recorder_errors_do_not_stop_the_conversation():
    # 표가 없는 DB: SQL 기록기는 오류를 밖으로 내고, 진행 관리가 받아서 대화를 이어간다
    from sqlalchemy.exc import OperationalError
    from sqlmodel import create_engine

    broken = create_engine("sqlite://")
    with pytest.raises(OperationalError):  # no such table
        SqlRecorder(broken).record(sample_event())
    eng = engine_with_db(broken)
    s = eng.start(SID, seed=SEED)
    assert eng.turn(s.session_id, "등본").passed


def sample_event() -> TurnEvent:
    return TurnEvent(
        session_id="s", turn_index=0, scenario_id=SID, scenario_version="0.2",
        node_id="greeting", user_text="등본", npc_text="네", used_fallback=True,
        passed=True, filled_slots=["서류종류"], scorer_used="rule", hint_level=3,
        retry_count=0, prompt_version="fallback", model_name="none", latency_ms=1,
        outcome="pass", clarified=False, prior_tries=0, npc_style="counter",
        retry_step=0, question_key="greeting", session_seed=SEED, session_mode="practice",
    )  # fmt: skip


def _outdated_db(path) -> None:
    """예전 구조(prior_tries 칸이 없음)의 DB 파일을 만들고 기록 한 줄을 넣는다."""
    db = make_engine(f"sqlite:///{path}")
    SqlRecorder(db).record(sample_event())
    db.dispose()
    con = sqlite3.connect(path)
    con.execute("ALTER TABLE turn_event DROP COLUMN prior_tries")
    con.commit()
    con.close()


def test_outdated_db_file_is_kept_aside_and_a_new_one_is_made(tmp_path):
    # 예전 구조의 DB 파일로 시작하면, 기록이 조용히 사라지는 대신 그 파일을 보관용으로 옮기고 새로 만든다
    path = tmp_path / "majuchim.db"
    _outdated_db(path)

    db = make_engine(f"sqlite:///{path}")

    archived = list(tmp_path.glob("majuchim.*.old.db"))
    assert len(archived) == 1, "예전 파일은 지우지 않고 보관한다"
    con = sqlite3.connect(archived[0])
    assert con.execute("SELECT count(*) FROM turn_event").fetchone() == (1,)
    con.close()
    eng = engine_with_db(db)  # 새 파일에는 새 구조로 기록이 쌓인다
    s = eng.start(SID, seed=SEED)
    eng.turn(s.session_id, "등본")
    assert len(rows(db)) == 1 and rows(db)[0].prior_tries == 0


def test_outdated_db_twice_keeps_both_old_files(tmp_path):
    path = tmp_path / "majuchim.db"
    for _ in range(2):
        _outdated_db(path)
        make_engine(f"sqlite:///{path}").dispose()
    assert len(list(tmp_path.glob("majuchim.*.old.db"))) == 2


def test_outdated_server_db_cannot_be_moved_so_it_stops():
    # Postgres(Supabase)는 파일이 아니라 옮길 수 없다: 조용히 기록을 잃지 않게 멈춘다
    with pytest.raises(OutdatedDatabase, match="turn_event.prior_tries"):
        archive_outdated_file("postgresql://u@localhost/db", ["turn_event.prior_tries"])


def test_db_errors_do_not_carry_user_text(db_engine):
    # 저장 오류 메시지(로그에 남는다)에 이용자 발화를 싣지 않는다
    from sqlalchemy.exc import IntegrityError

    event = sample_event()
    event.id = 1
    SqlRecorder(db_engine).record(event)
    again = sample_event()
    again.id = 1  # 같은 기본 키로 한 번 더 넣어 오류를 낸다
    again.user_text = "비밀스러운 발화"
    try:
        SqlRecorder(db_engine).record(again)
    except IntegrityError as exc:
        assert "비밀스러운 발화" not in str(exc)
    else:
        raise AssertionError("오류가 나야 한다")


def test_uncertain_flag_exists_for_future_ai_scorer():
    assert ScoreResult(passed=False, filled_slots=[]).uncertain is False


def test_file_db_is_created_from_url(tmp_path):
    url = f"sqlite:///{tmp_path / 'dev.db'}"
    db = make_engine(url)
    eng = engine_with_db(db)
    s = eng.start(SID, seed=SEED)
    eng.turn(s.session_id, "등본")
    assert (tmp_path / "dev.db").exists() and len(rows(db)) == 1


def test_db_rules_no_raw_sql_in_engine():
    pattern = re.compile(r"\btext\(|\.execute\(|exec_driver_sql")
    for f in pathlib.Path("engine").rglob("*.py"):
        found = pattern.search(f.read_text(encoding="utf-8"))
        assert not found, f"{f}: 직접 SQL 금지 (7-4 DB 규칙 1): {found.group()}"


# ---- 힌트 단계 선택 저장소 (plan.md 4-8) ----

HINT_CHOICE_COLUMNS = ["participant_code", "scenario_id", "hint_stage", "updated_at"]


def test_hint_choice_columns_match_the_agreed_structure():
    assert [c.name for c in HintChoiceRow.__table__.columns] == HINT_CHOICE_COLUMNS


def test_sql_choice_store_saves_updates_and_loads(db_engine):
    store = SqlChoiceStore(db_engine)
    assert store.load("P-001", SID) is None
    store.save("P-001", SID, 2)
    store.save("P-001", SID, 1)
    store.save("P-002", SID, 0)
    assert (store.load("P-001", SID), store.load("P-002", SID)) == (1, 0)
    with Session(db_engine) as s:
        # 참여자 · 시나리오당 한 줄
        assert len(list(s.exec(select(HintChoiceRow)))) == 2


def test_outdated_db_file_in_use_stops_with_a_clear_message(tmp_path, monkeypatch):
    # Windows는 다른 프로그램(예전 서버, DB Browser)이 연 파일의 이름을 바꿀 수 없다 (WinError 32)
    path = tmp_path / "majuchim.db"
    _outdated_db(path)

    def in_use(self, target):
        raise PermissionError(32, "다른 프로세스가 파일을 사용 중")

    monkeypatch.setattr(pathlib.Path, "rename", in_use)
    with pytest.raises(OutdatedDatabase, match="다른 프로그램이 DB 파일을 쓰고 있다"):
        make_engine(f"sqlite:///{path}")
    assert path.exists() and not list(tmp_path.glob("*.old.db")), (
        "원래 파일은 그대로 둔다"
    )


def _old_server_table(path) -> None:
    """BIGINT 전(#23 전)에 만든 표: 앱 시각 칸이 INTEGER다 (11월 Supabase 리허설 때 남은 표 모양)."""
    import sqlalchemy as sa
    from sqlmodel import SQLModel

    old = sa.MetaData()
    sa.Table(
        "turn_event",
        old,
        *[
            sa.Column(
                c.name,
                sa.Integer if c.name.startswith("client_") else c.type,
                primary_key=c.primary_key,
                nullable=c.nullable,
            )
            for c in SQLModel.metadata.tables["turn_event"].columns
        ],
    )
    db = sa.create_engine(f"sqlite:///{path}")
    old.create_all(db)
    db.dispose()


def test_server_db_with_narrow_time_columns_stops_and_says_how_to_fix(
    tmp_path, monkeypatch
):
    # Postgres integer(약 21억)에는 앱 시각(ms, 약 1.7조)이 안 들어간다. 칸 이름은 다 있어도 멈춘다
    import engine.db as db_module

    path = tmp_path / "server.db"
    _old_server_table(path)
    real_create = db_module._create

    def as_server_db(url):
        eng = real_create(url)
        eng.dialect.name = (
            "postgresql"  # 여기엔 Postgres가 없어 서버 DB처럼 보이게 한다
        )
        return eng

    monkeypatch.setattr(db_module, "_create", as_server_db)
    with pytest.raises(OutdatedDatabase) as err:
        make_engine(f"sqlite:///{path}")
    msg = str(err.value)
    for col in ("client_npc_output_end", "client_user_input_start"):
        assert f"ALTER TABLE turn_event ALTER COLUMN {col} TYPE BIGINT;" in msg


def test_sqlite_file_with_old_integer_time_columns_is_fine(tmp_path):
    # SQLite 정수는 늘 64비트라 종류가 INTEGER여도 큰 시각이 그대로 들어간다
    path = tmp_path / "majuchim.db"
    _old_server_table(path)
    db = make_engine(f"sqlite:///{path}")
    assert not list(tmp_path.glob("*.old.db"))
    eng = engine_with_db(db)
    s = eng.start(SID, seed=SEED)
    ts = ClientTimestamps(
        npc_output_end=1_764_480_000_000, user_input_start=1_764_480_004_200
    )
    eng.turn(s.session_id, "등본", ts)
    assert rows(db)[0].client_npc_output_end == 1_764_480_000_000


def test_migration_file_fixes_every_narrow_column():
    # 엔진이 멈추며 가리키는 파일이 있고, 앱 시각 칸 둘을 모두 BIGINT로 바꾸며, 표가 없어도 돈다
    sql = pathlib.Path(
        "migrations/2026-11-30_turn_event_client_ts_bigint.sql"
    ).read_text(encoding="utf-8")
    assert "ALTER TABLE IF EXISTS public.turn_event" in sql
    for col in ("client_npc_output_end", "client_user_input_start"):
        assert f"ALTER COLUMN {col} TYPE BIGINT" in sql
