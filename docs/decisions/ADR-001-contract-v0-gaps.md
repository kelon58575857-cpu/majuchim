# ADR-001 약속 v0 빈칸 정리

- 날짜: 2026-10-07
- 제안: 성욱
- 승인: 예원 (성욱 제안이라 plan.md 8장 2단계), 앱에 닿는 항목은 가연 확인
- 상태: 제안. 10/12(월)까지 이의가 없으면 확정하고 "약속 v0 확정"으로 공지

## 맥락

`engine/contract.py`를 plan.md 4-1대로 옮기다가 약속에서 빈 곳 4개가 나왔다.

1. `GET /scenarios`를 만들 방법이 없다. API는 `engine` · `engine.contract` · `engine.fake`만 import할 수 있고(P4) 시나리오 폴더를 직접 읽으면 안 되는데(3-1), `DialogueEngine`에 목록을 주는 함수가 없다.
2. `client_ts`가 `dict`라서 7-4("모듈 사이 데이터는 Pydantic 모델")와 맞지 않는다. 키 이름이 틀려도 조용히 넘어간다.
3. 6-5는 개발용 콘솔이 "미리 쓴 대사 사용 여부"를 보여줘야 한다고 하는데, `StartResult` · `TurnResult`에 그 값이 없다.
4. 빈 `user_text`(빈 문자열, 공백만)를 어떻게 처리할지 정해져 있지 않다.

## 결정

| # | 결정 | 이유 |
|---|---|---|
| 1 | `DialogueEngine.list_scenarios() -> list[ScenarioInfo]` 추가. `ScenarioInfo = {scenario_id, title}` | API가 엔진 공개 입구만으로 목록을 받을 수 있다 |
| 1-1 | 순서는 `scenario_id` 오름차순 | 실행할 때마다 같은 순서 (재현성) |
| 1-2 | 파일 이름이 `_`로 시작하면 목록에서 빼고, `start("_dummy")`는 허용 | 앱에 테스트용 시나리오가 안 보이게. 완료 기준 8은 `start`로 확인하므로 영향 없음 |
| 2 | `client_ts`를 `ClientTimestamps` 모델로. 모르는 키는 거부(`extra="forbid"`) | `npcOutputEnd`처럼 이름이 다르면 반응 시간 데이터가 조용히 사라진다 (P5) |
| 2-1 | 값은 `StrictInt` (소수 · 문자열은 422). 앱은 `Date.now()`를 보낸다 | `performance.now()`는 기준 시각이 다르고 소수가 나온다 |
| 3 | `StartResult` · `TurnResult` 둘 다 `used_fallback: bool` 추가. HTTP 응답에도 싣고 앱은 표시하지 않는다 | `start`는 기록을 안 남겨서 결과 필드 말고는 알 방법이 없다. API에서 걸러내면 P4 세 단계를 넘는다 |
| 4 | 빈 · 공백 발화는 엔진에서 채점하지 않고 실패로 처리 (재시도 +1, 힌트) | 아무 말 못 함 = "모르겠다"는 신호라 힌트가 맞다. 음성 단계의 무응답도 같은 규칙. API 422로 막으면 콘솔과 동작이 달라진다 (동일성) |
| 5 | 위 내용은 약속 v0 확정에 포함 | 아직 확정 전이라 결정 기록과 공지를 한 번에 처리한다 |

## 고려한 대안

- 1: API가 시나리오 폴더를 직접 읽기 → 3-1 · P4 위반. `engine/__init__.py`에 모듈 함수로 두기 → 약속(`DialogueEngine`) 밖이라 가짜 엔진이 따라 만들 근거가 없다.
- 1-2: `_dummy`도 목록에 노출 → 앱 사용자에게 테스트용 시나리오가 보인다.
- 2: 모르는 키 무시 → 오타가 조용히 null로 기록된다. 일반 `int` → `1.0`, `"123"`이 슬쩍 통과한다.
- 3: `TurnResult`에만 넣기 → 첫 대사가 대체됐는지 알 수 없다. API에서 빼고 보내기 → API에 걸러내는 로직이 생긴다.
- 4: API에서 422 → 콘솔 경로와 달라진다. 실패로 세지 않고 다시 묻기만 → 힌트 없이 같은 질문이 반복된다.

## 결과

- plan.md v1.3: 4-1 코드, 4-2 `client_ts` 규칙, 4-4 `list_scenarios()` · 빈 발화 규칙, 6-6 화면 표시 규칙, 13 용어, 14 이력
- `engine/contract.py`: `feat/engine-contract-v0` 브랜치에서 plan.md 4-1과 같게 고친 뒤 합친다
- 이후 영향: `engine/fake.py`에 `list_scenarios()` 구현 (예원), `app/src/api/types.ts`에 `used_fallback` · `ClientTimestamps` 반영 (가연), 개발용 콘솔에 `used_fallback` 표시 (성욱)
