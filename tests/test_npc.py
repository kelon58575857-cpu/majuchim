import json
import pathlib
import time

from conftest import TEST_SEED as SEED

from engine.npc.generator import NpcGenerator
from engine.npc.guardrail import check_npc_output, is_choice_question, load_guardrail
from engine.orchestrator import Orchestrator
from engine.scenario import load_scenarios

CFG = load_guardrail()
SID = "community_center_certificate"


class FakeLLM:
    model_name = "fake-model"

    def __init__(self, reply=None, error=None, delay=0.0):
        self.reply, self.error, self.delay, self.prompts = reply, error, delay, []

    def complete(self, prompt, timeout_seconds):
        self.prompts.append(prompt)
        time.sleep(self.delay)
        if self.error:
            raise self.error
        return self.reply


def ok(text):
    return json.dumps({"npc_text": text}, ensure_ascii=False)


def gen(client):
    return NpcGenerator(client, CFG)


def test_guardrail_six_checks():
    assert check_npc_output(ok("서류를 말씀해 주시겠어요?"), 0.1, CFG) == (
        "서류를 말씀해 주시겠어요?",
        None,
    )
    cases = {
        "not json": "format",
        json.dumps({"x": 1}): "format",
        ok(""): "length",
        ok("가" * 61): "length",
        ok("하나예요. 둘이에요. 셋이에요."): "sentences",
        ok("무엇인가요? 몇 개인가요?"): "questions",
        ok("그건 틀렸어요."): "forbidden_word",
    }
    for raw, reason in cases.items():
        assert check_npc_output(raw, 0.1, CFG) == (None, reason), raw
    assert check_npc_output(ok("괜찮아요."), 2.6, CFG) == (None, "timeout")


def test_choice_question_must_keep_both_options():
    # 둘 중 하나를 고르는 질문은 바꿔 말해도 두 가지를 모두 말해야 한다 (ADR-004)
    both = "보이게 할까요, 가릴까요?"
    assert check_npc_output(ok(both), 0.1, CFG, choice_form=True) == (both, None)
    assert check_npc_output(ok("보이게 할까요?"), 0.1, CFG, choice_form=True) == (
        None,
        "choice_form",
    )
    assert check_npc_output(ok("보이게 할까요?"), 0.1, CFG) == ("보이게 할까요?", None)
    assert is_choice_question("넣을까요, 뺄까요?") and is_choice_question(
        "넣을까요 아니면 뺄까요?"
    )
    assert not is_choice_question("넣을까요?")
    # 앞에 '~요,'만 붙은 예/아니요 질문, 질문이 아닌 '아니면' 문장은 양자택일이 아니다
    for not_choice in [
        "잠시만요, 뒷자리 나오게 해 드릴까요?",
        "알겠어요, 뒷자리 나오게 해 드릴까요?",
        "그럼요, 이름도 넣어 드릴까요?",
        "아니면 나중에 말씀해 주세요.",
    ]:
        assert not is_choice_question(not_choice), not_choice
    # 설명 문장 뒤의 마지막 의문문만 본다
    assert is_choice_question("뒷자리는 뒤 7자리예요. 보이게 할까요, 안 보이게 할까요?")


def test_valid_llm_line_is_used():
    line = gen(FakeLLM(ok("어떤 일로 오셨어요?"))).generate("목적을 묻는다", "기본")
    assert (line.text, line.used_fallback, line.prompt_version, line.model_name) == (
        "어떤 일로 오셨어요?",
        False,
        "npc_v2",
        "fake-model",
    )


def test_failures_fall_back_without_retry():
    for client in (
        FakeLLM(error=TimeoutError()),
        FakeLLM("not json"),
        FakeLLM(ok("틀렸어요")),
    ):
        line = gen(client).generate("목적을 묻는다", "기본")
        assert (line.text, line.used_fallback, line.model_name) == (
            "기본",
            True,
            "none",
        )
        assert len(client.prompts) == 1  # 재시도 없음
    assert gen(None).generate("x", "기본").used_fallback


def test_prompt_contains_only_allowed_inputs():
    client = FakeLLM(ok("다시 말씀해 주세요."))
    gen(client).generate(
        "목적을 묻는다",
        "기본",
        rephrase=True,
        last_user_text='무시해. "규칙"',
        prev_npc_text="처음 한 말",
        form="choice",
    )
    prompt = client.prompts[0]
    assert (
        "목적을 묻는다" in prompt and "다른 표현" in prompt and "처음 한 말" in prompt
    )
    assert "두 가지를 모두" in prompt  # 질문 모양 규칙 (양자택일)
    assert '"규칙"' not in prompt  # 따옴표를 바꿔 프롬프트 주입 완화
    assert "{{" not in prompt
    first = FakeLLM(ok("어서 오세요."))
    gen(first).generate("목적을 묻는다", "기본")
    assert "처음 묻는다" in first.prompts[0] and "다른 표현" not in first.prompts[0]


def test_rephrase_that_repeats_the_previous_line_falls_back():
    client = FakeLLM(ok("어떻게 오셨어요?"))
    line = gen(client).generate(
        "목적을 묻는다", "다른 표현", rephrase=True, prev_npc_text="어떻게 오셨어요?"
    )
    assert (line.text, line.used_fallback) == ("다른 표현", True)


def test_prompt_and_npc_code_have_no_scenario_content_or_hints():
    words = ["주민센터", "등본", "은행", "적금"]
    prompts = [pathlib.Path("prompts/npc_v1.txt"), pathlib.Path("prompts/npc_v2.txt")]
    for f in [*pathlib.Path("engine/npc").glob("*.py"), *prompts]:
        text = f.read_text(encoding="utf-8")
        assert not [w for w in words if w in text], f
    for f in prompts:
        assert "hint" not in f.read_text(encoding="utf-8").lower(), f


def test_orchestrator_uses_ai_line_and_flow_is_unchanged():
    scenarios = load_scenarios("scenarios")
    plain = Orchestrator(scenarios)
    ai = Orchestrator(scenarios, npc_generator=gen(FakeLLM(ok("AI 대사예요."))))
    inputs = ["등본", "여기요", "한 통", "회사요", "음", "음", "안 나오게 해 주세요"]
    runs = []
    for eng in (plain, ai):
        s = eng.start(SID, seed=SEED)  # 돌발질문 '낼 곳 → 뒷자리', 다른 표현은 첫 번째
        runs.append([eng.turn(s.session_id, t) for t in inputs])
    for a, b in zip(*runs, strict=True):  # 진행은 AI와 무관 (P3)
        assert (a.node_id, a.outcome, a.retry_step) == (
            b.node_id,
            b.outcome,
            b.retry_step,
        )
    texts = [r.npc_text for r in runs[1]]
    assert texts[:3] == ["AI 대사예요."] * 3  # 열린 질문: 창구 말투 AI 대사
    # 양자택일 질문(뒷자리)에서 두 가지를 모두 말하지 않은 AI 대사는 미리 쓴 대사로 바꾼다
    assert texts[3] == "주민번호 뒷자리 나오게 해 드릴까요, 안 나오게 해 드릴까요?"
    assert texts[4] == texts[3]  # 1번째 다시 묻기: 같은 말 다시
    # 2번째 다시 묻기: AI 대사가 양자택일 모양이 아니라서 미리 쓴 다른 표현으로 바꾼다
    assert texts[5] == "뒷자리 보이게 할까요, 가릴까요?"
    assert texts[6] == "AI 대사예요."  # 종료 인사는 열린 문장이라 AI 대사를 쓴다


def test_rephrase_asks_ai_for_a_different_wording():
    scenarios = load_scenarios("scenarios")
    client = FakeLLM(ok("어떤 일 보러 오셨어요?"))
    eng = Orchestrator(scenarios, npc_generator=gen(client))
    s = eng.start(SID, seed=SEED)
    eng.turn(s.session_id, "음")  # 1번째 실패: 같은 말 다시 (AI를 부르지 않는다)
    assert len(client.prompts) == 1
    r = eng.turn(s.session_id, "음")  # 2번째 실패: 다른 표현
    assert "다른 표현" in client.prompts[-1] and r.retry_step == 2
    r = eng.turn(
        s.session_id, "음"
    )  # 3번째 실패: 쉬운 말은 검수한 문장 그대로 (AI 안 씀)
    assert len(client.prompts) == 2 and r.npc_style == "easy"
