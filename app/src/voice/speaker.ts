// 직원 대사를 목소리로 읽어 주는 순서 관리 — 합성은 대사마다 걸리는 시간이 달라서, 늦게 돌아온 옛 대사가
// 더 새 대사를 끊거나 그 뒤에 재생되면 안 된다. speak마다 순번을 두고, 최신이 아니면 결과를 버린다.
// (화면을 나갈 때 stop()을 부르면 순번이 올라가므로, 그 뒤에 돌아온 합성도 버려진다.)
// 이 파일은 React · 브라우저 기능을 쓰지 않는다 (합성 · 재생 함수를 받아서 쓴다).

import type { Playback } from './playerTypes';

export interface SpeakerDeps {
  synthesize(text: string): Promise<Blob>;
  play(audio: Blob): Playback;
  enabled(): boolean; // 소리 켜기 · 지원 여부
  onPlaybackEnd(): void; // 목소리가 끝까지 재생됐을 때 (다음 턴의 npc_output_end)
}

export interface Speaker {
  speak(text: string): Promise<void>;
  stop(): void;
}

export function createSpeaker(deps: SpeakerDeps): Speaker {
  let seq = 0;
  let current: Playback | null = null;

  function stop() {
    seq += 1; // 합성 중이던 것도 버려지게 한다
    current?.stop();
    current = null;
  }

  async function speak(text: string) {
    if (!deps.enabled()) return;
    const mine = seq + 1;
    stop(); // 새 대사가 시작되면 앞의 소리는 끊는다 (seq는 mine이 된다)
    try {
      const audio = await deps.synthesize(text);
      if (mine !== seq || !deps.enabled()) return; // 더 새 speak · stop이 있었다
      const playback = deps.play(audio);
      current = playback;
      await playback.done;
      if (mine === seq && current === playback) {
        current = null;
        deps.onPlaybackEnd();
      }
    } catch {
      // 소리 없이 글자로만 이어간다
    }
  }

  return { speak, stop };
}
