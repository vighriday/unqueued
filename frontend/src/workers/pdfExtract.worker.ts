import * as pdfjsLib from 'pdfjs-dist';
import type { PendingExtractionItem } from '../types/api';

// Configure PDF.js worker cleanly inside browser bundle
pdfjsLib.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url,
).toString();

const KNOWN_SKILLS = [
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
];

const INTEREST_KEYWORDS = [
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
];

export interface PdfExtractionOutput {
  status: 'ok' | 'unreadable_or_scanned' | 'error';
  pageCount: number;
  charCount: number;
  rawTextPreview: string;
  proposals: PendingExtractionItem[];
  message: string;
}

export function extractProposalsFromText(
  pages: Array<{ page: number; text: string }>,
): PendingExtractionItem[] {
  const proposals: PendingExtractionItem[] = [];
  const seen = new Set<string>();

  for (const { page, text } of pages) {
    const lower = text.toLowerCase();

    for (const skill of KNOWN_SKILLS) {
      const idx = lower.indexOf(skill.toLowerCase());
      if (idx !== -1 && !seen.has(`skill:${skill.toLowerCase()}`)) {
        seen.add(`skill:${skill.toLowerCase()}`);
        const start = Math.max(0, idx - 32);
        const end = Math.min(text.length, idx + 48);
        proposals.push({
          id: `ext_sk_${proposals.length + 1}`,
          kind: 'skill',
          label: skill,
          excerpt: `"...${text.slice(start, end).replace(/\s+/g, ' ').trim()}..."`,
          page,
        });
      }
    }

    for (const intr of INTEREST_KEYWORDS) {
      const idx = lower.indexOf(intr);
      if (idx !== -1 && !seen.has(`int:${intr}`)) {
        seen.add(`int:${intr}`);
        const start = Math.max(0, idx - 28);
        const end = Math.min(text.length, idx + 45);
        proposals.push({
          id: `ext_in_${proposals.length + 1}`,
          kind: 'interest',
          label: intr,
          excerpt: `"...${text.slice(start, end).replace(/\s+/g, ' ').trim()}..."`,
          page,
        });
      }
    }

    // Heuristic project bullet extraction (explicit lines mentioning Built / Engineered / Implemented)
    const lines = text.split(/\n|•|\u2022/);
    for (const rawLine of lines) {
      const line = rawLine.replace(/\s+/g, ' ').trim();
      if (
        line.length >= 28 &&
        line.length <= 240 &&
        /\b(built|engineered|developed|implemented|created|designed|architected)\b/i.test(line)
      ) {
        const key = line.slice(0, 48).toLowerCase();
        if (!seen.has(`prj:${key}`) && proposals.filter((p) => p.kind === 'project').length < 4) {
          seen.add(`prj:${key}`);
          const shortTitle = line.split(/[:\-–]/)[0].slice(0, 56).trim() || 'Extracted Project';
          proposals.push({
            id: `ext_prj_${proposals.length + 1}`,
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

  return proposals.slice(0, 16);
}

self.onmessage = async (event: MessageEvent<{ buffer: ArrayBuffer; fileName: string }>) => {
  try {
    const bytes = new Uint8Array(event.data.buffer);
    if (bytes.byteLength < 8) {
      self.postMessage({
        status: 'error',
        pageCount: 0,
        charCount: 0,
        rawTextPreview: '',
        proposals: [],
        message: 'File is empty or truncated. Enter your facts manually below.',
      } satisfies PdfExtractionOutput);
      return;
    }

    // Verify %PDF- magic header
    const magic = String.fromCharCode(...bytes.slice(0, 5));
    if (magic !== '%PDF-') {
      self.postMessage({
        status: 'error',
        pageCount: 0,
        charCount: 0,
        rawTextPreview: '',
        proposals: [],
        message: 'Invalid PDF header. Upload a real text PDF or use manual entry.',
      } satisfies PdfExtractionOutput);
      return;
    }

    const loadingTask = pdfjsLib.getDocument({
      data: bytes,
      disableAutoFetch: true,
      disableStream: true,
    });
    const pdf = await loadingTask.promise;
    const totalPages = Math.min(pdf.numPages, 10);
    const pages: Array<{ page: number; text: string }> = [];
    let totalChars = 0;

    for (let p = 1; p <= totalPages; p += 1) {
      const page = await pdf.getPage(p);
      const content = await page.getTextContent();
      const strings = content.items
        .map((item) => ('str' in item ? item.str : ''))
        .filter(Boolean);
      const pageText = strings.join(' ').replace(/\s+/g, ' ').trim();
      totalChars += pageText.length;
      pages.push({ page: p, text: pageText });
    }

    if (totalChars < 60) {
      self.postMessage({
        status: 'unreadable_or_scanned',
        pageCount: pdf.numPages,
        charCount: totalChars,
        rawTextPreview: '',
        proposals: [],
        message:
          'Scanned or image-only PDF detected (insufficient extractable text). OCR is out of scope; please add facts manually.',
      } satisfies PdfExtractionOutput);
      return;
    }

    const proposals = extractProposalsFromText(pages);
    const preview = pages.map((p) => `[Page ${p.page}] ${p.text}`).join('\n\n').slice(0, 1200);

    self.postMessage({
      status: 'ok',
      pageCount: pdf.numPages,
      charCount: totalChars,
      rawTextPreview: preview,
      proposals,
      message:
        pdf.numPages > 10
          ? `Extracted first 10 of ${pdf.numPages} pages locally inside browser worker.`
          : `Extracted ${totalChars} characters from ${pdf.numPages} page(s) locally in your browser.`,
    } satisfies PdfExtractionOutput);
  } catch (err) {
    const msg = err instanceof Error ? err.message : 'PDF parsing failed';
    const encryptedHint = /password|encrypt/i.test(msg)
      ? 'Encrypted or password-protected PDF detected. Enter facts manually.'
      : `Could not parse PDF (${msg}). Use manual entry instead.`;
    self.postMessage({
      status: 'unreadable_or_scanned',
      pageCount: 0,
      charCount: 0,
      rawTextPreview: '',
      proposals: [],
      message: encryptedHint,
    } satisfies PdfExtractionOutput);
  }
};
