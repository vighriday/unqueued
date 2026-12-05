import type { ClaimClause } from '../types/api';

/**
 * Client mirror of the server claim diff (backend/drafts.py `segment_body`).
 * It only powers the live meter in the studio; the server re-derives the
 * grounded clause bank on review and is the source of truth.
 */

const SENTENCE_SPLIT_RE = /(?<=[.!?])\s+|\n+/;
const CITATION_TAG_RE = /\[\d+\]/g;
const GREETING_RE = /^(hi|hello|hey|dear)\s+[^\s,.!?:;]+(\s+[^\s,.!?:;]+){0,2},$/i;
const SIGNOFF_LINES = new Set([
  'best,',
  'best regards,',
  'kind regards,',
  'warm regards,',
  'regards,',
  'thanks,',
  'thank you,',
  'many thanks,',
  'cheers,',
  'sincerely,',
]);
const SIGNATURE_NAME_RE = /^\p{L}[\p{L}\p{N}_'’.-]*(\s+\p{L}[\p{L}\p{N}_'’.-]*){0,4}$/u;

export interface BodySegment {
  text: string;
  structural: boolean;
}

export function normalizeClauseText(text: string): string {
  return text.replace(CITATION_TAG_RE, '').replace(/\s+/g, ' ').trim().toLowerCase();
}

export function splitSegments(text: string): string[] {
  return text
    .split(SENTENCE_SPLIT_RE)
    .map((s) => s.trim())
    .filter(Boolean);
}

export function segmentBody(body: string): BodySegment[] {
  const out: BodySegment[] = [];
  let afterSignoff = false;
  for (const raw of body.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line) continue;
    const norm = line.toLowerCase().replace(/\s+/g, ' ');
    if (GREETING_RE.test(norm) || SIGNOFF_LINES.has(norm)) {
      out.push({ text: line, structural: true });
      afterSignoff = SIGNOFF_LINES.has(norm);
      continue;
    }
    if (afterSignoff && SIGNATURE_NAME_RE.test(line)) {
      out.push({ text: line, structural: true });
      afterSignoff = false;
      continue;
    }
    afterSignoff = false;
    for (const seg of splitSegments(line)) out.push({ text: seg, structural: false });
  }
  return out;
}

export interface LiveClaimPreview {
  supported: number;
  edited: string[];
}

/** Count body segments that still match generated clauses vs. edited/new segments. */
export function previewClaimDiff(body: string, generated: ClaimClause[]): LiveClaimPreview {
  const bank = new Set<string>();
  for (const clause of generated) {
    for (const seg of splitSegments(clause.text)) bank.add(normalizeClauseText(seg));
  }
  let supported = 0;
  const edited: string[] = [];
  for (const seg of segmentBody(body)) {
    if (seg.structural) continue;
    const norm = normalizeClauseText(seg.text);
    if (!norm) continue;
    if (bank.has(norm)) supported += 1;
    else edited.push(seg.text);
  }
  return { supported, edited };
}
