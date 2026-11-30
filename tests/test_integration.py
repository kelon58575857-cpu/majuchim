"""부품을 합쳐야 확인되는 완료 기준 (plan.md 2-3): 5 재현성, 9 동일성, AI 대사 기록."""

import json

import pytest
from conftest import TEST_SEED as SEED
from fastapi.testclient import TestClient
from sqlmodel import Session, select

import cli
from api.main import app
from engine import build_engine
from engine.db import TurnEvent
from engine.npc.generator import NpcGenerator
from engine.npc.guardrail import load_guardrail
from engine.orchestrator import SEED_MAX, Orchestrator
from engine.recorder import SqlRecorder
from engine.scenario import load_scenarios

SID = "community_center_certificate"
# 통과 · 실패(같은 말 · 다른 표현 · 쉬운 말) · 되묻기 · 정리 · 돌발질문을 모두 지나가는 입력
INPUTS = [
    "음",  # 실패 1: 같은 말 다시
    "등본 말고요",  # 실패 2: 다른 표현
    "뭐라고요?",  # 되묻기: 쉬운 말
    "등본이요",  # 통과
    "신분증은 없어요",  # 실패 1
    "",  # 말 없음: 되묻기
    "음",  # 실패 2: 쉬운 말로 바뀐 뒤라 쉬운 말
    "글쎄요",  # 통과 못 한 턴 4번째: 정리하고 다음 질문
    "한 통이요",
    "회사에 낼 거예요",
    "안 나오게 해 주세요",
]
# 어느 돌발질문이 골라져도 끝까지 가는 입력 (낼 곳 · 보이게 할지를 한 말에 담았다) — 여러 seed로 볼 때 쓴다
ANY_SEED_INPUTS = [
    "음",
    "뭐라고요?",
    "등본이요",
    "여기요",
    "한 통이요",
    "회사에 낼 거고 안 나오게 해 주세요",
    "회사에 낼 거고 안 나오게 해 주세요",
]
FIELDS = ("node_id", "passed", "retry_count", "hint", "finished", "outcome")
FIELDS += ("npc_style", "retry_step", "npc_text")


def scene_trace(results):
    return [tuple(getattr(r, f) for f in FIELDS) for r in results]


def run_console(inputs, seed):
    it = iter(inputs)

    def read(_):
        try:
            return next(it)
        except StopIteration:
            raise EOFError from None

    return cli.run_session(build_engine(), SID, read, lambda _: None, seed=seed)


def run_api(inputs, seed):
    client = TestClient(app)
    body = {"scenario_id": SID, "seed": seed}
    sid = client.post("/sessions", json=body).json()["session_id"]
    out = []
    for text in inputs:
        r = client.post(f"/sessions/{sid}/turns", json={"user_text": text})
        assert r.status_code == 200
        d = r.json()
        out.append(tuple(d[f] for f in FIELDS))
    return out


def test_criterion_5_same_input_10_times_same_scene_order():
    # 완료 기준 5: 같은 seed · 같은 입력 10회 → 같은 장면 순서 (seed를 직접 넘긴다)
    traces = []
    for _ in range(10):
        eng = build_engine()
        s = eng.start(SID, seed=SEED)
        traces.append(scene_trace([eng.turn(s.session_id, t) for t in INPUTS]))
    assert all(t == traces[0] for t in traces)
    assert traces[0][-1][4] is True  # 끝까지 갔다
    assert [t[5] for t in traces[0]] == [
        "fail", "fail", "clarify", "pass", "fail", "clarify", "fail", "wrap",
        "pass", "pass", "pass",
    ]  # fmt: skip


def test_criterion_9_console_path_equals_api_path():
    # 완료 기준 9: 같은 seed · 같은 입력이면 콘솔 경로 = API 경로
    console = scene_trace(run_console(INPUTS, SEED))
    api = run_api(INPUTS, SEED)
    assert console == api


@pytest.mark.parametrize("seed", [0, 3, 7, 42, 999_999, SEED_MAX])
def test_criteria_5_and_9_hold_for_other_seeds(seed):
    # 테스트용 seed 하나에 기대지 않는다: 다른 돌발질문 · 다른 표현이 골라져도 재현 · 동일성이 지켜진다
    def engine_trace():
        eng = build_engine()
        s = eng.start(SID, seed=seed)
        return scene_trace([eng.turn(s.session_id, t) for t in ANY_SEED_INPUTS])

    first = engine_trace()
    assert all(engine_trace() == first for _ in range(3))
    assert scene_trace(run_console(ANY_SEED_INPUTS, seed)) == first
    assert run_api(ANY_SEED_INPUTS, seed) == first
    assert first[-1][4] is True  # 끝까지 갔다


def test_wrap_and_repeat_turns_record_where_the_line_came_from(db_engine):
    # 4-4 규칙 9: 정리 턴은 뒤에 붙는 다음 질문 대사의 출처를, 같은 말 다시는 처음 그 말의 출처를 남긴다
    class FakeLLM:
        model_name = "fake-model"

        def complete(self, prompt, timeout_seconds):
            return json.dumps({"npc_text": "AI 대사예요."}, ensure_ascii=False)

    npc = NpcGenerator(FakeLLM(), load_guardrail())
    eng = Orchestrator(
        load_scenarios("scenarios"), recorder=SqlRecorder(db_engine), npc_generator=npc
    )
    s = eng.start(SID, seed=SEED)
    for t in ["음", "음", "음", "음"]:
        eng.turn(s.session_id, t)
    with Session(db_engine) as session:
        repeat, _, easy, wrap = session.exec(select(TurnEvent).order_by(TurnEvent.id))
    assert (repeat.retry_step, repeat.npc_text) == (1, "AI 대사예요.")
    assert (repeat.used_fallback, repeat.model_name) == (False, "fake-model")
    assert (easy.npc_style, easy.used_fallback, easy.prompt_version) == (
        "easy",
        True,
        "fallback",
    )
    assert wrap.outcome == "wrap" and wrap.npc_text.endswith("AI 대사예요.")
    assert (wrap.used_fallback, wrap.prompt_version) == (False, "npc_v2")


def test_ai_line_is_recorded_with_model_and_prompt_version(db_engine):
    class FakeLLM:
        model_name = "fake-model"

        def complete(self, prompt, timeout_seconds):
            return json.dumps({"npc_text": "어떤 일로 오셨나요?"}, ensure_ascii=False)

    npc = NpcGenerator(FakeLLM(), load_guardrail())
    eng = Orchestrator(
        load_scenarios("scenarios"), recorder=SqlRecorder(db_engine), npc_generator=npc
    )
    s = eng.start(SID)
    assert s.used_fallback is False and s.npc_text == "어떤 일로 오셨나요?"
    eng.turn(s.session_id, "등본이요")
    with Session(db_engine) as session:
        row = session.exec(select(TurnEvent)).one()
    assert (row.used_fallback, row.model_name, row.prompt_version) == (
        False,
        "fake-model",
        "npc_v2",
    )
    assert row.npc_text == "어떤 일로 오셨나요?"
