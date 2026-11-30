# 음성 · 대화 엔진 연동 인수인계 (UI 담당자용)

작성: 임예원 / 2026-11-02 / 브랜치 `feat/voice-engine`

> **어느 브랜치를 받나:** `main`에는 대화 엔진의 약속(`contract.py`)만 있고, 동작하는 대화 엔진·서버 API는 아직 합쳐지지 않은 PR들에 있습니다. **`feat/voice-engine` 하나를 받으면 대화 + 음성이 모두 들어 있습니다.**
> 대화 엔진 연동은 **9장**, 대화 API 타입은 `docs/voice/dialogue-types.draft.ts`입니다.

> **이 문서의 `/voice/*` 경로는 초안입니다.** plan.md 4-2의 공식 약속(contract)에 아직 없고, 8장 절차(contract 이슈 승인)를 거치기 전까지 바뀔 수 있습니다. 타입은 `docs/voice/voice-types.draft.ts`에 있으며, 승인 후에 공식 `types.ts`로 옮깁니다.

## 1. 한눈에 보기

```
[앱]  녹음 ──► POST /voice/transcribe ──► 글자 + 말하기 측정값
[앱]  글자 ──► POST /sessions/{id}/turns ──► 직원 대사(글자)
[앱]  대사 ──► POST /voice/synthesize ──► 음성(WAV) ──► 재생
```

- 음성 엔진은 **대화 엔진을 모릅니다.** 두 API를 이어 붙이는 것은 **앱의 일**입니다.
- 서버는 오디오를 **저장하지 않습니다.** 글자와 측정값만 DB(`voice_event`)에 남습니다.

## 2. 앱이 하는 순서

1. `GET /scenarios` → 시나리오 선택
2. `POST /sessions` `{scenario_id, participant_code?}` → `npc_text` 받기
3. `POST /voice/synthesize` `{text: npc_text}` → WAV 재생
4. **재생이 끝난 순간** `npcOutputEnd = Date.now()` 저장
5. 사용자가 말하기 시작할 때 `recordStart = Date.now()` 저장 후 녹음
6. 녹음 종료 → **16kHz 모노 16비트 WAV**로 변환 → `POST /voice/transcribe?session_id=…&npc_output_end=…&record_start=…` (본문은 WAV 그대로, `Content-Type: audio/wav`)
7. 응답의 `action`에 따라:
   - `send` → `POST /sessions/{id}/turns` `{user_text: text}` 후 `TurnResult` 처리 (3번으로)
   - `retry` → 대화 엔진에 **보내지 말고** "다시 한 번 말씀해 주세요"만 안내 (사용자 실패가 아님)
8. `TurnResult.finished`가 true면 종료. `hint`가 있으면 직원 대사와 **따로** 보여줍니다.

`reason: "silence"`(아무 말 없음)는 `action: "send"`, `text: ""`로 옵니다. 그대로 대화 엔진에 보내면 실패 처리 + 힌트가 나옵니다(plan 4-4).

## 3. 꼭 지켜야 할 것

| # | 내용 | 안 지키면 |
|---|---|---|
| 1 | 녹음은 **WAV(16bit PCM 또는 float32)**로 보낸다. 변환 방법은 `tools/voice_lab.html`의 `toWav` 참고 | m4a/webm을 그대로 보내면 글자는 나오지만 **측정값이 비고(`metrics_error`), 무음 판정이 안 되어** 침묵이 "다시 말하기"로 처리됨 |
| 2 | `npc_output_end`, `record_start`는 **같은 시계(`Date.now()`, ms)**로 잰다 | 응답 속도가 틀리거나 비어 있음 |
| 3 | **`metrics`, `flags`, `confidence`를 화면에 보여 주지 않는다** (P6: 사용자에게 점수·평가 표시 없음) | 원칙 위반. `slow_response` 같은 표시는 연구자용 |
| 4 | `used_fallback`도 화면에 표시하지 않는다 | - |
| 5 | 응답의 `text`가 비었거나 `action: "retry"`면 대화 엔진을 호출하지 않는다 | 부당한 실패 처리 |

## 4. 요청과 응답

### `POST /voice/transcribe`
- 쿼리: `session_id`, `npc_output_end`, `record_start` (모두 선택, 없으면 해당 측정값이 비어 있음)
- 본문: 녹음 파일 그대로
- 응답: `HeardUtterance` (`voice-types.draft.ts` 참고)
- 오류: `413 audio_too_large`(10MB 초과), `502 stt_failed`

### `POST /voice/synthesize`
- 본문(JSON): `{ "text": "...", "speed": 1.0, "voice": null }` (`speed` 0.25~4, `text` 최대 200자)
- 응답: `audio/wav` 본문, 헤더 `x-duration-ms`(길이)
- 오류: `413 text_too_long`, `502 tts_failed`

### 대화 엔진 (기존, 변경 없음)
`GET /scenarios`, `POST /sessions`, `POST /sessions/{id}/turns` — 타입은 `engine/contract.py` 참고. `turns`의 `client_ts`(`npc_output_end`, `user_input_start`)는 기존 약속이므로 같은 값을 넣어도 됩니다(음성 경로와 중복되는 점은 contract 이슈에서 정리 예정).

## 5. 서버 띄우기 (UI 개발용)

`~/majuchim`에서:

```bash
VOICE_FAKE_TEXT="등본이요" uv run uvicorn api.main:app --port 8001
```

- 기본은 **가짜 STT/TTS**입니다. 가짜 STT는 어떤 말이든 `VOICE_FAKE_TEXT`로 돌려주고(비우면 WAV에는 빈 글자), 가짜 TTS는 **"삐—" 소리**(길이만 글자 수에 비례)를 냅니다. 키와 모델 없이 UI 흐름을 만들 수 있습니다.
- 진짜 STT: `VOICE_STT_PROVIDER=whisper` + `uv run --extra voice …` (모델은 처음에 자동 다운로드)
- 진짜 TTS: `VOICE_TTS_PROVIDER=google` + `GOOGLE_TTS_API_KEY` (키는 본인 터미널에서만 입력, 문서·채팅에 붙이지 않기)
- 개발자용 시험 화면: `VOICE_LAB=1`을 추가하고 `http://localhost:8001/voice/lab`
- 서버는 **워커 1개**로 실행합니다(세션이 메모리에 있음, 4-1).

## 6. 브라우저·모바일에서 조심할 점 (일반적으로 알려진 것, 이 프로젝트에서 시험하지 못함)
- 마이크는 `https` 또는 `localhost`에서만 허용되는 경우가 많습니다.
- 브라우저와 iOS는 **사용자 터치 없이 자동 재생을 막을 수 있습니다.** 첫 직원 대사는 "시작" 버튼을 누른 뒤에 재생하는 것이 안전합니다.
- 블루투스 이어폰은 재생이 늦게 끝나 응답 속도 측정이 어긋날 수 있습니다.
- 휴대폰 녹음 기본 형식은 m4a/webm인 경우가 많으니 WAV 변환이 필요합니다.

## 7. 아직 안 된 것 / 결정이 필요한 것
- 실제 사람 목소리로 측정 임계값(0.5초 멈춤, 3초 느린 응답, 2음절/초 등) 보정 — 모두 **임시값**
- 인식된 글자를 학생에게 보여 주고 고치게 할지 (시험 화면은 고칠 수 있음, 제품 결정 아님)
- 음성 기록과 대화 기록의 턴 번호 연결 (지금은 `session_id` + 시각으로만)
- 인증·호출 횟수 제한 없음 (운영 전 필요)
- 학생 발화 글자 보관 기간 (Q8 미정)
- Google TTS 실제 음질·속도 조절 동작 미확인 (Chirp 3 HD는 속도 조절 미지원 문서)
- LLM 대사에서 외국어가 섞여도 가드레일이 막지 못함 (별도 수정 필요)

## 8. 코드 위치
- 음성 엔진: `voice/`, 설정: `config/voice.yaml`, API: `api/voice.py`
- 시험 화면(녹음→WAV 변환 예시): `tools/voice_lab.html`
- 도구: `voice_cli.py` (`stt`, `tts`, `bench`, `prewarm`)
- 테스트: `tests/test_voice*.py` (`uv run pytest -q`)

## 9. 대화 엔진 연동 (기존 약속 v0, 음성과 무관하게 동작)

대화 엔진은 **글자만 주고받습니다.** 음성 없이도 단독으로 쓸 수 있어서, 음성이 막히면 글자 입력으로 먼저 UI를 만들 수 있습니다. 타입은 `docs/voice/dialogue-types.draft.ts`(`engine/contract.py`와 같은 내용)입니다.

### 9-1. 호출 순서
1. `GET /scenarios` → `ScenarioInfo[]` (목록 화면)
2. `POST /sessions` `{scenario_id, participant_code?}` → `StartResult` (`session_id` 저장, `npc_text`가 직원의 첫 대사)
3. 사용자가 답하면 `POST /sessions/{session_id}/turns` `{user_text, client_ts?}` → `TurnResult`
4. `TurnResult.finished`가 `true`가 될 때까지 3번을 반복

### 9-2. `TurnResult`를 화면에 어떻게 쓰나
| 필드 | 앱이 할 일 |
|---|---|
| `npc_text` | 직원 대사로 보여 주고(음성이면 `/voice/synthesize`로 재생) 다음 응답을 받는다 |
| `hint` | 있으면 직원 대사와 **따로** 도움말로 보여 준다. 대사에 섞지 않는다. 힌트를 음성으로 읽어 줄지는 **미정**(제품 결정 필요) |
| `passed` | "맞았다/틀렸다"로 **보여 주지 않는다** (P6). 화면 전환 판단에만 쓴다 |
| `retry_count`, `used_fallback` | 화면에 표시하지 않는다 |
| `finished` | `true`면 종료 화면으로 간다. 이후 같은 세션에 또 보내면 409 |

### 9-3. 오류 처리
| 상황 | 응답 | 앱이 할 일 |
|---|---|---|
| 없는 시나리오 | 404 `scenario_not_found` | 목록을 다시 불러온다 |
| 세션이 없음 | 404 `session_not_found` | **서버를 껐다 켰다면 세션이 사라진 것**이다. 처음부터 다시 시작하게 안내한다 |
| 이미 끝난 세션 | 409 `session_finished` | 종료 화면으로 보낸다 |
| 형식 오류 | 422 | 요청을 확인한다 (`client_ts`에 모르는 키, 시각이 정수가 아님 등) |

### 9-4. 알아 둘 점
- **세션은 서버 메모리에 있습니다**(워커 1개 전제, 4-1). 서버를 다시 켜면 진행 중인 세션이 모두 사라집니다.
- **지금 직원 대사는 미리 쓴 대사입니다.** 클라우드 LLM을 한 번도 연결해 보지 않았습니다. LLM을 연결해도 시간 제한(2.5초) 안에 오지 않으면 미리 쓴 대사로 돌아가므로 화면은 멈추지 않습니다. 실제 AI 대사의 말투와 속도는 연결 후 달라질 수 있습니다.
- **`client_ts`**: 글자 입력이면 `user_input_start`는 입력을 시작한 시각입니다. **음성이면 녹음을 시작한 시각**으로 정의하자는 안이 이슈에 있고, 아직 승인 전입니다. 두 모드의 값을 섞어 분석하면 안 됩니다. `/voice/transcribe`에 보내는 `npc_output_end`와 같은 값을 `client_ts`에도 보냅니다.
- **CORS가 설정되어 있지 않습니다.** 네이티브 앱은 영향이 없지만 Expo 웹이나 다른 주소의 브라우저 화면에서 호출하면 막힙니다. `api/main.py`(성욱님 담당 영역)에 설정을 추가해야 하며, 아직 안 했습니다.
- **휴대폰·에뮬레이터에서 접속**하려면 서버를 `--host 0.0.0.0`으로 켜고 같은 네트워크에 있어야 합니다(일반적인 방법, 이 프로젝트에서 시험 안 함). 기본은 내 컴퓨터 안에서만 열립니다.
- 시나리오 파일은 `scenarios/`에 있습니다. 시나리오 추가·수정은 성욱님 담당입니다.

### 9-5. 음성과 합친 전체 순서
```
POST /sessions                      → npc_text
POST /voice/synthesize {npc_text}   → 재생 → npcOutputEnd = Date.now()
(사용자 말하기) recordStart = Date.now() → 녹음 → WAV
POST /voice/transcribe              → HeardUtterance
  ├─ action = retry → "다시 말씀해 주세요" (대화 엔진 호출 안 함)
  └─ action = send  → POST /sessions/{id}/turns {user_text: text, client_ts}
                      → TurnResult → npc_text 재생, hint는 따로 표시
```

## 10. 음성공학 수업 내용 반영 (2026-11, 브랜치 `feat/voice-demo`)

수업(W2~W11) 중 마주침에 맞는 것만 가져왔다. 수업 코드를 복사하지 않고 구조만 마주침 규칙(P1·P3·P6)에 맞춰 다시 썼다.

| 수업 | 반영 | 위치 | 상태 |
|---|---|---|---|
| W7 지연 측정 | 한 턴의 단계별 시간(STT · 대화 엔진 · TTS)을 시험 화면 ⑥에 표시. 합성 시간은 `/voice/synthesize` 응답 헤더 `x-synth-ms` | `api/voice.py`, `tools/voice_lab.html` | 가짜 엔진으로 확인. 실제 Whisper·Google TTS·LLM 포함 시간은 아직 안 잼. 한 턴의 시작·끝 정의는 팀 합의 전 |
| W8 입력 가드레일 | 위기 발화 **감지**: `HeardUtterance.alerts` (예: `self_harm`, `abuse`). 감지해도 대화 흐름을 바꾸지 않는다(P3). 패턴은 `config/voice.yaml`의 `safety` | `voice/safety.py` | 오탐 시험(“문제를 맞았어요” 등)은 통과. 놓치는 표현(재현율)은 측정 안 함, 패턴은 임시값 |
| W10 잡음제거 | STT 앞에 noisereduce를 끼움. 기본 꺼짐(`VOICE_DENOISE=nr`로 켬). 지표는 원본으로 측정 | `voice/denoise.py`, `tools/noise_eval.py` | **효과 없음 또는 역효과일 수 있음**: 합성 음성 1문장 시험에서 켠 쪽이 같거나 나빴다(SNR 5·0dB에서 오류율 상승). 켜지 말고 실제 사람 목소리 여러 문장으로 다시 잴 것 |
| W2 형식 점검 | 새 코드 없음. 이미 16kHz 모노 16비트 WAV를 요구하고 `metrics_error`로 알린다(3장) | — | — |

**약속 변경 필요:** `HeardUtterance`에 `alerts` 칸이 늘었다(기본 `[]`, 기존 필드는 그대로). `/voice/*`는 아직 공식 약속이 아니므로 contract 이슈(8장)에 함께 올린다. `alerts`도 연구자·앱 내부용이며 사용자 화면에 그대로 보이지 않는다(P6).

**수업 내용 중 넣지 않은 것:** 따라 말하기(W6, P7과 충돌), 화자 인증(W10, 생체정보), 통화 기억(W9, Q7과 충돌), 감정 인식(W11, 한국어 부정확·윤리 검토 필요), Google STT(W4, 외부 전송 합의 필요).

**`alerts`는 DB에 저장하지 않는다.** `voice_event` 테이블 구조를 바꾸지 않았다. 기록이 필요하면 기록기 변경을 따로 제안한다.
