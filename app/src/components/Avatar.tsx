// 동그란 아바타 자리. 지금은 기본 이모지, 나중에 캐릭터 그림으로 바꿀 때는 이 파일만 고친다.
import { StyleSheet, Text, View } from 'react-native';
import { colors } from '../theme';

interface Props {
  emoji: string; // 기본 아이콘 (직원 🧑‍💼 / 나 🙂)
  diameter?: number;
}

export default function Avatar({ emoji, diameter = 40 }: Props) {
  return (
    <View
      style={[
        styles.circle,
        { width: diameter, height: diameter, borderRadius: diameter / 2 },
      ]}
    >
      <Text style={{ fontSize: diameter * 0.55 }}>{emoji}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  circle: {
    backgroundColor: colors.accentSoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
