// 녹음기 — 이 파일은 "지원하지 않는 환경"의 기본값이다. 웹은 recorder.web.ts가 대신 쓰인다 (Metro가 플랫폼별 파일을 고른다).
// 휴대폰(iOS · Android) 녹음은 아직 만들지 않았다 → recorderSupported가 false이면 화면에 마이크가 나오지 않는다.
// 만들 때는 expo-audio 같은 라이브러리가 필요하다 (plan.md 7장 "라이브러리 추가 제안" 절차).

import { RecorderError } from './recorderTypes';
import type { Recorder } from './recorderTypes';

export { RecorderError } from './recorderTypes';
export type { Recorder, RecorderErrorCode, RecordingSettings } from './recorderTypes';

export const recorderSupported = false;

export function createRecorder(): Recorder {
  throw new RecorderError('unavailable');
}
