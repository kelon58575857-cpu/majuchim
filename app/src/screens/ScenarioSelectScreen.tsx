// 시나리오 선택 화면 — api.listScenarios()로 받은 목록을 카드로 보여준다.
// 카드에는 title만 쓴다 (ScenarioInfo = scenario_id, title). 아이콘은 모든 카드가 같은 기본 아이콘 하나
// (시나리오별 아이콘·설명을 코드에 박지 않는다 — 2-2 확장성).
// 점수·진행률·횟수·passed·retry_count·used_fallback은 화면에 표시하지 않는다 (P6).
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { api } from '../api';
import type { ScenarioInfo, StartResult } from '../api';
import PrimaryButton from '../components/PrimaryButton';
import { colors, fontSize, size, spacing } from '../theme';

// 임시: 비난 없는 실패 문구 (doc-gap 7번)
const ERROR_TEXT = '잠시 연결이 안 돼요. 다시 해볼까요?';

// 모든 시나리오가 함께 쓰는 기본 아이콘 (이모지 글자 — 아이콘 라이브러리 없이)
const DEFAULT_ICON = '💬';

type LoadState =
  | { kind: 'loading' }
  | { kind: 'error' }
  | { kind: 'ready'; scenarios: ScenarioInfo[] };

interface Props {
  onBack: () => void;
}

export default function ScenarioSelectScreen({ onBack }: Props) {
  const [load, setLoad] = useState<LoadState>({ kind: 'loading' });
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState(false);
  // 임시: 대화 화면은 다음 작업. 지금은 첫 직원 대사를 받았다는 것만 보여준다.
  const [started, setStarted] = useState<StartResult | null>(null);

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
      setStarted(await api.createSession({ scenario_id: scenario.scenario_id }));
    } catch {
      setStartError(true);
    } finally {
      setStarting(false);
    }
  }

  function renderBody() {
    if (started) {
      // 임시 자리: 다음 작업에서 대화 화면으로 교체
      return (
        <View style={styles.notice}>
          <Text style={styles.noticeTitle}>대화 화면으로 갈 준비가 됐어요</Text>
          <Text style={styles.noticeText}>{started.npc_text}</Text>
        </View>
      );
    }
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
          <Pressable
            key={scenario.scenario_id}
            accessibilityRole="button"
            accessibilityLabel={scenario.title}
            disabled={starting}
            onPress={() => handleSelect(scenario)}
            style={({ pressed }) => [styles.card, pressed && styles.cardPressed]}
          >
            <View style={styles.iconCircle}>
              <Text style={styles.icon}>{DEFAULT_ICON}</Text>
            </View>
            <Text style={styles.cardTitle}>{scenario.title}</Text>
          </Pressable>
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
      <View style={styles.backRow}>
        <PrimaryButton label="뒤로" variant="secondary" onPress={onBack} />
      </View>
      <Text style={styles.title}>어떤 상황을 연습할까요?</Text>
      {renderBody()}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: spacing.lg },
  backRow: { alignSelf: 'flex-start', marginBottom: spacing.lg },
  title: {
    fontSize: fontSize.title,
    fontWeight: '800',
    color: colors.text,
    marginBottom: spacing.lg,
  },
  list: { gap: spacing.md },
  card: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    minHeight: 72,
    padding: spacing.md,
    backgroundColor: colors.card,
    borderRadius: size.radiusLarge,
    borderWidth: 1,
    borderColor: colors.border,
  },
  cardPressed: { backgroundColor: colors.background },
  iconCircle: {
    width: size.iconCircle,
    height: size.iconCircle,
    borderRadius: size.iconCircle / 2,
    backgroundColor: colors.accent,
    alignItems: 'center',
    justifyContent: 'center',
  },
  icon: { fontSize: 24 },
  cardTitle: { flex: 1, fontSize: fontSize.body, fontWeight: '700', color: colors.text },
  notice: { alignItems: 'center', gap: spacing.md, paddingVertical: spacing.xl },
  noticeTitle: { fontSize: fontSize.title, fontWeight: '800', color: colors.text },
  noticeText: { fontSize: fontSize.body, color: colors.text, textAlign: 'center' },
});
