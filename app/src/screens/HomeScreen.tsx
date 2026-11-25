// 홈 화면 — 한 화면에 할 일 하나: [연습 시작하기]
import { StyleSheet, Text, View } from 'react-native';
import PrimaryButton from '../components/PrimaryButton';
import { colors, fontSize, spacing } from '../theme';

interface Props {
  onStart: () => void;
}

export default function HomeScreen({ onStart }: Props) {
  return (
    <View style={styles.container}>
      <View style={styles.center}>
        <Text style={styles.title}>마주침</Text>
        <Text style={styles.subtitle}>실제 상황처럼 대화를 연습해요</Text>
      </View>
      <PrimaryButton label="연습 시작하기" onPress={onStart} />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: spacing.lg },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  title: { fontSize: fontSize.hero, fontWeight: '800', color: colors.primary },
  subtitle: {
    marginTop: spacing.sm,
    fontSize: fontSize.body,
    color: colors.textSub,
    textAlign: 'center',
  },
});
