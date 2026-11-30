// 웹 브라우저 녹음기 — MediaRecorder로 녹음하고, 16kHz 모노 16비트 WAV로 바꿔 돌려준다.
// 서버(voice 엔진)는 이 형식이어야 말소리 구간과 측정값을 계산한다 (서버 문서 3장).
// 마이크는 HTTPS 또는 localhost에서만 열린다 (브라우저 규칙).
// 새 라이브러리 없이 브라우저 기본 기능만 쓴다.

import { RecorderError } from './recorderTypes';
import type { Recorder } from './recorderTypes';

export { RecorderError } from './recorderTypes';
export type { Recorder, RecorderErrorCode } from './recorderTypes';

export const recorderSupported =
  typeof navigator !== 'undefined' &&
  !!navigator.mediaDevices?.getUserMedia &&
  typeof MediaRecorder !== 'undefined';

const TARGET_RATE = 16000;

function encodeWav(buf: AudioBuffer): Blob {
  const n = buf.length;
  const samples = buf.getChannelData(0);
  const view = new DataView(new ArrayBuffer(44 + n * 2));
  const put = (offset: number, s: string) => {
    for (let i = 0; i < s.length; i += 1) view.setUint8(offset + i, s.charCodeAt(i));
  };
  put(0, 'RIFF');
  view.setUint32(4, 36 + n * 2, true);
  put(8, 'WAVEfmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // 모노
  view.setUint32(24, buf.sampleRate, true);
  view.setUint32(28, buf.sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  put(36, 'data');
  view.setUint32(40, n * 2, true);
  for (let i = 0; i < n; i += 1) {
    view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, samples[i])) * 0x7fff, true);
  }
  return new Blob([view], { type: 'audio/wav' });
}

// 브라우저가 녹음한 형식(webm · mp4 등)을 풀어서 16kHz 모노로 다시 뽑는다
async function toWav16k(parts: Blob[]): Promise<Blob> {
  const ctx = new AudioContext();
  let decoded: AudioBuffer;
  try {
    decoded = await ctx.decodeAudioData(await new Blob(parts).arrayBuffer());
  } finally {
    void ctx.close();
  }
  const offline = new OfflineAudioContext(1, Math.max(1, Math.ceil(decoded.duration * TARGET_RATE)), TARGET_RATE);
  const source = offline.createBufferSource();
  source.buffer = decoded;
  source.connect(offline.destination);
  source.start();
  return encodeWav(await offline.startRendering());
}

export function createRecorder(): Recorder {
  let media: MediaRecorder | null = null;
  let stream: MediaStream | null = null;
  let parts: Blob[] = [];

  const release = () => {
    stream?.getTracks().forEach((t) => t.stop());
    stream = null;
    media = null;
  };

  return {
    async start() {
      if (!recorderSupported) throw new RecorderError('unavailable');
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      } catch (e) {
        const name = (e as { name?: string }).name;
        throw new RecorderError(name === 'NotAllowedError' || name === 'SecurityError' ? 'permission' : 'unavailable');
      }
      parts = [];
      media = new MediaRecorder(stream);
      media.ondataavailable = (ev) => {
        if (ev.data.size > 0) parts.push(ev.data);
      };
      media.start();
    },

    stop() {
      const current = media;
      if (!current || current.state === 'inactive') {
        release();
        return Promise.reject(new RecorderError('unavailable'));
      }
      return new Promise<Blob>((resolve, reject) => {
        current.onstop = () => {
          const recorded = parts;
          release();
          toWav16k(recorded).then(resolve, () => reject(new RecorderError('unavailable')));
        };
        current.stop();
      });
    },

    cancel() {
      if (media && media.state !== 'inactive') {
        media.onstop = null;
        media.stop();
      }
      release();
    },
  };
}
