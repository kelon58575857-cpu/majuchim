// 음성 API 타입 (초안) — 서버 docs/voice/voice-types.draft.ts와 같게 유지한다.
// plan.md 4-2 약속에 아직 없는 경로(/voice/*)라서 types.ts와 분리했다. contract 이슈 승인 뒤 공식 types.ts로 옮긴다 (8장).

// POST /voice/transcribe 쿼리 (모두 선택). 시각은 Date.now() 정수(ms)로 같은 시계에서 잰다.
export interface TranscribeQuery {
  session_id?: string;
  npc_output_end?: number; // 직원 음성 재생이 끝난 시각
  record_start?: number; // 녹음을 시작한 시각
}

export type HeardAction = 'send' | 'retry';

// 앱은 text · action · reason만 쓴다. 나머지(점수 · 신뢰도 · 측정값 · alerts)는 화면에 보여주지 않는다 (P6).
export interface HeardUtterance {
  text: string; // action이 send이고 reason이 silence면 ""
  confidence: number | null;
  // send: /sessions/{id}/turns 로 보낸다. retry: 보내지 말고 다시 말하게 한다 (사용자 실패가 아님)
  action: HeardAction;
  reason: 'silence' | 'empty_transcript' | 'low_confidence' | null;
  metrics: unknown | null; // 연구자용. 앱은 읽지 않는다
  metrics_error: string | null;
  stt_latency_ms: number;
  alerts?: string[]; // 위기 발화 감지 신호(서버 초안). 앱은 읽지 않는다
}

// POST /voice/synthesize 선택 값
export interface SynthesizeOptions {
  speed?: number; // 0.25~4.0, 기본 1.0 (느리게 들려줄 때 1.0보다 작게)
}

// 오류 (HTTP status → detail). voice_unavailable(503): 서버의 음성 설정이 잘못돼 음성만 못 쓴다 (글자 대화는 된다)
export type VoiceErrorDetail =
  | 'audio_too_large'
  | 'text_too_long'
  | 'stt_failed'
  | 'tts_failed'
  | 'voice_unavailable';
