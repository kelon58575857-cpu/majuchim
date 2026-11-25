// 임시: 데모용 예정 목록. 진짜 시나리오가 생기면 여기서 지운다.
// 둘러보기 화면의 예정 카드에서만 쓴다 (누를 수 없는 카드).
import type { IllustrationName } from './components/Illustration';

export interface ComingSoonItem {
  name: string;
  icon: IllustrationName;
}

export const comingSoon: ComingSoonItem[] = [
  // 장소와 할 일 사이에서만 줄이 바뀌도록, 할 일 안의 띄어쓰기는 줄바꿈 안 되는 공백( )을 쓴다.
  { name: '편의점에서 물건 사기', icon: 'scene-convenience-store' },
  { name: '은행 업무 보기', icon: 'scene-bank' },
  { name: '음식점에서 주문하기', icon: 'scene-restaurant' },
];
