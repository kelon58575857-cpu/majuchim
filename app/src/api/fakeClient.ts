// 가짜 클라이언트 — 서버 없이 화면을 만들기 위한 대역 (plan.md 6-6, R6).
// 진짜 서버(4-2)와 같은 모양의 함수를 제공하고, 주민센터 시나리오 흐름을 흉내 낸다.
// 출처: 시나리오 파일 (d09466f, scenarios/community_center_certificate.yaml)
// 임시: 그 파일 자체가 plan.md 4-3 예시를 옮긴 임시본이다. 성욱의 시나리오 v0가 올라오면 아래 값을 다시 맞춘다.
// 임시: 아래 대사·힌트·정답 표현은 임시 문구다. 진짜 시나리오는 서버의 YAML이 가진다.
// 임시: 채점은 "정답 표현이 들어 있는가"만 본다. 부정 처리(4-4)는 진짜 엔진의 일이다.
//
// 이 파일은 타입만 import 한다(import type). 그래서 Node에서도 그대로 실행해볼 수 있다.

import type { ApiClient, ApiErrorDetail } from './apiClient';
import type {
  CreateSessionRequest,
  ScenarioInfo,
  StartResult,
  TurnRequest,
  TurnResult,
} from './types';

// 진짜 서버가 실패 응답을 줄 때와 같은 모양의 오류 (404 · 409 · 422)
export class ApiError extends Error {
  status: number;
  detail: ApiErrorDetail;

  constructor(status: number, detail: ApiErrorDetail) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

// ---- 임시 시나리오 (주민센터: 4장면 + 돌발질문 2개) ----

interface FakeQuestion {
  intent: string; // 참고용 (임시)
  slots: string[][]; // 채워야 할 정보 목록 → 각 정보마다 인정 표현들 (임시)
  hints: string[]; // 뒤로 갈수록 구체적. 마지막이 모범 문장 (임시)
  fallbackText: string; // 직원 대사 (임시)
}

interface FakeNode extends FakeQuestion {
  next?: string;
  terminal?: boolean;
  curveballs?: FakeQuestion[];
}

const FAKE_SCENARIO_ID = 'community_center_certificate';

const FAKE_SCENARIO_TITLE = '주민센터에서 주민등록등본 떼기'; // 임시

const FAKE_START = 'greeting';

const FAKE_NODES: Record<string, FakeNode> = {
  greeting: {
    intent: '방문 목적을 묻는다',
    slots: [['등본', '주민등록등본', '주민등록 등본', '주소 나오는 서류']],
    hints: ['핵심 단어: 등본', "'등본 떼러 왔어요'라고 말해보세요"],
    fallbackText: '어떤 일로 오셨어요?',
    next: 'id_check',
  },
  id_check: {
    intent: '신분증을 보여달라고 한다',
    slots: [['신분증', '주민등록증', '운전면허증', '여기요', '여기 있어요']],
    hints: ['핵심 단어: 신분증', "'여기 신분증이요'라고 말해보세요"],
    fallbackText: '신분증 보여주시겠어요?',
    next: 'detail',
  },
  detail: {
    intent: '몇 통이 필요한지 묻는다',
    slots: [['한 통', '1통', '한 장', '두 통', '2통']],
    hints: ['핵심 단어: 한 통', "'한 통이요'라고 말해보세요"],
    fallbackText: '몇 통 필요하세요?',
    curveballs: [
      {
        intent: '세대원 정보를 포함할지 묻는다',
        slots: [['넣어주세요', '포함', '빼주세요', '빼고', '괜찮아요']],
        hints: ['핵심 단어: 넣어주세요 · 빼주세요', "'빼주세요'라고 말해보세요"],
        fallbackText: '세대원 정보도 넣어드릴까요?',
      },
      {
        intent: '무인발급기 이용을 권한다',
        slots: [['네', '좋아요', '그냥 여기서', '아니요', '괜찮아요']],
        hints: ['핵심 단어: 네 · 그냥 여기서', "'그냥 여기서 할게요'라고 말해보세요"],
        fallbackText: '무인발급기로 하시면 더 빨라요. 그쪽으로 안내해드릴까요?',
      },
    ],
    next: 'done',
  },
  done: {
    intent: '발급을 마치고 인사한다',
    slots: [],
    hints: [],
    fallbackText: '여기 있습니다. 안녕히 가세요.',
    terminal: true,
  },
};

// ---- 세션 상태 (4-4의 상태 표 중 필요한 것만) ----

interface FakeSession {
  scenarioId: string;
  participantCode: string | null;
  nodeId: string;
  phase: 'main' | 'curveball';
  curveballIndex: number;
  retryCount: number;
  progress: Map<string, Progress>; // 질문(장면 의도)별 힌트 단계 (4-4 힌트 페이딩)
  finished: boolean;
}

const sessions = new Map<string, FakeSession>();

// ---- 힌트 페이딩 (4-4 · 4-8, ADR-003) ----
// 힌트 단계는 질문(장면 의도)마다 따로 관리한다. 표현이 바뀌어도 같은 의도면 같은 단계.
// 처음엔 모범 문장 → 연속 2번 통과하면 핵심 단어 → 또 2번이면 힌트 없음. 실패하면 한 단계 늘린다 (임시, Q3).
// 서버처럼 참여자 코드가 있을 때만 단계를 기억해 다음 연습에서 이어간다 (가짜는 앱을 끄면 사라진다).
const HINT_FADE_AFTER = 2; // 임시 (12장 Q3)

interface Progress {
  hintStage: number; // 0 = 힌트 없음, 힌트 개수 = 모범 문장
  correctStreak: number; // 지금 단계에서 연속으로 통과한 횟수
}

// 참여자|시나리오 → (질문 키 → 단계)
const savedProgress = new Map<string, Map<string, Progress>>();

function participantKey(session: FakeSession): string | null {
  return session.participantCode ? `${session.participantCode}|${session.scenarioId}` : null;
}

// 질문 키: 기본 질문은 장면 ID, 돌발질문은 '장면ID#번호' (서버와 같은 규칙)
function questionKey(session: FakeSession): string {
  return session.phase === 'curveball'
    ? `${session.nodeId}#${session.curveballIndex}`
    : session.nodeId;
}

function progressOf(session: FakeSession): Progress {
  const key = questionKey(session);
  let progress = session.progress.get(key);
  if (!progress) {
    progress = { hintStage: currentQuestion(session).hints.length, correctStreak: 0 }; // 처음엔 모범 문장
    session.progress.set(key, progress);
  }
  return progress;
}

function saveProgress(session: FakeSession): void {
  const key = participantKey(session);
  if (key) savedProgress.set(key, new Map(session.progress));
}

// 지금 위치의 질문과 함께 보여줄 힌트. 종료했거나 단계가 0이면 null
function hintFor(session: FakeSession): string | null {
  if (session.finished) return null;
  const hints = currentQuestion(session).hints;
  const level = Math.min(progressOf(session).hintStage, hints.length);
  return level > 0 ? hints[level - 1] : null;
}
let sessionCounter = 0;

// 임시: 새 라이브러리 없이 만드는 간단한 세션 ID (진짜는 서버가 uuid4로 만든다)
function newSessionId(): string {
  sessionCounter += 1;
  return `fake-${sessionCounter}-${Date.now().toString(36)}`;
}

// 문장부호와 공백을 지워 비교한다 (임시: 진짜 정규화는 서버의 형태소 분석)
function normalize(text: string): string {
  return text.replace(/[\s.,!?'"~]/g, '');
}

// 현재 질문의 정보를 모두 채웠는가. 빈 입력·공백만 있는 입력은 채점 없이 실패 (ADR-001 #4).
function isPassed(question: FakeQuestion, userText: string): boolean {
  const spoken = normalize(userText);
  if (spoken === '') return false;
  return question.slots.every((expressions) =>
    expressions.some((expression) => spoken.includes(normalize(expression))),
  );
}

// 지금 사용자가 답해야 하는 질문 (장면의 기본 질문 또는 진행 중인 돌발질문)
function currentQuestion(session: FakeSession): FakeQuestion {
  const node = FAKE_NODES[session.nodeId];
  if (session.phase === 'curveball' && node.curveballs) {
    return node.curveballs[session.curveballIndex];
  }
  return node;
}

// ---- 서버와 같은 모양의 함수 ----

async function listScenarios(): Promise<ScenarioInfo[]> {
  // 실제 서버처럼 '_'로 시작하는 시나리오는 빼고, scenario_id 오름차순
  return [{ scenario_id: FAKE_SCENARIO_ID, title: FAKE_SCENARIO_TITLE }];
}

async function createSession(req: CreateSessionRequest): Promise<StartResult> {
  if (req.scenario_id !== FAKE_SCENARIO_ID) {
    throw new ApiError(404, 'scenario_not_found');
  }
  const sessionId = newSessionId();
  const session: FakeSession = {
    scenarioId: req.scenario_id,
    participantCode: req.participant_code ?? null,
    nodeId: FAKE_START,
    phase: 'main',
    curveballIndex: 0,
    retryCount: 0,
    progress: new Map(), // 저장된 단계가 없는 질문은 모범 문장부터
    finished: false,
  };
  const key = participantKey(session);
  const saved = key ? savedProgress.get(key) : undefined;
  if (saved) {
    saved.forEach((value, questionId) => session.progress.set(questionId, { ...value }));
  }
  sessions.set(sessionId, session);
  return {
    session_id: sessionId,
    node_id: FAKE_START,
    npc_text: FAKE_NODES[FAKE_START].fallbackText,
    hint: hintFor(session),
    used_fallback: true, // 가짜는 미리 쓴 대사만 쓴다
  };
}

async function sendTurn(sessionId: string, req: TurnRequest): Promise<TurnResult> {
  const session = sessions.get(sessionId);
  if (!session) throw new ApiError(404, 'session_not_found');
  if (session.finished) throw new ApiError(409, 'session_finished');

  const question = currentQuestion(session);
  const progress = progressOf(session);

  if (!isPassed(question, req.user_text)) {
    // 실패: 위치는 그대로, 재시도 +1, 이 질문의 힌트 단계 +1 (모범 문장에서는 그대로 — 12장 Q3 임시)
    session.retryCount += 1;
    progress.hintStage = Math.min(progress.hintStage + 1, question.hints.length);
    progress.correctStreak = 0;
    saveProgress(session);
    return {
      node_id: session.nodeId,
      npc_text: question.fallbackText, // 같은 질문을 다시 묻는다. 힌트는 섞지 않는다 (D14)
      passed: false,
      hint: hintFor(session),
      retry_count: session.retryCount,
      finished: false,
      used_fallback: true,
    };
  }

  // 통과: 연속 통과 횟수를 세고, 다음 위치로 이동 (4-4 3번)
  session.retryCount = 0;
  progress.correctStreak += 1;
  if (progress.correctStreak >= HINT_FADE_AFTER) {
    progress.hintStage = Math.max(progress.hintStage - 1, 0);
    progress.correctStreak = 0;
  }
  const node = FAKE_NODES[session.nodeId];
  if (session.phase === 'main' && node.curveballs && node.curveballs.length > 0) {
    session.phase = 'curveball';
    session.curveballIndex = 0;
  } else if (
    session.phase === 'curveball' &&
    node.curveballs &&
    session.curveballIndex + 1 < node.curveballs.length
  ) {
    session.curveballIndex += 1;
  } else {
    session.nodeId = node.next as string;
    session.phase = 'main';
    session.curveballIndex = 0;
    if (FAKE_NODES[session.nodeId].terminal) session.finished = true;
  }

  saveProgress(session);
  return {
    node_id: session.nodeId,
    npc_text: currentQuestion(session).fallbackText,
    passed: true,
    hint: hintFor(session),
    retry_count: 0,
    finished: session.finished,
    used_fallback: true,
  };
}

export const fakeClient: ApiClient = { listScenarios, createSession, sendTurn };
