// 동그란 아바타. 직원 = staff, 나 = me 그림을 쓴다 (파일 목록은 Illustration.tsx).
// 그림이 있으면 위쪽 정렬로 잘라 얼굴과 어깨가 보이게 하고, 없으면 이모지를 보여준다.
import { Image, StyleSheet, View } from 'react-native';
import AppText from './AppText';
import { colors } from '../theme';
import { getGlyph, getSource } from './Illustration';

interface Props {
  who?: 'npc' | 'me';
  diameter?: number;
}

// 임시: 그림이 정사각형이라고 가정하고 가로를 이만큼 키워 위쪽(얼굴·어깨)만 보이게 한다
const ZOOM = 1.15;

export default function Avatar({ who = 'npc', diameter = 44 }: Props) {
  const name = who === 'me' ? 'me' : 'staff';
  const source = getSource(name);
  const width = diameter * ZOOM;
  return (
    <View
      style={[styles.circle, { width: diameter, height: diameter, borderRadius: diameter / 2 }]}
    >
      {source !== undefined ? (
        <Image
          source={source}
          resizeMode="cover"
          style={{ position: 'absolute', top: 0, left: (diameter - width) / 2, width, height: width }}
        />
      ) : (
        <AppText style={{ fontSize: diameter * 0.55 }}>{getGlyph(name)}</AppText>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  circle: {
    backgroundColor: colors.softBlue,
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'hidden',
  },
});
