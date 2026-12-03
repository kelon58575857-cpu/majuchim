// 대화 화면 — 직원과 주고받는 말풍선, 도움말 카드, 입력창.
// 규칙:
//  - 다음 화면으로 갈지는 응답의 finished로만 정한다 (P3). 통과 여부를 앱이 판단하지 않는다.
//  - passed · retry_count · used_fallback · outcome은 읽지도, 화면에 보여주지도 않는다 (P6).
//  - [잘 모르겠어요]는 빈 말을 보낸다. 서버는 이것을 되묻기로 보고 직원이 쉬운 말로 다시 말한다 (4-4).
//  - 힌트는 직원 말풍선이 아니라 따로 떨어진 도움말 카드로만 보여준다 (D14).
//  - client_ts 두 값은 Date.now() 정수이고 턴마다 새로 잰다 (4-2).
//  - 음성(웹 전용, 서버 주소가 있을 때만): 마이크로 말하면 서버가 글자로 바꿔 평소 보내기와 같은 길로 보낸다.
//    직원 답은 목소리로도 읽어 준다. 점수 · 신뢰도 · 위기 신호 등은 읽지도 보여주지도 않는다 (P6).
//    잘 못 들었을 때(retry)는 사용자 잘못이 아니므로 부드러운 안내만 하고 보내지 않는다.
//    음성을 쓸 수 있으면 큰 마이크 버튼과 상태 안내가 중심이다. [글자로 답하기]를 누르거나 마이크를 쓸 수
//    없으면 마이크 대신 입력창이 나오고, [말로 답하기]로 돌아온다 (좁은 화면에서 대화가 보이게 하나만).
import { useCallback, useContext, useEffect, useRef, useState } from 'react';
import {
  Alert,
  AppState,
  BackHandler,
  FlatList,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  StyleSheet,
  TextInput,
  View,
} from 'react-native';
import AppText from '../components/AppText';
import { ApiError, api, voiceApi } from '../api';
import type { HintStage, TurnRequest } from '../api';
import ChatBubble from '../components/ChatBubble';
import type { ChatMessage } from '../components/ChatBubble';
import HintCard from '../components/HintCard';
import MicButton from '../components/MicButton';
import PrimaryButton from '../components/PrimaryButton';
import VoiceStatus from '../components/VoiceStatus';
import type { VoiceState } from '../components/VoiceStatus';
import { FontsReadyContext, colors, fontFamilyFor, fontSize, size, spacing } from '../theme';
import { createRecorder, recorderSupported } from '../voice/recorder';
import type { Recorder } from '../voice/recorder';
import { playBlob } from '../voice/player';
import { createSpeaker } from '../voice/speaker';
import type { Speaker } from '../voice/speaker';

// 임시: 비난 없는 안내 문구 (doc-gap 7번)
const ERROR_TEXT = '잠시 연결이 안 돼요. 다시 보내볼까요?';
const DONT_KNOW_TEXT = '잘 모르겠어요';

interface Props {
  scenarioId: string; // session_not_found일 때 새 세션을 만들려고 필요하다
  title: string;
  sessionId: string;
  firstNpcText: string;
  firstHint: string | null; // 첫 질문과 함께 보여줄 도움말 (4-4)
  hintChoice: HintStage | null; // 처음부터 다시 할 때 보낼 힌트 단계 (없으면 첫 연습)
  onBack: () => void;
  onFinish: (messages: ChatMessage[]) => void;
}

let messageCounter = 0;
function newMessage(who: ChatMessage['who'], text: string): ChatMessage {
  messageCounter += 1;
  return { id: `m${messageCounter}`, who, text };
}

export default function ChatScreen({
  scenarioId,
  title,
  sessionId,
  firstNpcText,
  firstHint,
  hintChoice,
  onBack,
  onFinish,
}: Props) {
  const fontsReady = useContext(FontsReadyContext);
  const [sid, setSid] = useState(sessionId);
  const [messages, setMessages] = useState<ChatMessage[]>(() => [newMessage('npc', firstNpcText)]);
  const [hint, setHint] = useState<string | null>(firstHint);
  const [hintPulse, setHintPulse] = useState(0);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [finished, setFinished] = useState(false);
  const [error, setError] = useState(false);
  const voiceEnabled = voiceApi !== null && recorderSupported; // 서버가 없거나 웹이 아니면 마이크를 숨긴다
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [notice, setNotice] = useState<'retry' | 'denied' | null>(null);
  const [speakerOn, setSpeakerOn] = useState(true);
  const [npcSpeaking, setNpcSpeaking] = useState(false);
  const [textOpen, setTextOpen] = useState(false); // 음성일 때 글자 입력창을 열었는가

  // 값이 바뀌어도 화면을 다시 그릴 필요 없는 것들은 ref에 둔다.
  const npcEndRef = useRef<number | null>(Date.now()); // 직원 대사를 화면에 보여준 시각
  const inputStartRef = useRef<number | null>(null); // 이번 턴에 처음 글자를 친 시각
  const pendingRef = useRef<TurnRequest | null>(null); // 오류 때 같은 말을 다시 보내려고 보관
  // 보내는 중인가. sending 상태는 화면을 다시 그린 뒤에야 바뀌어서, 그 전에 두 번 누르면 두 번 다
  // 보내진다(되묻기가 두 번 기록되고 정리가 빨리 온다). 이 값은 바로 바뀌므로 두 번째 누름을 막는다
  const busyRef = useRef(false);
  const listRef = useRef<FlatList<ChatMessage>>(null);
  const recorderRef = useRef<Recorder | null>(null);
  const recordStartRef = useRef<number | null>(null);
  const speakerOnRef = useRef(true);
  const startingRef = useRef(false); // 녹음을 시작하는 중인가 (마이크 권한 창이 떠 있는 동안)
  const speechSeqRef = useRef(0); // 가장 최근 직원 대사 순번

  // [뒤로]와 기기 뒤로 버튼: 확인 후 시나리오 선택으로 (세션은 버린다 — 임시, doc-gap 1번)
  const confirmBack = useCallback(() => {
    Alert.alert('처음부터 다시 할까요?', undefined, [
      { text: '아니요', style: 'cancel' },
      { text: '네', onPress: onBack },
    ]);
  }, [onBack]);

  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      confirmBack();
      return true;
    });
    return () => sub.remove();
  }, [confirmBack]);

  // 직원 말을 목소리로 읽어 준다. 실패해도 글자는 이미 화면에 있으므로 조용히 넘어간다.
  // 합성이 늦게 돌아온 옛 대사가 새 대사를 끊지 않도록 순서는 speaker가 맡는다 (voice/speaker.ts).
  const speakerRef = useRef<Speaker | null>(null);
  if (speakerRef.current === null) {
    speakerRef.current = createSpeaker({
      synthesize: (text) => voiceApi!.synthesize(text),
      play: playBlob,
      enabled: () => !!voiceApi && recorderSupported && speakerOnRef.current,
      onPlaybackEnd: () => {
        npcEndRef.current = Date.now(); // 목소리가 끝난 시각이 다음 턴의 npc_output_end
      },
    });
  }

  // speaker.speak는 재생이 끝나면 (소리를 껐으면 바로) 끝난다. 그때까지가 "직원이 말하는 중"이다.
  // 옛 대사가 늦게 끝나도 새 대사의 상태를 풀지 않도록 순번을 본다.
  function speak(text: string) {
    const mine = ++speechSeqRef.current;
    setNpcSpeaking(true);
    void speakerRef.current?.speak(text).finally(() => {
      if (mine === speechSeqRef.current) setNpcSpeaking(false);
    });
  }

  function stopSpeaking() {
    speechSeqRef.current += 1;
    setNpcSpeaking(false); // 합성을 기다리는 중이어도 바로 푼다
    speakerRef.current?.stop();
  }

  function toggleSpeaker() {
    const next = !speakerOnRef.current;
    speakerOnRef.current = next;
    setSpeakerOn(next);
    if (!next) stopSpeaking();
  }

  useEffect(() => {
    speak(firstNpcText); // 화면에 들어온 직후 첫 말
    return () => {
      recorderRef.current?.cancel();
      stopSpeaking();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // 녹음 중에 앱이 뒤로 가면(홈 버튼 · 다른 탭) 녹음을 버린다. 서버에 보내지 않는다.
  useEffect(() => {
    const sub = AppState.addEventListener('change', (next) => {
      if (next === 'active' || !recorderRef.current) return;
      recorderRef.current.cancel();
      recorderRef.current = null;
      setRecording(false);
    });
    return () => sub.remove();
  }, []);

  async function startRecording() {
    if (!voiceEnabled || blocked || recording || transcribing || startingRef.current) return;
    startingRef.current = true; // 두 번 눌러도 녹음기는 하나만
    setNotice(null);
    stopSpeaking(); // 직원 목소리와 내 목소리가 섞이지 않게
    const recorder = createRecorder();
    try {
      await recorder.start();
    } catch {
      setNotice('denied');
      setTextOpen(true); // 글자로 답할 수 있게
      return;
    } finally {
      startingRef.current = false;
    }
    recorderRef.current = recorder;
    recordStartRef.current = Date.now();
    setRecording(true);
  }

  async function stopRecording() {
    const recorder = recorderRef.current;
    if (!recorder || !voiceApi) return;
    recorderRef.current = null;
    setRecording(false);
    setTranscribing(true);
    const recordStart = recordStartRef.current;
    try {
      const wav = await recorder.stop();
      const heard = await voiceApi.transcribe(wav, {
        session_id: sid,
        npc_output_end: npcEndRef.current ?? undefined,
        record_start: recordStart ?? undefined,
      });
      if (heard.action === 'retry') {
        setNotice('retry'); // 보내지 않는다
        return;
      }
      inputStartRef.current = recordStart; // 말하기 시작한 시각이 user_input_start
      send(heard.text); // 빈 글자는 기존 "잘 모르겠어요" 길로 간다
    } catch (e) {
      console.warn('[voice] 음성 처리 실패', e); // 개발 중 원인 확인용 (화면에는 보이지 않는다)
      setNotice('retry');
    } finally {
      setTranscribing(false);
    }
  }

  function handleMicPress() {
    if (recording) void stopRecording();
    else void startRecording();
  }

  function toggleText() {
    if (startingRef.current) return; // 권한 창이 떠 있을 때 바꾸면 마이크 버튼 없이 녹음이 시작될 수 있다
    setNotice(null);
    setTextOpen((open) => !open);
  }

  // 새 세션으로 처음부터 다시 시작한다 (session_not_found 때)
  async function restart() {
    if (busyRef.current) return;
    busyRef.current = true;
    setSending(true);
    setError(false);
    try {
      const started = await api.createSession({ scenario_id: scenarioId, hint_choice: hintChoice });
      setSid(started.session_id);
      setMessages([newMessage('npc', started.npc_text)]);
      speak(started.npc_text);
      setHint(started.hint);
      setFinished(false);
      pendingRef.current = null;
      npcEndRef.current = Date.now();
      inputStartRef.current = null;
    } catch {
      pendingRef.current = null;
      setError(true);
    } finally {
      busyRef.current = false;
      setSending(false);
    }
  }

  async function submit(payload: TurnRequest) {
    if (busyRef.current) return;
    busyRef.current = true;
    setSending(true);
    setError(false);
    pendingRef.current = payload;
    try {
      const res = await api.sendTurn(sid, payload);
      pendingRef.current = null;
      setMessages((prev) => [...prev, newMessage('npc', res.npc_text)]);
      npcEndRef.current = Date.now(); // 다음 턴의 npc_output_end (목소리가 나오면 끝난 시각으로 다시 갱신)
      speak(res.npc_text);
      inputStartRef.current = null; // 턴마다 새로 잰다
      setHint(res.hint);
      if (res.hint !== null) setHintPulse((n) => n + 1);
      if (res.finished) setFinished(true);
    } catch (e) {
      if (e instanceof ApiError && e.detail === 'session_not_found') {
        pendingRef.current = null;
        Alert.alert('처음부터 다시 해볼까요?', undefined, [{ text: '확인', onPress: restart }]);
      } else {
        setError(true); // 같은 말은 pendingRef에 남아 있다
      }
    } finally {
      busyRef.current = false;
      setSending(false);
    }
  }

  function send(text: string) {
    if (busyRef.current || sending || finished || error) return;
    setNotice(null);
    // 임시: 빈 입력으로 [보내기]를 눌러도 말풍선은 "잘 모르겠어요"로 보여준다 (문서에 없는 동작)
    const shown = text.trim() === '' ? DONT_KNOW_TEXT : text;
    setMessages((prev) => [...prev, newMessage('me', shown)]);
    setInput('');
    void submit({
      user_text: text,
      client_ts: { npc_output_end: npcEndRef.current, user_input_start: inputStartRef.current },
    });
  }

  function handleChangeText(value: string) {
    if (inputStartRef.current === null && value !== '') inputStartRef.current = Date.now();
    setInput(value);
  }

  function handleRetry() {
    if (pendingRef.current) void submit(pendingRef.current);
    else void restart();
  }

  const blocked = sending || error || recording || transcribing;
  const showInput = !voiceEnabled || textOpen;
  const voiceState: VoiceState = recording
    ? 'recording'
    : transcribing || sending
      ? 'hearing'
      : npcSpeaking
        ? 'npcSpeaking'
        : (notice ?? 'myTurn');

  return (
    <KeyboardAvoidingView
      style={styles.container}
      behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
    >
      <View style={styles.header}>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="뒤로"
          onPress={confirmBack}
          style={styles.backButton}
        >
          <AppText style={styles.backText}>‹</AppText>
        </Pressable>
        <AppText style={styles.headerTitle}>연습</AppText>
        {voiceEnabled ? (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={speakerOn ? '소리 끄기' : '소리 켜기'}
            onPress={toggleSpeaker}
            style={styles.backButton}
          >
            <AppText style={styles.speakerText}>{speakerOn ? '🔊' : '🔇'}</AppText>
          </Pressable>
        ) : (
          <View style={styles.backButton} />
        )}
      </View>
      <View style={styles.situationRow}>
        <View style={styles.situationChip}>
          <AppText style={styles.situationChipText}>상황 대화</AppText>
        </View>
        <AppText style={styles.situationTitle} numberOfLines={1}>
          {title}
        </AppText>
      </View>
      <AppText style={styles.guide}>직원의 질문에 내 말로 답해 보세요</AppText>

      <FlatList
        ref={listRef}
        style={styles.list}
        contentContainerStyle={styles.listContent}
        data={messages}
        keyExtractor={(m) => m.id}
        renderItem={({ item }) => <ChatBubble who={item.who} text={item.text} />}
        ListFooterComponent={sending ? <ChatBubble who="npc" text="…" /> : undefined}
        onContentSizeChange={() => listRef.current?.scrollToEnd({ animated: true })}
        onLayout={() => listRef.current?.scrollToEnd({ animated: false })} // 아래 영역 크기가 바뀔 때
      />

      {finished ? (
        <View style={styles.bottom}>
          <PrimaryButton label="마치기" onPress={() => onFinish(messages)} />
        </View>
      ) : (
        <View style={styles.bottom}>
          {hint !== null && <HintCard text={hint} pulse={hintPulse} />}
          {error && (
            <View style={styles.errorBox}>
              <AppText style={styles.errorText}>{ERROR_TEXT}</AppText>
              <PrimaryButton label="다시 보내기" onPress={handleRetry} />
            </View>
          )}
          {voiceEnabled && !textOpen && (
            <View style={styles.voiceArea}>
              {!error && <VoiceStatus state={voiceState} />}
              <MicButton
                recording={recording}
                disabled={sending || error || transcribing || (npcSpeaking && !recording)}
                onPress={handleMicPress}
              />
            </View>
          )}
          {textOpen && notice === 'denied' && <VoiceStatus state="denied" />}
          {showInput && (
            <View style={styles.inputRow}>
              <TextInput
                style={[styles.input, fontsReady && { fontFamily: fontFamilyFor('400') }]}
                value={input}
                onChangeText={handleChangeText}
                placeholder="답 입력"
                placeholderTextColor={colors.textMuted}
                editable={!blocked}
              />
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="보내기"
                disabled={blocked}
                onPress={() => send(input)}
                style={({ pressed }) => [
                  styles.sendButton,
                  pressed && styles.sendPressed,
                  blocked && styles.sendDisabled,
                ]}
              >
                <AppText style={styles.sendIcon}>➤</AppText>
              </Pressable>
            </View>
          )}
          <View style={styles.actionRow}>
            <View style={[styles.dontKnow, voiceEnabled && styles.dontKnowWide]}>
              <PrimaryButton
                label={DONT_KNOW_TEXT}
                variant="secondary"
                disabled={blocked}
                onPress={() => send('')}
              />
            </View>
            {voiceEnabled && (
              <Pressable
                accessibilityRole="button"
                disabled={recording || transcribing}
                onPress={toggleText}
                style={[styles.textToggle, (recording || transcribing) && styles.sendDisabled]}
              >
                <AppText style={styles.textToggleText}>
                  {textOpen ? '말로 답하기' : '글자로 답하기'}
                </AppText>
              </Pressable>
            )}
          </View>
        </View>
      )}
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: spacing.md,
  },
  backButton: { width: 52, minHeight: 52, justifyContent: 'center' },
  speakerText: { fontSize: 26, textAlign: 'right' },
  backText: { fontSize: 36, fontWeight: '700', color: colors.primary },
  headerTitle: {
    flex: 1,
    textAlign: 'center',
    fontSize: fontSize.button,
    fontWeight: '800',
    color: colors.title,
  },
  situationRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    marginHorizontal: spacing.md,
  },
  situationChip: {
    paddingVertical: 4,
    paddingHorizontal: spacing.sm,
    backgroundColor: colors.softBlue,
    borderRadius: size.radiusPill,
  },
  situationChipText: { fontSize: 14, fontWeight: '700', color: colors.primary },
  situationTitle: { flex: 1, fontSize: 16, fontWeight: '700', color: colors.title },
  guide: {
    marginHorizontal: spacing.md,
    marginTop: spacing.sm,
    paddingBottom: spacing.sm,
    fontSize: fontSize.small,
    color: colors.textMuted,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
  },
  list: { flex: 1 },
  listContent: { padding: spacing.md },
  bottom: { padding: spacing.md, paddingBottom: spacing.lg },
  errorBox: { gap: spacing.sm, marginBottom: spacing.sm },
  errorText: { fontSize: fontSize.body, color: colors.text, textAlign: 'center' },
  voiceArea: { gap: 4, marginBottom: spacing.sm },
  inputRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm, marginBottom: spacing.sm },
  input: {
    flex: 1,
    minWidth: 0, // 웹: 좁은 화면에서 입력창이 줄어들어야 보내기 버튼이 밀리지 않는다
    minHeight: size.buttonHeight,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: size.radiusControl,
    paddingHorizontal: spacing.md,
    fontSize: fontSize.body,
    color: colors.text,
  },
  sendButton: {
    width: size.buttonHeight,
    height: size.buttonHeight,
    borderRadius: size.radiusControl,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
  sendPressed: { backgroundColor: colors.primaryPressed },
  sendDisabled: { opacity: 0.5 },
  sendIcon: { fontSize: 22, color: colors.onPrimary },
  actionRow: { flexDirection: 'row', justifyContent: 'center', alignItems: 'center', gap: spacing.sm },
  dontKnow: { minWidth: 220 },
  dontKnowWide: { flex: 1, minWidth: 0 },
  textToggle: { minHeight: size.buttonHeight, justifyContent: 'center', paddingHorizontal: spacing.xs },
  textToggleText: { fontSize: fontSize.small, color: colors.textSub, textDecorationLine: 'underline' },
});
