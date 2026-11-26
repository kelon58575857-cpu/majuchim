"""부품을 합쳐야 확인되는 완료 기준 (plan.md 2-3): 5 재현성, 9 동일성, AI 대사 기록."""

import json

from fastapi.testclient import TestClient
from sqlmodel import Session, select

import cli
from api.main import app
from engine import build_engine
from engine.db import TurnEvent
from engine.npc.generator import NpcGenerator
from engine.npc.guardrail import load_guardrail
from engine.orchestrator import Orchestrator
from engine.recorder import SqlRecorder
from engine.scenario import load_scenarios

SID = "community_center_certificate"
# 실패 · 재시도 · 돌발질문을 모두 지나가는 입력 (장면 순서를 만드는 입력 열)
INPUTS = [
    "음",
    "등본 말고요",
    "등본이요",
    "신분증은 없어요",
    "여기요",
    "한 통이요",
    "회사에 낼 거예요",
    "안 나오게 해 주세요",
]


def scene_trace(results):
    return [(r.node_id, r.passed, r.retry_count, r.hint, r.finished) for r in results]


def run_console(inputs):
    it = iter(inputs)

    def read(_):
        try:
            return next(it)
        except StopIteration:
            raise EOFError from None

    return cli.run_session(build_engine(), SID, read, lambda _: None)


def run_api(inputs):
    client = TestClient(app)
    sid = client.post("/sessions", json={"scenario_id": SID}).json()["session_id"]
    out = []
    for text in inputs:
        r = client.post(f"/sessions/{sid}/turns", json={"user_text": text})
        assert r.status_code == 200
        d = r.json()
        out.append(
            (d["node_id"], d["passed"], d["retry_count"], d["hint"], d["finished"])
        )
    return out


def test_criterion_5_same_input_10_times_same_scene_order():
    traces = []
    for _ in range(10):
        eng = build_engine()
        s = eng.start(SID)
        traces.append(scene_trace([eng.turn(s.session_id, t) for t in INPUTS]))
    assert all(t == traces[0] for t in traces)
    assert traces[0][-1][-1] is True  # 끝까지 갔다


def test_criterion_9_console_path_equals_api_path():
    console = scene_trace(run_console(INPUTS))
    api = run_api(INPUTS)
    assert console == api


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
        "npc_v1",
    )
    assert row.npc_text == "어떤 일로 오셨나요?"
