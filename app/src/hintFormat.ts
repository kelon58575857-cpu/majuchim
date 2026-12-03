// 도움말(hint) 글자를 화면에서만 줄로 나눈다. 서버가 준 글자는 바꾸지 않는다 (4-2).
// 서버 hint 모양: [설명 문장.] '따라 할 문장'라고 해 보세요 [(___: 빈칸 풀이)]
//   - 3 모범 문장  "무슨 일로 왔는지 묻는 말이에요. '등본 떼러 왔어요'라고 해 보세요"
//   - 2 빈칸 문장  "'___ 떼러 왔어요'라고 해 보세요 (___: 같이 사는 가족이 함께 나오는 서류)"
//   - 1 핵심 단어  "넣을 말: 등본" (따옴표 없음 → 나누지 않는다)

export interface HintParts {
  lead: string | null; // 설명 문장 (따옴표 앞)
  quote: string; // 따라 할 문장 ('' 안, 따옴표 제외)
  tail: string; // 따옴표 바로 뒤 말 ("라고 해 보세요")
  note: string | null; // 빈칸 풀이 "(___: …)"
}

// 따라 할 문장이 이 글자 수를 넘으면 줄바꿈 안 되는 공백을 쓰지 않는다 (카드 밖으로 넘치는 것 방지)
export const MAX_GLUE_LENGTH = 20;

const NBSP = ' ';

// 따옴표 '가 정확히 한 쌍일 때만 나눈다. 아니면 null (호출하는 쪽이 글자 그대로 보여 준다).
export function splitHint(text: string): HintParts | null {
  if (text.split("'").length - 1 !== 2) return null;
  const open = text.indexOf("'");
  const close = text.lastIndexOf("'");
  const quote = text.slice(open + 1, close);
  if (quote.trim() === '') return null;

  const lead = text.slice(0, open).trim() || null;
  const rest = text.slice(close + 1);
  const p = rest.indexOf('(');
  const hasNote = p >= 0 && rest.trimEnd().endsWith(')');
  const tail = (hasNote ? rest.slice(0, p) : rest).trimEnd();
  const note = hasNote ? rest.slice(p).trim() : null;
  return { lead, quote, tail, note };
}

// 따라 할 문장 속 공백을 줄바꿈 안 되는 공백으로 바꾼다. 너무 길면 그대로 둔다.
export function glueQuote(quote: string): string {
  return quote.length > MAX_GLUE_LENGTH ? quote : quote.replace(/ /g, NBSP);
}
