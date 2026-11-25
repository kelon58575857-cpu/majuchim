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
  hints: string[]; // 실패할 때마다 순서대로 (임시)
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
    hints: ['어떤 서류가 필요한지 말해보세요', "'등본 떼러 왔어요'라고 말해보세요"],
    fallbackText: '어떤 일로 오셨어요?',
    next: 'id_check',
  },
  id_check: {
    intent: '신분증을 보여달라고 한다',
    slots: [['신분증', '주민등록증', '운전면허증', '여기요', '여기 있어요']],
    hints: ['신분증을 보여주면 돼요', "'여기 신분증이요'라고 말해보세요"],
    fallbackText: '신분증 보여주시겠어요?',
    next: 'detail',
  },
  detail: {
    intent: '몇 통이 필요한지 묻는다',
    slots: [['한 통', '1통', '한 장', '두 통', '2통']],
    hints: ['필요한 개수를 말해보세요', "'한 통이요'라고 말해보세요"],
    fallbackText: '몇 통 필요하세요?',
    curveballs: [
      {
        intent: '세대원 정보를 포함할지 묻는다',
        slots: [['넣어주세요', '포함', '빼주세요', '빼고', '괜찮아요']],
        hints: ['넣을지 뺄지 말해보세요', "'빼주세요'라고 말해보세요"],
        fallbackText: '세대원 정보도 넣어드릴까요?',
      },
      {
        intent: '무인발급기 이용을 권한다',
        slots: [['네', '좋아요', '그냥 여기서', '아니요', '괜찮아요']],
        hints: ['좋은지 싫은지 말해보세요', "'그냥 여기서 할게요'라고 말해보세요"],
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
  nodeId: string;
  phase: 'main' | 'curveball';
  curveballIndex: number;
  retryCount: number;
  finished: boolean;
}

const sessions = new Map<string, FakeSession>();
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
  sessions.set(sessionId, {
    scenarioId: req.scenario_id,
    nodeId: FAKE_START,
    phase: 'main',
    curveballIndex: 0,
    retryCount: 0,
    finished: false,
  });
  return {
    session_id: sessionId,
    node_id: FAKE_START,
    npc_text: FAKE_NODES[FAKE_START].fallbackText,
    used_fallback: true, // 가짜는 미리 쓴 대사만 쓴다
  };
}

async function sendTurn(sessionId: string, req: TurnRequest): Promise<TurnResult> {
  const session = sessions.get(sessionId);
  if (!session) throw new ApiError(404, 'session_not_found');
  if (session.finished) throw new ApiError(409, 'session_finished');

  const question = currentQuestion(session);

  if (!isPassed(question, req.user_text)) {
    // 실패: 위치는 그대로, 재시도 +1, 힌트 단계 +1 (다 쓰면 마지막 힌트 반복 — 12장 Q3 임시)
    session.retryCount += 1;
    const hintLevel = Math.min(session.retryCount, question.hints.length);
    return {
      node_id: session.nodeId,
      npc_text: question.fallbackText, // 같은 질문을 다시 묻는다. 힌트는 섞지 않는다 (D14)
      passed: false,
      hint: question.hints[hintLevel - 1],
      retry_count: session.retryCount,
      finished: false,
      used_fallback: true,
    };
  }

  // 통과: 다음 위치로 이동 (4-4 3번)
  session.retryCount = 0;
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

  return {
    node_id: session.nodeId,
    npc_text: currentQuestion(session).fallbackText,
    passed: true,
    hint: null,
    retry_count: 0,
    finished: session.finished,
    used_fallback: true,
  };
}

export const fakeClient: ApiClient = { listScenarios, createSession, sendTurn };
