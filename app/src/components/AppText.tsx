// 공통 Text — 한글을 단어 단위로 줄바꿈한다 (iOS: lineBreakStrategyIOS).
// 이 prop은 스타일이 아니라 Text의 속성이라 theme.ts에 둘 수 없고, React 19에서는 defaultProps도 쓸 수 없다.
// 한글 문장을 보여주는 Text는 react-native의 Text 대신 이것을 쓴다.
import { Text } from 'react-native';
import type { TextProps } from 'react-native';

export default function AppText(props: TextProps) {
  return <Text lineBreakStrategyIOS="hangul-word" {...props} />;
}
