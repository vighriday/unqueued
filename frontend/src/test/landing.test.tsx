import { cleanup, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import { FounderTrailSection } from '../components/FounderTrailSection';
import { Reveal } from '../components/Reveal';
import type { EmailEngineSummary } from '../types/api';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const engine: EmailEngineSummary = {
  isMeasured: true,
  attempted: 40,
  tiers: { verified: 8, published: 3, likely: 6, guess: 15, shared: 4, none: 4, stale: 0 },
  found: 11,
  waterfall: [],
  mailbox: { accepted: 9, rejected: 2, catchAll: 20, blocked: 6, notTested: 3 },
  providers: { google: 18 },
  catchAllDomains: 9,
  blockedDomains: 3,
  accuracy: { n: 9, top1: 5, top3: 7, founderN: 9, founderTop1: 5 },
  accuracyWithColleagues: { n: 9, top1: 5, top3: 7, founderN: 9, founderTop1: 5 },
  calibration: null,
  medianAutomatedSeconds: 4.2,
  manualMinutesTotal: 26,
  smtpSessions: 22,
  cashInr: 0,
};

function renderTrail(e: EmailEngineSummary | null | undefined) {
  return render(
    <MemoryRouter>
      <FounderTrailSection engine={e} />
    </MemoryRouter>,
  );
}

describe('FounderTrailSection', () => {
  it('shows the illustrative five-step trail in order, with no address anywhere', () => {
    const { container } = renderTrail(engine);
    expect(screen.getByRole('heading', { level: 2, name: "How we find a founder's email" })).toBeInTheDocument();
    expect(screen.getByText('Illustrative example')).toBeInTheDocument();

    const steps = within(screen.getByRole('list', { name: 'Steps for the illustrative founder' })).getAllByRole('listitem');
    expect(steps.map((s) => s.querySelector('h3')?.textContent)).toEqual([
      'Company pages',
      'DNS records',
      'Address format learned',
      "Company's mail server asked, nothing sent",
      'Mailbox confirmed',
    ]);
    expect(container.textContent).not.toContain('@');
  });

  it('reads every live number from the engine summary', () => {
    renderTrail(engine);
    const numbers = screen.getByRole('list', { name: 'From the latest contact search' });
    expect(within(numbers).getByText('11')).toBeInTheDocument();
    expect(within(numbers).getByText(/of 40/)).toBeInTheDocument();
    expect(within(numbers).getByText('8')).toBeInTheDocument();
    expect(within(numbers).getByText(/22 mail server checks/)).toBeInTheDocument();
    expect(within(numbers).getByText('₹0')).toBeInTheDocument();
    cleanup();

    renderTrail({ ...engine, found: 23, attempted: 54, tiers: { ...engine.tiers, verified: 16 }, cashInr: 1500, smtpSessions: 30 });
    const next = screen.getByRole('list', { name: 'From the latest contact search' });
    expect(within(next).getByText('23')).toBeInTheDocument();
    expect(within(next).getByText(/of 54/)).toBeInTheDocument();
    expect(within(next).getByText('16')).toBeInTheDocument();
    expect(within(next).getByText('₹1,500')).toBeInTheDocument();
  });

  it('keeps the trail but drops the numbers when there is no measured run', () => {
    for (const e of [null, undefined, { ...engine, isMeasured: false }, { ...engine, attempted: 0 }]) {
      renderTrail(e);
      expect(screen.getByText('Illustrative example')).toBeInTheDocument();
      expect(screen.queryByRole('list', { name: 'From the latest contact search' })).not.toBeInTheDocument();
      expect(document.body.textContent).not.toContain('₹');
      cleanup();
    }
  });
});

describe('Reveal', () => {
  it('shows children straight away when reduced motion is preferred', () => {
    render(
      <Reveal delay={120}>
        <p>Grounded first email</p>
      </Reveal>,
    );
    const wrapper = screen.getByText('Grounded first email').parentElement!;
    expect(wrapper).not.toHaveClass('reveal');
  });

  it('holds children back until they scroll into view when motion is allowed', () => {
    vi.spyOn(window, 'matchMedia').mockImplementation(
      (query: string) => ({ matches: false, media: query, addEventListener: () => {}, removeEventListener: () => {} }) as unknown as MediaQueryList,
    );
    render(
      <Reveal>
        <p>Grounded first email</p>
      </Reveal>,
    );
    const wrapper = screen.getByText('Grounded first email').parentElement!;
    expect(wrapper).toHaveClass('reveal');
    expect(wrapper).not.toHaveClass('is-shown');
  });
});
