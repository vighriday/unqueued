import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import { DataTransparencyPage } from '../pages/DataTransparencyPage';
import { WorkspaceProvider } from '../state/workspaceContext';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  window.sessionStorage.clear();
});

const emailEngine = {
  isMeasured: true,
  attempted: 40,
  tiers: { verified: 8, published: 3, likely: 6, guess: 15, shared: 4, none: 4, stale: 0 },
  found: 11,
  waterfall: [
    { stage: 'published_site', label: 'Published on the company’s website', resolved: 3 },
    { stage: 'format_verified', label: 'Mailbox confirmed by the company’s mail server', resolved: 8 },
    { stage: 'prior_guess', label: 'Pattern guess from other companies', resolved: 25 },
    { stage: 'none', label: 'Nothing usable', resolved: 4 },
  ],
  mailbox: { accepted: 11, rejected: 2, catchAll: 20, blocked: 6, notTested: 1 },
  providers: { google: 18, microsoft: 4 },
  catchAllDomains: 9,
  blockedDomains: 3,
  accuracy: { n: 9, top1: 5, top3: 7, founderN: 9, founderTop1: 5 },
  accuracyWithColleagues: { n: 9, top1: 5, top3: 7, founderN: 9, founderTop1: 5 },
  calibration: { positive: 'accepted', negative: 'rejected', ambiguous: 'catch_all' },
  medianAutomatedSeconds: 4.2,
  manualMinutesTotal: 26,
  smtpSessions: 22,
  cashInr: 0,
  baseline: { found: 2, attempted: 54, method: 'manual check of official pages', date: '2026-12-05' },
};

const stats = {
  catalogRelease: 'rel_test',
  generatedAt: '2026-12-06T10:00:00Z',
  counts: { companies: 22, founders: 40, affiliations: 40, reviewedEvidence: 90, signals: 12 },
  sourceFamilies: { company_official: 90 },
  cities: { Pune: 22 },
  sectors: { Fintech: 22 },
  diversityMetrics: { nonBengaluruCompanyShare: 0.5, nonYcCompanyShare: 0.5, distinctCities: 5, distinctSourceFamilies: 3 },
  contactAuditSummary: {
    isMeasured: true,
    attempted: 40,
    publishedNamed: 6,
    publishedShared: 28,
    unresolved: 6,
    invalid: 0,
    dnsValidAmongNamed: 6,
    medianMinutesPerAttempt: 0.5,
  },
  costEstimates: { isAssumption: true, currency: 'INR', assumedHourlyRateInr: 300, keylessHybridPer1kAttemptsInr: 6000, notes: '' },
  emailEngine,
};

function renderPage(body: unknown) {
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = typeof input === 'string' ? input : input.toString();
    return url.includes('/api/v1/catalog/stats') ? new Response(JSON.stringify(body), { status: 200 }) : new Response('{}', { status: 404 });
  });
  return render(
    <MemoryRouter>
      <WorkspaceProvider>
        <DataTransparencyPage />
      </WorkspaceProvider>
    </MemoryRouter>,
  );
}

describe('DataTransparencyPage email engine section', () => {
  it('reports how many founders have a confirmed or published address and how well the format guess did', async () => {
    renderPage(stats);

    expect(await screen.findByText('We have a confirmed or published address for 11 of 40 founders.')).toBeInTheDocument();
    expect(
      screen.getByText('Format predicted right first time for 5 of 9 known addresses (7 of 9 in the top three)'),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        'Calibration from the same run: a real company inbox was accepted, a made-up address at the same company was rejected, and a catch-all server was recognised.',
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText(/Checked on known addresses first/)).not.toBeInTheDocument();
    expect(document.body.textContent).not.toContain('@');
  });

  it('says only that no founder address is shown, and does not claim every founder was asked', async () => {
    renderPage(stats);
    await screen.findByText(/We have a confirmed or published address/);
    expect(screen.getByText(/No founder address is shown anywhere in the app\./)).toBeInTheDocument();
    expect(screen.queryByText(/No address is shown anywhere/)).not.toBeInTheDocument();
    expect(
      screen.getByText(/^For founders whose company server answers, we asked the company’s mail server whether the mailbox exists\./),
    ).toBeInTheDocument();
    expect(screen.queryByText(/For each founder we asked/)).not.toBeInTheDocument();
  });

  it('blames no cause for a refused check and calls the research time what it is', async () => {
    renderPage(stats);
    await screen.findByText(/We have a confirmed or published address/);
    expect(screen.getByText('Refused our check').nextElementSibling).toHaveTextContent('3');
    expect(document.body.textContent).not.toMatch(/home connection|home-network/i);
    expect(
      screen.getByLabelText(/^Research time \(measured wall-clock, includes agent-assisted web research\)/),
    ).toBeInTheDocument();
    expect(screen.getByText('Research time')).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/Manual (research|minutes)/);
  });

  it('shows the manual baseline the engine is compared with, when the summary has one', async () => {
    renderPage(stats);
    expect(await screen.findByText('Before the engine: 2 of 54 (manual check of official pages, 5 Dec 2026)')).toBeInTheDocument();
    cleanup();
    const { baseline: _baseline, ...older } = emailEngine;
    renderPage({ ...stats, emailEngine: older });
    await screen.findByText(/We have a confirmed or published address/);
    expect(screen.queryByText(/Before the engine/)).not.toBeInTheDocument();
  });

  it('describes the contact card as the source of the engine run, and keeps the old wording for a snapshot without one', async () => {
    renderPage(stats);
    await screen.findByText(/We have a confirmed or published address/);
    expect(screen.getByText('Where the contact route came from')).toBeInTheDocument();
    expect(screen.queryByText(/researched on official pages/)).not.toBeInTheDocument();
    cleanup();
    const { emailEngine: _engine, ...older } = stats;
    renderPage(older);
    expect(await screen.findByText('Founder contact pilot')).toBeInTheDocument();
    expect(screen.getByText(/researched on official pages/)).toBeInTheDocument();
  });

  it('lists the waterfall stages in order with their counts and the tier and mailbox mix', async () => {
    renderPage(stats);
    await screen.findByText(/We have a confirmed or published address/);

    const stages = within(screen.getByRole('list', { name: 'Where each founder’s route was first found' })).getAllByRole('listitem');
    expect(stages.map((li) => li.textContent)).toEqual([
      'Published on the company’s website3',
      'Mailbox confirmed by the company’s mail server8',
      'Pattern guess from other companies25',
      'Nothing usable4',
    ]);

    const tiers = screen.getByRole('list', { name: 'Founders by how sure we are of the address' });
    expect(within(tiers).getByText('Mailbox confirmed').closest('li')).toHaveTextContent('8');
    expect(within(tiers).queryByText('Published address no longer accepted')).not.toBeInTheDocument();

    expect(screen.getByText('Google')).toBeInTheDocument();
    expect(screen.getByText('Accept every address').nextElementSibling).toHaveTextContent('9');
  });

  it('works out the cost per 1,000 founders from measured inputs and assumptions you can change', async () => {
    renderPage(stats);
    await screen.findByText(/We have a confirmed or published address/);

    // 26 min / 40 founders = 0.65 min; x Rs 300/h = Rs 3.25 each; Rs 3,250 per 1,000 + Rs 500 host
    expect(screen.getByText('26 min ÷ 40 founders (measured) × ₹300/h (assumption) × 1,000 founders')).toBeInTheDocument();
    expect(screen.getByText('₹3,750')).toBeInTheDocument();
    // 27.5% found: 3,750 / 0.275
    expect(screen.getByText('₹13,636')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Clean-IP host/), { target: { value: '1000' } });
    expect(screen.getByText('₹4,250')).toBeInTheDocument();
  });

  it('leaves out the calibration line when none was recorded', async () => {
    renderPage({ ...stats, emailEngine: { ...emailEngine, calibration: null } });
    await screen.findByText(/We have a confirmed or published address/);
    expect(screen.queryByText(/Calibration from the same run/)).not.toBeInTheDocument();
  });

  it('falls back to the earlier cost model when the snapshot has no engine summary', async () => {
    const { emailEngine: _engine, ...older } = stats;
    renderPage(older);

    expect(await screen.findByText('Minutes per attempt')).toBeInTheDocument();
    expect(screen.queryByText(/We have a confirmed or published address/)).not.toBeInTheDocument();
  });
});
