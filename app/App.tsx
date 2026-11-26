// 화면 이동은 새 라이브러리 없이 상태값 하나로 한다.
// 흐름: 홈 ⇄ 둘러보기(탭) → 대화 → 결과 → (홈: 홈 / 다시 연습: 대화)
// 하단 탭바는 홈 · 둘러보기에서만 보인다 (대화 · 결과에서는 숨김).
// 힌트 단계: 첫 연습은 모범 문장. 마치면 결과 화면에서 다음 연습의 단계를 고르고, 그 시나리오의
// 다음 연습부터 고른 단계를 보낸다 (ADR-004). 임시: 앱을 끄면 잊는다 (저장 라이브러리 없음, Q11).
import { useFonts } from 'expo-font';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { BackHandler, Platform, StyleSheet, View } from 'react-native';
import type { HintStage, ScenarioInfo, StartResult } from './src/api';
import type { ChatMessage } from './src/components/ChatBubble';
import { FIRST_CHOICE } from './src/hintStages';
import TabBar from './src/components/TabBar';
import ChatScreen from './src/screens/ChatScreen';
import HomeScreen from './src/screens/HomeScreen';
import ResultScreen from './src/screens/ResultScreen';
import ScenarioSelectScreen from './src/screens/ScenarioSelectScreen';
import { FontsReadyContext, colors, fontFiles } from './src/theme';

type Screen = 'home' | 'select' | 'chat' | 'result';

// 대화 화면이 시작할 때 필요한 값 (시나리오 + 새로 만든 세션)
interface ChatStart {
  scenario: ScenarioInfo;
  started: StartResult;
}

export default function App() {
  // 글꼴이 다 불러와지기 전(또는 실패)에는 빈 화면 대신 기존 글꼴로 먼저 보여준다.
  const [fontsLoaded] = useFonts(fontFiles);
  const [screen, setScreen] = useState<Screen>('home');
  const [chatStart, setChatStart] = useState<ChatStart | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]); // 결과 화면에서 다시 보여줄 대화
  // 시나리오별로 이용자가 고른 힌트 단계. 없으면 첫 연습이라 보내지 않는다 (서버가 모범 문장으로)
  const [hintChoices, setHintChoices] = useState<Record<string, HintStage>>({});

  function hintChoiceFor(scenarioId: string): HintStage | null {
    return hintChoices[scenarioId] ?? null;
  }

  function chooseHint(scenarioId: string, stage: HintStage) {
    setHintChoices((prev) => ({ ...prev, [scenarioId]: stage }));
  }

  // 안드로이드 기기의 뒤로 버튼: 둘러보기·결과에서는 홈으로. (대화 화면은 ChatScreen이 직접 처리)
  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (screen === 'select' || screen === 'result') {
        setScreen('home');
        return true;
      }
      return false;
    });
    return () => sub.remove();
  }, [screen]);

  function startChat(scenario: ScenarioInfo, started: StartResult) {
    setChatStart({ scenario, started });
    setScreen('chat');
  }

  function renderScreen() {
    if (screen === 'chat' && chatStart) {
      return (
        <ChatScreen
          // 세션마다 새 화면으로 시작하도록 session_id를 key로 쓴다 (다시 연습 때 상태 초기화)
          key={chatStart.started.session_id}
          scenarioId={chatStart.scenario.scenario_id}
          title={chatStart.scenario.title}
          sessionId={chatStart.started.session_id}
          firstNpcText={chatStart.started.npc_text}
          firstHint={chatStart.started.hint}
          hintChoice={hintChoiceFor(chatStart.scenario.scenario_id)}
          onBack={() => setScreen('home')}
          onFinish={(finalMessages) => {
            const scenarioId = chatStart.scenario.scenario_id;
            // 첫 연습을 마쳤으면 추천 단계(빈칸 문장)를 먼저 골라 둔다. 결과 화면에서 바꿀 수 있다
            if (hintChoiceFor(scenarioId) === null) chooseHint(scenarioId, FIRST_CHOICE);
            setMessages(finalMessages);
            setScreen('result');
          }}
        />
      );
    }
    if (screen === 'result' && chatStart) {
      const scenarioId = chatStart.scenario.scenario_id;
      return (
        <ResultScreen
          scenarioId={scenarioId}
          title={chatStart.scenario.title}
          messages={messages}
          usedStage={chatStart.started.hint_stage}
          hintChoice={hintChoiceFor(scenarioId) ?? FIRST_CHOICE}
          onChangeHint={(stage) => chooseHint(scenarioId, stage)}
          onRestart={(started) => startChat(chatStart.scenario, started)}
          onHome={() => setScreen('home')}
        />
      );
    }
    if (screen === 'select') {
      return <ScenarioSelectScreen hintChoiceFor={hintChoiceFor} onStarted={startChat} />;
    }
    return <HomeScreen hintChoiceFor={hintChoiceFor} onStarted={startChat} />;
  }

  const showTabs = screen === 'home' || screen === 'select';
  // 홈 · 둘러보기는 회색 배경 + 흰 카드, 대화 · 결과는 흰 배경 (직원 말풍선이 회색이라)
  const rootBackground = showTabs ? colors.background : colors.card;

  return (
    <FontsReadyContext.Provider value={fontsLoaded}>
      <View style={[styles.root, { backgroundColor: rootBackground }]}>
        <View style={styles.body}>{renderScreen()}</View>
        {showTabs && <TabBar current={screen as 'home' | 'select'} onChange={setScreen} />}
        <StatusBar style="dark" />
      </View>
    </FontsReadyContext.Provider>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
    // 상태바(시계·배터리)와 겹치지 않도록 위쪽 여백
    paddingTop: Platform.OS === 'ios' ? 56 : 40,
  },
  body: { flex: 1 },
});
