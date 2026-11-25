// 말풍선 한 개. 직원 = 왼쪽 · 흰 바탕 · 위에 "직원" / 나 = 오른쪽 · 연한 청록.
// 대화 화면과 결과 화면("대화 다시 보기")이 함께 쓴다.
// 맞음·틀림·점수 표시는 두지 않는다 (P6).
import { StyleSheet, Text, View } from 'react-native';
import { colors, fontSize, size, spacing } from '../theme';

export interface ChatMessage {
  id: string;
  who: 'npc' | 'me';
  text: string;
}

interface Props {
  who: 'npc' | 'me';
  text: string;
}

export default function ChatBubble({ who, text }: Props) {
  if (who === 'me') {
    return (
      <View style={[styles.row, styles.rowMe]}>
        <View style={[styles.bubble, styles.bubbleMe]}>
          <Text style={styles.text}>{text}</Text>
        </View>
      </View>
    );
  }
  return (
    <View style={styles.row}>
      {/* 나중에 직원 캐릭터 그림을 넣을 자리. 지금은 아무것도 그리지 않는다. */}
      <View style={styles.avatarSlot} />
      <View style={{ flexShrink: 1 }}>
        <Text style={styles.name}>직원</Text>
        <View style={[styles.bubble, styles.bubbleNpc]}>
          <Text style={styles.text}>{text}</Text>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'flex-start', marginBottom: spacing.sm },
  rowMe: { justifyContent: 'flex-end' },
  avatarSlot: { width: 0 }, // 캐릭터 그림 자리 (지금은 폭 0)
  name: { fontSize: 14, color: colors.textSub, marginBottom: 4, marginLeft: 4 },
  bubble: {
    maxWidth: '85%',
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.md,
    borderRadius: size.radius,
  },
  bubbleNpc: { backgroundColor: colors.card, borderWidth: 1, borderColor: colors.border },
  bubbleMe: { backgroundColor: colors.myBubble, maxWidth: '85%' },
  text: { fontSize: fontSize.body, color: colors.text },
});
