import type { PendingExtractionItem } from '../types/api';

export const KNOWN_SKILLS = [
  'Python',
  'TypeScript',
  'JavaScript',
  'Rust',
  'Go',
  'Java',
  'FastAPI',
  'React',
  'Next.js',
  'Node.js',
  'PostgreSQL',
  'SQL',
  'Kubernetes',
  'Docker',
  'PyTorch',
  'LLMs',
  'Retrieval',
  'WebRTC',
  'Linux',
  'FinOps',
] as const;

export const INTEREST_KEYWORDS = [
  'fintech',
  'finops',
  'ai infrastructure',
  'developer tools',
  'voice ai',
  'distributed systems',
  'climate tech',
  'data engineering',
  'llmops',
  'payments',
] as const;

const INSTITUTION_REGEX =
  /\b(?:(?:IIT|IIIT|NIT|BITS)\s+[A-Z][A-Za-z]{2,24}|IISc(?:\s+(?:Bangalore|Bengaluru))?|Anna\s+University|Jadavpur\s+University|Delhi\s+Technological\s+University)\b/g;

function escapeRegex(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function findTokenIndex(text: string, token: string): number {
  const pattern = new RegExp(`(?:^|[^A-Za-z0-9_+#-])(${escapeRegex(token)})(?=$|[^A-Za-z0-9_+#-])`, 'i');
  const match = pattern.exec(text);
  if (!match) return -1;
  return match.index + match[0].length - match[1].length;
}

export function extractProposalsFromPages(
  pages: Array<{ page: number; text: string }>,
  prefix: 'ext' | 'paste' = 'ext',
  maxItems = 16,
): PendingExtractionItem[] {
  const proposals: PendingExtractionItem[] = [];
  const seen = new Set<string>();

  for (const { page, text } of pages) {
    for (const skill of KNOWN_SKILLS) {
      const idx = findTokenIndex(text, skill);
      const key = `skill:${skill.toLowerCase()}`;
      if (idx !== -1 && !seen.has(key)) {
        seen.add(key);
        const start = Math.max(0, idx - 28);
        const end = Math.min(text.length, idx + skill.length + 40);
        proposals.push({
          id: `${prefix}_sk_${proposals.length + 1}`,
          kind: 'skill',
          label: skill,
          excerpt: `"...${text.slice(start, end).replace(/\s+/g, ' ').trim()}..."`,
          page,
        });
      }
    }

    const instMatches = text.matchAll(INSTITUTION_REGEX);
    for (const m of instMatches) {
      const inst = m[0].replace(/\s+/g, ' ').trim();
      const key = `inst:${inst.toLowerCase()}`;
      if (inst && !seen.has(key)) {
        seen.add(key);
        const idx = m.index ?? 0;
        const start = Math.max(0, idx - 24);
        const end = Math.min(text.length, idx + inst.length + 36);
        proposals.push({
          id: `${prefix}_ed_${proposals.length + 1}`,
          kind: 'institution',
          label: inst,
          excerpt: `"...${text.slice(start, end).replace(/\s+/g, ' ').trim()}..."`,
          page,
        });
      }
    }

    for (const intr of INTEREST_KEYWORDS) {
      const idx = findTokenIndex(text, intr);
      const key = `int:${intr}`;
      if (idx !== -1 && !seen.has(key)) {
        seen.add(key);
        const start = Math.max(0, idx - 28);
        const end = Math.min(text.length, idx + intr.length + 40);
        proposals.push({
          id: `${prefix}_in_${proposals.length + 1}`,
          kind: 'interest',
          label: intr,
          excerpt: `"...${text.slice(start, end).replace(/\s+/g, ' ').trim()}..."`,
          page,
        });
      }
    }

    const lines = text.split(/\n|•|\u2022/);
    for (const rawLine of lines) {
      const line = rawLine.replace(/\s+/g, ' ').trim();
      if (
        line.length >= 24 &&
        line.length <= 240 &&
        /\b(built|engineered|developed|implemented|created|designed|architected)\b/i.test(line)
      ) {
        const key = `prj:${line.slice(0, 48).toLowerCase()}`;
        if (!seen.has(key) && proposals.filter((p) => p.kind === 'project').length < 4) {
          seen.add(key);
          const shortTitle = line.split(/[:\-–]/)[0].slice(0, 56).trim() || 'Extracted Project';
          proposals.push({
            id: `${prefix}_prj_${proposals.length + 1}`,
            kind: 'project',
            label: shortTitle,
            detail: line,
            excerpt: `"${line.slice(0, 120)}${line.length > 120 ? '...' : ''}"`,
            page,
          });
        }
      }
    }
  }

  return proposals.slice(0, maxItems);
}
