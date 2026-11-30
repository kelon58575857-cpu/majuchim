// HTTP 약속 타입 — plan.md 4-2 · ADR-001과 이름·필드·타입을 똑같이 유지한다.
// 새 필드가 필요하면 여기에 먼저 추가하지 말고 [약속 변경 제안]을 한다.
//
// null 표현 (임시 — doc-gap 이슈 5번):
//   요청: 생략 가능 → `?: T | null`
//   응답: 키는 항상 있고 값만 null일 수 있음 → `T | null`

// GET /scenarios 응답의 항목
export interface ScenarioInfo {
  scenario_id: string; // 시나리오 ID (파일 이름과 같음)
  title: string; // 앱 목록에 보여줄 제목
}

// 앱이 측정해서 보내는 시각. 값은 Date.now() 정수(ms). performance.now() 금지.
// 이 두 키 말고 다른 키를 보내면 서버가 422로 거부한다.
export interface ClientTimestamps {
  npc_output_end?: number | null; // 직원 대사 표시가 끝난 시각
  user_input_start?: number | null; // 사용자가 입력을 시작한 시각
}

// POST /sessions 요청
export interface CreateSessionRequest {
  scenario_id: string;
  participant_code?: string | null;
}

// POST /sessions 응답
export interface StartResult {
  session_id: string;
  node_id: string; // 시작 장면 ID
  npc_text: string; // 직원의 첫 대사
  hint: string | null; // 첫 질문과 함께 보여줄 도움말 (힌트 단계 0이면 null)
  used_fallback: boolean; // 화면에 표시하지 않는다 (P6)
}

// POST /sessions/{session_id}/turns 요청
export interface TurnRequest {
  user_text: string;
  client_ts?: ClientTimestamps | null;
}

// POST /sessions/{session_id}/turns 응답
export interface TurnResult {
  node_id: string; // 다음에 사용자가 답해야 할 장면
  npc_text: string; // 직원 말풍선. 힌트를 포함하지 않는다
  passed: boolean; // 진행 제어·기록에만 쓰고 화면에 표시하지 않는다 (P6)
  hint: string | null; // 다음에 답할 질문과 함께 보여줄 도움말 (힌트 단계 0 · 종료 시 null)
  retry_count: number; // 화면에 표시하지 않는다 (P6)
  finished: boolean; // true면 마침 화면
  used_fallback: boolean; // 화면에 표시하지 않는다 (P6)
}
