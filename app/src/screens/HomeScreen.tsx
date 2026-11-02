// 홈 화면 — 인사 + 오늘 연습할 상황 카드(listScenarios 첫 항목) + 둘러보기 카드.
// 시나리오 이름은 코드에 박지 않고 api.listScenarios() 첫 항목의 title을 쓴다.
// 점수·진행률·횟수·passed·retry_count·used_fallback은 표시하지 않는다 (P6).
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { api } from '../api';
import type { ScenarioInfo, StartResult } from '../api';
import PrimaryButton from '../components/PrimaryButton';
import { cardShadow, colors, fontSize, size, spacing } from '../theme';

// 임시: 비난 없는 실패 문구 (doc-gap 7번)
const ERROR_TEXT = '잠시 연결이 안 돼요. 다시 해볼까요?';
const DEFAULT_ICON = '💬';

type LoadState =
  | { kind: 'loading' }
  | { kind: 'error' }
  | { kind: 'ready'; scenario: ScenarioInfo | null };

interface Props {
  onStarted: (scenario: ScenarioInfo, started: StartResult) => void;
  onBrowse: () => void;
}

export default function HomeScreen({ onStarted, onBrowse }: Props) {
  const [load, setLoad] = useState<LoadState>({ kind: 'loading' });
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState(false);

  const loadFirst = useCallback(async () => {
    setLoad({ kind: 'loading' });
    try {
      const list = await api.listScenarios();
      setLoad({ kind: 'ready', scenario: list[0] ?? null });
    } catch {
      setLoad({ kind: 'error' });
    }
  }, []);

  useEffect(() => {
    loadFirst();
  }, [loadFirst]);

  async function handleStart(scenario: ScenarioInfo) {
    if (starting) return; // 중복 누름 방지
    setStarting(true);
    setStartError(false);
    try {
      onStarted(scenario, await api.createSession({ scenario_id: scenario.scenario_id }));
    } catch {
      setStartError(true);
      setStarting(false);
    }
  }

  function renderTodayCard() {
    if (load.kind === 'loading') {
      return (
        <View style={[styles.card, styles.notice]}>
          <ActivityIndicator color={colors.primary} />
          <Text style={styles.noticeText}>불러오고 있어요</Text>
        </View>
      );
    }
    if (load.kind === 'error' || load.scenario === null) {
      return (
        <View style={[styles.card, styles.notice]}>
          <Text style={styles.noticeText}>{ERROR_TEXT}</Text>
          <PrimaryButton label="다시 시도" onPress={loadFirst} />
        </View>
      );
    }
    const scenario = load.scenario;
    return (
      <View style={styles.card}>
        <View style={styles.cardTop}>
          <View style={styles.iconCircle}>
            <Text style={styles.icon}>{DEFAULT_ICON}</Text>
          </View>
          <View style={styles.cardText}>
            <Text style={styles.cardTitle}>{scenario.title}</Text>
            <Text style={styles.cardSub}>오늘 연습할 상황</Text>
          </View>
        </View>
        <PrimaryButton
          label="시작하기"
          trailing=">"
          disabled={starting}
          onPress={() => handleStart(scenario)}
        />
        {startError && <Text style={styles.errorText}>{ERROR_TEXT}</Text>}
      </View>
    );
  }

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.title}>마주침</Text>
      <Text style={styles.greeting}>오늘도 좋은 하루예요!</Text>

      {renderTodayCard()}

      <Pressable
        accessibilityRole="button"
        accessibilityLabel="둘러보기"
        onPress={onBrowse}
        style={({ pressed }) => [styles.card, styles.browseCard, pressed && styles.pressed]}
      >
        <View style={styles.squareIcon}>
          <Text style={styles.icon}>🔍</Text>
        </View>
        <View style={styles.cardText}>
          <Text style={styles.cardTitle}>둘러보기</Text>
          <Text style={styles.cardSub}>상황 시나리오 선택</Text>
        </View>
        <Text style={styles.chevron}>›</Text>
      </Pressable>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: spacing.lg, gap: spacing.md },
  title: { fontSize: fontSize.hero, fontWeight: '800', color: colors.primary },
  greeting: { fontSize: fontSize.body, color: colors.textSub, marginBottom: spacing.sm },
  card: {
    backgroundColor: colors.card,
    borderRadius: size.radiusLarge,
    padding: spacing.md,
    gap: spacing.md,
    ...cardShadow,
  },
  cardTop: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  cardText: { flex: 1 },
  cardTitle: { fontSize: fontSize.body, fontWeight: '800', color: colors.text },
  cardSub: { fontSize: fontSize.small, color: colors.textSub, marginTop: 2 },
  iconCircle: {
    width: size.iconCircle,
    height: size.iconCircle,
    borderRadius: size.iconCircle / 2,
    backgroundColor: colors.accentSoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  squareIcon: {
    width: size.iconCircle,
    height: size.iconCircle,
    borderRadius: 14,
    backgroundColor: colors.accentSoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  icon: { fontSize: 26 },
  browseCard: { flexDirection: 'row', alignItems: 'center' },
  pressed: { backgroundColor: colors.background },
  chevron: { fontSize: 32, color: colors.tabInactive },
  notice: { alignItems: 'center' },
  noticeText: { fontSize: fontSize.body, color: colors.text, textAlign: 'center' },
  errorText: { fontSize: fontSize.body, color: colors.text, textAlign: 'center' },
});
