import type { PendingExtractionItem } from '../types/api';

/**
 * Message contract between the main thread and the PDF extraction worker.
 *
 * PDF.js's own worker module auto-attaches to `self` when it is imported inside our worker
 * and posts its handshake (`{ targetName, action: 'ready', ... }`) to the main thread. Every
 * result we send is therefore tagged so the client can ignore those internal messages.
 */
export const PDF_RESULT_KIND = 'unqueued:pdf-extraction-result' as const;
/** The worker reads at most this many pages of a CV. */
export const MAX_PDF_PAGES = 10;

export type PdfExtractionStatus = 'ok' | 'unreadable_or_scanned' | 'error';

export interface PdfExtractionOutput {
  status: PdfExtractionStatus;
  pageCount: number;
  charCount: number;
  rawTextPreview: string;
  proposals: PendingExtractionItem[];
  message: string;
}

export interface PdfResultMessage extends PdfExtractionOutput {
  kind: typeof PDF_RESULT_KIND;
}

export function isPdfResultMessage(data: unknown): data is PdfResultMessage {
  if (!data || typeof data !== 'object') return false;
  const msg = data as Partial<PdfResultMessage>;
  return (
    msg.kind === PDF_RESULT_KIND &&
    (msg.status === 'ok' || msg.status === 'unreadable_or_scanned' || msg.status === 'error') &&
    Array.isArray(msg.proposals) &&
    typeof msg.message === 'string'
  );
}

export function failure(status: Exclude<PdfExtractionStatus, 'ok'>, message: string): PdfExtractionOutput {
  return { status, pageCount: 0, charCount: 0, rawTextPreview: '', proposals: [], message };
}
