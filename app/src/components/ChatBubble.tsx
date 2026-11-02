// 말풍선 한 개. 직원 = 왼쪽 · 아바타 + 위에 "직원" · 연한 회색 / 나 = 오른쪽 · 연한 파랑.
// 대화 화면과 결과 화면("대화 다시 보기")이 함께 쓴다.
// showMeLabel: 결과 화면에서만 켜서 내 말에도 아바타 + "나"를 붙인다.
// 맞음·틀림·점수 표시는 두지 않는다 (P6).
import { StyleSheet, Text, View } from 'react-native';
import { colors, fontSize, size, spacing } from '../theme';
import Avatar from './Avatar';

export interface ChatMessage {
  id: string;
  who: 'npc' | 'me';
  text: string;
}

interface Props {
  who: 'npc' | 'me';
  text: string;
  showMeLabel?: boolean;
}

export default function ChatBubble({ who, text, showMeLabel = false }: Props) {
  if (who === 'me') {
    return (
      <View style={[styles.row, styles.rowMe]}>
        <View style={[styles.column, styles.columnMe]}>
          {showMeLabel && <Text style={[styles.name, styles.nameMe]}>나</Text>}
          <View style={[styles.bubble, styles.bubbleMe]}>
            <Text style={styles.text}>{text}</Text>
          </View>
        </View>
        {showMeLabel && <Avatar emoji="🙂" />}
      </View>
    );
  }
  return (
    <View style={styles.row}>
      {/* 나중에 직원 캐릭터 그림으로 바꿀 자리 (Avatar.tsx) */}
      <Avatar emoji="🧑‍💼" />
      <View style={styles.column}>
        <Text style={styles.name}>직원</Text>
        <View style={[styles.bubble, styles.bubbleNpc]}>
          <Text style={styles.text}>{text}</Text>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: spacing.xs,
    marginBottom: spacing.md,
  },
  rowMe: { justifyContent: 'flex-end' },
  column: { flexShrink: 1, maxWidth: '82%' },
  columnMe: { alignItems: 'flex-end' },
  name: { fontSize: fontSize.small, color: colors.textSub, marginBottom: 4, marginLeft: 4 },
  nameMe: { marginRight: 4 },
  bubble: {
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.md,
    borderRadius: size.radius,
  },
  bubbleNpc: { backgroundColor: colors.npcBubble },
  bubbleMe: { backgroundColor: colors.myBubble },
  text: { fontSize: fontSize.body, color: colors.text },
});
