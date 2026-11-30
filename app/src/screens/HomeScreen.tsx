// 홈 화면 (시안 1번) — 인사, 연습 화면 미리보기, "오늘 연습할 상황"(listScenarios 첫 항목), 음성 연습 카드.
// 시나리오 이름은 코드에 박지 않고 api.listScenarios() 첫 항목의 title을 쓴다.
// 사용자 이름 · 점수 · 진행률 · 학습 기록은 없다. passed · retry_count · used_fallback은 표시하지 않는다 (P6).
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Alert, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { api } from '../api';
import type { HintStage, ScenarioInfo, StartResult } from '../api';
import AppText from '../components/AppText';
import Avatar from '../components/Avatar';
import HintCard from '../components/HintCard';
import { comingSoon } from '../comingSoon';
import Illustration, { sceneIllustration } from '../components/Illustration';
import PrimaryButton from '../components/PrimaryButton';
import { colors, fontSize, size, spacing, text as textStyle } from '../theme';

// 임시: 비난 없는 실패 문구 (doc-gap 7번)
const ERROR_TEXT = '잠시 연결이 안 돼요. 다시 해볼까요?';

type LoadState =
  | { kind: 'loading' }
  | { kind: 'error' }
  | { kind: 'ready'; scenario: ScenarioInfo | null };

interface Props {
  hintChoiceFor: (scenarioId: string) => HintStage | null; // 고른 힌트 단계 (없으면 첫 연습)
  onStarted: (scenario: ScenarioInfo, started: StartResult) => void;
}

// 임시: 연습 화면이 어떤 모양인지 보여주는 예시 문구. 시나리오 대사가 아니라 화면 안내용이다 (2-2).
const PREVIEW_NPC = '무엇을 도와드릴까요?';
const PREVIEW_HINT = '막히면 여기에 나와요';

// 직원 질문 하나와 도움말 카드 하나 — 연습 화면에서 실제로 보게 될 모습
function PracticePreview() {
  return (
    <View style={styles.preview}>
      <View style={styles.previewRow}>
        <Avatar diameter={40} />
        <View style={styles.previewBubble}>
          <AppText style={styles.previewText}>{PREVIEW_NPC}</AppText>
        </View>
      </View>
      <HintCard text={PREVIEW_HINT} pulse={0} style={{ marginBottom: 0 }} />
    </View>
  );
}

export default function HomeScreen({ hintChoiceFor, onStarted }: Props) {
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

  function renderTodayCard() {
    if (load.kind === 'loading') {
      return (
        <View style={styles.notice}>
          <ActivityIndicator color={colors.primary} />
          <AppText style={styles.noticeText}>불러오고 있어요</AppText>
        </View>
      );
    }
    if (load.kind === 'error' || load.scenario === null) {
      return (
        <View style={styles.notice}>
          <AppText style={styles.noticeText}>{ERROR_TEXT}</AppText>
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
            <Illustration name={sceneIllustration(scenario.scenario_id)} size={52} />
          </View>
          <View style={styles.todayText}>
            <AppText style={styles.todayLabel}>오늘 연습할 상황</AppText>
            <AppText style={styles.todayTitle}>{scenario.title}</AppText>
          </View>
          <AppText style={styles.todayChevron}>›</AppText>
        </Pressable>
        {startError && <AppText style={styles.errorText}>{ERROR_TEXT}</AppText>}
      </>
    );
  }

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <AppText style={styles.brand}>마주침</AppText>

      <AppText style={styles.greeting}>오늘도 연습해볼까요?</AppText>

      <PracticePreview />

      {renderTodayCard()}

      <Pressable
        accessibilityRole="button"
        accessibilityLabel="음성 연습"
        onPress={() => Alert.alert('음성 연습은 곧 열려요', '조금만 기다려 주세요.')}
        style={({ pressed }) => [styles.voiceCard, pressed && styles.voicePressed]}
      >
        <Illustration name="mic" size={36} />
        <View style={styles.voiceText}>
          <AppText style={styles.voiceTitle}>음성 연습</AppText>
          <AppText style={styles.voiceSub}>곧 열려요</AppText>
        </View>
        <AppText style={styles.chevron}>›</AppText>
      </Pressable>

      {/* 임시: 데모용 예정 목록 (comingSoon.ts). 누를 수 없는 카드라 Pressable을 쓰지 않는다. */}
      <AppText style={styles.soonTitle}>곧 열리는 상황</AppText>
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        contentContainerStyle={styles.soonRow}
      >
        {comingSoon.map((item) => (
          <View key={item.name} style={styles.soonCard}>
            <View style={styles.soonIcon}>
              <Illustration name={item.icon} size={56} />
            </View>
            <AppText style={styles.soonName} numberOfLines={2}>
              {item.name}
            </AppText>
            <View style={styles.badge}>
              <AppText style={styles.badgeText}>준비 중</AppText>
            </View>
          </View>
        ))}
      </ScrollView>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: spacing.lg, gap: spacing.md },
  brand: { fontSize: fontSize.title, fontWeight: '800', color: colors.title },
  greeting: {
    fontSize: fontSize.hero,
    fontWeight: '800',
    color: colors.title,
    marginVertical: spacing.sm,
    ...textStyle.title,
  },

  preview: {
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: size.radiusCard,
    padding: spacing.md,
    gap: spacing.sm,
  },
  previewRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  previewBubble: {
    flexShrink: 1,
    backgroundColor: colors.npcBubble,
    borderRadius: size.radiusBubble,
    borderTopLeftRadius: size.radiusTail,
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.md,
  },
  previewText: { fontSize: fontSize.body, color: colors.text, ...textStyle.body },

  todayCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    backgroundColor: colors.primary,
    borderRadius: size.radiusCard,
    padding: spacing.md,
    minHeight: 96,
  },
  todayPressed: { backgroundColor: colors.primaryPressed },
  disabled: { opacity: 0.6 },
  todayIcon: {
    width: size.iconBox,
    height: size.iconBox,
    borderRadius: size.radiusControl,
    backgroundColor: 'rgba(255,255,255,0.15)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  todayText: { flex: 1 },
  todayLabel: { fontSize: fontSize.small, color: colors.onPrimary, opacity: 0.85 },
  todayTitle: { fontSize: fontSize.body, fontWeight: '800', color: colors.onPrimary, marginTop: 2 },
  todayChevron: { fontSize: 34, color: colors.onPrimary },

  voiceCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: size.radiusCard,
    padding: spacing.md,
    minHeight: 80,
  },
  voicePressed: { backgroundColor: colors.softBlue },
  voiceText: { flex: 1 },
  voiceTitle: { fontSize: fontSize.body, fontWeight: '800', color: colors.title },
  voiceSub: { fontSize: fontSize.small, color: colors.textMuted },
  chevron: { fontSize: 26, color: colors.textMuted },

  soonTitle: { fontSize: fontSize.body, fontWeight: '800', color: colors.title, marginTop: spacing.sm },
  soonRow: { gap: spacing.sm },
  soonCard: {
    width: 128,
    alignItems: 'center',
    gap: spacing.xs,
    padding: spacing.sm,
    backgroundColor: colors.background, // 회색 (눌리지 않는 카드)
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: size.radiusCard,
  },
  soonIcon: { opacity: 0.75 },
  soonName: { flex: 1, fontSize: fontSize.small, fontWeight: '700', color: colors.textMuted, textAlign: 'center' },
  badge: {
    backgroundColor: colors.border,
    borderRadius: size.radiusPill,
    paddingHorizontal: 10,
    paddingVertical: 3,
  },
  badgeText: { fontSize: 12, fontWeight: '700', color: colors.textSub },

  notice: {
    alignItems: 'center',
    gap: spacing.md,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: size.radiusCard,
    padding: spacing.lg,
  },
  noticeText: { fontSize: fontSize.body, color: colors.text, textAlign: 'center' },
  errorText: { fontSize: fontSize.body, color: colors.text, textAlign: 'center' },
});
