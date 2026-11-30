// 소리 재생 — 지원하지 않는 환경의 기본값(아무것도 하지 않음). 웹은 player.web.ts가 대신 쓰인다.
// 휴대폰 재생은 녹음과 마찬가지로 아직 만들지 않았다 (recorder.ts 설명 참고).

import type { Playback } from './playerTypes';

export type { Playback } from './playerTypes';

export function playBlob(_blob: Blob): Playback {
  return { done: Promise.resolve(), stop: () => undefined };
}
