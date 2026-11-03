// 큰 버튼 하나. 두 모양: primary(남색 바탕) / secondary(흰 바탕 + 남색 테두리).
// trailing: 글자 뒤에 붙는 작은 표시 (예: ">")
import { Pressable, StyleSheet } from 'react-native';
import AppText from './AppText';
import { colors, fontSize, size } from '../theme';

interface Props {
  label: string;
  onPress: () => void;
  variant?: 'primary' | 'secondary';
  disabled?: boolean;
  trailing?: string;
}

export default function PrimaryButton({
  label,
  onPress,
  variant = 'primary',
  disabled = false,
  trailing,
}: Props) {
  const isPrimary = variant === 'primary';
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.base,
        isPrimary ? styles.primary : styles.secondary,
        pressed && (isPrimary ? styles.primaryPressed : styles.secondaryPressed),
        disabled && styles.disabled,
      ]}
    >
      <AppText style={[styles.label, isPrimary ? styles.labelPrimary : styles.labelSecondary]}>
        {trailing ? `${label}  ${trailing}` : label}
      </AppText>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    minHeight: size.buttonHeight,
    borderRadius: size.radiusControl,
    paddingHorizontal: 20,
    alignItems: 'center',
    justifyContent: 'center',
  },
  primary: { backgroundColor: colors.primary },
  primaryPressed: { backgroundColor: colors.primaryPressed },
  secondary: {
    backgroundColor: colors.card,
    borderWidth: 1.5,
    borderColor: colors.primary,
  },
  secondaryPressed: { backgroundColor: colors.softBlue },
  disabled: { opacity: 0.5 },
  label: { fontSize: fontSize.button, fontWeight: '700' },
  labelPrimary: { color: colors.onPrimary },
  labelSecondary: { color: colors.primary },
});
