"""대화 엔진. 콘솔과 API가 함께 쓰는 유일한 엔진 생성 입구는 build_engine()이다 (plan.md 4-1)."""

from engine.contract import DialogueEngine
from engine.orchestrator import Orchestrator
from engine.scenario import load_scenarios


def build_engine(scenarios_dir: str = "scenarios") -> DialogueEngine:
    return Orchestrator(load_scenarios(scenarios_dir))
