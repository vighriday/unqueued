import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { MAILBOX_LABEL, TIER_LABEL } from '../lib/labels';
import { DiscoverPage } from '../pages/DiscoverPage';
import { DraftReviewPage } from '../pages/DraftReviewPage';
import { PersonDossierPage } from '../pages/PersonDossierPage';
import { EMPTY_FACTS, SESSION_KEY, WorkspaceProvider } from '../state/workspaceContext';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  window.sessionStorage.clear();
});

const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 });

function mockApi(routes: Record<string, unknown>) {
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = typeof input === 'string' ? input : input.toString();
    const hit = Object.keys(routes).find((path) => url.includes(path));
    return hit ? json(routes[hit]) : new Response('{}', { status: 404 });
  });
}

function renderAt(path: string, routes: Array<[string, React.ReactElement]>) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <WorkspaceProvider>
        <Routes>
          {routes.map(([p, el]) => (
            <Route key={p} path={p} element={el} />
          ))}
        </Routes>
      </WorkspaceProvider>
    </MemoryRouter>,
  );
}

const dossier = {
  affiliationId: 'aff_acme_riya_rao',
  founderId: 'fnd_riya_rao',
  displayName: 'Riya Rao',
  role: 'Co-Founder & CEO',
  status: 'current',
  background: { summary: 'Built payments tooling.', pastEmployers: [], institutions: [], interests: [] },
  company: {
    id: 'cmp_acme',
    name: 'Acme Labs',
    canonicalDomain: 'acme.in',
    city: 'Pune',
    indiaPresenceType: 'india_hq',
    sector: 'Fintech',
    stage: 'Seed',
    activeStatus: 'active',
    summary: 'Payments for small shops.',
    selectionReason: 'Official source.',
    skillTags: ['python'],
  },
  contact: {
    category: 'published_shared',
    dnsStatus: 'valid_mx',
    checkedAt: '2026-12-06T13:42:43Z',
    isStale: false,
    guidance: 'The address is kept private; test emails go to a capture sink.',
    tier: 'verified',
    mailbox: 'accepted',
    receipts: [
      { kind: 'format_evidence', label: 'Address format learned from 2 other address(es) at this company', observedAt: '2026-12-05T09:00:00Z' },
      { kind: 'mailbox_accepted', label: "The company's mail server confirmed this mailbox exists", observedAt: '2026-12-06T13:42:43Z' },
    ],
  },
  evidence: [],
  signals: [],
};

describe('TIER_LABEL', () => {
  it('uses the agreed plain-English copy for every tier', () => {
    expect(TIER_LABEL).toEqual({
      verified: 'Mailbox confirmed',
      published: 'Published by the founder or company',
      likely: 'Likely address',
      guess: 'Best guess',
      shared: 'Shared company inbox only',
      none: 'No route found',
      stale: 'Published address no longer accepted',
    });
  });
});

describe('MAILBOX_LABEL', () => {
  it('uses the agreed wording for a confirmed mailbox and never says delivered', () => {
    expect(MAILBOX_LABEL.accepted).toBe("The company's mail server confirmed this mailbox exists");
    expect(Object.values(MAILBOX_LABEL).join(' ')).not.toMatch(/deliver/i);
  });
});

describe('PersonDossierPage contact card', () => {
  it('shows the tier, the mailbox check and the receipt trail in order, without any address', async () => {
    mockApi({ '/api/v1/people/aff_acme_riya_rao': dossier });
    renderAt('/people/aff_acme_riya_rao', [['/people/:id', <PersonDossierPage />]]);

    expect(await screen.findByText('Mailbox confirmed')).toBeInTheDocument();
    expect(screen.getByText('Mailbox').nextElementSibling).toHaveTextContent("The company's mail server confirmed this mailbox exists");
    // the attribution axis sits beside the tier: where the route came from, not how sure we are
    expect(screen.getByText("Company's published route").nextElementSibling).toHaveTextContent('Shared team route');

    const trail = screen.getByRole('list', { name: 'How this route was found and checked' });
    const steps = within(trail).getAllByRole('listitem');
    expect(steps).toHaveLength(2);
    expect(steps[0]).toHaveTextContent('Address format learned from 2 other address(es) at this company');
    expect(steps[0]).toHaveTextContent('5 Dec 2026');
    expect(steps[1]).toHaveTextContent("The company's mail server confirmed this mailbox exists");
    expect(steps[1]).toHaveTextContent('6 Dec 2026');

    expect(
      screen.getByText('Addresses are never shown publicly. The app captures test emails to a sink; nothing is sent to founders.'),
    ).toBeInTheDocument();
    expect(document.body.textContent).not.toContain('@');
  });

  it('lists a pattern guess in the trail and the source row beside a guess tier', async () => {
    const guess = {
      ...dossier.contact,
      category: 'unresolved',
      tier: 'guess',
      mailbox: 'catch_all',
      receipts: [
        { kind: 'format_prior', label: 'Common address pattern (not learned from this company)', observedAt: '2026-12-06T13:42:43Z' },
        { kind: 'catch_all', label: 'This server accepts every address, so the mailbox can’t be confirmed', observedAt: '2026-12-06T13:42:43Z' },
      ],
    };
    mockApi({ '/api/v1/people/aff_acme_riya_rao': { ...dossier, contact: guess } });
    renderAt('/people/aff_acme_riya_rao', [['/people/:id', <PersonDossierPage />]]);

    expect(await screen.findByText('Best guess')).toBeInTheDocument();
    expect(screen.getByText("Company's published route").nextElementSibling).toHaveTextContent('No public route');
    const steps = within(screen.getByRole('list', { name: 'How this route was found and checked' })).getAllByRole('listitem');
    expect(steps[0]).toHaveTextContent('Common address pattern (not learned from this company)');
    expect(document.body.textContent).not.toContain('@');
  });

  it('lists the different-mail-domain step in the trail with the muted marker and no domain name', async () => {
    const mailDomain = {
      ...dossier.contact,
      tier: 'verified',
      mailbox: 'accepted',
      receipts: [
        { kind: 'mail_domain', label: "The company's own pages publish email on a different domain from its website", observedAt: '2026-12-06T13:42:43Z' },
        { kind: 'mailbox_accepted', label: "The company's mail server confirmed this mailbox exists", observedAt: '2026-12-06T13:42:43Z' },
      ],
    };
    mockApi({ '/api/v1/people/aff_acme_riya_rao': { ...dossier, contact: mailDomain } });
    renderAt('/people/aff_acme_riya_rao', [['/people/:id', <PersonDossierPage />]]);

    const steps = within(await screen.findByRole('list', { name: 'How this route was found and checked' })).getAllByRole('listitem');
    expect(steps[0]).toHaveTextContent("The company's own pages publish email on a different domain from its website");
    expect(steps[0].querySelector('span')).toHaveClass('bg-light-outline'); // context, confirms nothing
    expect(steps[1].querySelector('span')).toHaveClass('bg-light-primary');
    expect(document.body.textContent).not.toContain('@');
  });

  it('still shows the older contact label when the API sends no tier', async () => {
    const { tier: _tier, mailbox: _mailbox, receipts: _receipts, ...legacyContact } = dossier.contact;
    mockApi({ '/api/v1/people/aff_acme_riya_rao': { ...dossier, contact: legacyContact } });
    renderAt('/people/aff_acme_riya_rao', [['/people/:id', <PersonDossierPage />]]);

    expect(await screen.findByText('Shared team route')).toBeInTheDocument();
    expect(screen.queryByText("Company's published route")).not.toBeInTheDocument(); // the label already is the source
    expect(screen.queryByRole('list', { name: 'How this route was found and checked' })).not.toBeInTheDocument();
  });
});

const matchItem = {
  affiliationId: 'aff_acme_riya_rao',
  founderName: 'Riya Rao',
  founderRole: 'Co-Founder & CEO',
  companyId: 'cmp_acme',
  companyName: 'Acme Labs',
  city: 'Pune',
  sector: 'Fintech',
  stage: 'Seed',
  indiaPresenceType: 'india_hq',
  floor: 60,
  upper: 70,
  coverage: 90,
  displayFloor: 60,
  displayUpper: 70,
  features: {
    skillsAndRole: { weight: 35, score: 0.8, known: true },
    projectRelevance: { weight: 30, score: 0.7, known: true },
    timing: { weight: 15, score: 1, known: true },
    preferences: { weight: 15, score: 0.5, known: true, knownWeight: 15 },
    commonGround: { weight: 5, score: null, known: false },
  },
  reasons: ['Matched Python tags.'],
  whyNow: 'Hiring engineers',
  commonGround: [],
  evidenceIds: ['ev_1'],
  hardUnknownFlags: [],
  contactCategory: 'published_shared',
  contactTier: 'likely',
};

describe('Contact tier chips', () => {
  it('appears on a Discover card and in the match drawer', async () => {
    mockApi({
      '/api/v1/matches': { rankVersion: 'v1', mode: 'hybrid_semantic', catalogRelease: 'rel_test', totalEligible: 1, results: [matchItem] },
    });
    renderAt('/discover', [['/discover', <DiscoverPage />]]);

    await waitFor(() => expect(screen.getByText('Riya Rao')).toBeInTheDocument());
    expect(screen.getByText('Likely address')).toBeInTheDocument();
    expect(screen.queryByText('Shared team route')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Explain fit' }));
    expect(within(screen.getByRole('dialog')).getByText('Likely address')).toBeInTheDocument();
  });
});

describe('DraftReviewPage intended recipient', () => {
  it('names the founder with the contact tier and keeps the capture sink unchanged', async () => {
    window.sessionStorage.setItem(
      SESSION_KEY,
      JSON.stringify({
        profileMode: 'sample',
        profileVersion: 1,
        facts: EMPTY_FACTS,
        preferences: {},
        draftsByAff: {
          aff_acme_riya_rao: {
            draftId: 'drf_1',
            revision: 1,
            affiliationId: 'aff_acme_riya_rao',
            founderName: 'Riya Rao',
            companyName: 'Acme Labs',
            profileVersion: 1,
            catalogRelease: 'rel_test',
            angle: 'builder_proof_of_work',
            subject: 'Payments tooling for Acme Labs',
            body: 'Hi Riya,\n\nI built a payments service.',
            generatedClaimMap: [],
            confirmedUserClauses: [],
            warnings: [],
            approval: null,
          },
        },
      }),
    );
    mockApi({
      '/api/v1/catalog/companies': {
        catalogRelease: 'rel_test',
        companies: [
          {
            id: 'cmp_acme',
            name: 'Acme Labs',
            canonicalDomain: 'acme.in',
            city: 'Pune',
            hub: 'Pune',
            sector: 'Fintech',
            stage: 'Seed',
            indiaPresenceType: 'india_hq',
            summary: 'Payments.',
            skillTags: [],
            founders: [
              { affiliationId: 'aff_acme_riya_rao', displayName: 'Riya Rao', role: 'Co-Founder', contactCategory: 'published_shared', contactTier: 'guess' },
            ],
            primarySignal: null,
            discovery: [],
            sourceFamilies: [],
          },
        ],
      },
    });
    renderAt('/drafts/aff_acme_riya_rao/review', [['/drafts/:id/review', <DraftReviewPage />]]);

    expect(screen.getByText('INTENDED RECIPIENT')).toBeInTheDocument();
    expect(await screen.findByText('Best guess')).toBeInTheDocument();
    expect(screen.getByText('capture-sink@example.invalid')).toBeInTheDocument();
  });
});
