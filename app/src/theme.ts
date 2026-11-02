// 앱 공통 스타일 — 색과 크기를 한 곳에 모은다.
// 쉬운 화면 원칙(plan.md 6-6): 본문 글자 17 이상, 버튼 높이 52 이상.

export const colors = {
  background: '#F3F5F8', // 아주 연한 회색 (화면 배경)
  card: '#FFFFFF', // 카드
  primary: '#1F2A5C', // 남색 (주 버튼)
  primaryPressed: '#161F45', // 눌렀을 때 남색
  accent: '#14A3A3', // 청록 (강조)
  accentSoft: '#E3F5F5', // 연한 청록 (칩 · 아이콘 바탕 · 결과 카드)
  text: '#1B2447', // 진한 남색 계열 (글자)
  textSub: '#5A6385', // 보조 글자
  tabInactive: '#9AA1B5', // 탭바 회색
  border: '#D5DAE6', // 테두리
  onPrimary: '#FFFFFF', // 남색 위의 글자
  npcBubble: '#EEF0F4', // 직원 말풍선 (연한 회색)
  myBubble: '#DCEBFF', // 내 말풍선 (연한 파랑)
} as const;

export const fontSize = {
  small: 14,
  body: 18, // 본문 (17 이상)
  button: 20,
  title: 28,
  hero: 40,
} as const;

export const size = {
  buttonHeight: 56, // 52 이상
  radius: 18, // 둥근 모서리
  radiusLarge: 24,
  iconCircle: 52,
} as const;

export const spacing = {
  xs: 8,
  sm: 12,
  md: 16,
  lg: 24,
  xl: 32,
} as const;

// 카드에 쓰는 아주 옅은 그림자 (iOS는 shadow*, 안드로이드는 elevation)
export const cardShadow = {
  shadowColor: '#1F2A5C',
  shadowOpacity: 0.06,
  shadowRadius: 10,
  shadowOffset: { width: 0, height: 3 },
  elevation: 2,
} as const;
