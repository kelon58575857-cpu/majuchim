import pathlib
import re

from sqlmodel import Session, select

from engine.contract import ClientTimestamps
from engine.db import HintProgressRow, TurnEvent, make_engine
from engine.orchestrator import Orchestrator
from engine.recorder import HintProgress, SqlProgressStore, SqlRecorder
from engine.scenario import load_scenarios
from engine.scoring.base import ScoreResult

SID = "community_center_certificate"
INPUTS = ["등본이요", "여기요", "한 통이요", "빼주세요", "그냥 여기서 할게요"]
# plan.md 4-6의 칸 (이름 · 순서까지 같아야 한다: 바꾸려면 8장 절차)
COLUMNS = [
    "id", "session_id", "participant_code", "turn_index", "scenario_id", "scenario_version",
    "node_id", "curveball_intent", "user_text", "npc_text", "used_fallback", "passed",
    "filled_slots", "scorer_used", "hint_level", "retry_count", "client_npc_output_end",
    "client_user_input_start", "prompt_version", "model_name", "latency_ms", "created_at",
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
    s = eng.start(SID)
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
        None, None, None, "세대원 정보를 포함할지 묻는다", "무인발급기 이용을 권한다",
    ]  # fmt: skip
    first = got[0]
    assert (first.scenario_id, first.scenario_version, first.scorer_used) == (
        SID,
        "0.1",
        "rule",
    )
    assert (first.passed, first.filled_slots, first.retry_count, first.hint_level) == (
        True, ["서류종류"], 0, 2,
    )  # fmt: skip
    # hint_level은 답할 때 보고 있던 힌트 단계. 질문마다 따로라 첫 연습은 모두 모범 문장(2)
    assert [r.hint_level for r in got] == [2, 2, 2, 2, 2]
    assert (first.used_fallback, first.prompt_version, first.model_name) == (
        True,
        "fallback",
        "none",
    )
    assert first.npc_text == "신분증 보여주시겠어요?"  # 사용자에게 실제로 나간 대사
    assert first.latency_ms >= 0 and first.created_at is not None


def test_failed_turn_records_retry_and_hint_level(db_engine):
    eng = engine_with_db(db_engine)
    s = eng.start(SID)
    eng.turn(s.session_id, "음")
    eng.turn(s.session_id, "   ")
    a, b = rows(db_engine)
    # 처음부터 모범 문장(2단계)을 보고 답했고, 실패해도 모범 문장에서 더 올라가지 않는다
    assert (a.passed, a.retry_count, a.hint_level, a.filled_slots) == (False, 1, 2, [])
    assert (b.passed, b.retry_count, b.hint_level, b.user_text) == (False, 2, 2, "   ")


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


class ExplodingRecorder:
    def record(self, event):
        raise RuntimeError("DB 장애")


def test_conversation_continues_when_recording_fails():
    eng = Orchestrator(load_scenarios("scenarios"), recorder=ExplodingRecorder())
    s = eng.start(SID)
    results = [eng.turn(s.session_id, t) for t in INPUTS]
    assert results[-1].finished


def test_sql_recorder_swallows_db_errors():
    # 테이블이 없는 DB에 저장해도 예외를 밖으로 내보내지 않는다
    from sqlmodel import create_engine

    broken = create_engine("sqlite://")
    eng = engine_with_db(broken)
    s = eng.start(SID)
    assert eng.turn(s.session_id, "등본").passed


def test_uncertain_flag_exists_for_future_ai_scorer():
    assert ScoreResult(passed=False, filled_slots=[]).uncertain is False


def test_file_db_is_created_from_url(tmp_path):
    url = f"sqlite:///{tmp_path / 'dev.db'}"
    db = make_engine(url)
    eng = engine_with_db(db)
    s = eng.start(SID)
    eng.turn(s.session_id, "등본")
    assert (tmp_path / "dev.db").exists() and len(rows(db)) == 1


def test_db_rules_no_raw_sql_in_engine():
    pattern = re.compile(r"\btext\(|\.execute\(|exec_driver_sql")
    for f in pathlib.Path("engine").rglob("*.py"):
        found = pattern.search(f.read_text(encoding="utf-8"))
        assert not found, f"{f}: 직접 SQL 금지 (7-4 DB 규칙 1): {found.group()}"


# ---- 힌트 단계 저장소 (plan.md 4-8) ----

HINT_PROGRESS_COLUMNS = [
    "participant_code", "scenario_id", "question_key", "hint_stage", "correct_streak", "updated_at",
]  # fmt: skip


def test_hint_progress_columns_match_the_agreed_structure():
    assert [c.name for c in HintProgressRow.__table__.columns] == HINT_PROGRESS_COLUMNS


def test_sql_progress_store_saves_updates_and_loads(db_engine):
    store = SqlProgressStore(db_engine)
    assert store.load("P-001", SID) == {}
    store.save("P-001", SID, "greeting", HintProgress(hint_stage=2, correct_streak=1))
    store.save("P-001", SID, "greeting", HintProgress(hint_stage=1, correct_streak=0))
    store.save("P-001", SID, "detail#0", HintProgress(hint_stage=2, correct_streak=1))
    store.save("P-002", SID, "greeting", HintProgress(hint_stage=0, correct_streak=1))
    assert store.load("P-001", SID) == {
        "greeting": HintProgress(hint_stage=1, correct_streak=0),
        "detail#0": HintProgress(hint_stage=2, correct_streak=1),
    }
    assert store.load("P-002", SID) == {
        "greeting": HintProgress(hint_stage=0, correct_streak=1)
    }
    with Session(db_engine) as s:
        # 참여자 · 시나리오 · 질문당 한 줄
        assert len(list(s.exec(select(HintProgressRow)))) == 3
