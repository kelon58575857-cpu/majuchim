// 힌트 단계 고르기에 쓰는 이름과 설명 (4-4, ADR-004).
// 첫 연습은 모범 문장으로 한 바퀴 돈다. 그 뒤로는 이용자가 아래 넷 중 하나를 골라, 고른 단계로 연습한다.
// 시나리오마다 다른 문장은 서버가 hint로 보낸다. 여기에는 모든 상황에 같은 설명만 둔다 (2-2 확장성).
// 임시: 이름과 설명 문구는 가연 쉬운 말 검수 전.
import type { HintStage } from './api';

export interface HintStageOption {
  stage: HintStage;
  name: string;
  description: string;
}

// 도움이 많은 것부터 적은 것 순서 (화면에도 이 순서로 보인다)
export const HINT_STAGE_OPTIONS: HintStageOption[] = [
  { stage: 3, name: '모범 문장', description: '따라 말할 문장을 그대로 보여 줘요' },
  {
    stage: 2,
    name: '빈칸 문장',
    description: '문장에 빈칸이 있어요. 빈칸에 들어갈 말의 뜻을 보고 채워서 말해요',
  },
  { stage: 1, name: '핵심 단어', description: '꼭 넣을 말만 알려 줘요. 문장은 내가 만들어요' },
  { stage: 0, name: '힌트 없음', description: '도움말 없이 직원 말만 듣고 답해요' },
];

// 첫 연습(모범 문장)을 마친 뒤 처음 보여줄 추천 단계: 한 단계 줄인 빈칸 문장
export const FIRST_CHOICE: HintStage = 2;
