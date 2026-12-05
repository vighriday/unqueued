import type { PendingExtractionItem } from '../types/api';
import type { PdfExtractionOutput } from '../workers/pdfExtract.worker';
import { extractProposalsFromPages } from './factExtractor';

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
  return extractProposalsFromPages([{ page: 1, text: cleaned }], 'paste', 16);
}
