// 재생 공통 타입 — player.ts와 player.web.ts가 함께 쓴다

export interface Playback {
  done: Promise<void>; // 재생이 끝나거나 멈추면 이행된다 (실패해도 거부하지 않는다 — 글자는 이미 화면에 있다)
  stop(): void;
}
