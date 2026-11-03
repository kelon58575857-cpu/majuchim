// 앱 공통 스타일 — 색과 크기를 한 곳에 모은다.
// 색은 KRDS(정부 디자인 시스템) 값을 쓴다. 정부 로고 · 상징 · 서비스 이름은 쓰지 않는다.
// 쉬운 화면 원칙(plan.md 6-6): 본문 글자 17 이상, 버튼 높이 52 이상.

export const colors = {
  primary: '#063A74', // 주 남색 (주 버튼 · 오늘 연습할 상황 카드 · 보내기 · 완료 체크 · 선택된 탭)
  primaryPressed: '#042B58', // 눌렀을 때
  title: '#052B57', // 진한 남색 (큰 제목 · 화면 제목)
  softBlue: '#EEF2F7', // 연한 남색 (안내 카드 · 내 말풍선 · 아바타 바탕)
  hintBg: '#ECF2FE', // 도움말 카드 바탕
  hintAccent: '#256EF4', // 도움말 강조 (세로 줄 · 💡)
  background: '#F4F5F6', // 화면 배경
  npcBubble: '#F4F5F6', // 직원 말풍선
  myBubble: '#EEF2F7', // 내 말풍선
  card: '#FFFFFF', // 카드 · 대화/결과 화면 배경
  border: '#E6E8EA', // 테두리
  text: '#1E2124', // 본문
  textSub: '#464C53', // 보조
  textMuted: '#6D7882', // 작은 설명 · 잠긴 카드
  onPrimary: '#FFFFFF', // 남색 위의 글자
} as const;

export const fontSize = {
  small: 14,
  body: 18, // 본문 (17 이상)
  button: 20,
  title: 28,
  hero: 30,
} as const;

export const size = {
  buttonHeight: 56, // 52 이상
  radiusControl: 12, // 버튼 · 입력창
  radiusCard: 16, // 카드 · 도움말
  radiusBubble: 18, // 말풍선
  radiusTail: 4, // 말풍선의 말하는 쪽 아래 모서리
  radiusPill: 999, // 칩 · 배지
  iconBox: 56,
} as const;

// 글꼴을 새로 넣지 않고 줄 간격과 자간만 조정한다 (글꼴 추가는 [라이브러리 추가 제안])
export const text = {
  body: { lineHeight: 26, letterSpacing: -0.2 },
  title: { lineHeight: 36, letterSpacing: -0.4 },
} as const;

export const spacing = {
  xs: 8,
  sm: 12,
  md: 16,
  lg: 24,
  xl: 32,
} as const;
