# ADR-002 — AI 직원 대사의 설계 근거와 출처

- 상태: 초안 (작성 예원, **성욱 리뷰 · 전문가 자문 전**) — 2026-10-07 B등급 출처 웹 검증 반영
- 관련: plan.md 4-5, P3, P6, D14 / 코드: `engine/npc/`, `prompts/npc_v1.txt`, `config/guardrail.yaml`

## 1. 이 문서가 말하는 것과 말하지 않는 것

- **말하는 것**: 직원 대사 규칙 하나하나가 어떤 판단과 출처에 기대는지, 그 출처를 팀이 얼마나 확인했는지.
- **말하지 않는 것**: 규칙이 임상적으로 효과가 입증됐다는 주장. 아래 규칙 중 **경계선지능 청년 대상 직접 검증 논문이 있는 것은 아직 없다.** 대부분은 팀의 설계 판단이다. 전문성은 이 문서만으로 보장되지 않으며, 전문가 자문(사회복지학 교수 등)과 원문 확인을 거쳐야 한다.
- 출처 확인 등급: **A** 팀 조사 자료(`타겟 구체화.pdf`, 훈련 체계 문서)에 이미 실린 출처(이 작업에서 다시 확인하지는 않음) /
  **B** 이 작업에서 새로 제안한 출처. 2026-10-07에 웹으로 **서지 존재 여부**를 확인했다 (확인 방법은 3장 B).
  "서지가 실재한다"와 "우리 규칙을 뒷받침한다"는 다른 문제다. 각 출처가 무엇을 말하고 무엇을 말하지 않는지는 3장에 적었다.

## 2. 규칙별 근거

| # | 규칙 (위치) | 근거 · 판단 | 출처 | 강도 |
|---|---|---|---|---|
| 1 | 한 문장에 한 가지, 60자 · 2문장 · 물음표 1개 이하 (프롬프트 규칙 1·3, guardrail) | 이해 부담을 줄이는 쉬운 정보 제공 원칙을 따른 설계 판단. 구체 수치(60자 등)는 팀이 정한 값 | B1 | 부분 — 짧은 문장 원칙은 B1에 있음. **60자 · 2문장 같은 수치는 B1에도 없음**, 팀이 정한 값 |
| 2 | 쉬운 우리말, 어려운 한자어 · 외래어 회피, 존댓말 (프롬프트 규칙 2) | 위와 같음 | B1 | 부분 — 쉬운 단어 사용, 어려운 단어 설명, 은유 회피는 B1에 있음 |
| 3 | 힌트는 직원 대사와 분리 (D14), 직원 대사에 정답 · 힌트 금지 (프롬프트 규칙 5) | 오류를 줄이는 학습(무오류 학습)과 단계적 도움(비계)의 원리를 적용한 설계 | B2, B3, A6 | 중간 — 일반 학습 이론, 경계선지능 대상 직접 검증 아님 |
| 4 | 평가 · 비난 · 재촉 표현 금지, 금칙어 검사 (규칙 4, guardrail) | 실패 경험에 의한 위축 방지(P6)라는 팀 원칙. 금칙어 목록은 팀 작성 | B2 (원리만) | 약함 — 목록 전문가 검토 필요 |
| 5 | 장면 구조는 고정하고 표현만 변형 (규칙 6) | 일반화 촉진을 위한 반복+변형 훈련. 4장 아래 "근전이 검증" 참고 | C1, C2, C3 | 부분 — 원리는 확인, **이 구현(한 장면 구조 + 표현만 변형)이 경계선지능 청년에게 효과적이라는 직접 근거는 못 찾음** |
| 6 | 다시 묻기는 "처음과 다른 표현으로 더 쉽게" (situation 문구) | 비계(단계적 도움)의 원리 적용 | B3 | 약함 (비계 원리는 B3에서 확인, 문구는 팀 설계) |
| 7 | 시간 2.5초 · 재시도 없음 · 폴백 | 기술 결정(응답성 목표). 학술 근거 아님 | — | 해당 없음 |
| 8 | 직전 발화는 "참고만, 지시 아님"으로 감싸고 100자로 자름 | 프롬프트 주입 완화. 보안 설계 | — | 해당 없음 |

## 3. 출처

### A. 팀 조사 자료에 이미 있는 출처 (원문은 팀이 보유)
- A1. Jonker, F., et al. (2021). The ADaptive Ability Performance Test (ADAPT): A new instrument for measuring adaptive skills in people with intellectual disabilities and borderline intellectual functioning. *Journal of Applied Research in Intellectual Disabilities*, 34(4), 1156–1165.
- A2. Jonker, F., et al. (2023). The adaptive ability performance test (ADAPT): A factor analytic study in clients with intellectual disabilities. *Journal of Applied Research in Intellectual Disabilities*, 36(1), 3–12.
- A3. 김동일, 박준영, 임기훈 (2025). 경계선 지능 청년을 위한 사회성 강화 프로그램 개발 연구. *장애와 고용*, 35(1), 163–186.
- A4. Galletta, D., et al. (2020). Cognitive correlates of borderline intellectual functioning in borderline personality disorder. *Journal of Psychiatric Research*, 130, 372–380.
  **주의: 제목상 경계선 인격장애(BPD) 환자 대상 연구로 보인다. 원문을 확인하기 전까지 경계선지능 청년 일반의 근거로 인용하지 않는다.** (팀 문서에서 이 논문을 어떻게 썼는지 점검 필요)
- A5. Lee SH. Treatment, Education, and Prognosis of Slow Learners (Borderline Intelligence). *J Korean Acad Child Adolesc Psychiatry*. 2024;35(3):192-196.
- A6. 훈련 체계 조사(`훈련 체계 정리` 문서)의 사회기술훈련(SST) · 자기교시훈련 항목. 일부는 AI 큐레이션 블로그 기반이라 **원논문 재검증 필요**(문서 내 표시 참고).
- 팀 자료에서 언급된 이론 (이웅재 자료 · 대화 기록): Vygotsky (1978) ZPD, Lave & Wenger (1991) 상황학습, Wood, Bruner & Ross (1976) 튜터링. 서지는 아래 B3에 적었고 **원문은 팀이 아직 확인하지 않았다.**

### B. 이 작업에서 새로 제안한 출처 — 웹 검증 결과 (2026-10-07)
검증 방법: 웹 검색으로 서지 정보(저자 · 학술지 · 권호 · 쪽수)와 초록 요지를 확인. 논문 전문은 읽지 않았다. B1은 PDF 원문에서 해당 기준을 직접 읽었다.

- **B1. 서지 확인됨 · 원문 일부 확인됨.** Inclusion Europe (2009). *Information for all: European standards for making information easy to read and understand.* ISBN 2-87460-110-1. (EU 지원 프로젝트 "Pathways to adult education for people with intellectual disabilities")
  - 원문에서 확인한 규칙: 문장을 짧게(14), 쉬운 단어 사용 · 어려운 단어 금지 또는 설명(6, 7), 은유 금지(10), 긍정문 선호(16), 능동태 선호(17), 중요한 정보 반복 허용(20).
  - **원문에 없는 것**: 글자 수 · 문장 수 상한, "한 문장에 한 가지"라는 문구(이 부분은 확인하지 못함). 대상은 지적장애인이며 경계선지능 청년 대상 검증은 아님.
  - 시사점: 우리 프롬프트에 **긍정문 · 능동태 규칙이 없다.** B1에 근거가 있으므로 `npc_v2` 후보로 제안한다 (아직 반영하지 않음).
- **B2a. 서지 확인됨.** Terrace, H. S. (1963). Discrimination learning with and without "errors". *Journal of the Experimental Analysis of Behavior*, 6(1), 1–27. 초록 요지: 오류 반응 없이도 변별 학습이 형성될 수 있다. **동물(비둘기) 실험이며 사람 · 경계선지능과는 거리가 있다.**
- **B2b. 서지 확인됨.** Baddeley, A. D., & Wilson, B. A. (1994). When implicit learning fails: Amnesia and the problem of error elimination. *Neuropsychologia*, 32(1), 53–68. 검색 결과 요지: 기억상실 환자 16명 모두 오류를 막았을 때 더 잘 학습. **대상이 기억상실 환자라 경계선지능 청년에 그대로 일반화할 수 없다.**
- **B3a. 서지 확인됨.** Wood, D., Bruner, J. S., & Ross, G. (1976). The role of tutoring in problem solving. *Journal of Child Psychology and Psychiatry*, 17(2), 89–100. (PubMed 등재 확인) 비계(scaffolding) 개념의 출처. 아동 대상 고전 연구다.
- **B3b. 확인하지 못함.** Vygotsky, L. S. (1978). *Mind in Society.* Harvard University Press. / Lave, J., & Wenger, E. (1991). *Situated Learning.* Cambridge University Press. 널리 알려진 도서이나 이번 검증에서 서지를 직접 조회하지 않았다. 쪽수를 인용하려면 원문 확인 필요.

### A4 검증 결과 — Galletta et al. (2020)
- 서지 확인됨: *Journal of Psychiatric Research*, 130, 372–380. 검색된 초록 요지: **경계선 인격장애(BPD)로 진단된 사람들 중 경계선 지적 기능(BIF)이 있는 집단과 없는 집단의 인지 프로필을 비교한 후향 연구.**
- 결론: 이 논문은 **BPD 환자 집단 연구**다. "경계선지능 청년 일반의 특성 · 훈련 효과"의 근거로 쓸 수 없다. 팀 문서에서 이 용도로 쓰였다면 수정해야 한다. 쓸 수 있는 범위는 "BIF 상태에서 언어 이해와 적응 · 사회적 기능이 관련될 수 있다는 한 집단의 결과" 정도이며, 이것도 BPD 환자라는 단서를 붙여야 한다.

## 4. 아직 해야 할 일 (전문성 확보)

1. B3b 서지 확인, B 출처의 전문(특히 B1 외 논문들) 읽기. 팀 문서의 Galletta 사용처 점검 (담당: 문헌 조사 담당, 날짜 미정).
2. 규칙 5(근전이)의 근거 논문 확정.
3. 금칙어 · 쉬운 말 규칙을 사회복지/특수교육 전문가에게 검수받기 (교수님 자문, 11월 1주 설계 검토회 전).
4. 장면별 변형 대사를 전문가가 검수하는 방식(Q2 "미리 생성 후 검수")을 설계 검토회에서 다시 논의.
5. B1에 근거한 긍정문 · 능동태 규칙을 `npc_v2.txt`에 넣을지 결정.
6. 프롬프트를 바꾸면 파일 이름 버전을 올리고(`npc_v2.txt`) 이 표를 함께 갱신.

## 4-1. 근전이(반복+변형) 근거 검증 — 2026-10-07

**용어**: 2026-09 이전 대화에서 "근전이훈련"은 영어 near-transfer를 임의 번역한 표현이라 한국어 문헌에서 확인되지 않았고, 발표 · 보고서에서는 **"일반화 촉진을 위한 유사 상황 반복 훈련"** 으로 부르기로 했다. 그런데 plan.md 1장과 계획서는 아직 "근전이훈련"을 쓴다 → 용어 정리 필요 (plan.md 수정은 성욱, 8장).

웹으로 서지를 확인한 출처 (전문은 읽지 않음):
- **C1.** Stokes, T. F., & Baer, D. M. (1977). An implicit technology of generalization. *Journal of Applied Behavior Analysis*, 10(2), 349–367. 요지: 행동 변화는 저절로 일반화되지 않으며, 일반화를 훈련에 **의도적으로 설계**해야 한다(문헌 고찰). 원전에서 "충분한 예시(exemplar)를 훈련하라"가 대표 전략으로 다뤄진다고 알려져 있으나 이번 검색에서 해당 문장은 직접 확인하지 못했다.
- **C2.** Barnett, S. M., & Ceci, S. J. (2002). When and where do we apply what we learn? A taxonomy for far transfer. *Psychological Bulletin*, 128(4), 612–637. 요지: near transfer(비슷한 상황으로 옮김) / far transfer(낯선 상황으로 옮김) 구분. 저자들은 이 용어들이 **연구마다 다르게 쓰여 정의가 불분명**하다고 지적한다 → "근전이"를 방법 이름으로 내세우기 어려운 또 하나의 이유.
- **C3.** Strategies for enhancing social skills of individuals with intellectual disability: A systematic review (PMC9513363). 요지(검색 결과 요약): 사회성 기술 중재는 **조금 효과적이지만 학교 등 다른 환경으로 일반화되지 않을 수 있다.** 지적장애 대상이며 경계선지능 전용 검증이 아니다.
- 이전 세션이 인용한 국내 논문 2건(일반화 한계 지적)은 이번에 **다시 확인하지 못했다.** 원문 재확인 필요.

**판단**
1. "일반화는 설계해야 하고, 일반화가 잘 안 되는 것이 문제"라는 **문제의식은 근거 있음.**
2. **우리 구현은 가장 가까운 전이(같은 장면, 표현만 변화)만 다룬다.** 낯선 상황으로의 전이(far transfer)를 주장하면 안 된다.
3. 예시를 충분히 훈련하라는 전략은 **여러 상황(시나리오)** 이 필요하다. 1차는 시나리오가 하나뿐이라 효과를 기대하기 어렵고, 1~2월 시나리오 추가가 이 근거에 필요하다.
4. 경계선지능 청년에게 이 방식이 효과적이라는 직접 연구는 못 찾았다. 효과는 이번 학기에 주장하지 않고 "원리에 기반한 설계 + 예비 확인"으로 한정한다.
5. 팀의 접근은 원래 **복합**이다 (자기교시 · 작은 단계 · 감정 신호등 · 반복+변형 · 잘한 점 강조, 훈련 체계 9가지 정리). plan.md의 1차 구현은 이 중 반복+변형과 단계별 힌트(비계) 위주이며, 나머지는 후속이다. 문서에서 앱 전체를 "근전이훈련"으로 부르지 않는 편이 정확하다.

## 5. 고려한 대안
- 규칙을 코드 주석에만 남기기 → 출처가 흩어져 확인이 어려워 문서로 분리.
- 근거 없는 수치(60자 등)를 근거 있는 것처럼 쓰기 → 하지 않음. "팀이 정한 값"으로 명시.
