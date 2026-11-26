import pathlib

import pytest

from engine import build_engine
from engine.contract import ScenarioNotFound, SessionFinished, SessionNotFound
from engine.npc.guardrail import is_choice_question
from engine.orchestrator import MAX_TRIES, Orchestrator
from engine.recorder import SqlChoiceStore
from engine.scenario import load_scenarios
from engine.scoring.base import ScoreResult

SID = "community_center_certificate"


class AlwaysFail:
    name = "fail"

    def score(self, required_slots, slots, user_text):
        return ScoreResult(passed=False, filled_slots=[])


INPUTS = ["등본이요", "여기요", "한 통이요", "회사에 낼 거예요", "안 나오게 해 주세요"]
MODEL_GREETING = (  # 방문 목적 질문의 모범 문장(마지막 힌트). 창구 말의 뜻을 쉬운 말로 풀어 준다
    "무슨 일로 왔는지 묻는 말이에요. '등본 떼러 왔어요'라고 해 보세요"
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


EASY_GREETING = "무슨 일로 왔는지 여쭤본 거예요. 어떤 서류가 필요하세요?"


def test_fail_re_asks_in_order_same_words_other_words_easy_words():
    eng = Orchestrator(load_scenarios("scenarios"), scorer=AlwaysFail())
    s = eng.start(SID)
    r1, r2, r3 = (eng.turn(s.session_id, "음") for _ in range(3))
    assert [r.node_id for r in (r1, r2, r3)] == ["greeting"] * 3
    assert [r.retry_count for r in (r1, r2, r3)] == [1, 2, 3]
    assert [r.outcome for r in (r1, r2, r3)] == ["fail"] * 3
    # 1번째 같은 말 다시(음성은 천천히) → 2번째 다른 표현(창구 말투) → 3번째 쉬운 말 (4-4)
    assert [(r.retry_step, r.npc_style) for r in (r1, r2, r3)] == [
        (1, "counter"),
        (2, "counter"),
        (3, "easy"),
    ]
    assert [r.npc_text for r in (r1, r2, r3)] == [
        "어떻게 오셨어요?",
        "무슨 서류 떼러 오셨어요?",
        EASY_GREETING,
    ]
    # 고른 단계가 없으면 모범 문장. 실패해도 힌트 단계는 바뀌지 않는다 (4-4)
    assert [r.hint for r in (r1, r2, r3)] == [MODEL_GREETING] * 3
    assert all(
        MODEL_GREETING not in r.npc_text for r in (r1, r2, r3)
    )  # 대사와 힌트는 따로


def test_after_max_tries_the_clerk_wraps_up_and_moves_on():
    eng = Orchestrator(load_scenarios("scenarios"), scorer=AlwaysFail())
    s = eng.start(SID)
    results = [eng.turn(s.session_id, "음") for _ in range(MAX_TRIES)]
    last = results[-1]
    assert (last.outcome, last.node_id, last.retry_count, last.passed) == (
        "wrap",
        "id_check",
        0,
        False,
    )
    # 정리하는 말 + 다음 질문을 처음 묻는 말 (창구 말투)
    assert last.npc_text == "등본 떼러 오신 걸로 도와드릴게요. 신분증 보여주시겠어요?"
    assert (last.npc_style, last.retry_step) == ("counter", 0)
    r = eng.turn(s.session_id, "음")  # 새 질문은 다시 1번째 다시 묻기부터
    assert (r.retry_step, r.npc_text) == (1, "신분증 보여주시겠어요?")


def test_failing_every_question_still_reaches_the_end():
    # 같은 자리에서 끝없이 맴돌지 않는다: 질문마다 MAX_TRIES번이면 다음으로 넘어간다
    eng = Orchestrator(load_scenarios("scenarios"), scorer=AlwaysFail())
    s = eng.start(SID)
    results = [eng.turn(s.session_id, "음") for _ in range(5 * MAX_TRIES)]
    assert results[-1].finished and results[-1].outcome == "wrap"
    assert results[-1].npc_text == (
        "뒷자리는 안 나오게 해 드릴게요. 네, 여기 등본 나왔습니다. 안녕히 가세요."
    )
    assert results[-1].hint is None


@pytest.mark.parametrize("text", ["뭐라고요?", "네?", "무슨 뜻이에요?", "몰라요"])
def test_asking_back_gets_easy_words_and_is_not_a_failure(text):
    eng = build_engine()
    s = eng.start(SID)
    r = eng.turn(s.session_id, text)
    assert (r.outcome, r.passed, r.node_id, r.retry_count) == (
        "clarify",
        False,
        "greeting",
        0,
    )
    assert (r.npc_style, r.retry_step, r.npc_text) == ("easy", 3, EASY_GREETING)
    assert r.hint == MODEL_GREETING  # 되묻기도 힌트 단계를 바꾸지 않는다


def test_once_easy_the_question_stays_easy_and_next_question_is_counter_speech():
    eng = build_engine()
    s = eng.start(SID)
    eng.turn(s.session_id, "뭐라고요?")  # 되묻기 → 쉬운 말
    r = eng.turn(s.session_id, "음")  # 그 뒤 실패도 쉬운 말로 (같은 말 다시가 아니라)
    assert (r.outcome, r.retry_count, r.npc_style, r.npc_text) == (
        "fail",
        1,
        "easy",
        EASY_GREETING,
    )
    r = eng.turn(s.session_id, "등본이요")
    assert (r.outcome, r.npc_style, r.npc_text) == (
        "pass",
        "counter",
        "신분증 보여주시겠어요?",
    )


def test_asking_back_counts_toward_wrap_up():
    # 되묻기는 실패로 세지 않지만, 같은 질문에서 끝없이 반복되지 않게 정리 횟수에는 넣는다
    eng = build_engine()
    s = eng.start(SID)
    results = [eng.turn(s.session_id, "네?") for _ in range(MAX_TRIES)]
    assert [r.outcome for r in results] == ["clarify"] * (MAX_TRIES - 1) + ["wrap"]
    assert all(r.retry_count == 0 for r in results)


def test_either_or_question_keeps_its_shape_in_every_re_ask():
    eng = build_engine()
    s = eng.start(SID)
    for t in INPUTS[:4]:
        r = eng.turn(s.session_id, t)
    lines = [r.npc_text] + [eng.turn(s.session_id, "음").npc_text for _ in range(3)]
    # 처음 · 같은 말 · 다른 표현 · 쉬운 말 모두 '~할까요, ~할까요?' 모양 ("네"만으로 답하지 않게)
    assert all(is_choice_question(line) for line in lines), lines
    assert len(set(lines[1:])) == 3


MODEL_HINTS = [
    "'여기 신분증이요'라고 해 보세요",
    "'한 통이요'라고 해 보세요",
    "등본을 어디에 낼 건지 묻는 말이에요. '회사에 낼 거예요'라고 해 보세요",
    "주민번호 뒤 7자리를 보이게 할지 묻는 말이에요. '안 나오게 해 주세요'라고 해 보세요",
    None,  # 종료 장면에는 힌트가 없다
]
KEYWORD_HINTS = [
    "넣을 말: 신분증",
    "넣을 말: 한 통",
    "넣을 말: 낼 곳 (회사, 학교, 은행 등)",
    "넣을 말: 나오게 또는 안 나오게",
    None,
]


BLANK_GREETING = (
    "'___ 떼러 왔어요'라고 해 보세요 (___: 같이 사는 가족이 함께 나오는 서류)"
)
BLANK_HINTS = [
    "'여기 ___이요'라고 해 보세요 (___: 얼굴 사진이 있는 주민등록증 같은 카드)",
    "'___ 통이요'라고 해 보세요 (___: 필요한 장 수)",
    "'___에 낼 거예요'라고 해 보세요 (___: 일하러 가는 곳)",
    "'안 ___ 해 주세요'라고 해 보세요 (___: 보이게)",
    None,
]


def _practice(eng, participant_code=None, hint_choice=None):
    """한 번 연습: 힌트 단계, 시작 힌트, 매 턴 힌트를 모은다."""
    s = eng.start(SID, participant_code=participant_code, hint_choice=hint_choice)
    return s.hint_stage, s.hint, [eng.turn(s.session_id, t).hint for t in INPUTS]


def test_first_practice_shows_model_sentence_for_every_question():
    # 고른 단계가 없는 첫 연습은 모든 질문에 모범 문장 (4-4)
    assert _practice(build_engine()) == (3, MODEL_GREETING, MODEL_HINTS)


@pytest.mark.parametrize(
    ("stage", "first", "rest"),
    [
        (3, MODEL_GREETING, MODEL_HINTS),
        (2, BLANK_GREETING, BLANK_HINTS),
        (1, "넣을 말: 등본", KEYWORD_HINTS),
        (0, None, [None] * 5),
    ],
)
def test_chosen_stage_is_used_for_the_whole_practice(stage, first, rest):
    assert _practice(build_engine(), hint_choice=stage) == (stage, first, rest)


def test_failure_does_not_change_the_chosen_stage():
    # 고른 단계로 고정: 실패해도 힌트 단계는 그대로 (실패했을 때 돕는 건 직원이 다시 묻는 쪽, 4-4)
    eng = Orchestrator(load_scenarios("scenarios"), scorer=AlwaysFail())
    s = eng.start(SID, hint_choice=1)
    assert [eng.turn(s.session_id, "음").hint for _ in range(3)] == [
        "넣을 말: 등본"
    ] * 3


def test_choice_is_saved_with_participant_code_and_reused(db_engine):
    store = SqlChoiceStore(db_engine)
    eng = Orchestrator(load_scenarios("scenarios"), choice_store=store)
    assert eng.start(SID, participant_code="P-001").hint_stage == 3  # 고른 적 없음
    assert eng.start(SID, participant_code="P-001", hint_choice=1).hint_stage == 1
    assert store.load("P-001", SID) == 1
    assert eng.start(SID, participant_code="P-001").hint_stage == 1  # 다음 연습에도
    assert eng.start(SID, participant_code="P-002").hint_stage == 3  # 참여자마다 따로
    eng.start(SID, hint_choice=0)  # 참여자 코드가 없으면 저장하지 않는다
    assert store.load("P-002", SID) is None


class ExplodingStore:
    def load(self, participant_code, scenario_id):
        raise RuntimeError("DB 장애")

    def save(self, participant_code, scenario_id, hint_stage):
        raise RuntimeError("DB 장애")


def test_conversation_continues_when_choice_store_fails():
    eng = Orchestrator(load_scenarios("scenarios"), choice_store=ExplodingStore())
    s = eng.start(SID, participant_code="P-001")
    assert (s.hint_stage, s.hint) == (3, MODEL_GREETING)  # 불러오기 실패 → 모범 문장
    chosen = eng.start(SID, participant_code="P-001", hint_choice=2)
    assert chosen.hint_stage == 2  # 저장이 실패해도 고른 단계로 시작한다
    results = [eng.turn(s.session_id, t) for t in INPUTS]
    assert results[-1].finished


def test_hint_choice_must_be_a_stage():
    with pytest.raises(ValueError):
        build_engine().start(SID, hint_choice=4)


def test_blank_utterance_is_asking_back_without_scoring():
    # 말이 없으면("잘 모르겠어요" 버튼 포함) 못 알아들었다는 신호로 보고 쉬운 말로 다시 말한다 (4-4)
    eng = build_engine()
    for blank in ("", "   "):
        s = eng.start(SID)
        r = eng.turn(s.session_id, blank)
        assert (r.passed, r.node_id, r.retry_count, r.outcome) == (
            False,
            "greeting",
            0,
            "clarify",
        )
        assert (r.npc_text, r.hint) == (EASY_GREETING, MODEL_GREETING)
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
