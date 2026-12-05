import { describe, expect, it, vi } from 'vitest';

vi.mock('pdfjs-dist', () => ({ GlobalWorkerOptions: {}, getDocument: vi.fn() }));

const { itemsToLines } = await import('../workers/pdfExtract.worker');

const item = (str: string, y: number, hasEOL = false) => ({
  str,
  hasEOL,
  transform: [1, 0, 0, 1, 50, y],
});

describe('PDF text line reconstruction', () => {
  it('keeps bullets on separate lines using EOL flags and baseline changes', () => {
    const text = itemsToLines([
      item('Projects', 700, true),
      item('Ledger Diff Engine:', 686),
      item('Built a PostgreSQL ledger diff tool.', 686, true),
      item('Voice Notes Search: Implemented retrieval', 672),
      item('Skills: Python, SQL', 658),
    ]);
    expect(text.split('\n')).toEqual([
      'Projects',
      'Ledger Diff Engine: Built a PostgreSQL ledger diff tool.',
      'Voice Notes Search: Implemented retrieval',
      'Skills: Python, SQL',
    ]);
  });
});
