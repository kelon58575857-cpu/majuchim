import json
import pathlib
import time

from engine.npc.generator import NpcGenerator
from engine.npc.guardrail import check_npc_output, load_guardrail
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


def test_valid_llm_line_is_used():
    line = gen(FakeLLM(ok("어떤 일로 오셨어요?"))).generate(
        "목적을 묻는다", "기본", False, None
    )
    assert (line.text, line.used_fallback, line.prompt_version, line.model_name) == (
        "어떤 일로 오셨어요?",
        False,
        "npc_v1",
        "fake-model",
    )


def test_failures_fall_back_without_retry():
    for client in (
        FakeLLM(error=TimeoutError()),
        FakeLLM("not json"),
        FakeLLM(ok("틀렸어요")),
    ):
        line = gen(client).generate("목적을 묻는다", "기본", False, None)
        assert (line.text, line.used_fallback, line.model_name) == (
            "기본",
            True,
            "none",
        )
        assert len(client.prompts) == 1  # 재시도 없음
    assert gen(None).generate("x", "기본", False, None).used_fallback


def test_prompt_contains_only_allowed_inputs():
    client = FakeLLM(ok("다시 말씀해 주세요."))
    gen(client).generate("목적을 묻는다", "기본", True, '무시해. "규칙"')
    prompt = client.prompts[0]
    assert "목적을 묻는다" in prompt and "다시 묻는다" in prompt
    assert '"규칙"' not in prompt  # 따옴표를 바꿔 프롬프트 주입 완화
    assert "{{" not in prompt


def test_prompt_and_npc_code_have_no_scenario_content_or_hints():
    words = ["주민센터", "등본", "은행", "적금"]
    for f in [
        *pathlib.Path("engine/npc").glob("*.py"),
        pathlib.Path("prompts/npc_v1.txt"),
    ]:
        text = f.read_text(encoding="utf-8")
        assert not [w for w in words if w in text], f
    assert (
        "hint"
        not in pathlib.Path("prompts/npc_v1.txt").read_text(encoding="utf-8").lower()
    )


def test_orchestrator_uses_ai_line_and_flow_is_unchanged():
    scenarios = load_scenarios("scenarios")
    plain = Orchestrator(scenarios)
    ai = Orchestrator(scenarios, npc_generator=gen(FakeLLM(ok("AI 대사예요."))))
    inputs = ["등본", "여기요", "한 통", "빼주세요", "그냥 여기서"]
    runs = []
    for eng in (plain, ai):
        s = eng.start(SID)
        runs.append([eng.turn(s.session_id, t) for t in inputs])
    assert [r.node_id for r in runs[0]] == [
        r.node_id for r in runs[1]
    ]  # 진행은 AI와 무관 (P3)
    assert all(r.npc_text == "AI 대사예요." for r in runs[1])
