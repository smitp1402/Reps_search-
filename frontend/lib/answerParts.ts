// Split answer text into plain text and citation markers like [1].
// The page renders markers as small links; everything else stays plain text.

export type AnswerPart =
  { kind: "text"; text: string } | { kind: "citation"; index: number };

const MARKER = /\[(\d+)\]/g;

export function splitAnswer(text: string): AnswerPart[] {
  const parts: AnswerPart[] = [];
  let position = 0;
  for (const match of text.matchAll(MARKER)) {
    const start = match.index;
    if (start > position) {
      parts.push({ kind: "text", text: text.slice(position, start) });
    }
    parts.push({ kind: "citation", index: Number(match[1]) });
    position = start + match[0].length;
  }
  if (position < text.length) {
    parts.push({ kind: "text", text: text.slice(position) });
  }
  return parts;
}
