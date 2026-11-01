// 연습 결과 화면 — 격려 문구와 "대화 다시 보기". 점수 · 맞음/틀림 표시 없음 (P6, D12).
// 시나리오 이름은 받은 title을 그대로 쓴다 (문구에 이름을 박지 않는다 — 2-2 확장성).
import { useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { api } from '../api';
import type { StartResult } from '../api';
import ChatBubble from '../components/ChatBubble';
import type { ChatMessage } from '../components/ChatBubble';
import PrimaryButton from '../components/PrimaryButton';
import { colors, fontSize, spacing } from '../theme';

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

  return (
    <View style={styles.container}>
      <ScrollView contentContainerStyle={styles.content}>
        <Text style={styles.check}>✅</Text>
        <Text style={styles.heading}>연습 완료!</Text>
        <Text style={styles.sub}>{title} 연습을 끝냈어요</Text>

        <Text style={styles.replayTitle}>대화 다시 보기</Text>
        <View style={styles.replay}>
          {messages.map((m) => (
            <ChatBubble key={m.id} who={m.who} text={m.text} />
          ))}
        </View>
      </ScrollView>

      <View style={styles.bottom}>
        {error && <Text style={styles.errorText}>{ERROR_TEXT}</Text>}
        <PrimaryButton label="다시 연습하기" disabled={starting} onPress={handleRestart} />
        <PrimaryButton label="처음으로" variant="secondary" onPress={onHome} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  content: { padding: spacing.lg, alignItems: 'stretch' },
  check: { fontSize: 56, textAlign: 'center' },
  heading: {
    fontSize: fontSize.title,
    fontWeight: '800',
    color: colors.primary,
    textAlign: 'center',
    marginTop: spacing.sm,
  },
  sub: {
    fontSize: fontSize.body,
    color: colors.text,
    textAlign: 'center',
    marginTop: spacing.xs,
    marginBottom: spacing.lg,
  },
  replayTitle: {
    fontSize: fontSize.body,
    fontWeight: '800',
    color: colors.text,
    marginBottom: spacing.sm,
  },
  replay: { paddingTop: spacing.xs },
  bottom: { padding: spacing.lg, gap: spacing.sm },
  errorText: { fontSize: fontSize.body, color: colors.text, textAlign: 'center' },
});
