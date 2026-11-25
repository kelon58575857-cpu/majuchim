import pathlib

import pytest

from engine import build_engine
from engine.contract import ScenarioNotFound, SessionFinished, SessionNotFound
from engine.orchestrator import Orchestrator
from engine.recorder import HintProgress, SqlProgressStore
from engine.scenario import load_scenarios
from engine.scoring.base import ScoreResult

SID = "community_center_certificate"


class AlwaysFail:
    name = "fail"

    def score(self, required_slots, slots, user_text):
        return ScoreResult(passed=False, filled_slots=[])


INPUTS = ["등본이요", "여기요", "한 통이요", "빼주세요", "그냥 여기서 할게요"]
MODEL_GREETING = (
    "'등본 떼러 왔어요'라고 말해보세요"  # 방문 목적 질문의 모범 문장(마지막 힌트)
)


def test_walks_through_to_the_end():
    eng = build_engine()
    s = eng.start(SID)
    assert s.node_id == "greeting"
    results = [eng.turn(s.session_id, t) for t in INPUTS]
    assert [r.node_id for r in results] == [
        "id_check",
        "detail",
        "detail",
        "detail",
        "done",
    ]
    assert [r.finished for r in results] == [False] * 4 + [True]
    with pytest.raises(SessionFinished):
        eng.turn(s.session_id, "또")


def test_unknown_scenario_and_session():
    eng = build_engine()
    with pytest.raises(ScenarioNotFound):
        eng.start("nope")
    with pytest.raises(SessionNotFound):
        eng.turn("nope", "x")


def test_fail_keeps_position_and_repeats_model_sentence():
    eng = Orchestrator(load_scenarios("scenarios"), scorer=AlwaysFail())
    s = eng.start(SID)
    r1, r2, r3 = (eng.turn(s.session_id, "음") for _ in range(3))
    assert [r.node_id for r in (r1, r2, r3)] == ["greeting"] * 3
    assert [r.retry_count for r in (r1, r2, r3)] == [1, 2, 3]
    # 이미 모범 문장 단계라 실패해도 더 올라가지 않고 모범 문장을 반복한다 (임시, Q3)
    assert [r.hint for r in (r1, r2, r3)] == [MODEL_GREETING] * 3
    assert r1.npc_text == "어떤 일로 오셨어요?"  # 직원 대사에 힌트를 섞지 않는다


def test_hint_starts_with_model_sentence_and_fades_after_two_passes():
    eng = build_engine()
    s = eng.start(SID)
    assert s.hint == MODEL_GREETING  # 처음부터 모범 문장
    hints = [eng.turn(s.session_id, t).hint for t in INPUTS]
    assert hints == [
        "'여기 신분증이요'라고 말해보세요",  # 1번 통과: 아직 모범 문장 단계
        "필요한 개수를 말해보세요",  # 2번 연속 통과 → 한 단계 줄임 (단서)
        "넣을지 뺄지 말해보세요",
        None,  # 다시 2번 연속 통과 → 힌트 없음
        None,  # 종료 장면에는 힌트가 없다
    ]


def test_fail_steps_hint_back_up_and_resets_streak():
    eng = build_engine()
    s = eng.start(SID)
    eng.turn(s.session_id, "등본이요")
    assert eng.turn(s.session_id, "여기요").hint == "필요한 개수를 말해보세요"
    r = eng.turn(s.session_id, "음")  # 단서 단계에서 실패 → 모범 문장으로 (임시, Q3)
    assert (r.passed, r.node_id, r.retry_count) == (False, "detail", 1)
    assert r.hint == "'한 통이요'라고 말해보세요"
    assert r.npc_text == "몇 통 필요하세요?"
    # 실패로 연속 횟수가 0이 되어, 1번 통과로는 아직 줄지 않는다
    assert eng.turn(s.session_id, "한 통이요").hint == "'빼주세요'라고 말해보세요"


def test_hint_stage_continues_for_the_same_participant(db_engine):
    store = SqlProgressStore(db_engine)
    eng = Orchestrator(load_scenarios("scenarios"), progress_store=store)
    s = eng.start(SID, participant_code="P-001")
    for t in INPUTS:
        eng.turn(s.session_id, t)
    assert store.load("P-001", SID) == HintProgress(hint_stage=0, correct_streak=1)
    # 다시 시작하면 저장된 단계(힌트 없음)부터 이어간다
    assert eng.start(SID, participant_code="P-001").hint is None
    # 다른 참여자 · 참여자 코드 없음은 모범 문장부터, 코드가 없으면 저장하지 않는다
    assert eng.start(SID, participant_code="P-002").hint == MODEL_GREETING
    s2 = eng.start(SID)
    assert s2.hint == MODEL_GREETING
    eng.turn(s2.session_id, "등본이요")
    assert store.load("P-002", SID) is None


class ExplodingStore:
    def load(self, participant_code, scenario_id):
        raise RuntimeError("DB 장애")

    def save(self, participant_code, scenario_id, progress):
        raise RuntimeError("DB 장애")


def test_conversation_continues_when_progress_store_fails():
    eng = Orchestrator(load_scenarios("scenarios"), progress_store=ExplodingStore())
    s = eng.start(SID, participant_code="P-001")
    assert s.hint == MODEL_GREETING  # 불러오기 실패 → 모범 문장부터
    results = [eng.turn(s.session_id, t) for t in INPUTS]
    assert results[-1].finished


def test_blank_utterance_fails_without_scoring():
    eng = build_engine()  # 채점은 항상 통과인 임시 채점기
    for blank in ("", "   "):
        s = eng.start(SID)
        r = eng.turn(s.session_id, blank)
        assert (r.passed, r.node_id, r.retry_count) == (False, "greeting", 1)
        assert r.hint == MODEL_GREETING
        assert eng.turn(s.session_id, "등본").retry_count == 0


def test_list_scenarios_hides_underscore_but_start_allows(tmp_path):
    src = pathlib.Path("scenarios/community_center_certificate.yaml")
    for name in ("b_scenario", "_dummy", "a_scenario"):
        text = src.read_text(encoding="utf-8").replace(
            "scenario: community_center_certificate", f"scenario: {name}"
        )
        (tmp_path / f"{name}.yaml").write_text(text, encoding="utf-8")
    eng = build_engine(str(tmp_path))
    assert [i.scenario_id for i in eng.list_scenarios()] == ["a_scenario", "b_scenario"]
    assert eng.start("_dummy").node_id == "greeting"


def test_used_fallback_true_without_llm():
    eng = build_engine()
    s = eng.start(SID)
    assert s.used_fallback is True
    assert eng.turn(s.session_id, "등본").used_fallback is True
