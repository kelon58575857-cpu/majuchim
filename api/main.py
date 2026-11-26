"""서버 API — 얇은 층 (plan.md P4, 4-2): 요청 확인 → 엔진 호출 → 결과 반환."""

from typing import Annotated

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, StrictInt

from engine import build_engine
from engine.contract import (
    ClientTimestamps,
    ScenarioInfo,
    ScenarioNotFound,
    SessionFinished,
    SessionNotFound,
    StartResult,
    TurnResult,
)

app = FastAPI(title="마주침")
engine = build_engine()  # 서버는 워커 1개로 실행한다 (세션이 메모리에 있음, 4-1)


class StartRequest(BaseModel):
    scenario_id: str
    participant_code: str | None = None
    # 이용자가 고른 힌트 단계 (3 모범 문장, 2 빈칸 문장, 1 핵심 단어, 0 없음). 생략하면 첫 연습 (4-2)
    hint_choice: Annotated[StrictInt, Field(ge=0, le=3)] | None = None


class TurnRequest(BaseModel):
    user_text: str
    client_ts: ClientTimestamps | None = None


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/scenarios")
def scenarios() -> list[ScenarioInfo]:
    return engine.list_scenarios()


@app.post("/sessions")
def create_session(req: StartRequest) -> StartResult:
    try:
        return engine.start(req.scenario_id, req.participant_code, req.hint_choice)
    except ScenarioNotFound:
        raise HTTPException(status_code=404, detail="scenario_not_found")


@app.post("/sessions/{session_id}/turns")
def create_turn(session_id: str, req: TurnRequest) -> TurnResult:
    try:
        return engine.turn(session_id, req.user_text, req.client_ts)
    except SessionNotFound:
        raise HTTPException(status_code=404, detail="session_not_found")
    except SessionFinished:
        raise HTTPException(status_code=409, detail="session_finished")
