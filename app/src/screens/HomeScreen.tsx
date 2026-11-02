// 홈 화면 — 인사 + "오늘 연습할 상황"(listScenarios 첫 항목) + "다른 상황"(나머지) + "추후 추가 예정".
// 시나리오 이름은 코드에 박지 않고 api.listScenarios()의 title을 쓴다.
// 점수·진행률·횟수·passed·retry_count·used_fallback은 표시하지 않는다 (P6).
// 화면이 길어지면 스크롤된다.
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, ScrollView, StyleSheet, Text, View } from 'react-native';
import { api } from '../api';
import type { ScenarioInfo, StartResult } from '../api';
import { comingSoon } from '../comingSoon';
import PrimaryButton from '../components/PrimaryButton';
import { cardShadow, colors, fontSize, size, spacing } from '../theme';

// 임시: 비난 없는 실패 문구 (doc-gap 7번)
const ERROR_TEXT = '잠시 연결이 안 돼요. 다시 해볼까요?';
// 모든 시나리오가 함께 쓰는 기본 아이콘 (이모지 글자 — 아이콘 라이브러리 없이)
const DEFAULT_ICON = '💬';

type LoadState =
  | { kind: 'loading' }
  | { kind: 'error' }
  | { kind: 'ready'; scenarios: ScenarioInfo[] };

interface Props {
  onStarted: (scenario: ScenarioInfo, started: StartResult) => void;
}

export default function HomeScreen({ onStarted }: Props) {
  const [load, setLoad] = useState<LoadState>({ kind: 'loading' });
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState(false);

  const loadScenarios = useCallback(async () => {
    setLoad({ kind: 'loading' });
    try {
      setLoad({ kind: 'ready', scenarios: await api.listScenarios() });
    } catch {
      setLoad({ kind: 'error' });
    }
  }, []);

  useEffect(() => {
    loadScenarios();
  }, [loadScenarios]);

  async function handleStart(scenario: ScenarioInfo) {
    if (starting) return; // 중복 누름 방지
    setStarting(true);
    setStartError(false);
    try {
      // 세션을 만들면 대화 화면으로 넘어간다 (화면 이동은 App이 한다)
      onStarted(scenario, await api.createSession({ scenario_id: scenario.scenario_id }));
    } catch {
      setStartError(true);
      setStarting(false);
    }
  }

  function scenarioCard(scenario: ScenarioInfo, sub?: string) {
    return (
      <View key={scenario.scenario_id} style={styles.card}>
        <View style={styles.cardTop}>
          <View style={styles.iconCircle}>
            <Text style={styles.icon}>{DEFAULT_ICON}</Text>
          </View>
          <View style={styles.cardText}>
            <Text style={styles.cardTitle}>{scenario.title}</Text>
            {sub !== undefined && <Text style={styles.cardSub}>{sub}</Text>}
          </View>
        </View>
        <PrimaryButton
          label="시작하기"
          trailing=">"
          disabled={starting}
          onPress={() => handleStart(scenario)}
        />
      </View>
    );
  }

  function renderScenarios() {
    if (load.kind === 'loading') {
      return (
        <View style={[styles.card, styles.notice]}>
          <ActivityIndicator color={colors.primary} />
          <Text style={styles.noticeText}>불러오고 있어요</Text>
        </View>
      );
    }
    if (load.kind === 'error' || load.scenarios.length === 0) {
      return (
        <View style={[styles.card, styles.notice]}>
          <Text style={styles.noticeText}>{ERROR_TEXT}</Text>
          <PrimaryButton label="다시 시도" onPress={loadScenarios} />
        </View>
      );
    }
    const [first, ...others] = load.scenarios;
    return (
      <>
        {scenarioCard(first, '오늘 연습할 상황')}
        {startError && <Text style={styles.noticeText}>{ERROR_TEXT}</Text>}

        {others.length > 0 && (
          <>
            <Text style={styles.sectionTitle}>다른 상황</Text>
            {others.map((s) => scenarioCard(s))}
          </>
        )}
      </>
    );
  }

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.title}>마주침</Text>
      <Text style={styles.greeting}>오늘도 좋은 하루예요!</Text>

      {renderScenarios()}

      {/* 임시: 데모용 예정 목록 (comingSoon.ts). 누를 수 없는 카드라 Pressable을 쓰지 않는다. */}
      <Text style={styles.sectionTitle}>추후 추가 예정</Text>
      {comingSoon.map((name) => (
        <View key={name} style={styles.soonCard}>
          <Text style={styles.lock}>🔒</Text>
          <View style={styles.cardText}>
            <Text style={styles.soonName}>{name}</Text>
            <Text style={styles.soonSub}>추후 업데이트 예정입니다.</Text>
          </View>
        </View>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: spacing.lg, gap: spacing.md },
  title: { fontSize: fontSize.hero, fontWeight: '800', color: colors.primary },
  greeting: { fontSize: fontSize.body, color: colors.textSub, marginBottom: spacing.sm },
  sectionTitle: {
    fontSize: fontSize.small,
    fontWeight: '700',
    color: colors.textSub,
    marginTop: spacing.sm,
  },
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
  icon: { fontSize: 26 },
  notice: { alignItems: 'center' },
  noticeText: { fontSize: fontSize.body, color: colors.text, textAlign: 'center' },
  soonCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    padding: spacing.md,
    backgroundColor: colors.npcBubble, // 연한 회색 (눌리지 않는 카드)
    borderRadius: size.radiusLarge,
  },
  lock: { fontSize: 24, opacity: 0.6 },
  soonName: { fontSize: fontSize.body, fontWeight: '700', color: colors.textSub },
  soonSub: { fontSize: fontSize.small, color: colors.tabInactive, marginTop: 2 },
});
