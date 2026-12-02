// 음성 API 클라이언트 — 녹음을 글자로(/voice/transcribe), 글자를 목소리로(/voice/synthesize).
// 서버가 오디오를 저장하지 않는다는 점은 서버 문서(docs/voice/handoff.md)를 따른다.
// 연결 실패나 서버 오류는 VoiceError로 던지고, 화면은 비난 없는 안내 문구로만 처리한다.

import type { HeardUtterance, SynthesizeOptions, TranscribeQuery, VoiceErrorDetail } from './voiceTypes';

export class VoiceError extends Error {
  status: number;
  detail: VoiceErrorDetail | 'network';

  constructor(status: number, detail: VoiceErrorDetail | 'network') {
    super(detail);
    this.name = 'VoiceError';
    this.status = status;
    this.detail = detail;
  }
}

export interface VoiceApi {
  // 16kHz 모노 16비트 WAV를 보낸다. 다른 형식은 글자는 나와도 측정값이 비고 침묵 판정이 안 된다 (서버 문서 3장).
  transcribe(wav: Blob, query: TranscribeQuery): Promise<HeardUtterance>;
  // 글자 1~200자 → 음성 파일. speed는 0.25~4.0 (기본 1.0). '같은 말 다시 — 음성 단계에서는 천천히'
  // (plan.md 4-4 한 턴 처리 6번)처럼 느리게 들려줄 때 화면이 정한다. 이 클라이언트는 값을 정하지 않는다.
  synthesize(text: string, options?: SynthesizeOptions): Promise<Blob>;
}

const TIMEOUT_MS = 30000; // 인식·합성은 몇 초 걸릴 수 있다

export function createVoiceClient(baseUrl: string): VoiceApi {
  const base = baseUrl.replace(/\/+$/, '');

  async function call(path: string, init: RequestInit): Promise<Response> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
    let res: Response;
    try {
      res = await fetch(base + path, { ...init, signal: controller.signal });
    } catch {
      throw new VoiceError(0, 'network');
    } finally {
      clearTimeout(timer);
    }
    if (!res.ok) {
      let detail: unknown = null;
      try {
        detail = ((await res.json()) as { detail?: unknown }).detail;
      } catch {
        /* 본문 없음 */
      }
      throw new VoiceError(res.status, (typeof detail === 'string' ? detail : 'network') as VoiceErrorDetail);
    }
    return res;
  }

  return {
    async transcribe(wav, query) {
      const q = new URLSearchParams();
      if (query.session_id) q.set('session_id', query.session_id);
      if (query.npc_output_end !== undefined) q.set('npc_output_end', String(query.npc_output_end));
      if (query.record_start !== undefined) q.set('record_start', String(query.record_start));
      const qs = q.toString();
      const res = await call('/voice/transcribe' + (qs ? `?${qs}` : ''), {
        method: 'POST',
        headers: { 'content-type': 'audio/wav' },
        body: wav,
      });
      return (await res.json()) as HeardUtterance;
    },
    async synthesize(text, options) {
      // 서버 허용 범위(0.25~4.0)를 벗어나면 422가 나므로 여기서 맞춘다
      const speed = Math.min(4, Math.max(0.25, options?.speed ?? 1.0));
      const res = await call('/voice/synthesize', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ text: text.slice(0, 200), speed }),
      });
      return await res.blob();
    },
  };
}
