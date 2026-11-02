// 연습 결과 화면 (시안 4번) — 격려 문구, 2×2 안내 카드, "대화 다시 보기". 점수 · 숫자 · 맞음/틀림 표시 없음 (P6, D12).
// 시나리오 이름은 받은 title을 그대로 쓴다 (문구에 이름을 박지 않는다 — 2-2 확장성).
import { useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { api } from '../api';
import type { StartResult } from '../api';
import ChatBubble from '../components/ChatBubble';
import type { ChatMessage } from '../components/ChatBubble';
import PrimaryButton from '../components/PrimaryButton';
import { colors, fontSize, size, spacing } from '../theme';

// 임시: 비난 없는 실패 문구 (doc-gap 7번)
const ERROR_TEXT = '잠시 연결이 안 돼요. 다시 해볼까요?';

interface Props {
  scenarioId: string;
  title: string;
  messages: ChatMessage[];
  onRestart: (started: StartResult) => void;
  onHome: () => void;
}

export default function ResultScreen({ scenarioId, title, messages, onRestart, onHome }: Props) {
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState(false);

  async function handleRestart() {
    if (starting) return; // 중복 누름 방지
    setStarting(true);
    setError(false);
    try {
      onRestart(await api.createSession({ scenario_id: scenarioId }));
    } catch {
      setError(true);
      setStarting(false);
    }
  }

  // 숫자 없는 안내 카드 4개 (label은 없을 수 있다)
  const infoCards = [
    { icon: '🎯', label: '연습한 상황', value: title },
    { icon: '💬', value: '끝까지 대화했어요' },
    { icon: '✨', value: '다른 말로도 답해 보세요' },
    { icon: '🔜', label: '다음 상황', value: '준비 중이에요' },
  ];

  return (
    <View style={styles.container}>
      <ScrollView contentContainerStyle={styles.content}>
        <View style={styles.checkCircle}>
          <Text style={styles.check}>✓</Text>
        </View>
        <Text style={styles.heading}>연습 완료!</Text>
        <Text style={styles.sub}>{title} 연습을 끝냈어요</Text>

        <View style={styles.grid}>
          {infoCards.map((card) => (
            <View key={card.icon} style={styles.infoCard}>
              <Text style={styles.infoIcon}>{card.icon}</Text>
              <View style={styles.infoText}>
                {card.label !== undefined && <Text style={styles.infoLabel}>{card.label}</Text>}
                <Text style={styles.infoValue}>{card.value}</Text>
              </View>
            </View>
          ))}
        </View>

        <Text style={styles.replayTitle}>대화 다시 보기</Text>
        {messages.map((m) => (
          <ChatBubble key={m.id} who={m.who} text={m.text} replay />
        ))}
      </ScrollView>

      <View style={styles.bottom}>
        {error && <Text style={styles.errorText}>{ERROR_TEXT}</Text>}
        <View style={styles.buttonRow}>
          <View style={styles.buttonCell}>
            <PrimaryButton
              label="다시 연습하기"
              variant="secondary"
              disabled={starting}
              onPress={handleRestart}
            />
          </View>
          <View style={styles.buttonCell}>
            <PrimaryButton label="홈으로" onPress={onHome} />
          </View>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  content: { padding: spacing.lg, alignItems: 'stretch' },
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
    marginBottom: spacing.lg,
  },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, marginBottom: spacing.lg },
  infoCard: {
    width: '48.5%',
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: size.radius,
    padding: spacing.sm,
    minHeight: 76,
  },
  infoIcon: { fontSize: 24 },
  infoText: { flex: 1 },
  infoLabel: { fontSize: 13, color: colors.textMuted },
  infoValue: { fontSize: 15, fontWeight: '800', color: colors.title },
  replayTitle: {
    fontSize: fontSize.body,
    fontWeight: '800',
    color: colors.title,
    marginBottom: spacing.sm,
  },
  bottom: { padding: spacing.lg, gap: spacing.sm },
  buttonRow: { flexDirection: 'row', gap: spacing.sm },
  buttonCell: { flex: 1 },
  errorText: { fontSize: fontSize.body, color: colors.text, textAlign: 'center' },
});
