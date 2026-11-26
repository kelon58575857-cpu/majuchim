# engine/contract.py
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, StrictInt

# 힌트 단계 (4-4): 첫 연습은 모범 문장, 그 뒤로는 이용자가 고른 단계로 고정한다
HINT_NONE = 0  # 힌트 없음
HINT_KEYWORD = 1  # 핵심 단어
HINT_BLANK = 2  # 빈칸 문장 + 빈칸 낱말의 쉬운 풀이
HINT_MODEL = 3  # 모범 문장

# 한 턴의 결과 (4-4): pass 통과 · clarify 되묻기(실패 아님) · fail 실패 · wrap 정리하고 넘어감
Outcome = Literal["pass", "clarify", "fail", "wrap"]
# 직원 대사 말투 (4-4): counter 창구 말투 · easy 쉬운 말 (못 알아들었을 때)
NpcStyle = Literal["counter", "easy"]
# 회기 종류 (4-4): practice 연습 · evaluation 평가 (평가용 돌발질문을 처음 들려준다)
SessionMode = Literal["practice", "evaluation"]


class ScenarioInfo(BaseModel):
    scenario_id: str  # 시나리오 ID (파일 이름과 같음)
    title: str  # 앱 목록에 보여줄 제목


class ClientTimestamps(BaseModel):
    model_config = ConfigDict(extra="forbid")  # 모르는 키는 거부 (API: 422)

    npc_output_end: StrictInt | None = None  # 직원 대사 표시가 끝난 시각 (ms)
    user_input_start: StrictInt | None = None  # 사용자가 입력을 시작한 시각 (ms)


class StartResult(BaseModel):
    session_id: str  # 엔진이 만든 세션 ID (uuid4 문자열)
    node_id: str  # 시작 장면 ID
    npc_text: str  # 직원의 첫 대사
    hint: str | None  # 첫 질문과 함께 보여줄 도움말 (힌트 단계 0이면 None, 4-4)
    hint_stage: int  # 이번 연습의 힌트 단계 (0~3, 4-4)
    seed: int  # 돌발질문 · 다른 표현을 고른 seed. 같은 seed + 같은 입력이면 같은 진행 (화면 표시 X)
    used_fallback: bool  # 미리 쓴 대사로 대체했는가 (화면 표시 X)


class TurnResult(BaseModel):
    node_id: str  # 다음에 사용자가 답해야 할 장면 ID (이번 턴 처리 후 위치)
    npc_text: str  # 직원 대사. 힌트 내용을 포함하지 않는다 (4-4 참고)
    passed: bool  # 이번 발화가 현재 질문의 꼭 말해야 할 정보를 모두 채웠는가
    hint: str | None  # 다음 질문과 함께 보여줄 도움말 (단계 0 · 종료 시 None)
    retry_count: int  # 현재 질문에서 실패한 횟수 (통과하면 0으로 초기화)
    finished: bool  # 시나리오 종료 여부
    used_fallback: bool  # 미리 쓴 대사로 대체했는가 (화면 표시 X)
    outcome: Outcome  # 이번 턴의 결과 (화면 표시 X)
    npc_style: NpcStyle  # 직원 대사 말투
    retry_step: int  # 0 처음 묻기 · 1 같은 말 다시(천천히) · 2 다른 표현 · 3 쉬운 말


class ScenarioNotFound(Exception): ...


class SessionNotFound(Exception): ...


class SessionFinished(Exception): ...


class DialogueEngine(Protocol):
    def list_scenarios(self) -> list[ScenarioInfo]: ...

    def start(
        self,
        scenario_id: str,
        participant_code: str | None = None,
        hint_choice: int | None = None,
        seed: int | None = None,
        mode: SessionMode = "practice",
    ) -> StartResult: ...

    def turn(
        self,
        session_id: str,
        user_text: str,
        client_ts: ClientTimestamps | None = None,
    ) -> TurnResult: ...
