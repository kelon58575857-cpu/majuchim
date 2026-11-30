// 둘러보기 화면 (시안 2번) — api.listScenarios()로 받은 목록을 테두리 카드로, 아래에 잠긴 카드.
// 카드에는 title과 모든 상황 공통 칩만 쓴다 (시나리오별 설명을 코드에 박지 않는다 — 2-2 확장성).
// 점수·진행률·횟수·passed·retry_count·used_fallback은 화면에 표시하지 않는다 (P6).
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, ScrollView, StyleSheet, View } from 'react-native';
import AppText from '../components/AppText';
import { api } from '../api';
import type { HintStage, ScenarioInfo, StartResult } from '../api';
import { comingSoon } from '../comingSoon';
import Illustration, { sceneIllustration } from '../components/Illustration';
import PrimaryButton from '../components/PrimaryButton';
import { colors, fontSize, size, spacing } from '../theme';

// 임시: 비난 없는 실패 문구 (doc-gap 7번)
const ERROR_TEXT = '잠시 연결이 안 돼요. 다시 해볼까요?';

// 임시: 모든 상황 공통 칩. 돌발질문이 없는 시나리오가 생기면 이 문구는 맞지 않게 되므로 그때 고친다.
const COMMON_CHIPS = ['글자로 대화', '돌발질문 있어요'];

type LoadState =
  | { kind: 'loading' }
  | { kind: 'error' }
  | { kind: 'ready'; scenarios: ScenarioInfo[] };

interface Props {
  hintChoiceFor: (scenarioId: string) => HintStage | null; // 고른 힌트 단계 (없으면 첫 연습)
  onStarted: (scenario: ScenarioInfo, started: StartResult) => void;
}

export default function ScenarioSelectScreen({ hintChoiceFor, onStarted }: Props) {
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

  async function handleSelect(scenario: ScenarioInfo) {
    if (starting) return; // 중복 누름 방지
    setStarting(true);
    setStartError(false);
    try {
      // 세션을 만들면 대화 화면으로 넘어간다 (화면 이동은 App이 한다)
      const started = await api.createSession({
        scenario_id: scenario.scenario_id,
        hint_choice: hintChoiceFor(scenario.scenario_id),
      });
      onStarted(scenario, started);
    } catch {
      setStartError(true);
      setStarting(false);
    }
  }

  function renderScenarios() {
    if (load.kind === 'loading') {
      return (
        <View style={styles.notice}>
          <ActivityIndicator size="large" color={colors.primary} />
          <AppText style={styles.noticeText}>불러오고 있어요</AppText>
        </View>
      );
    }
    if (load.kind === 'error') {
      return (
        <View style={styles.notice}>
          <AppText style={styles.noticeText}>{ERROR_TEXT}</AppText>
          <PrimaryButton label="다시 시도" onPress={loadScenarios} />
        </View>
      );
    }
    return (
      <>
        {load.scenarios.map((scenario) => (
          <View key={scenario.scenario_id} style={styles.card}>
            <View style={styles.cardTop}>
              <View style={styles.iconBox}>
                <Illustration name={sceneIllustration(scenario.scenario_id)} size={60} />
              </View>
              <View style={styles.cardText}>
                <AppText style={styles.cardTitle}>{scenario.title}</AppText>
                <View style={styles.chips}>
                  {COMMON_CHIPS.map((chip) => (
                    <View key={chip} style={styles.chip}>
                      <AppText style={styles.chipText}>{chip}</AppText>
                    </View>
                  ))}
                </View>
              </View>
            </View>
            <PrimaryButton
              label="연습 시작"
              disabled={starting}
              onPress={() => handleSelect(scenario)}
            />
          </View>
        ))}
        {startError && <AppText style={styles.noticeText}>{ERROR_TEXT}</AppText>}
      </>
    );
  }

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <AppText style={styles.title}>둘러보기</AppText>
      <AppText style={styles.subtitle}>연습할 상황</AppText>

      {renderScenarios()}

      {/* 임시: 데모용 예정 목록 (comingSoon.ts). 누를 수 없는 카드라 Pressable을 쓰지 않는다. */}
      {comingSoon.map((item) => (
        <View key={item.name} style={styles.soonCard}>
          <View style={styles.soonIcon}>
            <Illustration name={item.icon} size={60} />
          </View>
          <AppText style={styles.soonName}>{item.name}</AppText>
          <View style={styles.badge}>
            <AppText style={styles.badgeText}>준비 중</AppText>
          </View>
        </View>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: spacing.lg, gap: spacing.md },
  title: { fontSize: fontSize.title, fontWeight: '800', color: colors.title },
  subtitle: { fontSize: fontSize.body, color: colors.textSub, marginBottom: spacing.xs },
  card: {
    gap: spacing.md,
    padding: spacing.md,
    backgroundColor: colors.card,
    borderWidth: 1.5,
    borderColor: colors.primary,
    borderRadius: size.radiusCard,
  },
  cardTop: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  cardText: { flex: 1, gap: 6 },
  iconBox: {
    width: 64,
    height: 64,
    borderRadius: size.radiusControl,
    backgroundColor: colors.softBlue,
    alignItems: 'center',
    justifyContent: 'center',
  },
  cardTitle: { fontSize: fontSize.body, fontWeight: '800', color: colors.title },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  chip: {
    backgroundColor: colors.softBlue,
    borderRadius: size.radiusPill,
    paddingHorizontal: 10,
    paddingVertical: 3,
  },
  chipText: { fontSize: 13, fontWeight: '700', color: colors.primary },

  soonCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    padding: spacing.md,
    backgroundColor: colors.background, // 회색 (눌리지 않는 카드)
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: size.radiusCard,
  },
  soonIcon: { opacity: 0.75 },
  soonName: { flex: 1, fontSize: fontSize.body, fontWeight: '700', color: colors.textMuted },
  badge: {
    backgroundColor: colors.border,
    borderRadius: size.radiusPill,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  badgeText: { fontSize: 13, fontWeight: '700', color: colors.textSub },

  notice: { alignItems: 'center', gap: spacing.md, paddingVertical: spacing.xl },
  noticeText: { fontSize: fontSize.body, color: colors.text, textAlign: 'center' },
});
