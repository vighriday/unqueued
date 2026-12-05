import type { PendingExtractionItem } from '../types/api';
import { extractProposalsFromPages } from './factExtractor';
import { failure, isPdfResultMessage, type PdfExtractionOutput } from './pdfProtocol';

export type { PdfExtractionOutput } from './pdfProtocol';

export const MAX_PDF_BYTES = 5 * 1024 * 1024;
export const WORKER_TIMEOUT_MS = 15_000;

export interface ExtractionWorker {
  onmessage: ((event: MessageEvent<unknown>) => void) | null;
  onerror: ((event: ErrorEvent) => void) | null;
  postMessage(message: unknown, transfer: Transferable[]): void;
  terminate(): void;
}

export type WorkerFactory = () => ExtractionWorker;

const defaultWorkerFactory: WorkerFactory = () =>
  new Worker(new URL('../workers/pdfExtract.worker.ts', import.meta.url), { type: 'module' });

function readFileBytes(file: Blob): Promise<ArrayBuffer> {
  if (typeof file.arrayBuffer === 'function') return file.arrayBuffer();
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as ArrayBuffer);
    reader.onerror = () => reject(reader.error ?? new Error('File read failed'));
    reader.readAsArrayBuffer(file);
  });
}

/**
 * Extract text and proposed facts from a PDF entirely inside a browser worker.
 * The raw file never leaves the tab; the worker is terminated on result, error or timeout.
 */
export async function extractPdfLocally(
  file: File,
  createWorker: WorkerFactory = defaultWorkerFactory,
): Promise<PdfExtractionOutput> {
  if (file.size > MAX_PDF_BYTES) {
    return failure(
      'error',
      'PDF exceeds the 5 MB client safety cap. Paste the text instead or upload a smaller CV.',
    );
  }

  let buffer: ArrayBuffer;
  try {
    buffer = await readFileBytes(file);
  } catch {
    return failure('error', 'The browser could not read that file. Paste your CV text instead.');
  }

  return new Promise<PdfExtractionOutput>((resolve) => {
    let worker: ExtractionWorker;
    try {
      worker = createWorker();
    } catch {
      resolve(failure('error', 'This browser could not start the local PDF worker. Use manual entry.'));
      return;
    }

    let settled = false;
    const finish = (out: PdfExtractionOutput) => {
      if (settled) return;
      settled = true;
      window.clearTimeout(timer);
      worker.terminate();
      resolve(out);
    };

    const timer = window.setTimeout(() => {
      finish(
        failure(
          'unreadable_or_scanned',
          'PDF parsing timed out after 15s and the worker was stopped. Enter your facts manually.',
        ),
      );
    }, WORKER_TIMEOUT_MS);

    worker.onmessage = (event) => {
      // Ignore PDF.js's internal handshake and any other untagged traffic.
      if (!isPdfResultMessage(event.data)) return;
      const { kind: _kind, ...out } = event.data;
      finish(out);
    };

    worker.onerror = () => {
      finish(failure('error', 'The browser PDF worker hit an error. Use manual text entry instead.'));
    };

    worker.postMessage({ buffer, fileName: file.name }, [buffer]);
  });
}

export function extractProposalsFromPastedText(rawText: string): PendingExtractionItem[] {
  const cleaned = rawText.trim();
  if (!cleaned) return [];
  return extractProposalsFromPages([{ page: 1, text: cleaned }], 'paste', 20);
}
