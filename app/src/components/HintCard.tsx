// 💡 도움말 카드 — 말풍선이 아니라 왼쪽 세로 줄이 있는 파란 네모 카드 (직원이 하는 말처럼 보이면 안 된다, D14).
// pulse 숫자가 바뀔 때마다 카드가 잠깐 커졌다 돌아와서 "새로 나온 도움말"임을 알린다.
// 같은 문장이 또 와도 pulse가 달라지면 강조된다.
import { useEffect, useRef } from 'react';
import { Animated, StyleSheet, Text, View } from 'react-native';
import { colors, fontSize, size, spacing } from '../theme';

interface Props {
  text: string;
  pulse: number;
}

export default function HintCard({ text, pulse }: Props) {
  const scale = useRef(new Animated.Value(1)).current;

  useEffect(() => {
    Animated.sequence([
      Animated.timing(scale, { toValue: 1.03, duration: 150, useNativeDriver: true }),
      Animated.timing(scale, { toValue: 1, duration: 200, useNativeDriver: true }),
    ]).start();
  }, [pulse, scale]);

  return (
    <Animated.View style={[styles.card, { transform: [{ scale }] }]}>
      <View style={styles.bar} />
      <View style={styles.body}>
        <Text style={styles.title}>💡 도움말</Text>
        <Text style={styles.text}>{text}</Text>
      </View>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  card: {
    flexDirection: 'row',
    backgroundColor: colors.hintBg,
    borderRadius: size.radius,
    overflow: 'hidden',
    marginBottom: spacing.sm,
  },
  bar: { width: 5, backgroundColor: colors.hintAccent },
  body: { flex: 1, padding: spacing.md },
  title: { fontSize: 16, fontWeight: '800', color: colors.hintAccent, marginBottom: 4 },
  text: { fontSize: fontSize.body, color: colors.text },
});
