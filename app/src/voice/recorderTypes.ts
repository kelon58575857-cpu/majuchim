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

export interface Recorder {
  start(): Promise<void>; // 마이크 권한을 요청하고 녹음을 시작한다
  stop(): Promise<Blob>; // 녹음을 끝내고 16kHz 모노 16비트 WAV를 돌려준다 (서버가 요구하는 형식)
  cancel(): void; // 결과를 버리고 마이크를 끈다
}
