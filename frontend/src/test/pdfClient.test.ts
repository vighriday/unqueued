import { describe, expect, it, vi } from 'vitest';
import { extractPdfLocally, type ExtractionWorker } from '../services/pdfClient';
import { PDF_RESULT_KIND } from '../services/pdfProtocol';

class FakeWorker implements ExtractionWorker {
  onmessage: ((event: MessageEvent<unknown>) => void) | null = null;
  onerror: ((event: ErrorEvent) => void) | null = null;
  terminated = false;
  constructor(private readonly script: (w: FakeWorker) => void) {}
  postMessage(): void {
    queueMicrotask(() => this.script(this));
  }
  emit(data: unknown): void {
    this.onmessage?.({ data } as MessageEvent<unknown>);
  }
  terminate(): void {
    this.terminated = true;
  }
}

const pdfFile = () => new File([new Uint8Array([37, 80, 68, 70, 45, 49])], 'cv.pdf');

describe('PDF worker protocol', () => {
  it('ignores PDF.js handshake traffic and resolves on the tagged result', async () => {
    let worker: FakeWorker | null = null;
    const result = extractPdfLocally(pdfFile(), () => {
      worker = new FakeWorker((w) => {
        w.emit({ sourceName: 'worker', targetName: 'main', action: 'ready' });
        w.emit({ status: 'ok' }); // untagged lookalike
        w.emit({
          kind: PDF_RESULT_KIND,
          status: 'ok',
          pageCount: 1,
          charCount: 120,
          rawTextPreview: '',
          proposals: [{ id: 'ext_sk_1', kind: 'skill', label: 'Python', excerpt: '...', page: 1 }],
          message: 'Read 1 page(s)',
        });
      });
      return worker;
    });
    const out = await result;
    expect(out.status).toBe('ok');
    expect(out.proposals.map((p) => p.label)).toEqual(['Python']);
    expect(out).not.toHaveProperty('kind');
    expect(worker!.terminated).toBe(true);
  });

  it('times out, terminates the worker and falls back to manual entry', async () => {
    vi.useFakeTimers();
    try {
      let worker: FakeWorker | null = null;
      const result = extractPdfLocally(pdfFile(), () => {
        worker = new FakeWorker(() => undefined);
        return worker;
      });
      await vi.advanceTimersByTimeAsync(15_001);
      const out = await result;
      expect(out.status).toBe('unreadable_or_scanned');
      expect(out.message).toMatch(/timed out/i);
      expect(worker!.terminated).toBe(true);
    } finally {
      vi.useRealTimers();
    }
  });

  it('reports a friendly error when the worker cannot start', async () => {
    const out = await extractPdfLocally(pdfFile(), () => {
      throw new Error('Worker unsupported');
    });
    expect(out.status).toBe('error');
  });
});
