// 화면 이동은 새 라이브러리 없이 상태값 하나로 한다 (홈 ↔ 시나리오 선택).
import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { BackHandler, Platform, StyleSheet, View } from 'react-native';
import HomeScreen from './src/screens/HomeScreen';
import ScenarioSelectScreen from './src/screens/ScenarioSelectScreen';
import { colors } from './src/theme';

type Screen = 'home' | 'select';

export default function App() {
  const [screen, setScreen] = useState<Screen>('home');

  // 안드로이드 기기의 뒤로 버튼: 시나리오 선택에서는 홈으로 돌아간다.
  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (screen === 'select') {
        setScreen('home');
        return true;
      }
      return false;
    });
    return () => sub.remove();
  }, [screen]);

  return (
    <View style={styles.root}>
      {screen === 'home' ? (
        <HomeScreen onStart={() => setScreen('select')} />
      ) : (
        <ScenarioSelectScreen onBack={() => setScreen('home')} />
      )}
      <StatusBar style="dark" />
    </View>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
    backgroundColor: colors.background,
    // 상태바(시계·배터리)와 겹치지 않도록 위쪽 여백
    paddingTop: Platform.OS === 'ios' ? 56 : 40,
  },
});
