// 앱 내부용 타입. HTTP 약속(4-2)이 아니라서 types.ts와 분리했다.
// types.ts는 4-2와 글자 하나까지 같게 유지해야 한다 (plan.md 6-6).

import type {
  CreateSessionRequest,
  ScenarioInfo,
  StartResult,
  TurnRequest,
  TurnResult,
} from './types';

// 실패 응답의 detail 값 (4-2). 422는 detail이 문자열이 아니라 목록이다.
export type ApiErrorDetail =
  | 'scenario_not_found' // 404
  | 'session_not_found' // 404
  | 'session_finished' // 409
  | 'validation_error'; // 422 (임시 표기 — doc-gap 5번)

// 화면 코드가 쓰는 함수 모양. fakeClient와 (11월에 만들) 진짜 client.ts가 똑같이 따른다.
export interface ApiClient {
  listScenarios(): Promise<ScenarioInfo[]>;
  createSession(req: CreateSessionRequest): Promise<StartResult>;
  sendTurn(sessionId: string, req: TurnRequest): Promise<TurnResult>;
}
