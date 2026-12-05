import { describe, expect, it } from 'vitest';
import { previewClaimDiff, segmentBody } from '../services/claimDiff';
import type { ClaimClause } from '../types/api';

const clause = (text: string): ClaimClause => ({
  clauseId: 'cl_1',
  citation: '[1]',
  text,
  status: 'source_supported',
  evidenceIds: ['ev_1'],
  candidateFactIds: [],
});

const BODY = [
  'Hi Satya,',
  '',
  'I saw Bluecopa is hiring for engineering roles [1].',
  '',
  'Recently I built Ledger Service: Built a reconciliation API. It validates settlement files [2].',
  '',
  'Best,',
  'Aarav R. Mehta',
].join('\n');

const GENERATED = [
  clause('I saw Bluecopa is hiring for engineering roles [1].'),
  clause('Recently I built Ledger Service: Built a reconciliation API. It validates settlement files [2].'),
];

describe('claim diff mirror', () => {
  it('treats greeting, sign-off and signature as structural', () => {
    const structural = segmentBody(BODY)
      .filter((s) => s.structural)
      .map((s) => s.text);
    expect(structural).toEqual(['Hi Satya,', 'Best,', 'Aarav R. Mehta']);
  });

  it('keeps multi-sentence generated clauses supported', () => {
    expect(previewClaimDiff(BODY, GENERATED)).toEqual({ supported: 3, edited: [] });
  });

  it('flags short free-form lines and greeting-smuggled claims', () => {
    const edited = BODY.replace('Best,', 'Ex-Google SWE\n\nBest,').replace(
      'Hi Satya,',
      'Hi Satya, ex-Googler here,',
    );
    expect(previewClaimDiff(edited, GENERATED).edited).toEqual([
      'Hi Satya, ex-Googler here,',
      'Ex-Google SWE',
    ]);
  });
});
