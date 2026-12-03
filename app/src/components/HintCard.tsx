// 도움말 카드 — 말풍선이 아니라 연한 청색 네모 카드 (직원이 하는 말처럼 보이면 안 된다, D14).
// 전구 표시는 "직원 말이 아니라 도움말"이라는 신호라 남긴다. 그림은 Illustration에서 바꾼다.
// pulse 숫자가 바뀔 때마다 카드가 잠깐 커졌다 돌아와서 "새로 나온 도움말"임을 알린다.
// 같은 문장이 또 와도 pulse가 달라지면 강조된다.
import { useEffect, useRef } from 'react';
import { Animated, StyleSheet, View } from 'react-native';
import type { StyleProp, ViewStyle } from 'react-native';
import AppText from './AppText';
import { colors, fontSize, size, spacing } from '../theme';
import Illustration from './Illustration';
import { glueQuote, splitHint } from '../hintFormat';

interface Props {
  text: string;
  pulse: number;
  style?: StyleProp<ViewStyle>; // 바깥 여백 덮어쓰기용 (홈 미리보기에서 marginBottom: 0)
}

export default function HintCard({ text, pulse, style }: Props) {
  const scale = useRef(new Animated.Value(1)).current;
  // 서버 글자(text)는 그대로 두고, 그리기 직전에만 줄을 나눈다. 못 나누면 null → 글자 그대로
  const parts = splitHint(text);

  useEffect(() => {
    Animated.sequence([
      Animated.timing(scale, { toValue: 1.03, duration: 150, useNativeDriver: true }),
      Animated.timing(scale, { toValue: 1, duration: 200, useNativeDriver: true }),
    ]).start();
  }, [pulse, scale]);

  return (
    <Animated.View style={[styles.card, style, { transform: [{ scale }] }]}>
      <View style={styles.titleRow}>
        <Illustration name="bulb" size={24} />
        <AppText style={styles.title}>도움말</AppText>
      </View>
      {parts === null ? (
        <AppText style={styles.text}>{text}</AppText>
      ) : (
        <>
          {parts.lead !== null && <AppText style={styles.text}>{parts.lead}</AppText>}
          <AppText style={styles.text}>
            <AppText style={styles.quote}>{`'${glueQuote(parts.quote)}'`}</AppText>
            {parts.tail}
          </AppText>
          {parts.note !== null && <AppText style={styles.text}>{parts.note}</AppText>}
        </>
      )}
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: colors.hintBg,
    borderRadius: size.radiusCard,
    padding: spacing.md,
    gap: 4,
    marginBottom: spacing.sm,
  },
  titleRow: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  title: { fontSize: 16, fontWeight: '800', color: colors.hintAccent },
  text: { fontSize: fontSize.body, color: colors.text, lineHeight: 26 },
  quote: { fontWeight: '800' }, // 따라 할 문장
});
