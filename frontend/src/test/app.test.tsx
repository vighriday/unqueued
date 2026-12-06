import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { csvSafeCell } from '../pages/OutreachPage';
import { LandingPage } from '../pages/LandingPage';
import { DiscoverPage } from '../pages/DiscoverPage';
import { SettingsPage } from '../pages/SettingsPage';
import { extractPdfLocally, extractProposalsFromPastedText } from '../services/pdfClient';
import { WorkspaceProvider } from '../state/workspaceContext';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  window.sessionStorage.clear();
});

describe('LandingPage', () => {
  it('renders core brand hero, interactive chapters, and India hubs map', () => {
    render(
      <WorkspaceProvider>
        <MemoryRouter>
          <LandingPage />
        </MemoryRouter>
      </WorkspaceProvider>,
    );
    expect(screen.getByRole('heading', { level: 1, name: "Don't wait for the opening." })).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/Assignment demonstration/i);

    fireEvent.click(screen.getByText("Find the companies shaping what's next."));
    expect(screen.getAllByText('Bluecopa').length).toBeGreaterThanOrEqual(1);

    fireEvent.click(screen.getByRole('button', { name: 'Mumbai' }));
    expect(screen.getByText('HUB · MUMBAI')).toBeInTheDocument();
  });
});

describe('Client PDF safety & text extraction', () => {
  it('rejects oversized files (> 5 MB) without invoking worker', async () => {
    const bigBlob = new Uint8Array(5 * 1024 * 1024 + 10);
    const file = new File([bigBlob], 'too_big.pdf', { type: 'application/pdf' });
    const res = await extractPdfLocally(file);
    expect(res.status).toBe('error');
    expect(res.message).toMatch(/5 MB/i);
  });

  it('extracts skills, institutions, and project bullets without substring false positives', () => {
    const noisy = extractProposalsFromPastedText(
      'Attended IIT Delhi. Built algorithm for Google Cloud with JavaScript, NoSQL, and trust scoring.',
    );
    const noisyLabels = noisy.map((p) => p.label);
    expect(noisyLabels).toContain('JavaScript');
    expect(noisyLabels).toContain('IIT Delhi');
    expect(noisyLabels).not.toContain('Go');
    expect(noisyLabels).not.toContain('Java');
    expect(noisyLabels).not.toContain('SQL');
    expect(noisyLabels).not.toContain('Rust');

    const proposals = extractProposalsFromPastedText(
      'Skills: Python, FastAPI, PostgreSQL, Go, SQL, Rust\nBuilt a distributed reconciliation service reducing tail latency by 35%.',
    );
    const labels = proposals.map((p) => p.label);
    expect(labels).toContain('Python');
    expect(labels).toContain('FastAPI');
    expect(labels).toContain('Go');
    expect(labels).toContain('SQL');
    expect(labels).toContain('Rust');
    expect(proposals.some((p) => p.kind === 'project')).toBe(true);
  });
});

describe('CSV export formula injection sanitization', () => {
  it('prefixes spreadsheet formula starters cleanly', () => {
    expect(csvSafeCell('=CMD("calc")')).toBe('"\'=CMD(""calc"")"');
    expect(csvSafeCell('+1234')).toBe('"\'+1234"');
    expect(csvSafeCell('-SUM(A1)')).toBe('"\'-SUM(A1)"');
    expect(csvSafeCell('@evil')).toBe('"\'@evil"');
    expect(csvSafeCell('Normal note')).toBe('"Normal note"');
  });
});

describe('DiscoverPage + MatchDrawer + Settings reset', () => {
  it('renders ranked cards from /api/v1/matches, opens drawer, closes on Escape, and resets workspace', async () => {
    const mockMatches = {
      rankVersion: 'hybrid-v1',
      mode: 'hybrid_semantic',
      catalogRelease: 'rel_test_1',
      totalEligible: 1,
      results: [
        {
          affiliationId: 'aff_bluecopa_satya_buddhavarapu',
          founderName: 'Satya Prakash Buddhavarapu',
          founderRole: 'Co-Founder & CEO',
          companyId: 'cmp_bluecopa',
          companyName: 'Bluecopa',
          city: 'Hyderabad',
          sector: 'Fintech / FinOps',
          stage: 'Series A',
          indiaPresenceType: 'india_hq',
          floor: 72.5,
          upper: 77.5,
          coverage: 95.0,
          displayFloor: 73,
          displayUpper: 78,
          features: {
            skillsAndRole: { weight: 35, score: 0.8, known: true },
            projectRelevance: { weight: 30, score: 0.7, known: true },
            timing: { weight: 15, score: 1.0, known: true },
            preferences: { weight: 15, score: 0.566, known: true, knownWeight: 15 },
            commonGround: { weight: 5, score: null, known: false },
          },
          reasons: ['Matched Python & FastAPI tags.'],
          whyNow: 'Active Engineering Roles',
          commonGround: [],
          evidenceIds: ['ev_1'],
          hardUnknownFlags: [],
          contactCategory: 'unresolved',
        },
      ],
    };

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.includes('/api/v1/health')) {
        return new Response(
          JSON.stringify({
            ready: true,
            catalogRelease: 'rel_test_1',
            semanticReady: true,
            rankMode: 'hybrid_semantic',
            modelVersion: 'BAAI/bge-small-en-v1.5@fastembed-onnx',
            affiliationCount: 54,
            companyCount: 30,
          }),
          { status: 200 },
        );
      }
      if (url.includes('/api/v1/matches')) {
        return new Response(JSON.stringify(mockMatches), { status: 200 });
      }
      return new Response('{}', { status: 404 });
    });

    render(
      <MemoryRouter initialEntries={['/discover']}>
        <WorkspaceProvider>
          <Routes>
            <Route path="/discover" element={<DiscoverPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Routes>
        </WorkspaceProvider>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Satya Prakash Buddhavarapu')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Explain fit' }));
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(screen.getByText('Skills & role · 35')).toBeInTheDocument();

    fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('link', { name: 'Workspace settings' }));
    fireEvent.click(screen.getByRole('button', { name: 'Reset workspace' }));
    expect(screen.getByRole('alertdialog')).toBeInTheDocument();
    expect(window.sessionStorage.getItem('unqueued_workspace_v2')).not.toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Erase everything' }));
    expect(window.sessionStorage.getItem('unqueued_workspace_v2')).toBeNull();
  });
});
