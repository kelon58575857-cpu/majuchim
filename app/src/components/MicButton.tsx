// 마이크 버튼 — 한 번 누르면 녹음 시작, 다시 누르면 끝 (누르고 있는 방식 아님).
// 동그라미 안에 마이크 그림, 아래에 글자를 함께 둔다. 전체가 한 버튼이다.
// 색과 글꼴은 theme.ts(KRDS)와 AppText(Pretendard)를 그대로 쓴다.
import { Pressable, StyleSheet, View } from 'react-native';
import AppText from './AppText';
import Illustration from './Illustration';
import { colors, fontSize, spacing } from '../theme';

const DIAMETER = 80; // 72 이상

interface Props {
  recording: boolean; // 녹음 중이면 true
  disabled: boolean; // 직원이 말하는 중 · 알아듣는 중
  onPress: () => void;
}

export default function MicButton({ recording, disabled, onPress }: Props) {
  const label = recording ? '다 말했어요' : '말하기';
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={recording ? '녹음 끝내기' : '녹음 시작'}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={[styles.wrap, disabled && styles.disabled]}
    >
      {({ pressed }) => (
        <>
          <View
            style={[
              styles.circle,
              recording ? styles.circleRecording : styles.circleIdle,
              pressed && !recording && styles.circlePressed,
            ]}
          >
            <Illustration name="mic" size={40} />
          </View>
          <AppText style={styles.label}>{label}</AppText>
        </>
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  wrap: { alignItems: 'center', gap: spacing.xs, alignSelf: 'center' },
  disabled: { opacity: 0.5 },
  circle: {
    width: DIAMETER,
    height: DIAMETER,
    borderRadius: DIAMETER / 2,
    alignItems: 'center',
    justifyContent: 'center',
  },
  circleIdle: { backgroundColor: colors.primary },
  circlePressed: { backgroundColor: colors.primaryPressed },
  // 녹음 중: 흰 바탕 + 두꺼운 남색 테두리 (색만이 아니라 모양과 글자로도 구분)
  circleRecording: { backgroundColor: colors.card, borderWidth: 4, borderColor: colors.primary },
  label: { fontSize: fontSize.body, fontWeight: '700', color: colors.title },
});
