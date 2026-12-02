// 말하기 버튼 — 보내기 버튼과 같은 크기의 둥근 모서리 버튼.
//  - 평소: 흰 바탕 + 남색 테두리 + 마이크 그림
//  - 녹음 중: 붉은 바탕 + 멈춤 표시 (누르면 녹음이 끝나고 글자로 바뀐다)
// 맞음·틀림·점수 표시는 두지 않는다 (P6).
import { Pressable, StyleSheet } from 'react-native';
import AppText from './AppText';
import Illustration from './Illustration';
import { colors, size } from '../theme';

interface Props {
  recording: boolean;
  disabled?: boolean;
  onPress: () => void;
}

const RECORDING_COLOR = '#D12D35'; // 녹음 중 표시 (KRDS 위험 계열 빨강, 임시)

export default function MicButton({ recording, disabled = false, onPress }: Props) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={recording ? '말하기 끝' : '말하기'}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.base,
        recording ? styles.recording : styles.idle,
        pressed && styles.pressed,
        disabled && styles.disabled,
      ]}
    >
      {recording ? <AppText style={styles.stopIcon}>■</AppText> : <Illustration name="mic" size={30} />}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    width: size.buttonHeight,
    height: size.buttonHeight,
    borderRadius: size.radiusControl,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 2,
  },
  idle: { backgroundColor: colors.card, borderColor: colors.primary },
  recording: { backgroundColor: RECORDING_COLOR, borderColor: RECORDING_COLOR },
  pressed: { opacity: 0.8 },
  disabled: { opacity: 0.5 },
  stopIcon: { fontSize: 22, color: colors.onPrimary },
});
