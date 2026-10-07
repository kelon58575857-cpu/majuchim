# 엔진 함수 약속 v0 — plan.md 4-1과 이름 · 필드 · 타입을 같게 유지한다.
# 바꾸려면 plan.md 8장 약속 변경 절차를 따른다.
from typing import Protocol

from pydantic import BaseModel


class StartResult(BaseModel):
    session_id: str  # 엔진이 만든 세션 ID (uuid4 문자열)
    node_id: str  # 시작 장면 ID
    npc_text: str  # 직원의 첫 대사


class TurnResult(BaseModel):
    node_id: str  # 다음에 사용자가 답해야 할 장면 ID (이번 턴 처리 후 위치)
    npc_text: str  # 직원 대사. 힌트 내용을 포함하지 않는다 (4-4 참고)
    passed: bool  # 이번 발화가 현재 질문의 꼭 말해야 할 정보를 모두 채웠는가
    hint: str | None  # 앱이 직원 대사와 따로 보여줄 도움말 (통과 시 None)
    retry_count: int  # 현재 질문에서 실패한 횟수 (통과하면 0으로 초기화)
    finished: bool  # 시나리오 종료 여부


class ScenarioNotFound(Exception): ...


class SessionNotFound(Exception): ...


class SessionFinished(Exception): ...


class DialogueEngine(Protocol):
    def start(
        self, scenario_id: str, participant_code: str | None = None
    ) -> StartResult: ...
    def turn(
        self, session_id: str, user_text: str, client_ts: dict | None = None
    ) -> TurnResult: ...
