// 말풍선 한 개.
//  - 대화 화면: 직원 = 왼쪽 아바타 + 아래 "직원" + 회색 말풍선 / 나 = 오른쪽 연한 남색 말풍선
//  - 결과 화면(replay): 한 줄에 [아바타] [직원/나] [말풍선] (다시 보기 목록)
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
  replay?: boolean; // 결과 화면의 "대화 다시 보기" 모양
}

export default function ChatBubble({ who, text, replay = false }: Props) {
  if (replay) {
    return (
      <View style={styles.replayRow}>
        {who === 'npc' ? <Avatar diameter={40} /> : <Avatar emoji="🙂" diameter={40} />}
        <Text style={styles.replayName}>{who === 'npc' ? '직원' : '나'}</Text>
        <View style={[styles.bubble, styles.replayBubble, who === 'npc' ? styles.npc : styles.me]}>
          <Text style={styles.text}>{text}</Text>
        </View>
      </View>
    );
  }
  if (who === 'me') {
    return (
      <View style={[styles.row, styles.rowMe]}>
        <View style={[styles.bubble, styles.me, styles.bubbleMax]}>
          <Text style={styles.text}>{text}</Text>
        </View>
      </View>
    );
  }
  return (
    <View style={styles.row}>
      {/* 아바타는 Avatar.tsx에서만 바꾸면 된다 */}
      <View style={styles.avatarColumn}>
        <Avatar diameter={52} />
        <Text style={styles.name}>직원</Text>
      </View>
      <View style={[styles.bubble, styles.npc, styles.bubbleMax]}>
        <Text style={styles.text}>{text}</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: spacing.sm,
    marginBottom: spacing.md,
  },
  rowMe: { justifyContent: 'flex-end' },
  avatarColumn: { alignItems: 'center', width: 56 },
  name: { fontSize: fontSize.small, color: colors.textSub, marginTop: 2 },
  bubble: {
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.md,
    borderRadius: size.radius,
  },
  bubbleMax: { flexShrink: 1, maxWidth: '78%' },
  npc: { backgroundColor: colors.npcBubble },
  me: { backgroundColor: colors.myBubble },
  text: { fontSize: fontSize.body, color: colors.text },
  replayRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs,
    marginBottom: spacing.sm,
  },
  replayName: { width: 30, fontSize: fontSize.small, color: colors.textSub },
  replayBubble: { flex: 1 },
});
