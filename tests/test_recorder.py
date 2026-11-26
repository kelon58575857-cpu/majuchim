import pathlib
import re

from sqlmodel import Session, select

from engine.contract import ClientTimestamps
from engine.db import HintChoiceRow, TurnEvent, make_engine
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
    "outcome", "clarified", "npc_style", "retry_step", "question_key",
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


def test_failed_turn_records_retry_and_hint_level(db_engine):
    eng = engine_with_db(db_engine)
    s = eng.start(SID)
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
