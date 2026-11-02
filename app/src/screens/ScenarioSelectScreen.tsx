// 둘러보기 화면 (시안 2번) — api.listScenarios()로 받은 목록을 테두리 카드로, 아래에 잠긴 카드.
// 카드에는 title과 모든 상황 공통 칩만 쓴다 (시나리오별 설명을 코드에 박지 않는다 — 2-2 확장성).
// 점수·진행률·횟수·passed·retry_count·used_fallback은 화면에 표시하지 않는다 (P6).
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, ScrollView, StyleSheet, Text, View } from 'react-native';
import { api } from '../api';
import type { ScenarioInfo, StartResult } from '../api';
import { comingSoon } from '../comingSoon';
import PrimaryButton from '../components/PrimaryButton';
import { colors, fontSize, size, spacing } from '../theme';

// 임시: 비난 없는 실패 문구 (doc-gap 7번)
const ERROR_TEXT = '잠시 연결이 안 돼요. 다시 해볼까요?';

// 모든 시나리오가 함께 쓰는 기본 아이콘 (이모지 글자 — 아이콘 라이브러리 없이)
const DEFAULT_ICON = '🏛️';

// 임시: 모든 상황 공통 칩. 돌발질문이 없는 시나리오가 생기면 이 문구는 맞지 않게 되므로 그때 고친다.
const COMMON_CHIPS = ['글자로 대화', '돌발질문 있어요'];

type LoadState =
  | { kind: 'loading' }
  | { kind: 'error' }
  | { kind: 'ready'; scenarios: ScenarioInfo[] };

interface Props {
  onStarted: (scenario: ScenarioInfo, started: StartResult) => void;
}

export default function ScenarioSelectScreen({ onStarted }: Props) {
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
      onStarted(scenario, await api.createSession({ scenario_id: scenario.scenario_id }));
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
          <Text style={styles.noticeText}>불러오고 있어요</Text>
        </View>
      );
    }
    if (load.kind === 'error') {
      return (
        <View style={styles.notice}>
          <Text style={styles.noticeText}>{ERROR_TEXT}</Text>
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
                <Text style={styles.icon}>{DEFAULT_ICON}</Text>
              </View>
              <View style={styles.cardText}>
                <Text style={styles.cardTitle}>{scenario.title}</Text>
                <View style={styles.chips}>
                  {COMMON_CHIPS.map((chip) => (
                    <View key={chip} style={styles.chip}>
                      <Text style={styles.chipText}>{chip}</Text>
                    </View>
                  ))}
                </View>
              </View>
            </View>
            <PrimaryButton
              label="이 시나리오로 시작하기"
              trailing=">"
              disabled={starting}
              onPress={() => handleSelect(scenario)}
            />
          </View>
        ))}
        {startError && <Text style={styles.noticeText}>{ERROR_TEXT}</Text>}
      </>
    );
  }

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.title}>둘러보기</Text>
      <Text style={styles.subtitle}>지금 연습할 수 있는 상황이에요.</Text>

      {renderScenarios()}

      {/* 임시: 데모용 예정 목록 (comingSoon.ts). 누를 수 없는 카드라 Pressable을 쓰지 않는다. */}
      {comingSoon.map((item) => (
        <View key={item.name} style={styles.soonCard}>
          <Text style={styles.soonIcon}>{item.icon}</Text>
          <View style={styles.cardText}>
            <Text style={styles.soonName}>{item.name}</Text>
            <Text style={styles.soonSub}>추후 업데이트 예정입니다.</Text>
          </View>
          <Text style={styles.lock}>🔒</Text>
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
    borderRadius: size.radiusLarge,
  },
  cardTop: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  cardText: { flex: 1, gap: 6 },
  iconBox: {
    width: 64,
    height: 64,
    borderRadius: 14,
    backgroundColor: colors.softBlue,
    alignItems: 'center',
    justifyContent: 'center',
  },
  icon: { fontSize: 32 },
  cardTitle: { fontSize: fontSize.body, fontWeight: '800', color: colors.title },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  chip: {
    backgroundColor: colors.softBlue,
    borderRadius: 999,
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
    borderRadius: size.radiusLarge,
  },
  soonIcon: { fontSize: 30, opacity: 0.6 },
  soonName: { fontSize: fontSize.body, fontWeight: '700', color: colors.textMuted },
  soonSub: { fontSize: fontSize.small, color: colors.textMuted },
  lock: { fontSize: 22, opacity: 0.6 },

  notice: { alignItems: 'center', gap: spacing.md, paddingVertical: spacing.xl },
  noticeText: { fontSize: fontSize.body, color: colors.text, textAlign: 'center' },
});
