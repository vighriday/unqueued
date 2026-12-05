import type { PendingExtractionItem } from '../types/api';
import type { PdfExtractionOutput } from '../workers/pdfExtract.worker';

const MAX_PDF_BYTES = 5 * 1024 * 1024;
const WORKER_TIMEOUT_MS = 15_000;

export async function extractPdfLocally(file: File): Promise<PdfExtractionOutput> {
  if (file.size > MAX_PDF_BYTES) {
    return {
      status: 'error',
      pageCount: 0,
      charCount: 0,
      rawTextPreview: '',
      proposals: [],
      message: 'PDF exceeds the 5 MB client safety cap. Please paste text or upload a smaller CV.',
    };
  }

  const buffer = await file.arrayBuffer();

  return new Promise<PdfExtractionOutput>((resolve) => {
    const worker = new Worker(new URL('../workers/pdfExtract.worker.ts', import.meta.url), {
      type: 'module',
    });

    const timer = window.setTimeout(() => {
      worker.terminate();
      resolve({
        status: 'unreadable_or_scanned',
        pageCount: 0,
        charCount: 0,
        rawTextPreview: '',
        proposals: [],
        message: 'PDF parsing timed out after 15s and worker was terminated. Please enter facts manually.',
      });
    }, WORKER_TIMEOUT_MS);

    worker.onmessage = (e: MessageEvent<PdfExtractionOutput>) => {
      window.clearTimeout(timer);
      worker.terminate();
      resolve(e.data);
    };

    worker.onerror = () => {
      window.clearTimeout(timer);
      worker.terminate();
      resolve({
        status: 'error',
        pageCount: 0,
        charCount: 0,
        rawTextPreview: '',
        proposals: [],
        message: 'Browser PDF worker encountered an error. Please use manual text entry.',
      });
    };

    worker.postMessage({ buffer, fileName: file.name }, [buffer]);
  });
}

export function extractProposalsFromPastedText(rawText: string): PendingExtractionItem[] {
  const cleaned = rawText.trim();
  if (!cleaned) return [];
  const lower = cleaned.toLowerCase();
  const knownSkills = [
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
    'PyTorch',
    'LLMs',
    'Retrieval',
    'WebRTC',
    'FinOps',
  ];
  const out: PendingExtractionItem[] = [];
  for (const sk of knownSkills) {
    const idx = lower.indexOf(sk.toLowerCase());
    if (idx !== -1) {
      out.push({
        id: `paste_sk_${out.length + 1}`,
        kind: 'skill',
        label: sk,
        excerpt: `"...${cleaned.slice(Math.max(0, idx - 24), Math.min(cleaned.length, idx + 42)).replace(/\s+/g, ' ')}..."`,
        page: 1,
      });
    }
  }
  const lines = cleaned.split(/\n+/);
  for (const l of lines) {
    const s = l.trim();
    if (
      s.length >= 24 &&
      s.length <= 240 &&
      /\b(built|engineered|developed|implemented|created|designed)\b/i.test(s)
    ) {
      out.push({
        id: `paste_prj_${out.length + 1}`,
        kind: 'project',
        label: s.split(/[:\-–]/)[0].slice(0, 52).trim() || 'Pasted Project',
        detail: s,
        excerpt: `"${s.slice(0, 110)}"`,
        page: 1,
      });
    }
  }
  return out.slice(0, 14);
}
