import pytest

from engine.contract import ScenarioNotFound, SessionFinished, SessionNotFound
from engine.fake import FAKE_SCENARIO_ID, FakeEngine


def test_fake_walks_to_the_end():
    eng = FakeEngine()
    s = eng.start(FAKE_SCENARIO_ID)
    results = [eng.turn(s.session_id, "네") for _ in range(3)]
    assert [r.node_id for r in results] == ["step_2", "step_3", "done"]
    assert results[-1].finished and all(r.passed for r in results)
    assert [r.outcome for r in results] == ["pass"] * 3
    # 힌트 단계는 연습 동안 고정이라 질문마다 힌트가 나오고, 끝나면 없다
    assert [r.hint is None for r in results] == [False, False, True]
    with pytest.raises(SessionFinished):
        eng.turn(s.session_id, "네")


def test_fake_empty_input_is_asking_back_with_easy_words():
    eng = FakeEngine()
    s = eng.start(FAKE_SCENARIO_ID)
    r = eng.turn(s.session_id, "  ")
    assert (r.passed, r.node_id, r.retry_count) == (False, "step_1", 0)
    assert (r.outcome, r.npc_style, r.retry_step) == ("clarify", "easy", 3)
    assert r.hint and r.hint not in r.npc_text
    assert eng.turn(s.session_id, "네").outcome == "pass"


def test_fake_start_follows_hint_choice():
    eng = FakeEngine()
    first = eng.start(FAKE_SCENARIO_ID)
    assert (first.hint_stage, bool(first.hint)) == (3, True)
    none = eng.start(FAKE_SCENARIO_ID, hint_choice=0)
    assert (none.hint_stage, none.hint) == (0, None)
    assert eng.start(FAKE_SCENARIO_ID, seed=5, mode="evaluation").seed == 5


def test_fake_errors():
    eng = FakeEngine()
    with pytest.raises(ScenarioNotFound):
        eng.start("nope")
    with pytest.raises(SessionNotFound):
        eng.turn("nope", "x")
