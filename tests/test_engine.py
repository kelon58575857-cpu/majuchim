import pathlib

import pytest

from engine import build_engine
from engine.contract import ScenarioNotFound, SessionFinished, SessionNotFound
from engine.orchestrator import Orchestrator
from engine.scenario import load_scenarios
from engine.scoring.base import ScoreResult

SID = "community_center_certificate"


class AlwaysFail:
    name = "fail"

    def score(self, required_slots, slots, user_text):
        return ScoreResult(passed=False, filled_slots=[])


INPUTS = ["등본이요", "여기요", "한 통이요", "빼주세요", "그냥 여기서 할게요"]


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


def test_fail_keeps_position_and_steps_hints():
    eng = Orchestrator(load_scenarios("scenarios"), scorer=AlwaysFail())
    s = eng.start(SID)
    r1, r2, r3 = (eng.turn(s.session_id, "음") for _ in range(3))
    assert [r.node_id for r in (r1, r2, r3)] == ["greeting"] * 3
    assert [r.retry_count for r in (r1, r2, r3)] == [1, 2, 3]
    assert r1.hint == "어떤 서류가 필요한지 말해보세요"
    assert r3.hint == "'등본 떼러 왔어요'라고 말해보세요"  # 임시(Q3): 마지막 힌트 반복
    assert r1.npc_text == "어떤 일로 오셨어요?"  # 직원 대사에 힌트를 섞지 않는다


def test_blank_utterance_fails_without_scoring():
    eng = build_engine()  # 채점은 항상 통과인 임시 채점기
    for blank in ("", "   "):
        s = eng.start(SID)
        r = eng.turn(s.session_id, blank)
        assert (r.passed, r.node_id, r.retry_count) == (False, "greeting", 1)
        assert r.hint == "어떤 서류가 필요한지 말해보세요"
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
