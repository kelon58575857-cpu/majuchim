// 음성 API 타입 초안 — contract 이슈 승인 전이라 공식 types.ts가 아니다.
// 서버 모델과 글자 하나까지 같게 유지한다: voice/service.py (HeardUtterance), voice/metrics.py (SpeechMetrics)
// 승인 후 공식 types.ts로 옮기고, plan.md 4-2 · contract.py와 한 PR에서 함께 고친다 (8장).

// POST /voice/transcribe 쿼리 (모두 선택). 시각은 앱의 Date.now() (ms), 같은 시계로 잰다.
export interface TranscribeQuery {
  session_id?: string;
  npc_output_end?: number; // 직원 음성 재생이 끝난 시각
  record_start?: number; // 녹음을 시작한 시각
}

// 연구자용 원자료. 사용자 화면에 보여 주지 않는다 (P6).
export interface SpeechMetrics {
  recording_ms: number;
  voiced: boolean; // 말소리가 있었는가
  leading_silence_ms: number | null; // 녹음 시작 후 첫 소리까지
  speech_span_ms: number | null; // 첫 소리 ~ 마지막 소리
  voiced_ms: number | null; // 소리가 난 시간의 합
  pause_count: number; // 말 도중 500ms 이상 멈춘 횟수
  total_pause_ms: number;
  longest_pause_ms: number;
  syllable_count: number;
  speech_rate: number | null; // 음절/초, 멈춤 포함
  articulation_rate: number | null; // 음절/초, 멈춤 제외
  filler_count: number;
  fillers: string[];
  response_latency_ms: number | null; // NPC 말 끝 → 첫 소리. 음수면 끼어들기
  flags: Array<"slow_response" | "long_pause" | "slow_rate" | "no_speech">;
}

export type HeardAction = "send" | "retry";

export interface HeardUtterance {
  text: string; // action이 send이고 reason이 silence면 ""
  confidence: number | null; // 화면에 표시하지 않는다
  // send: /sessions/{id}/turns 로 보낸다. retry: 보내지 말고 다시 말하게 한다 (사용자 실패 아님)
  action: HeardAction;
  reason: "silence" | "empty_transcript" | "low_confidence" | null;
  metrics: SpeechMetrics | null; // WAV가 아니면 null
  metrics_error: string | null; // metrics가 null인 이유
  stt_latency_ms: number;
}

// POST /voice/synthesize 요청. 응답은 audio/wav 본문 + 헤더 x-duration-ms.
export interface SynthesizeRequest {
  text: string; // 1~200자
  speed?: number; // 0.25 ~ 4, 기본 1.0
  voice?: string | null; // 비우면 서버 기본 음성
}

// 오류 (HTTP status → detail)
export type VoiceErrorDetail =
  | "audio_too_large" // 413
  | "text_too_long" // 413
  | "stt_failed" // 502
  | "tts_failed"; // 502
