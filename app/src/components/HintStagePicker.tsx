// 힌트 단계 고르기 — 다음 연습에서 받을 도움말을 넷 중 하나 고른다 (4-4, ADR-004).
// 고른 단계는 다음 연습 내내 그대로다. 점수 · 등급처럼 보이지 않게 '도움을 얼마나 받을지'로만 말한다 (P6).
// 한 줄에 한 가지, 줄 전체를 눌러 고른다 (쉬운 화면 원칙: 버튼 높이 52 이상).
import { Pressable, StyleSheet, View } from 'react-native';
import type { HintStage } from '../api';
import { HINT_STAGE_OPTIONS } from '../hintStages';
import { colors, fontSize, size, spacing, text as textStyle } from '../theme';
import AppText from './AppText';

interface Props {
  value: HintStage;
  onChange: (stage: HintStage) => void;
  disabled?: boolean;
}

export default function HintStagePicker({ value, onChange, disabled = false }: Props) {
  return (
    <View accessibilityRole="radiogroup" style={styles.group}>
      {HINT_STAGE_OPTIONS.map((option) => {
        const selected = option.stage === value;
        return (
          <Pressable
            key={option.stage}
            accessibilityRole="radio"
            accessibilityState={{ checked: selected, disabled }}
            accessibilityLabel={`${option.name}. ${option.description}`}
            disabled={disabled}
            onPress={() => onChange(option.stage)}
            style={({ pressed }) => [
              styles.row,
              selected && styles.rowSelected,
              pressed && styles.rowPressed,
            ]}
          >
            <View style={[styles.radio, selected && styles.radioSelected]}>
              {selected && <View style={styles.radioDot} />}
            </View>
            <View style={styles.texts}>
              <AppText style={[styles.name, selected && styles.nameSelected]}>
                {option.name}
              </AppText>
              <AppText style={styles.description}>{option.description}</AppText>
            </View>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  group: { gap: spacing.xs },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    minHeight: size.buttonHeight,
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.md,
    borderRadius: size.radiusControl,
    borderWidth: 1.5,
    borderColor: colors.border,
    backgroundColor: colors.card,
  },
  rowSelected: { borderColor: colors.primary, backgroundColor: colors.softBlue },
  rowPressed: { backgroundColor: colors.softBlue },
  radio: {
    width: 24,
    height: 24,
    borderRadius: 12,
    borderWidth: 2,
    borderColor: colors.textMuted,
    alignItems: 'center',
    justifyContent: 'center',
  },
  radioSelected: { borderColor: colors.primary },
  radioDot: { width: 12, height: 12, borderRadius: 6, backgroundColor: colors.primary },
  texts: { flex: 1, gap: 2 },
  name: { fontSize: fontSize.body, fontWeight: '700', color: colors.text },
  nameSelected: { color: colors.primary },
  description: { fontSize: fontSize.body, color: colors.textSub, ...textStyle.body },
});
