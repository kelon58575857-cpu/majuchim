// 그림 자리. PNG는 app/assets/illustrations/ 에 두고, 파일 목록(FILES)과 상황별 연결표(SCENE_BY_SCENARIO)는
// 이 파일 한 곳에만 둔다. 그림이 오면 FILES에서 해당 줄의 주석(//)만 풀면 된다.
// 파일이 없는 이름은 GLYPHS의 이모지를 그대로 보여준다.
// (없는 파일을 require하면 번들이 깨지므로, 파일이 올 때까지 줄을 주석으로 둔다.)
import { Image, Text } from 'react-native';
import type { ImageSourcePropType } from 'react-native';

export type IllustrationName =
  | 'staff'
  | 'me'
  | 'counter'
  | 'mic'
  | 'bulb'
  | 'done'
  | 'tab-home'
  | 'tab-browse'
  | 'scene-community-center'
  | 'scene-convenience-store'
  | 'scene-bank'
  | 'scene-restaurant'
  | 'document'; // 그림 목록에 없는 이름 — 이모지로만 쓴다

// 파일 목록 — 그림이 오는 대로 한 줄씩 주석을 푼다
const FILES: Partial<Record<IllustrationName, ImageSourcePropType>> = {
  // staff: require('../../assets/illustrations/staff.png'),
  // me: require('../../assets/illustrations/me.png'),
  // counter: require('../../assets/illustrations/counter.png'),
  // mic: require('../../assets/illustrations/mic.png'),
  // bulb: require('../../assets/illustrations/bulb.png'),
  // done: require('../../assets/illustrations/done.png'),
  // 'tab-home': require('../../assets/illustrations/tab-home.png'),
  // 'tab-browse': require('../../assets/illustrations/tab-browse.png'),
  // 'scene-community-center': require('../../assets/illustrations/scene-community-center.png'),
  // 'scene-convenience-store': require('../../assets/illustrations/scene-convenience-store.png'),
  // 'scene-bank': require('../../assets/illustrations/scene-bank.png'),
  // 'scene-restaurant': require('../../assets/illustrations/scene-restaurant.png'),
};

// 파일이 없을 때 대신 보여주는 이모지
const GLYPHS: Record<IllustrationName, string> = {
  staff: '🧑‍💼',
  me: '🙂',
  counter: '🏛️', // 상황 카드 기본 그림
  mic: '🎤',
  bulb: '💡', // 도움말 표시 (직원 말이 아니라는 뜻, D14)
  done: '✓',
  'tab-home': '🏠',
  'tab-browse': '▦',
  'scene-community-center': '🏛️',
  'scene-convenience-store': '🏪',
  'scene-bank': '🏦',
  'scene-restaurant': '🍽️',
  document: '📄',
};

// 둘러보기 카드 그림 연결표 (scenario_id → 그림). 새 시나리오는 여기에 한 줄 추가한다.
const SCENE_BY_SCENARIO: Record<string, IllustrationName> = {
  community_center_certificate: 'scene-community-center',
};

export function sceneIllustration(scenarioId: string): IllustrationName {
  return SCENE_BY_SCENARIO[scenarioId] ?? 'counter';
}

export function getSource(name: IllustrationName): ImageSourcePropType | undefined {
  return FILES[name];
}

export function getGlyph(name: IllustrationName): string {
  return GLYPHS[name];
}

export function hasIllustration(name: IllustrationName): boolean {
  return FILES[name] !== undefined;
}

interface Props {
  name: IllustrationName;
  size?: number;
  color?: string; // 이모지형 기호(▦)에만 적용된다. PNG에는 색을 입히지 않는다
}

export default function Illustration({ name, size = 28, color }: Props) {
  const source = FILES[name];
  if (source !== undefined) {
    return <Image source={source} resizeMode="contain" style={{ width: size, height: size }} />;
  }
  return <Text style={{ fontSize: size, color }}>{GLYPHS[name]}</Text>;
}
