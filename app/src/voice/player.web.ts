// 웹 소리 재생 — 서버가 만든 직원 목소리(wav 또는 mp3)를 재생한다.
// 브라우저는 사용자가 화면을 누르기 전에는 소리를 막을 수 있다. 막히면 조용히 끝나고 글자만 보인다.

import type { Playback } from './playerTypes';

export type { Playback } from './playerTypes';

export function playBlob(blob: Blob): Playback {
  const url = URL.createObjectURL(blob);
  const audio = new Audio(url);
  let finish: () => void = () => undefined;
  const done = new Promise<void>((resolve) => {
    finish = () => {
      URL.revokeObjectURL(url);
      resolve();
    };
  });
  audio.onended = finish;
  audio.onerror = finish;
  audio.play().catch(finish);
  return {
    done,
    stop() {
      audio.pause();
      finish();
    },
  };
}
