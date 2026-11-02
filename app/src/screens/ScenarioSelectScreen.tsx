// 둘러보기(시나리오 선택) 화면 — api.listScenarios()로 받은 목록을 카드로 보여준다.
// 카드에는 title만 쓴다 (ScenarioInfo = scenario_id, title). 아이콘은 모든 카드가 같은 기본 아이콘 하나
// (시나리오별 아이콘·설명을 코드에 박지 않는다 — 2-2 확장성).
// 점수·진행률·횟수·passed·retry_count·used_fallback은 화면에 표시하지 않는다 (P6).
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, ScrollView, StyleSheet, Text, View } from 'react-native';
import { api } from '../api';
import type { ScenarioInfo, StartResult } from '../api';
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

  function renderBody() {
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
      <ScrollView contentContainerStyle={styles.list}>
        {load.scenarios.map((scenario) => (
          <View key={scenario.scenario_id} style={styles.card}>
            <View style={styles.chip}>
              <Text style={styles.chipText}>현재 제공</Text>
            </View>
            <View style={styles.cardTop}>
              <View style={styles.iconCircle}>
                <Text style={styles.icon}>{DEFAULT_ICON}</Text>
              </View>
              <Text style={styles.cardTitle}>{scenario.title}</Text>
            </View>
            <PrimaryButton
              label="이 시나리오로 시작하기"
              trailing=">"
              disabled={starting}
              onPress={() => handleSelect(scenario)}
            />
          </View>
        ))}
        {starting && <ActivityIndicator color={colors.primary} />}
        {startError && (
          <View style={styles.notice}>
            <Text style={styles.noticeText}>{ERROR_TEXT}</Text>
          </View>
        )}
      </ScrollView>
    );
  }

  return (
    <View style={styles.container}>
      <Text style={styles.title}>둘러보기</Text>
      <Text style={styles.subtitle}>현재 연습할 수 있는 상황</Text>
      {renderBody()}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: spacing.lg },
  title: { fontSize: fontSize.title, fontWeight: '800', color: colors.text },
  subtitle: { fontSize: fontSize.body, color: colors.textSub, marginTop: 4, marginBottom: spacing.lg },
  list: { gap: spacing.md },
  card: {
    gap: spacing.md,
    padding: spacing.md,
    backgroundColor: colors.card,
    borderRadius: size.radiusLarge,
    ...cardShadow,
  },
  chip: {
    alignSelf: 'flex-start',
    backgroundColor: colors.accentSoft,
    borderRadius: 999,
    paddingHorizontal: 12,
    paddingVertical: 4,
  },
  chipText: { fontSize: fontSize.small, fontWeight: '700', color: colors.accent },
  cardTop: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  iconCircle: {
    width: size.iconCircle,
    height: size.iconCircle,
    borderRadius: size.iconCircle / 2,
    backgroundColor: colors.accentSoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  icon: { fontSize: 26 },
  cardTitle: { flex: 1, fontSize: fontSize.body, fontWeight: '800', color: colors.text },
  notice: { alignItems: 'center', gap: spacing.md, paddingVertical: spacing.xl },
  noticeText: { fontSize: fontSize.body, color: colors.text, textAlign: 'center' },
});
