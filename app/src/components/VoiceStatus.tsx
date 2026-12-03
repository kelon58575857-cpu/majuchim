// 말하기 버튼 위의 상태 안내 — 지금 누구 차례인지 글자로 알려 준다. 녹음 중에는 지난 시간도 보여 준다.
// 맞음·틀림·점수 표시는 두지 않는다 (P6).
import { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import AppText from './AppText';
import { colors, fontSize } from '../theme';

export type VoiceState = 'npcSpeaking' | 'myTurn' | 'recording' | 'hearing' | 'retry' | 'denied';

const GUIDE: Record<VoiceState, string> = {
  npcSpeaking: '직원이 말하고 있어요',
  myTurn: '버튼을 누르고 말해 주세요',
  recording: '다 말했으면 한 번 더 누르세요',
  hearing: '알아듣는 중이에요…',
  retry: '다시 한 번 말씀해 주세요',
  denied: '마이크를 쓸 수 없어요. 글자로 답해 주세요', // 임시: 비난 없는 안내 문구 (doc-gap 7번과 같은 방식)
};

function formatElapsed(seconds: number): string {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
}

// 녹음 중일 때만 화면에 있으므로, 나타날 때 0부터 세고 사라지면 타이머가 정리된다
function Elapsed() {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const startedAt = Date.now();
    const tick = setInterval(() => setSeconds(Math.floor((Date.now() - startedAt) / 1000)), 1000);
    return () => clearInterval(tick);
  }, []);
  return <AppText style={styles.elapsed}>{formatElapsed(seconds)}</AppText>;
}

export default function VoiceStatus({ state }: { state: VoiceState }) {
  return (
    <View style={styles.status}>
      {state === 'recording' && <Elapsed />}
      <AppText style={styles.text} accessibilityLiveRegion="polite">
        {GUIDE[state]}
      </AppText>
    </View>
  );
}

const styles = StyleSheet.create({
  status: { alignItems: 'center', gap: 4, minHeight: 52, justifyContent: 'center' },
  elapsed: { fontSize: fontSize.title, fontWeight: '800', color: colors.title },
  text: { fontSize: fontSize.body, fontWeight: '700', color: colors.text, textAlign: 'center' },
});
