// 홈 화면 (시안 1번) — 인사, "이렇게 연습해요", "오늘 연습할 상황"(listScenarios 첫 항목), 반쪽 카드 2개.
// 시나리오 이름은 코드에 박지 않고 api.listScenarios() 첫 항목의 title을 쓴다.
// 사용자 이름 · 점수 · 진행률 · 학습 기록은 없다. passed · retry_count · used_fallback은 표시하지 않는다 (P6).
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Alert, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { api } from '../api';
import type { ScenarioInfo, StartResult } from '../api';
import PrimaryButton from '../components/PrimaryButton';
import { colors, fontSize, size, spacing } from '../theme';

// 임시: 비난 없는 실패 문구 (doc-gap 7번)
const ERROR_TEXT = '잠시 연결이 안 돼요. 다시 해볼까요?';

type LoadState =
  | { kind: 'loading' }
  | { kind: 'error' }
  | { kind: 'ready'; scenario: ScenarioInfo | null };

interface Props {
  onStarted: (scenario: ScenarioInfo, started: StartResult) => void;
  onBrowse: () => void;
}

const STEPS = [
  { icon: '👂', label: '직원 말 듣기' },
  { icon: '💬', label: '내 말로 답하기' },
  { icon: '💡', label: '막히면 도움말' },
];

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
        <View style={styles.notice}>
          <ActivityIndicator color={colors.primary} />
          <Text style={styles.noticeText}>불러오고 있어요</Text>
        </View>
      );
    }
    if (load.kind === 'error' || load.scenario === null) {
      return (
        <View style={styles.notice}>
          <Text style={styles.noticeText}>{ERROR_TEXT}</Text>
          <PrimaryButton label="다시 시도" onPress={loadFirst} />
        </View>
      );
    }
    const scenario = load.scenario;
    return (
      <>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={`오늘 연습할 상황 ${scenario.title}`}
          disabled={starting}
          onPress={() => handleStart(scenario)}
          style={({ pressed }) => [
            styles.todayCard,
            pressed && styles.todayPressed,
            starting && styles.disabled,
          ]}
        >
          <View style={styles.todayIcon}>
            <Text style={styles.todayIconText}>📄</Text>
          </View>
          <View style={styles.todayText}>
            <Text style={styles.todayLabel}>오늘 연습할 상황</Text>
            <Text style={styles.todayTitle}>{scenario.title}</Text>
          </View>
          <Text style={styles.todayChevron}>›</Text>
        </Pressable>
        {startError && <Text style={styles.errorText}>{ERROR_TEXT}</Text>}
      </>
    );
  }

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.brand}>마주침</Text>

      <View style={styles.greetingRow}>
        <Text style={styles.greeting}>오늘도 연습해볼까요?</Text>
        <Text style={styles.building}>🏛️</Text>
      </View>

      {/* 임시 아님: 시안의 "오늘의 연습 1/1" 자리. 숫자 · 진행 막대 없이 연습 방법만 안내한다. */}
      <View style={styles.guideCard}>
        <Text style={styles.guideTitle}>이렇게 연습해요</Text>
        <View style={styles.steps}>
          {STEPS.map((step, i) => (
            <View key={step.label} style={styles.stepWrap}>
              <View style={styles.step}>
                <Text style={styles.stepIcon}>{step.icon}</Text>
                <Text style={styles.stepLabel}>{step.label}</Text>
              </View>
              {i < STEPS.length - 1 && <Text style={styles.arrow}>›</Text>}
            </View>
          ))}
        </View>
      </View>

      {renderTodayCard()}

      <View style={styles.halfRow}>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="둘러보기"
          onPress={onBrowse}
          style={({ pressed }) => [styles.half, pressed && styles.halfPressed]}
        >
          <View style={styles.halfTop}>
            <Text style={styles.halfIcon}>▦</Text>
            <Text style={styles.halfChevron}>›</Text>
          </View>
          <Text style={styles.halfTitle}>둘러보기</Text>
          <Text style={styles.halfSub}>다른 연습 상황을 확인해요</Text>
        </Pressable>

        <Pressable
          accessibilityRole="button"
          accessibilityLabel="음성 연습"
          onPress={() => Alert.alert('음성 연습은 곧 열려요', '조금만 기다려 주세요.')}
          style={({ pressed }) => [styles.half, pressed && styles.halfPressed]}
        >
          <View style={styles.halfTop}>
            <Text style={styles.halfIconEmoji}>🎤</Text>
            <Text style={styles.halfChevron}>›</Text>
          </View>
          <Text style={styles.halfTitle}>음성 연습</Text>
          <Text style={styles.halfSub}>곧 열려요</Text>
        </Pressable>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: spacing.lg, gap: spacing.md },
  brand: { fontSize: fontSize.title, fontWeight: '800', color: colors.title },
  greetingRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginVertical: spacing.sm,
  },
  greeting: { flex: 1, fontSize: fontSize.hero, fontWeight: '800', color: colors.title },
  building: { fontSize: 64 },

  guideCard: {
    backgroundColor: colors.softBlue,
    borderRadius: size.radiusLarge,
    padding: spacing.md,
    gap: spacing.sm,
  },
  guideTitle: { fontSize: fontSize.body, fontWeight: '800', color: colors.title },
  steps: { flexDirection: 'row', alignItems: 'center' },
  stepWrap: { flex: 1, flexDirection: 'row', alignItems: 'center' },
  step: {
    flex: 1,
    alignItems: 'center',
    backgroundColor: colors.card,
    borderRadius: size.radius,
    paddingVertical: spacing.sm,
    paddingHorizontal: 4,
    gap: 4,
  },
  stepIcon: { fontSize: 24 },
  stepLabel: { fontSize: 13, fontWeight: '700', color: colors.text, textAlign: 'center' },
  arrow: { fontSize: 22, color: colors.textMuted, paddingHorizontal: 2 },

  todayCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    backgroundColor: colors.primary,
    borderRadius: size.radiusLarge,
    padding: spacing.md,
    minHeight: 96,
  },
  todayPressed: { backgroundColor: colors.primaryPressed },
  disabled: { opacity: 0.6 },
  todayIcon: {
    width: size.iconBox,
    height: size.iconBox,
    borderRadius: 14,
    backgroundColor: 'rgba(255,255,255,0.15)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  todayIconText: { fontSize: 28 },
  todayText: { flex: 1 },
  todayLabel: { fontSize: fontSize.small, color: colors.onPrimary, opacity: 0.85 },
  todayTitle: { fontSize: fontSize.body, fontWeight: '800', color: colors.onPrimary, marginTop: 2 },
  todayChevron: { fontSize: 34, color: colors.onPrimary },

  halfRow: { flexDirection: 'row', gap: spacing.sm },
  half: {
    flex: 1,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: size.radiusLarge,
    padding: spacing.md,
    gap: 4,
  },
  halfPressed: { backgroundColor: colors.softBlue },
  halfTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  halfIcon: { fontSize: 30, color: colors.primary },
  halfIconEmoji: { fontSize: 28 },
  halfChevron: { fontSize: 26, color: colors.textMuted },
  halfTitle: { fontSize: fontSize.body, fontWeight: '800', color: colors.title },
  halfSub: { fontSize: fontSize.small, color: colors.textMuted },

  notice: {
    alignItems: 'center',
    gap: spacing.md,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: size.radiusLarge,
    padding: spacing.lg,
  },
  noticeText: { fontSize: fontSize.body, color: colors.text, textAlign: 'center' },
  errorText: { fontSize: fontSize.body, color: colors.text, textAlign: 'center' },
});
