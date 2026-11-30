// 진짜 API 클라이언트 — plan.md 4-2의 세 경로를 부른다 (GET /scenarios, POST /sessions, POST /sessions/{id}/turns).
// fakeClient.ts와 같은 함수 모양(ApiClient)이고, 어느 쪽을 쓸지는 api/index.ts 한 곳에서만 고른다 (6-6).
// 오류: 404 · 409 · 422는 ApiError(status, detail)로, 연결 실패 · 시간 초과는 일반 Error로 던진다.
// 화면은 일반 Error를 "잠시 연결이 안 돼요" 안내로 처리한다 (ChatScreen).

import type { ApiClient, ApiErrorDetail } from './apiClient';
import { ApiError } from './fakeClient';
import type {
  CreateSessionRequest,
  ScenarioInfo,
  StartResult,
  TurnRequest,
  TurnResult,
} from './types';

// 직원 대사 생성은 서버가 2.5초에서 끊는다(4-5). 네트워크 여유를 더해 15초까지만 기다린다.
const TIMEOUT_MS = 15000;

function toDetail(status: number, body: unknown): ApiErrorDetail | null {
  if (status === 422) return 'validation_error';
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (detail === 'scenario_not_found' || detail === 'session_not_found' || detail === 'session_finished') {
    return detail;
  }
  return null;
}

export function createHttpClient(baseUrl: string): ApiClient {
  const base = baseUrl.replace(/\/+$/, '');

  async function request<T>(path: string, init?: RequestInit): Promise<T> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
    let res: Response;
    try {
      res = await fetch(base + path, { ...init, signal: controller.signal });
    } catch {
      throw new Error('network'); // 연결 실패 · 시간 초과 (자세한 내용은 화면에 보이지 않는다)
    } finally {
      clearTimeout(timer);
    }
    if (!res.ok) {
      let body: unknown = null;
      try {
        body = await res.json();
      } catch {
        /* 본문 없음 */
      }
      const detail = toDetail(res.status, body);
      if (detail) throw new ApiError(res.status, detail);
      throw new Error(`http_${res.status}`);
    }
    return (await res.json()) as T;
  }

  const jsonPost = (body: unknown): RequestInit => ({
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  });

  return {
    listScenarios: () => request<ScenarioInfo[]>('/scenarios'),
    createSession: (req: CreateSessionRequest) => request<StartResult>('/sessions', jsonPost(req)),
    sendTurn: (sessionId: string, req: TurnRequest) =>
      request<TurnResult>(`/sessions/${encodeURIComponent(sessionId)}/turns`, jsonPost(req)),
  };
}
