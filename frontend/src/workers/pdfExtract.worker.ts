import * as pdfjsLib from 'pdfjs-dist';
import type { TextItem } from 'pdfjs-dist/types/src/display/api';
import { extractProposalsFromPages } from '../services/factExtractor';
import {
  MAX_PDF_PAGES,
  failure,
  PDF_RESULT_KIND,
  type PdfExtractionOutput,
  type PdfResultMessage,
} from '../services/pdfProtocol';

// Inside this worker PDF.js runs its parser in-thread ("fake worker"), loading this module.
pdfjsLib.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url,
).toString();

const MIN_TEXT_CHARS = 60;

function reply(out: PdfExtractionOutput): void {
  const message: PdfResultMessage = { kind: PDF_RESULT_KIND, ...out };
  self.postMessage(message);
}

/**
 * Rebuild readable lines from positioned text items. PDF.js reports end-of-line flags and
 * baseline coordinates; joining everything with spaces would merge every bullet into one
 * line and defeat project/role detection downstream.
 */
export function itemsToLines(items: Array<Pick<TextItem, 'str' | 'hasEOL' | 'transform'>>): string {
  const lines: string[] = [];
  let current = '';
  let lastY: number | null = null;
  for (const item of items) {
    const y = Array.isArray(item.transform) ? item.transform[5] : null;
    if (lastY !== null && y !== null && Math.abs(y - lastY) > 2 && current.trim()) {
      lines.push(current);
      current = '';
    }
    current += current && item.str && !current.endsWith(' ') ? ` ${item.str}` : item.str;
    if (y !== null) lastY = y;
    if (item.hasEOL) {
      lines.push(current);
      current = '';
      lastY = null;
    }
  }
  if (current.trim()) lines.push(current);
  return lines
    .map((line) => line.replace(/[ \t ]+/g, ' ').trim())
    .filter(Boolean)
    .join('\n');
}

self.onmessage = async (event: MessageEvent<{ buffer?: ArrayBuffer; fileName?: string }>) => {
  // PDF.js's own message port shares `self`; only handle our extraction requests.
  if (!event.data || !(event.data.buffer instanceof ArrayBuffer)) return;
  try {
    const bytes = new Uint8Array(event.data.buffer);
    if (bytes.byteLength < 8) {
      reply(failure('error', 'File is empty or truncated. Enter your facts manually below.'));
      return;
    }

    const magic = String.fromCharCode(...bytes.slice(0, 5));
    if (magic !== '%PDF-') {
      reply(failure('error', 'That file is not a PDF. Upload a text PDF or paste your CV text.'));
      return;
    }

    const pdf = await pdfjsLib.getDocument({
      data: bytes,
      disableAutoFetch: true,
      disableStream: true,
      isEvalSupported: false,
    }).promise;
    const totalPages = Math.min(pdf.numPages, MAX_PDF_PAGES);
    const pages: Array<{ page: number; text: string }> = [];
    let totalChars = 0;

    for (let p = 1; p <= totalPages; p += 1) {
      const page = await pdf.getPage(p);
      const content = await page.getTextContent();
      const items = content.items.filter((item): item is TextItem => 'str' in item);
      const pageText = itemsToLines(items);
      totalChars += pageText.replace(/\s/g, '').length;
      pages.push({ page: p, text: pageText });
    }

    if (totalChars < MIN_TEXT_CHARS) {
      reply({
        ...failure(
          'unreadable_or_scanned',
          'This looks like a scanned or image-only PDF (too little selectable text). OCR is out of scope; add your facts manually.',
        ),
        pageCount: pdf.numPages,
        charCount: totalChars,
      });
      return;
    }

    const proposals = extractProposalsFromPages(pages, 'ext');
    reply({
      status: 'ok',
      pageCount: pdf.numPages,
      charCount: totalChars,
      rawTextPreview: pages.map((p) => `[Page ${p.page}]\n${p.text}`).join('\n\n').slice(0, 1600),
      proposals,
      message:
        pdf.numPages > MAX_PDF_PAGES
          ? `Read the first ${MAX_PDF_PAGES} of ${pdf.numPages} pages locally and proposed ${proposals.length} fact(s).`
          : `Read ${pdf.numPages} page(s) locally in your browser and proposed ${proposals.length} fact(s) to confirm.`,
    });
  } catch (err) {
    const msg = err instanceof Error ? err.message : 'PDF parsing failed';
    reply(
      failure(
        'unreadable_or_scanned',
        /password|encrypt/i.test(msg)
          ? 'This PDF is encrypted or password-protected. Enter your facts manually.'
          : 'This PDF could not be read. Paste the text or enter your facts manually.',
      ),
    );
  }
};
