// 가짜 클라이언트 — 서버 없이 화면을 만들기 위한 대역 (plan.md 6-6, R6).
// 진짜 서버(4-2)와 같은 모양의 함수를 제공하고, 주민센터 시나리오 흐름을 흉내 낸다.
// 출처: scenarios/community_center_certificate.yaml (성욱 v0, version "0.2")
// 임시: 아래 대사·힌트·정답 표현은 그 파일에서 옮긴 사본이다. 진짜 시나리오는 서버의 YAML이 가진다.
// 임시: 채점은 "정답 표현이 글자 그대로 들어 있는가"만 본다. 형태소 분석 · 부정 처리(4-4)는 진짜 엔진의 일이라,
//       가짜의 정답 표현은 글자 비교에 맞게 고쳐 두었다 (예: 가리 → 가려).
// 임시: 돌발질문을 seed로 고르는 방법이 서버와 달라서, 같은 seed라도 서버와 다른 질문이 나올 수 있다.
//
// 흉내 내는 동작 (ADR-004)
//   - 힌트 단계: 첫 연습은 모범 문장(3), hint_choice가 오면 그 단계로 회기 내내 고정
//   - 되묻기: 빈 말 · "네?" · "뭐라고요?" 같은 말 → 실패로 세지 않고 쉬운 말
//     양자택일 질문에서는 질문 낱말을 되묻는 말("표시요?")도 되묻기 (정답 표현이 들어 있어도).
//     단 부탁 · 허락 구하기("가려 주시겠어요?" · "가려도 돼요?")는 고른 답
//   - 실패: 같은 말 다시 → 다른 표현 → 쉬운 말, 통과 못 한 턴이 4번이면 직원이 정리하고 다음으로
//   - 돌발질문: 연습용 3개 중 2개를 seed로 골라 파일 순서대로. 평가용은 mode=evaluation에서만
//
// 이 파일은 타입만 import 한다(import type). 그래서 Node에서도 그대로 실행해볼 수 있다.

import type { ApiClient, ApiErrorDetail } from './apiClient';
import type {
  CreateSessionRequest,
  HintStage,
  NpcStyle,
  Outcome,
  ScenarioInfo,
  SessionMode,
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

// ---- 임시 시나리오 (주민센터: 4장면 + 한 회기에 돌발질문 2개) ----

interface FakeHints {
  model: string; // 모범 문장 (단계 3)
  blank: string; // 빈칸 문장 (단계 2)
  keyword: string; // 핵심 단어 (단계 1)
}

interface FakeQuestion {
  id: string; // 돌발질문 id (기본 질문은 장면 ID)
  slots: string[][]; // 채워야 할 정보 목록 → 각 정보마다 인정 표현들 (임시: 글자 비교용)
  hints: FakeHints | null; // 종료 장면에는 없다
  fallbackText: string; // 처음 묻는 말 (창구 말투)
  retryTexts: string[]; // 다른 표현
  easyText: string; // 쉬운 말
  wrapText: string; // 정리하고 넘어가는 말
  probe?: boolean; // 평가용 질문
  form?: 'choice'; // 둘 중 하나를 고르는 질문 (없으면 자기 말로 답하는 질문)
}

interface FakeNode extends FakeQuestion {
  next?: string;
  terminal?: boolean;
  curveballs?: FakeQuestion[];
  curveballCount?: number; // 한 회기에 묻는 돌발질문 수
}

const FAKE_SCENARIO_ID = 'community_center_certificate';
const FAKE_SCENARIO_TITLE = '주민센터에서 주민등록등본 떼기'; // 임시
const FAKE_START = 'greeting';
const MAX_TRIES = 4; // 임시 (12장 Q12): 통과 못 한 턴이 이만큼이면 직원이 정리하고 넘어간다
const SEED_RANGE = 1_000_000;

// 보이게 할지 고르는 대답 (뒷자리 · 세대원 이름 · 세대원 뒷자리)
const SHOW_OR_HIDE = [
  '나오게', '나와', '보이게', '포함', '넣어', '표시', '필요', '안나오', '안보이', '가려', '가릴',
  '덮어', '빼', '뺄', '지워', '없이', '안해', '안넣', '괜찮', '됐어요', '상관없', '아무거나',
];

const FAKE_NODES: Record<string, FakeNode> = {
  greeting: {
    id: 'greeting',
    slots: [['등본']],
    hints: {
      model: "무슨 일로 왔는지 묻는 말이에요. '등본 떼러 왔어요'라고 해 보세요",
      blank: "'___ 떼러 왔어요'라고 해 보세요 (___: 같이 사는 가족이 함께 나오는 서류)",
      keyword: '넣을 말: 등본',
    },
    fallbackText: '어떻게 오셨어요?',
    retryTexts: ['무슨 서류 떼러 오셨어요?', '등본 떼러 오셨어요, 초본 떼러 오셨어요?'],
    easyText: '무슨 일로 왔는지 여쭤본 거예요. 어떤 서류가 필요하세요?',
    wrapText: '등본 떼러 오신 걸로 도와드릴게요.',
    next: 'id_check',
  },
  id_check: {
    id: 'id_check',
    slots: [['신분증', '등록증', '면허증', '여권', '여기요', '여기있', '여깄', '드릴게요', '드릴께요']],
    hints: {
      model: "'여기 신분증이요'라고 해 보세요",
      blank: "'여기 ___이요'라고 해 보세요 (___: 얼굴 사진이 있는 주민등록증 같은 카드)",
      keyword: '넣을 말: 신분증',
    },
    fallbackText: '신분증 보여주시겠어요?',
    retryTexts: ['신분증 좀 주시겠어요?', '본인 확인할게요. 신분증 주세요.'],
    easyText: '신분증은 얼굴 사진이 있는 주민등록증이나 운전면허증이에요. 보여 주시겠어요?',
    wrapText: '네, 신분증 확인했습니다.',
    next: 'detail',
  },
  detail: {
    id: 'detail',
    slots: [['한통', '두통', '세통', '1통', '2통', '3통', '한장', '두장', '1장', '2장', '한부', '1부', '하나']],
    hints: {
      model: "'한 통이요'라고 해 보세요",
      blank: "'___ 통이요'라고 해 보세요 (___: 필요한 장 수)",
      keyword: '넣을 말: 한 통',
    },
    fallbackText: '몇 통 드릴까요?',
    retryTexts: ['몇 장 필요하세요?', '몇 부 떼 드릴까요?'],
    easyText: "'몇 통'은 몇 장이냐는 뜻이에요. 한 장 드릴까요, 두 장 드릴까요?",
    wrapText: '일단 한 통으로 해 드릴게요.',
    curveballCount: 2,
    curveballs: [
      {
        id: 'submit_to',
        slots: [['회사', '직장', '가게', '알바', '취업', '면접', '학교', '대학', '학원', '은행', '대출',
          '통장', '보험', '병원', '장학금', '부동산', '집주인', '계약', '군대', '구청', '시청', '센터',
          '복지', '기관', '공단']],
        hints: {
          model: "등본을 어디에 낼 건지 묻는 말이에요. '회사에 낼 거예요'라고 해 보세요",
          blank: "'___에 낼 거예요'라고 해 보세요 (___: 일하러 가는 곳)",
          keyword: '넣을 말: 낼 곳 (회사, 학교, 은행 등)',
        },
        fallbackText: '어디 제출하실 거예요?',
        retryTexts: ['어디에 내실 서류예요?', '제출하실 곳이 어디세요?'],
        easyText: '이 등본을 어디에 내실 건지 여쭤본 거예요. 회사나 학교 같은 곳이요.',
        wrapText: '낼 곳은 나중에 정하셔도 돼요.',
      },
      {
        id: 'rrn_back',
        form: 'choice',
        slots: [SHOW_OR_HIDE],
        hints: {
          model: "주민번호 뒤 7자리를 보이게 할지 묻는 말이에요. '안 나오게 해 주세요'라고 해 보세요",
          blank: "'안 ___ 해 주세요'라고 해 보세요 (___: 보이게)",
          keyword: '넣을 말: 나오게 또는 안 나오게',
        },
        fallbackText: '주민번호 뒷자리 나오게 해 드릴까요, 안 나오게 해 드릴까요?',
        retryTexts: ['뒷자리 보이게 할까요, 가릴까요?', '주민번호 뒷자리 표시해 드릴까요, 안 해 드릴까요?'],
        easyText: '뒷자리는 주민번호 뒤 7자리예요. 등본에 보이게 할까요, 안 보이게 할까요?',
        wrapText: '뒷자리는 안 나오게 해 드릴게요.',
      },
      {
        id: 'others_names',
        form: 'choice',
        slots: [SHOW_OR_HIDE],
        hints: {
          model: "같이 사는 가족 이름도 보이게 할지 묻는 말이에요. '이름은 빼 주세요'라고 해 보세요",
          blank: "'이름은 ___ 주세요'라고 해 보세요 (___: 안 나오게 덜어 내 달라는 말)",
          keyword: '넣을 말: 나오게 또는 빼',
        },
        fallbackText: '다른 세대원 이름도 나오게 해 드릴까요, 빼 드릴까요?',
        retryTexts: ['가족분들 이름도 넣어 드릴까요, 뺄까요?', '세대원 이름 표시해 드릴까요, 안 해 드릴까요?'],
        easyText: '세대원은 같이 사는 가족이에요. 가족 이름도 보이게 할까요, 안 보이게 할까요?',
        wrapText: '가족 이름은 빼고 해 드릴게요.',
      },
      {
        id: 'rrn_back_family',
        probe: true,
        form: 'choice',
        slots: [SHOW_OR_HIDE],
        hints: {
          model: "같이 사는 가족의 주민번호 뒤 7자리를 보이게 할지 묻는 말이에요. '가려 주세요'라고 해 보세요",
          blank: "'___ 주세요'라고 해 보세요 (___: 안 보이게 덮어 달라는 말)",
          keyword: '넣을 말: 표시 또는 가려',
        },
        fallbackText: '세대원 주민번호 뒷자리도 표시해 드릴까요, 가려 드릴까요?',
        retryTexts: ['가족분들 뒷자리도 보이게 할까요, 가릴까요?'],
        easyText: '세대원은 같이 사는 가족이에요. 가족 주민번호 뒤 7자리도 보이게 할까요, 안 보이게 할까요?',
        wrapText: '가족 뒷자리는 가려 드릴게요.',
      },
    ],
    next: 'done',
  },
  done: {
    id: 'done',
    slots: [],
    hints: null,
    fallbackText: '네, 여기 등본 나왔습니다. 안녕히 가세요.',
    retryTexts: [],
    easyText: '',
    wrapText: '',
    terminal: true,
  },
};

// 되묻기로 보는 말 (임시: 서버 config/scorer.yaml을 글자 비교용으로 옮김)
const CLARIFY_WORDS = [
  '모르', '몰라', '무슨뜻', '무슨말', '뭐예요', '뭐에요', '뭐죠', '뭔지', '뭐라고', '뭐라구',
  '다시말', '다시한', '한번더', '천천히', '이해가안', '이해안', '못들었', '안들려', '안들리',
  '못알아듣', '알아듣지못', '어렵', '어려워',
];
const PARDON = /^\s*(네|예|응|뭐|뭐요|네에|어떻게요|다시요)\s*[?？]+\s*$/;

// ---- 세션 상태 ----

interface FakeSession {
  nodeId: string;
  phase: 'main' | 'curveball';
  curveballIndex: number;
  curveballs: Record<string, FakeQuestion[]>; // 장면마다 이번 회기에 묻는 돌발질문
  hintStage: HintStage; // 회기 내내 고정
  seed: number;
  retryCount: number; // 실패 횟수 (되묻기는 세지 않는다)
  tries: number; // 통과 못 한 턴 수 (실패 + 되묻기)
  easy: boolean; // 쉬운 말로 바꿨는가 (이 질문 동안 유지)
  lastSaid: string; // 이 질문을 마지막으로 물은 말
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
  return text.replace(/[\s.,!?？'"~]/g, '');
}

// 임시: seed로 정하는 순서값 (FNV-1a). 서버는 sha256을 쓴다
function rank(...parts: (string | number)[]): number {
  let h = 0x811c9dc5;
  for (const ch of parts.join(':')) {
    h ^= ch.charCodeAt(0);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h;
}

function planCurveballs(seed: number, mode: SessionMode): Record<string, FakeQuestion[]> {
  const plan: Record<string, FakeQuestion[]> = {};
  for (const [nodeId, node] of Object.entries(FAKE_NODES)) {
    if (!node.curveballs) continue;
    const probes = node.curveballs.filter((q) => q.probe);
    const practice = node.curveballs.filter((q) => !q.probe);
    if (mode === 'evaluation' && probes.length > 0) {
      plan[nodeId] = probes;
      continue;
    }
    const count = node.curveballCount ?? practice.length;
    const picked = new Set(
      [...practice]
        .sort((a, b) => rank(seed, nodeId, a.id) - rank(seed, nodeId, b.id))
        .slice(0, count)
        .map((q) => q.id),
    );
    plan[nodeId] = practice.filter((q) => picked.has(q.id)); // 파일에 적힌 순서대로
  }
  return plan;
}

// 지금 사용자가 답해야 하는 질문 (장면의 기본 질문 또는 진행 중인 돌발질문)
function currentQuestion(session: FakeSession): FakeQuestion {
  if (session.phase === 'curveball') {
    return session.curveballs[session.nodeId][session.curveballIndex];
  }
  return FAKE_NODES[session.nodeId];
}

// 지금 위치의 질문과 함께 보여줄 힌트. 종료했거나 단계가 0이면 null
function hintFor(session: FakeSession): string | null {
  const hints = currentQuestion(session).hints;
  if (session.finished || hints === null) return null;
  const byStage: Record<HintStage, string | null> = {
    3: hints.model,
    2: hints.blank,
    1: hints.keyword,
    0: null,
  };
  return byStage[session.hintStage];
}

// 현재 질문의 정보를 모두 채웠는가. 빈 입력은 채점하지 않는다
function isPassed(question: FakeQuestion, userText: string): boolean {
  const spoken = normalize(userText);
  if (spoken === '') return false;
  return question.slots.every((expressions) =>
    expressions.some((expression) => spoken.includes(normalize(expression))),
  );
}

function asksBack(userText: string): boolean {
  if (userText.trim() === '' || PARDON.test(userText)) return true;
  const spoken = normalize(userText);
  return CLARIFY_WORDS.some((word) => spoken.includes(word));
}

// 부탁 · 허락 구하기인가 ("가려 주시겠어요?" · "빼 줄래요?" · "가려도 돼요?").
// 실제 창구라면 직원이 그대로 해 줄 말이라 물음표로 끝나도 고른 답이다 (서버는 형태소로 본다)
const REQUEST = /(주|줘|줄|주실|주시)[^\s]*\s*[?？]?\s*$|주실\s*수|도\s*(돼|되|될)/;

function isRequest(userText: string): boolean {
  return REQUEST.test(userText.trim());
}

// 다음 질문으로 간다. 질문마다의 상태는 처음으로
function nextQuestion(session: FakeSession): void {
  session.retryCount = 0;
  session.tries = 0;
  session.easy = false;
  const node = FAKE_NODES[session.nodeId];
  const items = session.curveballs[session.nodeId] ?? [];
  if (session.phase === 'main' && items.length > 0) {
    session.phase = 'curveball';
    session.curveballIndex = 0;
  } else if (session.phase === 'curveball' && session.curveballIndex + 1 < items.length) {
    session.curveballIndex += 1;
  } else {
    session.nodeId = node.next as string;
    session.phase = 'main';
    session.curveballIndex = 0;
    if (FAKE_NODES[session.nodeId].terminal) session.finished = true;
  }
}

function questionKey(session: FakeSession, question: FakeQuestion): string {
  return session.phase === 'curveball' ? `${session.nodeId}#${question.id}` : session.nodeId;
}

// ---- 서버와 같은 모양의 함수 ----

async function listScenarios(): Promise<ScenarioInfo[]> {
  // 실제 서버처럼 '_'로 시작하는 시나리오는 빼고, scenario_id 오름차순
  return [{ scenario_id: FAKE_SCENARIO_ID, title: FAKE_SCENARIO_TITLE }];
}

async function createSession(req: CreateSessionRequest): Promise<StartResult> {
  const choice = req.hint_choice ?? null;
  const seedOk = req.seed == null || (Number.isInteger(req.seed) && req.seed >= 0);
  if ((choice !== null && ![0, 1, 2, 3].includes(choice)) || !seedOk) {
    throw new ApiError(422, 'validation_error');
  }
  if (req.scenario_id !== FAKE_SCENARIO_ID) {
    throw new ApiError(404, 'scenario_not_found');
  }
  const mode = req.mode ?? 'practice';
  const seed = req.seed ?? Math.floor(Math.random() * SEED_RANGE);
  // 첫 연습은 모범 문장. 평가 회기는 고른 단계가 없으면 힌트 없음 (임시, Q14)
  const defaultStage: HintStage = mode === 'evaluation' ? 0 : 3;
  const sessionId = newSessionId();
  const session: FakeSession = {
    nodeId: FAKE_START,
    phase: 'main',
    curveballIndex: 0,
    curveballs: planCurveballs(seed, mode),
    hintStage: choice ?? defaultStage,
    seed,
    retryCount: 0,
    tries: 0,
    easy: false,
    lastSaid: FAKE_NODES[FAKE_START].fallbackText,
    finished: false,
  };
  sessions.set(sessionId, session);
  return {
    session_id: sessionId,
    node_id: FAKE_START,
    npc_text: session.lastSaid,
    hint: hintFor(session),
    hint_stage: session.hintStage,
    seed,
    used_fallback: true, // 가짜는 미리 쓴 대사만 쓴다
  };
}

async function sendTurn(sessionId: string, req: TurnRequest): Promise<TurnResult> {
  const session = sessions.get(sessionId);
  if (!session) throw new ApiError(404, 'session_not_found');
  if (session.finished) throw new ApiError(409, 'session_finished');

  const question = currentQuestion(session);
  // 양자택일 질문은 직원이 두 갈래 낱말을 먼저 말해 준다. 그 낱말을 되묻는 말은 대답이 아니다 (4-4 규칙 6).
  // 부탁 · 허락 구하기는 물음표로 끝나도 고른 답이다
  const echoesOptions =
    question.form === 'choice' &&
    (asksBack(req.user_text) ||
      (/[?？]\s*$/.test(req.user_text) && !isRequest(req.user_text)));
  const passed = isPassed(question, req.user_text) && !echoesOptions;
  const askedBack = !passed && (echoesOptions || asksBack(req.user_text));
  let outcome: Outcome;
  let style: NpcStyle = 'counter';
  let step = 0;
  let said: string;

  if (passed) {
    outcome = 'pass';
    nextQuestion(session);
    said = currentQuestion(session).fallbackText;
    session.lastSaid = said;
  } else {
    session.tries += 1;
    if (!askedBack) session.retryCount += 1;
    if (session.tries >= MAX_TRIES) {
      // 같은 질문에서 맴돌지 않게 직원이 정리하고 다음 질문으로 넘어간다
      outcome = 'wrap';
      nextQuestion(session);
      session.lastSaid = currentQuestion(session).fallbackText;
      said = `${question.wrapText} ${session.lastSaid}`;
    } else if (askedBack) {
      // 되묻기는 실패가 아니다. 쉬운 말로 다시 말하고 이 질문 동안 쉬운 말을 유지한다
      outcome = 'clarify';
      step = 3;
      style = 'easy';
      session.easy = true;
      said = question.easyText;
      session.lastSaid = said;
    } else {
      outcome = 'fail';
      step = session.easy ? 3 : Math.min(session.retryCount, 3); // 1 같은 말 · 2 다른 표현 · 3 쉬운 말
      if (step === 3) {
        session.easy = true;
        style = 'easy';
        said = question.easyText;
      } else if (step === 1) {
        said = session.lastSaid; // 음성 단계에서는 천천히 읽는다
      } else {
        const texts = question.retryTexts;
        said = texts[rank(session.seed, questionKey(session, question), 'retry') % texts.length];
      }
      session.lastSaid = said;
    }
  }

  return {
    node_id: session.nodeId,
    npc_text: said, // 힌트는 섞지 않는다 (D14)
    passed,
    hint: hintFor(session),
    retry_count: session.retryCount,
    finished: session.finished,
    used_fallback: true,
    outcome,
    npc_style: style,
    retry_step: step,
  };
}

export const fakeClient: ApiClient = { listScenarios, createSession, sendTurn };
