"""대화 엔진. 콘솔과 API가 함께 쓰는 유일한 엔진 생성 입구는 build_engine()이다 (plan.md 4-1)."""

from engine.contract import DialogueEngine
from engine.db import make_engine
from engine.npc.generator import NpcGenerator
from engine.npc.guardrail import load_guardrail
from engine.npc.llm_client import build_llm_client
from engine.orchestrator import Orchestrator
from engine.recorder import SqlChoiceStore, SqlRecorder
from engine.scenario import load_scenarios


def build_engine(scenarios_dir: str = "scenarios") -> DialogueEngine:
    """시나리오는 scenarios_dir에서, DB는 DATABASE_URL에서, LLM은 환경 변수(없으면 미사용)에서 읽는다.

    턴 기록과 이용자가 고른 힌트 단계는 같은 DB에 저장한다 (plan.md 4-6 · 4-8).
    """
    db = make_engine()
    return Orchestrator(
        load_scenarios(scenarios_dir),
        recorder=SqlRecorder(db),
        npc_generator=NpcGenerator(build_llm_client(), load_guardrail()),
        choice_store=SqlChoiceStore(db),
    )
