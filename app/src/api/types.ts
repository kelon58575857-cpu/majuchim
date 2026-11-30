// HTTP 약속 타입 — plan.md 4-2 · ADR-001 · ADR-004와 이름·필드·타입을 똑같이 유지한다.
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

// 힌트 단계 (4-4): 3 모범 문장 · 2 빈칸 문장 · 1 핵심 단어 · 0 힌트 없음.
// 첫 연습은 모범 문장, 그 뒤로는 이용자가 고른 단계로 한 회기 동안 고정한다 (ADR-004).
export type HintStage = 0 | 1 | 2 | 3;

// 회기 종류: practice 연습 · evaluation 평가 (평가용 돌발질문을 들려준다). 앱은 보통 보내지 않는다.
export type SessionMode = 'practice' | 'evaluation';

// POST /sessions 요청
export interface CreateSessionRequest {
  scenario_id: string;
  participant_code?: string | null;
  hint_choice?: HintStage | null; // 이용자가 고른 힌트 단계. 생략하면 첫 연습(모범 문장)
  seed?: number | null; // 돌발질문 · 다른 표현을 고르는 seed (0 이상 정수). 생략하면 서버가 뽑는다
  mode?: SessionMode; // 생략하면 practice
}

// POST /sessions 응답
export interface StartResult {
  session_id: string;
  node_id: string; // 시작 장면 ID
  npc_text: string; // 직원의 첫 대사
  hint: string | null; // 첫 질문과 함께 보여줄 도움말 (힌트 단계 0이면 null)
  hint_stage: HintStage; // 이번 회기의 힌트 단계
  seed: number; // 이번 회기의 seed. 화면에 표시하지 않는다 (같은 회기 다시 보기 · 기록용)
  used_fallback: boolean; // 화면에 표시하지 않는다 (P6)
}

// POST /sessions/{session_id}/turns 요청
export interface TurnRequest {
  user_text: string; // 빈 문자열은 '잘 모르겠어요' — 서버가 되묻기로 보고 쉬운 말로 다시 말한다
  client_ts?: ClientTimestamps | null;
}

// 한 턴의 결과: pass 통과 · clarify 되묻기(실패 아님) · fail 실패 · wrap 직원이 정리하고 다음으로
export type Outcome = 'pass' | 'clarify' | 'fail' | 'wrap';

// 직원 대사 말투: counter 창구 말투 · easy 쉬운 말 (못 알아들었을 때)
export type NpcStyle = 'counter' | 'easy';

// POST /sessions/{session_id}/turns 응답
export interface TurnResult {
  node_id: string; // 다음에 사용자가 답해야 할 장면
  npc_text: string; // 직원 말풍선. 힌트를 포함하지 않는다
  passed: boolean; // 진행 제어·기록에만 쓰고 화면에 표시하지 않는다 (P6)
  hint: string | null; // 다음에 답할 질문과 함께 보여줄 도움말 (힌트 단계 0 · 종료 시 null)
  retry_count: number; // 화면에 표시하지 않는다 (P6)
  finished: boolean; // true면 마침 화면
  used_fallback: boolean; // 화면에 표시하지 않는다 (P6)
  outcome: Outcome; // 화면에 표시하지 않는다 (P6)
  npc_style: NpcStyle; // 화면에 표시하지 않는다. 음성 단계에서 읽는 방식에 쓸 수 있다
  retry_step: number; // 0 처음 · 1 같은 말 다시(음성은 천천히) · 2 다른 표현 · 3 쉬운 말. 화면 표시 X
}
