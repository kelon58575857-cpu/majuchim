// 공통 Text — 한글을 단어 단위로 줄바꿈하고 (iOS: lineBreakStrategyIOS, 웹: wordBreak), Pretendard 글꼴을 입힌다.
// 이 prop은 스타일이 아니라 Text의 속성이라 theme.ts에 둘 수 없고, React 19에서는 defaultProps도 쓸 수 없다.
// 한글 문장을 보여주는 Text는 react-native의 Text 대신 이것을 쓴다.
// 스타일의 fontWeight를 굵기별 Pretendard 글꼴(fontFamily)로 바꿔준다. 글꼴이 아직 없으면 기존 글꼴 그대로.
import { useContext } from 'react';
import { Platform, StyleSheet, Text } from 'react-native';
import type { TextProps, TextStyle } from 'react-native';
import { FontsReadyContext, fontFamilyFor } from '../theme';

// 웹 전용: CSS word-break: keep-all. React Native 타입에는 없는 값이라 형을 바꿔 넣는다.
const webWrap = Platform.OS === 'web' ? ({ wordBreak: 'keep-all' } as unknown as TextStyle) : null;

export default function AppText({ style, ...rest }: TextProps) {
  const fontsReady = useContext(FontsReadyContext);
  if (!fontsReady) {
    return <Text lineBreakStrategyIOS="hangul-word" style={webWrap ? [webWrap, style] : style} {...rest} />;
  }
  const { fontWeight, ...flat } = StyleSheet.flatten(style) ?? {};
  return (
    <Text
      lineBreakStrategyIOS="hangul-word"
      style={{ fontFamily: fontFamilyFor(fontWeight), ...webWrap, ...flat }}
      {...rest}
    />
  );
}
