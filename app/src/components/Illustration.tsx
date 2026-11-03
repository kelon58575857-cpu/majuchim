// 그림 자리. 지금은 이모지 글자로 그리고, 일러스트가 나오면 이 파일만 고친다.
// 아바타(직원 · 나)는 Avatar.tsx가 따로 이모지를 갖고 있다 (일러스트가 나오기 전까지 그대로).
import { Text } from 'react-native';

export type IllustrationName =
  | 'bulb'
  | 'building'
  | 'document'
  | 'mic'
  | 'home'
  | 'browse'
  | 'store'
  | 'bank'
  | 'food';

const GLYPHS: Record<IllustrationName, string> = {
  bulb: '💡', // 도움말 표시 (직원 말이 아니라는 뜻, D14)
  building: '🏛️', // 상황 카드 기본 그림
  document: '📄',
  mic: '🎤',
  home: '🏠',
  browse: '▦',
  store: '🏪',
  bank: '🏦',
  food: '🍽️',
};

interface Props {
  name: IllustrationName;
  size?: number;
  color?: string; // 글자형 기호(▦)에만 적용된다
}

export default function Illustration({ name, size = 28, color }: Props) {
  return <Text style={{ fontSize: size, color }}>{GLYPHS[name]}</Text>;
}
