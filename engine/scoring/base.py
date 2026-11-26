"""채점기 공통 형식 — 진행 관리(orchestrator)가 이것만 알고 채점기를 부른다 (plan.md 5-2).

12월 AI 채점기를 붙일 때 이 약속이 바뀌지 않도록, 규칙으로 판단하기 어려운 경우를 뜻하는
uncertain 칸을 처음부터 둔다. 규칙 채점기는 항상 False로 둔다.
"""

from typing import Protocol

from pydantic import BaseModel


class ScoreResult(BaseModel):
    passed: bool  # 현재 질문의 꼭 말해야 할 정보를 모두 채웠는가
    filled_slots: list[str]  # 채운 슬롯 이름 (기록의 filled_slots, 4-4 규칙 5)
    uncertain: bool = False  # 규칙으로 판단하기 어려운가 (AI 채점기로 넘길 신호, 12월)
    clarify: bool = (
        False  # 통과하지 못했고, 질문을 못 알아들었다는 말인가 (되묻기, ADR-004)
    )


class Scorer(Protocol):
    name: str  # 기록의 scorer_used 값 (예: "rule")

    def score(
        self, required_slots: list[str], slots: dict[str, list[str]], user_text: str
    ) -> ScoreResult: ...
