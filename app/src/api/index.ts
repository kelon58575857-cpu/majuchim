// 화면이 쓰는 API를 고르는 한 곳 (plan.md 6-6).
// 화면 코드는 항상 `import { api } from '../api'` 만 쓴다. 가짜/진짜 구분은 여기서만 한다.
//
// EXPO_PUBLIC_API_URL 이 비어 있으면 → fakeClient (서버 없이 개발)
// EXPO_PUBLIC_API_URL 이 있으면      → 진짜 client.ts (HTTP로 서버 호출)

import { createHttpClient } from './client';
import { fakeClient } from './fakeClient';
import type { ApiClient } from './apiClient';
import { createVoiceClient } from './voiceClient';
import type { VoiceApi } from './voiceClient';

// Expo는 빌드할 때 EXPO_PUBLIC_ 으로 시작하는 환경 변수만 앱에 넣어준다.
// (process 타입 선언이 없을 수 있어 안전하게 읽는다)
declare const process: { env: Record<string, string | undefined> };
const apiUrl = (process.env.EXPO_PUBLIC_API_URL ?? '').trim();

function pickClient(): ApiClient {
  return apiUrl === '' ? fakeClient : createHttpClient(apiUrl);
}

export const api: ApiClient = pickClient();

// 음성(녹음 · 목소리)은 서버가 있어야 쓸 수 있다. 가짜 클라이언트일 때는 null → 화면에 마이크가 나오지 않는다.
export const voiceApi: VoiceApi | null = apiUrl === '' ? null : createVoiceClient(apiUrl);

export type * from './types';
export type * from './apiClient';
export { ApiError } from './fakeClient';
export type * from './voiceTypes';
export type { VoiceApi } from './voiceClient';
export { VoiceError } from './voiceClient';
