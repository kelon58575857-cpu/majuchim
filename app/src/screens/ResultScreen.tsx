// 연습 결과 화면 (시안 4번) — 완료 문구, 격려 한 줄, 다음 연습 도움말 고르기, 대화 기록.
// 점수 · 숫자 · 맞음/틀림 표시 없음 (P6, D12).
// 시나리오 이름은 받은 title을 그대로 쓴다 (문구에 이름을 박지 않는다 — 2-2 확장성).
// 도움말(힌트 단계)은 이용자가 넷 중 하나를 고르고, [다시 연습]과 다음 연습에 그 단계를 쓴다 (ADR-004).
import { useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import AppText from '../components/AppText';
import { api } from '../api';
import type { HintStage, StartResult } from '../api';
import ChatBubble from '../components/ChatBubble';
import HintStagePicker from '../components/HintStagePicker';
import Illustration, { hasIllustration } from '../components/Illustration';
import type { ChatMessage } from '../components/ChatBubble';
import PrimaryButton from '../components/PrimaryButton';
import { HINT_STAGE_OPTIONS } from '../hintStages';
import { colors, fontSize, spacing, text as textStyle } from '../theme';

// 임시: 비난 없는 실패 문구 (doc-gap 7번)
const ERROR_TEXT = '잠시 연결이 안 돼요. 다시 해볼까요?';

interface Props {
  scenarioId: string;
  title: string;
  messages: ChatMessage[];
  usedStage: HintStage; // 이번 연습에서 쓴 힌트 단계
  hintChoice: HintStage; // 다음 연습에 쓸 힌트 단계 (고른 값)
  onChangeHint: (stage: HintStage) => void;
  onRestart: (started: StartResult) => void;
  onHome: () => void;
}

function stageName(stage: HintStage): string {
  return HINT_STAGE_OPTIONS.find((o) => o.stage === stage)?.name ?? '';
}

export default function ResultScreen({
  scenarioId,
  title,
  messages,
  usedStage,
  hintChoice,
  onChangeHint,
  onRestart,
  onHome,
}: Props) {
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState(false);

  async function handleRestart() {
    if (starting) return; // 중복 누름 방지
    setStarting(true);
    setError(false);
    try {
      onRestart(await api.createSession({ scenario_id: scenarioId, hint_choice: hintChoice }));
    } catch {
      setError(true);
      setStarting(false);
    }
  }

  return (
    <View style={styles.container}>
      {/* 완료 문구부터 대화 끝까지 한 스크롤로 이어진다 */}
      <ScrollView contentContainerStyle={styles.content}>
        {hasIllustration('done') ? (
          <View style={styles.doneImage}>
            <Illustration name="done" size={76} />
          </View>
        ) : (
          <View style={styles.checkCircle}>
            <AppText style={styles.check}>✓</AppText>
          </View>
        )}
        <AppText style={styles.heading}>연습 완료!</AppText>
        <AppText style={styles.sub}>{title} 연습을 끝냈어요</AppText>
        <AppText style={styles.encourage}>다음엔 다른 말로도 답해 보세요</AppText>

        <View style={styles.hintSection}>
          <AppText style={styles.replayTitle}>다음 연습 도움말</AppText>
          <AppText style={styles.hintGuide}>
            {`이번 연습은 '${stageName(usedStage)}' 도움말로 했어요. 다음 연습의 도움말을 골라 주세요.`}
          </AppText>
          <HintStagePicker value={hintChoice} onChange={onChangeHint} disabled={starting} />
        </View>

        <AppText style={styles.replayTitle}>대화 기록</AppText>
        {messages.map((m) => (
          <ChatBubble key={m.id} who={m.who} text={m.text} />
        ))}
      </ScrollView>

      <View style={styles.bottom}>
        {error && <AppText style={styles.errorText}>{ERROR_TEXT}</AppText>}
        <View style={styles.buttonRow}>
          <View style={styles.buttonCell}>
            <PrimaryButton
              label="다시 연습"
              variant="secondary"
              disabled={starting}
              onPress={handleRestart}
            />
          </View>
          <View style={styles.buttonCell}>
            <PrimaryButton label="홈" onPress={onHome} />
          </View>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  content: { padding: spacing.lg, alignItems: 'stretch' },
  doneImage: { alignSelf: 'center' },
  checkCircle: {
    alignSelf: 'center',
    width: 76,
    height: 76,
    borderRadius: 38,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
  check: { fontSize: 42, fontWeight: '800', color: colors.onPrimary },
  heading: {
    fontSize: 34,
    fontWeight: '800',
    color: colors.title,
    textAlign: 'center',
    marginTop: spacing.sm,
  },
  sub: {
    fontSize: fontSize.body,
    color: colors.textSub,
    textAlign: 'center',
    marginTop: spacing.xs,
    ...textStyle.body,
  },
  encourage: {
    fontSize: fontSize.body,
    fontWeight: '700',
    color: colors.primary,
    textAlign: 'center',
    marginTop: spacing.xs,
    marginBottom: spacing.xl,
    ...textStyle.body,
  },
  replayTitle: {
    fontSize: fontSize.body,
    fontWeight: '800',
    color: colors.title,
    marginBottom: spacing.md,
  },
  hintSection: { marginBottom: spacing.xl },
  hintGuide: {
    fontSize: fontSize.body,
    color: colors.textSub,
    marginTop: -spacing.xs,
    marginBottom: spacing.md,
    ...textStyle.body,
  },
  bottom: {
    padding: spacing.lg,
    gap: spacing.sm,
    borderTopWidth: 1,
    borderTopColor: colors.border,
  },
  buttonRow: { flexDirection: 'row', gap: spacing.sm },
  buttonCell: { flex: 1 },
  errorText: { fontSize: fontSize.body, color: colors.text, textAlign: 'center' },
});
