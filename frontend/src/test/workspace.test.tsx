import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { costModel } from '../pages/DataTransparencyPage';
import { DraftsIndexPage } from '../pages/DraftsIndexPage';
import { OutreachPage } from '../pages/OutreachPage';
import { ProfilePage } from '../pages/ProfilePage';
import { WelcomePage } from '../pages/WelcomePage';
import { migrateOutreachEvent } from '../state/outreach';
import { EMPTY_FACTS, SESSION_KEY, WorkspaceProvider } from '../state/workspaceContext';

beforeEach(() => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('{}', { status: 503 }));
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  window.sessionStorage.clear();
});

function renderAt(path: string, routes: Array<[string, React.ReactElement]>) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <WorkspaceProvider>
        <Routes>
          {routes.map(([p, el]) => (
            <Route key={p} path={p} element={el} />
          ))}
          <Route path="*" element={<p>elsewhere</p>} />
        </Routes>
      </WorkspaceProvider>
    </MemoryRouter>,
  );
}

describe('ProfilePage', () => {
  it('adds labelled skills, confirms every proposal at once and edits a project', () => {
    renderAt('/profile', [['/profile', <ProfilePage />]]);

    fireEvent.change(screen.getByLabelText(/Add a skill/), { target: { value: 'Elixir' } });
    fireEvent.click(within(screen.getByLabelText(/Add a skill/).closest('form')!).getByRole('button', { name: 'Add' }));
    expect(screen.getByRole('button', { name: 'Remove Elixir' })).toBeInTheDocument();

    expect(screen.getByText(/Review proposed facts \(1\)/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Confirm all' }));
    expect(screen.queryByText(/Review proposed facts/)).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Remove Kubernetes' })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Edit Local Vector Retrieval Service' }));
    fireEvent.change(screen.getByLabelText('Project title'), { target: { value: 'Vector Search Service' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save project' }));
    expect(screen.getByText('Vector Search Service')).toBeInTheDocument();
    expect(screen.queryByText('Local Vector Retrieval Service')).not.toBeInTheDocument();
  });

  it('skips proposals that are already confirmed or already pending', () => {
    renderAt('/profile', [['/profile', <ProfilePage />]]);
    fireEvent.change(screen.getByLabelText(/Experience, project bullets/), {
      target: { value: 'Services in Python, Rust and Kubernetes at IIT Bombay' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Propose facts' }));

    expect(screen.getByText(/3 already in your profile or awaiting review were skipped/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Confirm skill Rust' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Confirm skill Python' })).not.toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: 'Confirm skill Kubernetes' })).toHaveLength(1);
  });

  it('mirrors server limits on free-text inputs', () => {
    renderAt('/profile', [['/profile', <ProfilePage />]]);
    expect(screen.getByLabelText(/Add a skill/)).toHaveAttribute('maxLength', '100');
    expect(screen.getByLabelText('Target role')).toHaveAttribute('maxLength', '80');
    expect(screen.getByLabelText(/New project: what you built/)).toHaveAttribute('maxLength', '600');
  });
});

const seededDraft = {
  draftId: 'drf_1',
  revision: 2,
  affiliationId: 'aff_bluecopa_satya',
  founderName: 'Satya Prakash Buddhavarapu',
  companyName: 'Bluecopa',
  profileVersion: 1,
  catalogRelease: 'rel_test',
  angle: 'builder_proof_of_work',
  subject: 'Reconciliation work for Bluecopa',
  body: 'Hi Satya,\n\nI built a reconciliation service.\n\nAarav',
  generatedClaimMap: [],
  confirmedUserClauses: [],
  warnings: [],
  approval: null,
};

function seedWorkspace(extra: Record<string, unknown>) {
  window.sessionStorage.setItem(
    SESSION_KEY,
    JSON.stringify({ profileMode: 'sample', profileVersion: 3, facts: EMPTY_FACTS, preferences: {}, ...extra }),
  );
}

describe('DraftsIndexPage', () => {
  it('lists drafts with stage and staleness, and discards only after confirmation', () => {
    seedWorkspace({ draftsByAff: { aff_bluecopa_satya: seededDraft } });
    renderAt('/drafts', [['/drafts', <DraftsIndexPage />]]);

    expect(screen.getByText('Satya Prakash Buddhavarapu')).toBeInTheDocument();
    expect(screen.getByText('profile changed since drafting')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Review' })).toHaveAttribute('href', '/drafts/aff_bluecopa_satya/review');

    fireEvent.click(screen.getByRole('button', { name: 'Discard' }));
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(screen.getByText('Satya Prakash Buddhavarapu')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Discard' }));
    fireEvent.click(screen.getByRole('button', { name: 'Discard draft' }));
    expect(screen.getByText('No drafts yet')).toBeInTheDocument();
  });
});

describe('WelcomePage', () => {
  it('asks before replacing a profile that has drafts', () => {
    seedWorkspace({ draftsByAff: { aff_bluecopa_satya: seededDraft } });
    renderAt('/welcome', [['/welcome', <WelcomePage />]]);

    expect(screen.getByText('Continue where you left off')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Build my own profile/ }));
    expect(screen.getByRole('alertdialog')).toHaveTextContent('1 draft(s)');
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument();
    expect(screen.getByText('Continue where you left off')).toBeInTheDocument();
  });
});

describe('OutreachPage self-test', () => {
  it('opens the user own mail app with the decoded note and marks the self-test sent', () => {
    const mime = [
      'To: capture-sink@example.invalid',
      'Subject: Reconciliation work for Bluecopa',
      'Content-Transfer-Encoding: quoted-printable',
      '',
      'Hi Satya,',
      '',
      'It=E2=80=99s a reconciliation ser=',
      'vice.',
      '',
    ].join('\r\n');
    seedWorkspace({
      outreachEvents: [
        {
          captureId: 'cap_1',
          draftId: 'drf_1',
          affiliationId: 'aff_bluecopa_satya',
          founderName: 'Satya Prakash Buddhavarapu',
          companyName: 'Bluecopa',
          subject: 'Reconciliation work for Bluecopa',
          revision: 1,
          state: 'TEST_CAPTURED',
          capturedAt: '2026-12-06T08:00:00Z',
          fixedCaptureSink: 'capture-sink@example.invalid',
          emlFilename: 'cap_1.eml',
          mime,
          status: 'captured',
          history: [{ at: '2026-12-06T08:00:00Z', status: 'captured' }],
          note: '',
        },
      ],
    });
    renderAt('/outreach', [['/outreach', <OutreachPage />]]);

    fireEvent.click(screen.getByRole('button', { name: 'Send a test to myself' }));
    expect(screen.queryByRole('link', { name: 'Open in my mail app' })).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Your own email address'), { target: { value: 'me@example.com' } });

    const link = screen.getByRole('link', { name: 'Open in my mail app' });
    const href = link.getAttribute('href')!;
    expect(href.startsWith('mailto:me%40example.com?subject=Reconciliation%20work%20for%20Bluecopa')).toBe(true);
    expect(decodeURIComponent(href.split('body=')[1])).toBe('Hi Satya,\r\n\r\nIt’s a reconciliation service.');

    link.addEventListener('click', (e) => e.preventDefault());
    fireEvent.click(link);
    expect(screen.getByText('Self-test sent', { selector: 'span' })).toBeInTheDocument();
  });
});

describe('migrateOutreachEvent', () => {
  it('upgrades a legacy single-outcome event into status + history', () => {
    const migrated = migrateOutreachEvent({
      captureId: 'cap_1',
      capturedAt: '2026-11-30T10:00:00Z',
      manualOutcome: 'Self-test confirmed',
    });
    expect(migrated.status).toBe('self_test_received');
    expect(migrated.history).toEqual([{ at: '2026-11-30T10:00:00Z', status: 'self_test_received' }]);
    expect(migrated.note).toBe('');
    expect(migrated).not.toHaveProperty('manualOutcome');
  });

  it('keeps current events untouched and defaults unknown outcomes to captured', () => {
    const history = [{ at: '2026-12-01T00:00:00Z', status: 'replied' as const }];
    expect(migrateOutreachEvent({ captureId: 'c', status: 'replied', history, note: 'call Friday' })).toMatchObject({
      status: 'replied',
      history,
      note: 'call Friday',
    });
    expect(migrateOutreachEvent({ captureId: 'c', manualOutcome: 'something odd' }).status).toBe('captured');
  });
});

describe('costModel', () => {
  it('scales labour per attempt by yield', () => {
    const m = costModel(6, 600, 0.25);
    expect(m.perAttempt).toBe(60);
    expect(m.per1kAttempts).toBe(60_000);
    expect(m.hoursPer1k).toBe(100);
    expect(m.attemptsFor1k).toBe(4000);
    expect(m.per1kResults).toBe(240_000);
    expect(m.perResult).toBe(240);
  });

  it('reports no per-result cost when yield is zero or invalid', () => {
    for (const y of [0, -1, Number.NaN]) {
      const m = costModel(6, 600, y);
      expect(m.attemptsFor1k).toBeNull();
      expect(m.perResult).toBeNull();
    }
  });
});
