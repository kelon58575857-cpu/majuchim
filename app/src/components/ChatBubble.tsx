// 말풍선 한 개 (대화 화면과 결과 화면의 대화 기록이 같은 모양을 쓴다).
//  - 직원 = 왼쪽 아바타 + 아래 "직원" + 회색 말풍선
//  - 나 = 오른쪽 연한 남색 말풍선
// 맞음·틀림·점수 표시는 두지 않는다 (P6).
import { StyleSheet, View } from 'react-native';
import AppText from './AppText';
import { colors, fontSize, size, spacing, text as textStyle } from '../theme';
import Avatar from './Avatar';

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
        <View style={[styles.bubble, styles.me, styles.bubbleMax]}>
          <AppText style={styles.text}>{text}</AppText>
        </View>
      </View>
    );
  }
  return (
    <View style={styles.row}>
      {/* 아바타는 Avatar.tsx에서만 바꾸면 된다 */}
      <View style={styles.avatarColumn}>
        <Avatar diameter={52} />
        <AppText style={styles.name}>직원</AppText>
      </View>
      <View style={[styles.bubble, styles.npc, styles.bubbleMax]}>
        <AppText style={styles.text}>{text}</AppText>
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
    borderRadius: size.radiusBubble,
  },
  bubbleMax: { flexShrink: 1, maxWidth: '78%' },
  // 말하는 쪽 모서리를 조금 덜 둥글게 해서 누가 한 말인지 모양으로도 보이게 한다
  npc: { backgroundColor: colors.npcBubble, borderTopLeftRadius: size.radiusTail },
  me: { backgroundColor: colors.myBubble, borderBottomRightRadius: size.radiusTail },
  text: { fontSize: fontSize.body, color: colors.text, ...textStyle.body },
});
