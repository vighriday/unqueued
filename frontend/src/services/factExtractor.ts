import type { PendingExtractionItem } from '../types/api';

export const KNOWN_SKILLS = [
  'Python',
  'TypeScript',
  'JavaScript',
  'Rust',
  'Go',
  'Java',
  'C++',
  'FastAPI',
  'Django',
  'React',
  'Next.js',
  'Node.js',
  'PostgreSQL',
  'SQL',
  'Redis',
  'Kafka',
  'Kubernetes',
  'Docker',
  'Terraform',
  'AWS',
  'GCP',
  'PyTorch',
  'TensorFlow',
  'Machine Learning',
  'Computer Vision',
  'NLP',
  'LLMs',
  'MLOps',
  'DevOps',
  'Retrieval',
  'WebRTC',
  'WebGPU',
  'IoT',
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

/** Per-kind caps, so a skill-heavy CV never crowds out projects or employers. */
const KIND_CAP: Record<PendingExtractionItem['kind'], number> = {
  skill: 40,
  employer: 6,
  institution: 4,
  project: 6,
  interest: 8,
};

const INSTITUTION_PATTERN =
  '\\b(?:(?:IIT|IIIT|NIT|BITS)\\s+[A-Z][A-Za-z]{2,24}|IISc(?:\\s+(?:Bangalore|Bengaluru))?|Anna\\s+University|Jadavpur\\s+University|Delhi\\s+Technological\\s+University)\\b';
const INSTITUTION_REGEX = new RegExp(INSTITUTION_PATTERN, 'g');
const IS_INSTITUTION = new RegExp(INSTITUTION_PATTERN);

// "Backend Intern at Razorpay", "SDE @ Zoho".
const ROLE_AT_COMPANY_REGEX =
  /\b(?:intern(?:ship)?|engineer(?:ing)?|developer|analyst|associate|scientist|designer|consultant|researcher|sde|swe|founder|lead|manager)\b[^\n,;:()|]{0,40}?\s(?:at|@)\s+([^\n,;:()|]{2,60})/gi;
// Experience headers: "Razorpay — Backend Intern", "Backend Intern | Razorpay", "Zoho, Chennai - SDE".
const ROLE_WORD_REGEX =
  /^[^,;:()]{0,30}?\b(?:intern(?:ship)?|engineer|developer|analyst|associate|scientist|designer|consultant|researcher|sde|swe|co-?founder|founder|lead|manager)\b/i;
const HEADER_SEPARATOR = /\s*[—–|]\s*|\s+-\s+/;

/** Employer named in a "Company — Role" or "Role — Company" header line, or '' if the line is not one. */
export function employerFromHeaderLine(line: string): string {
  const parts = line.split(HEADER_SEPARATOR).map((p) => p.trim()).filter(Boolean);
  if (parts.length < 2) return '';
  const [first, second] = parts;
  const company = ROLE_WORD_REGEX.test(second) && !ROLE_WORD_REGEX.test(first) ? first : ROLE_WORD_REGEX.test(first) ? second : '';
  if (!company || PROJECT_VERB_REGEX.test(company)) return '';
  const employer = employerFrom(company.replace(/,.*$/, ''));
  return employer.length >= 2 && !IS_INSTITUTION.test(employer) ? employer : '';
}

const EMPLOYER_STOPWORDS = new Set([
  'Present', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Sept', 'Oct', 'Nov', 'Dec',
]);

const PROJECT_VERBS = 'built|engineered|developed|implemented|created|designed|architected|shipped|launched|trained|automated';
const PROJECT_VERB_REGEX = new RegExp(`\\b(?:${PROJECT_VERBS})\\b`, 'i');
const TITLE_SEPARATOR = /\s*[:|–—]\s+|\s+-\s+/;
const SECTION_LABEL_REGEX =/^(?:skills|technical skills|interests|education|experience|languages|tools)\s*:/i;

// Skills are read from the CV's own skills section, so any skill is found, not just KNOWN_SKILLS.
const SKILL_LABEL =
  /^(?:(?:technical|core|key|other|soft)\s+)?(?:skills?(?:\s*(?:&|and)\s*\w+)?|skill\s*set|tech(?:nical|nology)?\s*stack|stack|technologies|tools(?:\s*(?:&|and)\s*\w+)?|(?:programming\s+)?languages|frameworks(?:\s*(?:&|and)\s*\w+)?|libraries|platforms|databases|cloud|devops|competencies|expertise|proficienc(?:y|ies))$/i;
const SECTION_HEADING =
  /^(?:education|(?:work\s+|professional\s+)?experience|employment|projects?|personal projects|internships?|achievements|awards|certifications?|publications|interests|hobbies|extra-?curricular\w*|positions? of responsibility|leadership|volunteer\w*|summary|profile|objective|about me|contact|references|activities|coursework|relevant coursework)$/i;
const ITEM_SPLIT = /[,;|•·●▪◦()[\]]|\s+(?:and|&)\s+|\s{2,}|\s[–—-]\s/;
// Proficiency words and spoken languages that "Skills"/"Languages" lists mix in.
const NOT_A_SKILL = new Set(
  'advanced intermediate beginner basic basics proficient familiar expert fluent native working knowledge etc others misc miscellaneous english hindi tamil telugu kannada marathi bengali gujarati malayalam punjabi urdu odia french german spanish japanese'.split(
    ' ',
  ),
);
// "Built X using Flutter, Firebase and Maps API": tech named after a cue word, inside prose.
const USING_CUE = /\b(?:using|built with|powered by|stack\s*:|tech\s*:)\s+([^.;\n]{2,140})/gi;

function cleanSkill(raw: string): string {
  const item = raw.replace(/^[\s:*\-–—]+|[\s.:*]+$/g, '');
  const words = item.split(/\s+/);
  if (!item || item.length > 32 || words.length > 4 || !/[A-Za-z]/.test(item)) return '';
  return NOT_A_SKILL.has(item.toLowerCase()) ? '' : item;
}

/** Labelled skill lists ("Skills: A, B", a SKILLS heading over item lines) and "using X, Y" phrases. */
export function skillsFromText(text: string): Array<{ label: string; line: string }> {
  const out: Array<{ label: string; line: string }> = [];
  const take = (items: string, line: string) => {
    for (const part of items.split(ITEM_SPLIT)) {
      const label = cleanSkill(part);
      if (label) out.push({ label, line });
    }
  };
  let inSection = false;
  for (const rawLine of text.split('\n')) {
    const line = rawLine.replace(/\s+/g, ' ').trim();
    const heading = line.replace(/[:\s]+$/, '');
    if (!line) continue;
    if (SKILL_LABEL.test(heading)) {
      inSection = true;
      continue;
    }
    const labelled = /^([A-Za-z][A-Za-z &/+-]{1,38}?)\s*[:–—|]\s*(.+)$/.exec(line);
    if (labelled && SKILL_LABEL.test(labelled[1].trim())) {
      inSection = true;
      take(labelled[2], line);
      continue;
    }
    if (SECTION_HEADING.test(labelled ? labelled[1].trim() : heading) || PROJECT_VERB_REGEX.test(line) || line.length > 200) {
      inSection = false;
    } else if (inSection) {
      // Sub-labels inside the section ("Frameworks: React, Django") are dropped, their items kept.
      take(labelled ? labelled[2] : line, line);
      continue;
    }
    for (const m of line.matchAll(USING_CUE)) {
      for (const part of m[1].split(/,|\s+(?:and|&)\s+/)) {
        // Stop at the first plain-prose word ("using Kafka to cut latency" keeps only Kafka).
        const [name, ...rest] = part.split(/\s+(?:to|for|in|on|with|at)\s+/);
        const label = cleanSkill(name);
        if (!label || !/^(?:[A-Z]|.*[.+#]|.*\d)/.test(label)) break;
        out.push({ label, line });
        if (rest.length) break;
      }
    }
  }
  return out;
}

function escapeRegex(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function findTokenIndex(text: string, token: string): number {
  // Tokens of 4+ chars may run into a hyphen ("PostgreSQL-backed"); short ones may not ("Go-to").
  const after = token.length >= 4 ? '[^A-Za-z0-9_+#]' : '[^A-Za-z0-9_+#-]';
  // Short tokens are case-sensitive so "ready to go live" never proposes Go.
  const pattern = new RegExp(`(?:^|[^A-Za-z0-9_+#-])(${escapeRegex(token)})(?=$|${after})`, token.length <= 3 ? '' : 'i');
  const match = pattern.exec(text);
  if (!match) return -1;
  return match.index + match[0].length - match[1].length;
}

function excerptAround(text: string, idx: number, length: number): string {
  const start = Math.max(0, idx - 28);
  const end = Math.min(text.length, idx + length + 40);
  return `"...${text.slice(start, end).replace(/\s+/g, ' ').trim()}..."`;
}

/** Leading capitalised words of the text after "at": "Razorpay in Bengaluru" -> "Razorpay". */
export function employerFrom(raw: string): string {
  const words: string[] = [];
  for (const word of raw.trim().replace(/^the\s+/i, '').split(/\s+/)) {
    const clean = word.replace(/[.,'’-]+$/, '');
    if (!/^[A-Z0-9&]/.test(clean) || EMPLOYER_STOPWORDS.has(clean) || /^\d{4}$/.test(clean)) break;
    words.push(clean);
    if (words.length === 4) break;
  }
  return words.join(' ');
}

/** Short, readable project title: a "Title:" prefix when present, else the noun phrase after the build verb. */
export function deriveProjectTitle(line: string): string {
  const prefix = line.split(TITLE_SEPARATOR)[0]?.replace(/\s*\([^)]*\)\s*$/, '').trim() ?? '';
  if (prefix && prefix !== line.trim() && prefix.split(/\s+/).length <= 8 && !PROJECT_VERB_REGEX.test(prefix)) {
    return prefix.slice(0, 80);
  }
  const afterVerb = line.replace(new RegExp(`^.*?\\b(?:${PROJECT_VERBS})\\s+(?:an?\\s+|the\\s+)?`, 'i'), '');
  const phrase =
    afterVerb.split(
      /\s+(?:for|with|using|to|that|which|on|in|across|by|from|reducing|improving|cutting|increasing|enabling|serving)\s+|[,.;:(]/i,
    )[0] ?? '';
  const title = phrase.trim().split(/\s+/).filter(Boolean).slice(0, 6).join(' ').slice(0, 80);
  return title ? title.charAt(0).toUpperCase() + title.slice(1) : 'Untitled project';
}

export function extractProposalsFromPages(
  pages: Array<{ page: number; text: string }>,
  prefix: 'ext' | 'paste' = 'ext',
): PendingExtractionItem[] {
  const proposals: PendingExtractionItem[] = [];
  const seen = new Set<string>();
  const counts: Record<string, number> = {};

  const propose = (item: Omit<PendingExtractionItem, 'id'>, key: string) => {
    if (seen.has(key) || (counts[item.kind] ?? 0) >= KIND_CAP[item.kind]) return;
    seen.add(key);
    counts[item.kind] = (counts[item.kind] ?? 0) + 1;
    proposals.push({ ...item, id: `${prefix}_${item.kind}_${proposals.length + 1}` });
  };

  for (const { page, text } of pages) {
    for (const { label, line } of skillsFromText(text)) {
      propose({ kind: 'skill', label, excerpt: `"${line.slice(0, 100)}${line.length > 100 ? '...' : ''}"`, page }, `skill:${label.toLowerCase()}`);
    }
    for (const skill of KNOWN_SKILLS) {
      const idx = findTokenIndex(text, skill);
      if (idx !== -1) {
        propose({ kind: 'skill', label: skill, excerpt: excerptAround(text, idx, skill.length), page }, `skill:${skill.toLowerCase()}`);
      }
    }

    for (const m of text.matchAll(INSTITUTION_REGEX)) {
      const inst = m[0].replace(/\s+/g, ' ').trim();
      propose(
        { kind: 'institution', label: inst, excerpt: excerptAround(text, m.index ?? 0, inst.length), page },
        `inst:${inst.toLowerCase()}`,
      );
    }

    for (const m of text.matchAll(ROLE_AT_COMPANY_REGEX)) {
      const employer = employerFrom(m[1]);
      if (employer.length < 2 || IS_INSTITUTION.test(employer)) continue;
      propose(
        { kind: 'employer', label: employer, excerpt: excerptAround(text, m.index ?? 0, m[0].length - m[1].length + employer.length), page },
        `emp:${employer.toLowerCase()}`,
      );
    }

    const headerLines = text.split('\n');
    // The first line of a CV is usually the candidate's own "Name — Title", never an employer.
    const firstLine = page === pages[0]?.page ? headerLines.findIndex((l) => l.trim()) : -1;
    headerLines.forEach((rawLine, i) => {
      const line = rawLine.replace(/\s+/g, ' ').trim();
      const employer = i === firstLine || line.length > 120 ? '' : employerFromHeaderLine(line);
      if (employer) {
        propose(
          { kind: 'employer', label: employer, excerpt: `"${line.slice(0, 100)}"`, page },
          `emp:${employer.toLowerCase()}`,
        );
      }
    });

    for (const intr of INTEREST_KEYWORDS) {
      const idx = findTokenIndex(text, intr);
      if (idx !== -1) {
        propose({ kind: 'interest', label: intr, excerpt: excerptAround(text, idx, intr.length), page }, `int:${intr}`);
      }
    }

    for (const rawLine of text.split(/\n|•|•/)) {
      const line = rawLine.replace(/\s+/g, ' ').trim();
      if (line.length < 24 || line.length > 280 || SECTION_LABEL_REGEX.test(line) || !PROJECT_VERB_REGEX.test(line)) continue;
      const title = deriveProjectTitle(line);
      const titled = line.split(TITLE_SEPARATOR);
      const summary = titled.length > 1 && titled[0].trim().startsWith(title) ? titled.slice(1).join(' - ') : line;
      propose(
        {
          kind: 'project',
          label: title,
          detail: summary,
          excerpt: `"${line.slice(0, 140)}${line.length > 140 ? '...' : ''}"`,
          page,
        },
        `prj:${line.slice(0, 48).toLowerCase()}`,
      );
    }
  }

  return proposals;
}
