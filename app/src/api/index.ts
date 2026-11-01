// 화면이 쓰는 API를 고르는 한 곳 (plan.md 6-6).
// 화면 코드는 항상 `import { api } from '../api'` 만 쓴다. 가짜/진짜 구분은 여기서만 한다.
//
// EXPO_PUBLIC_API_URL 이 비어 있으면 → fakeClient (서버 없이 개발)
// EXPO_PUBLIC_API_URL 이 있으면      → 진짜 client.ts (11월 3~4주에 만든다)

import { fakeClient } from './fakeClient';
import type { ApiClient } from './apiClient';

// Expo는 빌드할 때 EXPO_PUBLIC_ 으로 시작하는 환경 변수만 앱에 넣어준다.
// (process 타입 선언이 없을 수 있어 안전하게 읽는다)
declare const process: { env: Record<string, string | undefined> };
const apiUrl = (process.env.EXPO_PUBLIC_API_URL ?? '').trim();

function pickClient(): ApiClient {
  if (apiUrl === '') return fakeClient;
  // 임시: 진짜 client.ts는 11월 3~4주 작업. 그 전에는 조용히 가짜로 넘어가지 않고 알린다.
  throw new Error(
    `EXPO_PUBLIC_API_URL(${apiUrl})이 설정됐지만 진짜 client.ts가 아직 없습니다. 비워서 가짜 클라이언트를 쓰세요.`,
  );
}

export const api: ApiClient = pickClient();

export type * from './types';
export type * from './apiClient';
export { ApiError } from './fakeClient';
