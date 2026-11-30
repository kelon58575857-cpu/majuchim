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


MODEL_HINTS = [
    "'여기 신분증이요'라고 말해보세요",
    "'한 통이요'라고 말해보세요",
    "'빼주세요'라고 말해보세요",
    "'그냥 여기서 할게요'라고 말해보세요",
    None,  # 종료 장면에는 힌트가 없다
]
KEYWORD_HINTS = [
    "핵심 단어: 신분증",
    "핵심 단어: 한 통",
    "핵심 단어: 넣어주세요 · 빼주세요",
    "핵심 단어: 네 · 그냥 여기서",
    None,
]


def _practice(eng, participant_code=None):
    """한 번 연습: 시작 힌트와 매 턴 힌트를 모은다."""
    s = eng.start(SID, participant_code=participant_code)
    return s.hint, [eng.turn(s.session_id, t).hint for t in INPUTS]


def test_hint_stage_is_kept_per_question():
    # 힌트 단계는 질문(장면 의도)마다 따로 — 다른 질문을 통과해도 이 질문의 단계는 줄지 않는다
    eng = build_engine()
    first, hints = _practice(eng)
    assert first == MODEL_GREETING  # 처음부터 모범 문장
    assert hints == MODEL_HINTS  # 질문마다 첫 만남이라 모두 모범 문장


def test_hint_fades_model_then_keyword_then_none(db_engine):
    # 같은 질문을 2번 연속 통과할 때마다 한 단계 줄인다: 모범 문장 → 핵심 단어 → 없음 (임시, Q3)
    eng = Orchestrator(
        load_scenarios("scenarios"), progress_store=SqlProgressStore(db_engine)
    )
    assert _practice(eng, "P-001") == (MODEL_GREETING, MODEL_HINTS)  # 1회차: 통과 1번
    assert _practice(eng, "P-001") == (
        MODEL_GREETING,
        MODEL_HINTS,
    )  # 2회차: 시작 힌트는 2번째 통과 전
    assert _practice(eng, "P-001") == (
        "핵심 단어: 등본",
        KEYWORD_HINTS,
    )  # 3회차: 핵심 단어
    assert _practice(eng, "P-001") == ("핵심 단어: 등본", KEYWORD_HINTS)
    assert _practice(eng, "P-001") == (None, [None] * 5)  # 5회차: 힌트 없음


def test_fail_steps_only_that_question_up_and_resets_streak(db_engine):
    store = SqlProgressStore(db_engine)
    eng = Orchestrator(load_scenarios("scenarios"), progress_store=store)
    for _ in range(2):
        _practice(eng, "P-001")  # 모든 질문이 핵심 단어 단계로
    s = eng.start(SID, participant_code="P-001")
    assert s.hint == "핵심 단어: 등본"
    eng.turn(s.session_id, "등본이요")
    r = eng.turn(
        s.session_id, "음"
    )  # 신분증 질문에서 실패 → 이 질문만 모범 문장으로 (비난 없이 한 단계 올림)
    assert (r.passed, r.node_id, r.retry_count) == (False, "id_check", 1)
    assert r.hint == "'여기 신분증이요'라고 말해보세요"
    assert r.npc_text == "신분증 보여주시겠어요?"  # 직원 대사에 힌트를 섞지 않는다
    # 다른 질문의 단계는 그대로
    assert eng.turn(s.session_id, "여기요").hint == "핵심 단어: 한 통"
    saved = store.load("P-001", SID)
    assert saved["id_check"] == HintProgress(hint_stage=2, correct_streak=1)
    assert saved["detail"] == HintProgress(hint_stage=1, correct_streak=0)


def test_hint_progress_saved_only_with_participant_code(db_engine):
    store = SqlProgressStore(db_engine)
    eng = Orchestrator(load_scenarios("scenarios"), progress_store=store)
    _practice(eng, "P-001")
    assert set(store.load("P-001", SID)) == {
        "greeting", "id_check", "detail", "detail#0", "detail#1",
    }  # fmt: skip
    # 다른 참여자 · 참여자 코드 없음은 모범 문장부터, 코드가 없으면 저장하지 않는다
    _practice(eng, "P-001")
    assert eng.start(SID, participant_code="P-002").hint == MODEL_GREETING
    assert _practice(eng) == (MODEL_GREETING, MODEL_HINTS)
    assert store.load("P-002", SID) == {}


class ExplodingStore:
    def load(self, participant_code, scenario_id):
        raise RuntimeError("DB 장애")

    def save(self, participant_code, scenario_id, question_key, progress):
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
