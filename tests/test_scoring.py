import collections
import csv
import pathlib

import pytest
import yaml

from engine.scenario import load_scenarios
from engine.scoring.base import ScoreResult
from engine.scoring.rule import RuleScorer

SLOTS = yaml.safe_load(
    pathlib.Path("scenarios/community_center_certificate.yaml").read_text(
        encoding="utf-8"
    )
)["slots"]
scorer = RuleScorer()


def passed(required, text, slots=SLOTS, s=scorer):
    return s.score(required, slots, text).passed


@pytest.mark.parametrize(
    "text",
    [
        "등본이요",
        "등본 좀",
        "주민등록등본",
        "주민등록 등본",
        "주민등록등본 떼러 왔어요",
    ],
)
def test_document_expressions_pass(text):
    assert passed(["서류종류"], text)


def test_address_paper_is_not_enough_to_know_which_document():
    # 초본에도 주소가 나와서 "주소 나오는 서류"로는 어느 서류인지 모른다 (직원이 다시 묻는다)
    assert not passed(["서류종류"], "주소 나오는 서류요")
    assert not passed(["서류종류"], "초본이요")


@pytest.mark.parametrize(
    "text",
    [
        "빼요",
        "뺄게요",
        "안 넣어도 돼요",
        "넣지 마세요",
        "나오지 않게 해 주세요",
        "표시하지 마세요",
        "덮어 주세요",
        "이름 넣어 주세요",
    ],
)
def test_either_or_show_or_hide_answers(text):
    # 한쪽을 부정하는 말도 다른 쪽을 고른 대답이라 통과 (뒷자리 · 세대원 이름 · 세대원 뒷자리 질문)
    assert passed(["표시여부"], text)


@pytest.mark.parametrize(
    "text",
    [
        "신분증 없어요",
        "신분증은 없어요",
        "신분증 안 가져왔어요",
        "신분증 못 가져왔어요",
    ],
)
def test_negation_right_after_the_expression_invalidates_it(text):
    assert not passed(["신분증제시"], text)


def test_negation_with_particle_in_between_is_still_caught():
    # 신분증 + 은(조사) + 없 — 조사를 건너뛰어야 "바로 뒤"를 잡는다
    assert not passed(["신분증제시"], "신분증은 없어요")


def test_malgo_means_not_that_one():
    assert not passed(["서류종류"], "등본 말고요")
    assert not passed(["서류종류"], "등본 말고 초본이요")


@pytest.mark.parametrize(
    "text",
    [
        "빼 주세요",
        "빼고요",
        "괜찮아요",
        "네 괜찮아요",
        "필요 없어요",
        "안 나오게 해 주세요",
    ],
)
def test_refusal_expressions_are_exempt_from_negation(text):
    # 정답 표현 자체가 거절 · 제외를 뜻하는 경우 (4-4 예외)
    assert passed(["표시여부"], text)


def test_bare_yes_or_no_does_not_answer_either_or_or_open_questions():
    # 돌발질문은 양자택일 · 열린 질문이라 "네" · "아니요"만으로는 어느 쪽인지 알 수 없다
    for text in ("네", "아니요"):
        assert not passed(["표시여부"], text)
        assert not passed(["제출처"], text)
    assert passed(["표시여부"], "네 나오게 해 주세요")
    assert passed(["제출처"], "회사 아니고 학교요")
    assert not passed(["제출처"], "회사 아니고요")  # 부정된 곳만 말함


def test_colloquial_forms_and_yes_without_id():
    assert passed(["신분증제시"], "여깄어요")
    assert not passed(["신분증제시"], "네")  # 건네는 말이 없다
    assert not passed(["신분증제시"], "네 신분증 없어요")


def test_quantity_and_other_slots():
    assert passed(["수량"], "한 통이요")
    assert passed(["수량"], "1통이요")
    assert passed(["신분증제시"], "여기 있어요")
    assert passed(["신분증제시"], "여기요")
    assert passed(["제출처"], "회사에 낼 거예요")
    assert passed(["표시여부"], "안 나오게 해 주세요")
    assert not passed(["수량"], "음")
    assert not passed(["서류종류"], "한 통이요")  # 다른 정보만 말함


def test_all_required_slots_must_be_filled():
    both = ["서류종류", "수량"]
    assert passed(both, "등본 한 통이요")
    r = scorer.score(both, SLOTS, "등본이요")
    assert (r.passed, r.filled_slots) == (False, ["서류종류"])


def test_blank_never_passes_and_result_shape():
    for text in ("", "   "):
        r = scorer.score(["서류종류"], SLOTS, text)
        assert (r.passed, r.filled_slots, r.uncertain) == (False, [], False)
    assert isinstance(scorer.score(["수량"], SLOTS, "한 통"), ScoreResult)


@pytest.mark.parametrize(
    "text",
    [
        "뭐라고요?",
        "네?",
        "예?",
        "어떻게요?",
        "무슨 뜻이에요?",
        "무슨 말씀이세요?",
        "몰라요",
        "잘 모르겠어요",
        "다시 한 번 말씀해 주세요",
        "천천히 말해 주세요",
        "이해가 안 돼요",
        "잘 안 들려요",
        "못 알아들었어요",
        "어려워요",
    ],
)
def test_asking_back_is_detected(text):
    r = scorer.score(["서류종류"], SLOTS, text)
    assert (r.passed, r.clarify) == (False, True)


@pytest.mark.parametrize(
    "text",
    [
        "네",
        "음",
        "버스 타고 왔어요",
        "서류 떼러 왔어요",
        "등본 말고요",
        "네 알아들었어요",
    ],
)
def test_other_failures_are_not_asking_back(text):
    r = scorer.score(["서류종류"], SLOTS, text)
    assert (r.passed, r.clarify) == (False, False)


@pytest.mark.parametrize(
    "text",
    [
        "표시요?",
        "표시가 뭐예요?",
        "네? 표시요?",
        "빼요?",
        "포함이요?",
        "세대원 주민번호 뒷자리도 표시해 드릴까요, 가려 드릴까요?",  # 질문 따라 읽기
    ],
)
def test_echoing_either_or_options_is_asking_back(text):
    # 양자택일 질문에서는 질문 낱말을 되묻는 말이 정답 표현에 걸려도 통과가 아니라 되묻기 (규칙 6)
    r = scorer.score(["표시여부"], SLOTS, text, form="choice")
    assert (r.passed, r.clarify, r.filled_slots) == (False, True, ["표시여부"])
    # 열린 질문이었다면 통과 (질문 모양에 따라서만 달라진다)
    assert scorer.score(["표시여부"], SLOTS, text).passed


@pytest.mark.parametrize("text", ["안 나오게 해 주세요", "가려 주세요", "빼 주세요"])
def test_either_or_answers_still_pass(text):
    r = scorer.score(["표시여부"], SLOTS, text, form="choice")
    assert (r.passed, r.clarify) == (True, False)


@pytest.mark.parametrize(
    "text",
    [
        "가려 주시겠어요?",
        "가려 주세요?",
        "빼 줄래요?",
        "안 나오게 해 주실래요?",
        "가려 주실 수 있어요?",
        "가려도 돼요?",
        "안 나오게 해도 될까요?",
    ],
)
def test_polite_requests_on_either_or_questions_pass(text):
    # 실제 창구라면 직원이 그대로 해 줄 말이다. 물음표로 끝나도 부탁 · 허락 구하기는 고른 답 (규칙 6)
    r = scorer.score(["표시여부"], SLOTS, text, form="choice")
    assert (r.passed, r.clarify) == (True, False)


def test_a_request_mixed_with_asking_back_is_still_asking_back():
    # 못 알아들었다는 말이 섞이면 부탁 모양이어도 되묻기
    r = scorer.score(["표시여부"], SLOTS, "뭐라고요? 가려 주시겠어요?", form="choice")
    assert (r.passed, r.clarify) == (False, True)


def test_open_question_answer_with_question_mark_still_passes():
    # 열린 질문은 직원이 정답 낱말을 먼저 말해 주지 않으므로 "등본이요?"도 대답이다
    r = scorer.score(["서류종류"], SLOTS, "등본이요?")
    assert (r.passed, r.clarify) == (True, False)


def test_a_right_answer_wins_over_asking_back():
    # 정답 정보를 말했으면 되묻는 말이 섞여 있어도 통과 (되묻기는 통과하지 못했을 때만)
    r = scorer.score(["서류종류"], SLOTS, "잘 모르겠는데 등본이요")
    assert (r.passed, r.clarify) == (True, False)


def test_same_input_always_same_result():
    results = {
        scorer.score(["서류종류"], SLOTS, "등본 말고요").model_dump_json()
        for _ in range(10)
    }
    assert len(results) == 1


def test_negation_window_is_configurable(tmp_path):
    cfg = yaml.safe_load(pathlib.Path("config/scorer.yaml").read_text(encoding="utf-8"))
    text = "신분증 가져오지 않았어요"
    assert passed(
        ["신분증제시"], text
    )  # 기본(바로 뒤): 가져오가 먼저라 못 잡음 — 알려진 한계
    cfg["negation_window"] = 2
    path = tmp_path / "scorer.yaml"
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    assert not passed(["신분증제시"], text, s=RuleScorer(str(path)))


def test_scorer_code_has_no_scenario_content():
    words = ["주민센터", "등본", "은행", "적금"]
    for f in [
        *pathlib.Path("engine/scoring").glob("*.py"),
        pathlib.Path("config/scorer.yaml"),
    ]:
        text = f.read_text(encoding="utf-8")
        assert not [w for w in words if w in text], f


# ---- 채점 연습 데이터 회귀 (plan.md 4-7) ----
# 세 사람이 서로 보지 않고 판정한 결과(final)와 규칙 채점기가 얼마나 맞는지 본다.
# 판정이 아직 없으면 일치율 테스트는 건너뛰고, 파일 모양만 검사한다.

GOLDEN = pathlib.Path("data/golden/community_center_certificate.csv")
GOLDEN_COLUMNS = [
    "id", "node_id", "curveball_id", "user_text",
    "label_seongwook", "label_yewon", "label_gayeon", "final",
]  # fmt: skip
LABEL_COLUMNS = ("label_seongwook", "label_yewon", "label_gayeon")
LABELS = {"", "pass", "fail", "clarify"}  # 되묻는 발화는 clarify (임시, 12장 Q13)
GOLDEN_TARGET = 0.8  # 임시 (12장 Q10): 1차 목표 기준 일치율
GOLDEN_SCENARIO = load_scenarios("scenarios")["community_center_certificate"]


def _golden_rows() -> list[dict[str, str]]:
    with GOLDEN.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _golden_question(row: dict[str, str]) -> tuple[list[str], str]:
    """그 줄이 채점할 질문의 (꼭 말해야 할 정보, 질문 모양)."""
    node = GOLDEN_SCENARIO.nodes[row["node_id"]]
    if not row["curveball_id"]:
        return node.required_slots, node.form
    item = next(i for i in node.curveball.items if i.id == row["curveball_id"])
    return item.required_slots, item.form


def _rule_label(row: dict[str, str]) -> str:
    """규칙 채점기의 판정. 빈 말은 엔진처럼 되묻기로 본다 (4-4 한 턴 처리 2번)."""
    if not row["user_text"].strip():
        return "clarify"
    required, form = _golden_question(row)
    result = scorer.score(required, GOLDEN_SCENARIO.slots, row["user_text"], form=form)
    return "pass" if result.passed else "clarify" if result.clarify else "fail"


def test_golden_file_has_the_agreed_shape():
    with GOLDEN.open(encoding="utf-8", newline="") as f:
        assert next(csv.reader(f)) == GOLDEN_COLUMNS
    rows = _golden_rows()
    assert len({r["id"] for r in rows}) == len(rows), "id가 겹친다"
    for r in rows:
        _golden_question(r)  # 없는 장면 · 돌발질문이면 여기서 실패한다
        assert r["user_text"].strip(), f"{r['id']}: 발화가 비었다"
        for col in (*LABEL_COLUMNS, "final"):
            assert r[col] in LABELS, f"{r['id']}: {col} 값 '{r[col]}'"
        labels = [r[c] for c in LABEL_COLUMNS]
        if r["final"] and all(labels):  # 세 사람이 모두 판정했으면 final은 다수결
            top, count = collections.Counter(labels).most_common(1)[0]
            if count >= 2:
                assert r["final"] == top, f"{r['id']}: final이 다수결({top})과 다르다"


def test_golden_every_question_has_examples():
    asked = {(r["node_id"], r["curveball_id"]) for r in _golden_rows()}
    for node_id, node in GOLDEN_SCENARIO.nodes.items():
        if node.terminal:
            continue
        assert (node_id, "") in asked, f"{node_id}: 예시 발화가 없다"
        for item in node.curveball.items if node.curveball else []:
            assert (node_id, item.id) in asked, f"{node_id}#{item.id}: 예시 발화가 없다"


def test_rule_scorer_agrees_with_team_labels():
    labeled = [r for r in _golden_rows() if r["final"]]
    if not labeled:
        pytest.skip(
            "채점 연습 데이터의 final 판정이 아직 없다 (4-7, 세 명 판정 후 확인)"
        )
    wrong = [r for r in labeled if _rule_label(r) != r["final"]]
    rate = 1 - len(wrong) / len(labeled)
    detail = ", ".join(
        f"{r['id']} '{r['user_text']}' 규칙={_rule_label(r)} 판정={r['final']}"
        for r in wrong
    )
    assert rate >= GOLDEN_TARGET, (
        f"일치율 {rate:.0%} ({len(labeled)}줄) — 다른 줄: {detail}"
    )
