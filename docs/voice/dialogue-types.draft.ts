// 대화 API 타입 초안 — engine/contract.py (약속 v0)와 api/main.py를 그대로 옮긴 것이다.
// 공식 types.ts가 아직 저장소에 없어서 앱 개발용으로 임시로 둔다. 공식 types.ts가 생기면 이 파일은 지운다.
// 4-2와 글자 하나까지 같아야 한다 (plan.md 7-5). 다르면 서버 쪽(contract.py)이 기준이다.

// GET /scenarios
export interface ScenarioInfo {
  scenario_id: string; // 시나리오 ID (파일 이름과 같음)
  title: string; // 앱 목록에 보여줄 제목
}

// POST /sessions 요청
export interface StartRequest {
  scenario_id: string;
  participant_code?: string | null; // 익명 참가자 코드
}

// POST /sessions 응답
export interface StartResult {
  session_id: string; // uuid4 문자열
  node_id: string; // 시작 장면 ID
  npc_text: string; // 직원의 첫 대사
  used_fallback: boolean; // 미리 쓴 대사로 대체했는가. 화면에 표시하지 않는다
}

// 시각 (ms, 앱의 Date.now()). 모르는 키를 넣으면 422.
export interface ClientTimestamps {
  npc_output_end?: number | null; // 직원 대사 표시(음성이면 재생)가 끝난 시각. 정수만
  user_input_start?: number | null; // 사용자가 입력을 시작한 시각 (음성 단계에서는 녹음 시작 시각 — 승인 대기)
}

// POST /sessions/{session_id}/turns 요청
export interface TurnRequest {
  user_text: string; // 말이 없었으면 ""를 그대로 보낸다 (실패 + 힌트로 처리됨)
  client_ts?: ClientTimestamps | null;
}

// POST /sessions/{session_id}/turns 응답
export interface TurnResult {
  node_id: string; // 다음에 사용자가 답해야 할 장면 ID
  npc_text: string; // 직원 대사. 힌트 내용을 포함하지 않는다
  passed: boolean; // 이번 발화가 꼭 말해야 할 정보를 모두 채웠는가
  hint: string | null; // 직원 대사와 따로 보여줄 도움말 (통과 시 null)
  retry_count: number; // 현재 질문에서 실패한 횟수
  finished: boolean; // 시나리오 종료 여부
  used_fallback: boolean; // 화면에 표시하지 않는다
}

// 오류 (HTTP status → detail)
export type DialogueErrorDetail =
  | "scenario_not_found" // 404 POST /sessions
  | "session_not_found" // 404 POST /turns (서버를 다시 켰거나 없는 ID)
  | "session_finished"; // 409 POST /turns (이미 끝난 세션)
// 요청 형식이 틀리면 422 (FastAPI 기본 형식)
