// 녹음기 공통 타입 — recorder.ts(기본)와 recorder.web.ts가 함께 쓴다 (플랫폼 파일끼리 서로 import하면 순환한다)

export type RecorderErrorCode = 'permission' | 'unavailable';

export class RecorderError extends Error {
  code: RecorderErrorCode;

  constructor(code: RecorderErrorCode) {
    super(code);
    this.name = 'RecorderError';
    this.code = code;
  }
}

// 녹음할 때 실제로 적용된 마이크 처리 (브라우저 MediaStreamTrack.getSettings 값). 값을 알 수 없으면 undefined.
// 서버는 소리 크기로 침묵 · 쉼 · 첫 소리 시각을 재므로, 자동 음량 보정 · 잡음 억제가 켜져 있었는지가 측정값에 영향을 준다.
export interface RecordingSettings {
  autoGainControl?: boolean;
  noiseSuppression?: boolean;
  echoCancellation?: boolean | string; // 일부 브라우저는 "all" · "remote-only" 같은 글자를 돌려준다
  sampleRate?: number;
  channelCount?: number;
}

export interface Recorder {
  start(): Promise<void>; // 마이크 권한을 요청하고 녹음을 시작한다
  stop(): Promise<Blob>; // 녹음을 끝내고 16kHz 모노 16비트 WAV를 돌려준다 (서버가 요구하는 형식)
  cancel(): void; // 결과를 버리고 마이크를 끈다
  settings(): RecordingSettings | null; // 가장 최근 녹음에 적용된 마이크 처리 (녹음을 시작하기 전에는 null)
}
