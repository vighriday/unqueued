import React, { createContext, useContext, useEffect, useState } from 'react';
import { api } from '../services/api';
import type {
  CandidatePreferences,
  CandidateProject,
  ConfirmedFacts,
  DraftReviewResponse,
  HealthResponse,
  MatchFilters,
  MatchesResponse,
  MatchResultItem,
  OutreachEvent,
  PendingExtractionItem,
  WorkspaceDraftState,
} from '../types/api';

const SESSION_KEY = 'unqueued_workspace_v1';

export type ProfileMode = 'sample' | 'custom';

export const SAMPLE_FACTS: ConfirmedFacts = {
  skills: ['Python', 'FastAPI', 'PostgreSQL', 'TypeScript', 'React', 'SQL'],
  projects: [
    {
      id: 'prj_ledger_diff',
      title: 'Automated Ledger & Reconciliation Pipeline',
      summary:
        'Built a Python + FastAPI + PostgreSQL ingestion service validating multi-bank settlement events with sub-50ms query latency.',
    },
    {
      id: 'prj_semantic_search',
      title: 'Local Vector Retrieval Service',
      summary:
        'Implemented an ONNX embedding index and citation linker for technical engineering documents without external API keys.',
    },
  ],
  institutions: ['IIT Bombay'],
  pastEmployers: [],
  interests: ['finops', 'developer tools', 'distributed systems'],
  targetRoles: ['Backend Engineer', 'Founding Engineer'],
};

export const SAMPLE_PREFS: CandidatePreferences = {
  sector: { value: 'Fintech', hard: false },
  role: { value: 'Backend Engineer', hard: false },
  locationOrRemote: { value: 'Hyderabad', hard: false },
  stage: null,
};

export const EMPTY_FACTS: ConfirmedFacts = {
  skills: [],
  projects: [],
  institutions: [],
  pastEmployers: [],
  interests: [],
  targetRoles: [],
};

interface PersistedWorkspace {
  profileMode: ProfileMode;
  candidateName: string;
  profileVersion: number;
  facts: ConfirmedFacts;
  preferences: CandidatePreferences;
  filters: MatchFilters;
  pendingProposals: PendingExtractionItem[];
  draftsByAff: Record<string, WorkspaceDraftState>;
  outreachEvents: OutreachEvent[];
  persistPersonalSession: boolean;
}

interface WorkspaceContextValue extends PersistedWorkspace {
  health: HealthResponse | null;
  matches: MatchesResponse | null;
  matchesLoading: boolean;
  matchesError: string | null;
  activeDrawerMatch: MatchResultItem | null;
  setActiveDrawerMatch: (item: MatchResultItem | null) => void;
  setPersistPersonalSession: (val: boolean) => void;
  loadSampleProfile: () => void;
  startCustomProfile: () => void;
  setCandidateName: (name: string) => void;
  updateFacts: (updater: (prev: ConfirmedFacts) => ConfirmedFacts) => void;
  updatePreferences: (prefs: CandidatePreferences) => void;
  updateFilters: (filters: MatchFilters) => void;
  setPendingProposals: React.Dispatch<React.SetStateAction<PendingExtractionItem[]>>;
  confirmProposal: (item: PendingExtractionItem) => void;
  dismissProposal: (id: string) => void;
  runMatches: (overrideFilters?: MatchFilters) => Promise<void>;
  saveDraft: (draft: WorkspaceDraftState) => void;
  setDraftApproval: (affiliationId: string, approval: DraftReviewResponse | null) => void;
  recordCapturedEvent: (evt: OutreachEvent) => void;
  updateOutreachEvent: (captureId: string, patch: Partial<OutreachEvent>) => void;
  resetWorkspace: () => void;
}

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

function initialWorkspace(): PersistedWorkspace {
  try {
    const raw = window.sessionStorage.getItem(SESSION_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as PersistedWorkspace;
      if (parsed && parsed.facts && typeof parsed.profileVersion === 'number') {
        return parsed;
      }
    }
  } catch {
    // ignore storage read failures
  }
  return {
    profileMode: 'sample',
    candidateName: 'Aarav Mehta',
    profileVersion: 1,
    facts: SAMPLE_FACTS,
    preferences: SAMPLE_PREFS,
    filters: { city: null, sector: null, nonBengaluruOnly: false, nonYcOnly: false, limit: 15 },
    pendingProposals: [
      {
        id: 'sample_pending_1',
        kind: 'skill',
        label: 'Kubernetes',
        excerpt: '"...deployed stateless containers via Kubernetes manifests..."',
        page: 1,
      },
    ],
    draftsByAff: {},
    outreachEvents: [],
    persistPersonalSession: false,
  };
}

export function WorkspaceProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<PersistedWorkspace>(initialWorkspace);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [matches, setMatches] = useState<MatchesResponse | null>(null);
  const [matchesLoading, setMatchesLoading] = useState(false);
  const [matchesError, setMatchesError] = useState<string | null>(null);
  const [activeDrawerMatch, setActiveDrawerMatch] = useState<MatchResultItem | null>(null);

  useEffect(() => {
    api
      .getHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  // Persist non-sensitive sample mode or explicitly opted-in personal session only
  useEffect(() => {
    try {
      if (state.profileMode === 'sample' || state.persistPersonalSession) {
        window.sessionStorage.setItem(SESSION_KEY, JSON.stringify(state));
      } else {
        window.sessionStorage.removeItem(SESSION_KEY);
      }
    } catch {
      // ignore storage write failures
    }
  }, [state]);

  const setPersistPersonalSession = (val: boolean) => {
    setState((prev) => ({ ...prev, persistPersonalSession: val }));
  };

  const loadSampleProfile = () => {
    setMatches(null);
    setMatchesError(null);
    setState((prev) => ({
      ...prev,
      profileMode: 'sample',
      candidateName: 'Aarav Mehta',
      profileVersion: prev.profileVersion + 1,
      facts: SAMPLE_FACTS,
      preferences: SAMPLE_PREFS,
      pendingProposals: [
        {
          id: 'sample_pending_1',
          kind: 'skill',
          label: 'Kubernetes',
          excerpt: '"...deployed stateless containers via Kubernetes manifests..."',
          page: 1,
        },
      ],
      draftsByAff: {},
    }));
  };

  const startCustomProfile = () => {
    setMatches(null);
    setMatchesError(null);
    setState((prev) => ({
      ...prev,
      profileMode: 'custom',
      candidateName: 'Candidate',
      profileVersion: prev.profileVersion + 1,
      facts: EMPTY_FACTS,
      preferences: {},
      pendingProposals: [],
      draftsByAff: {},
    }));
  };

  const setCandidateName = (name: string) => {
    setState((prev) => ({ ...prev, candidateName: name }));
  };

  const updateFacts = (updater: (prev: ConfirmedFacts) => ConfirmedFacts) => {
    setMatches(null);
    setState((prev) => ({
      ...prev,
      profileVersion: prev.profileVersion + 1,
      facts: updater(prev.facts),
    }));
  };

  const updatePreferences = (preferences: CandidatePreferences) => {
    setMatches(null);
    setState((prev) => ({
      ...prev,
      profileVersion: prev.profileVersion + 1,
      preferences,
    }));
  };

  const updateFilters = (filters: MatchFilters) => {
    setState((prev) => ({ ...prev, filters }));
  };

  const setPendingProposals: React.Dispatch<React.SetStateAction<PendingExtractionItem[]>> = (
    action,
  ) => {
    setState((prev) => ({
      ...prev,
      pendingProposals:
        typeof action === 'function' ? action(prev.pendingProposals) : action,
    }));
  };

  const confirmProposal = (item: PendingExtractionItem) => {
    setMatches(null);
    setState((prev) => {
      const nextFacts = { ...prev.facts };
      if (item.kind === 'skill' && !nextFacts.skills.includes(item.label)) {
        nextFacts.skills = [...nextFacts.skills, item.label];
      } else if (item.kind === 'interest' && !nextFacts.interests.includes(item.label)) {
        nextFacts.interests = [...nextFacts.interests, item.label];
      } else if (item.kind === 'institution' && !nextFacts.institutions.includes(item.label)) {
        nextFacts.institutions = [...nextFacts.institutions, item.label];
      } else if (item.kind === 'project') {
        const newProj: CandidateProject = {
          id: item.id,
          title: item.label,
          summary: item.detail || item.label,
        };
        if (!nextFacts.projects.some((p) => p.title === newProj.title)) {
          nextFacts.projects = [...nextFacts.projects, newProj];
        }
      }
      return {
        ...prev,
        profileVersion: prev.profileVersion + 1,
        facts: nextFacts,
        pendingProposals: prev.pendingProposals.filter((p) => p.id !== item.id),
      };
    });
  };

  const dismissProposal = (id: string) => {
    setState((prev) => ({
      ...prev,
      pendingProposals: prev.pendingProposals.filter((p) => p.id !== id),
    }));
  };

  const runMatches = async (overrideFilters?: MatchFilters) => {
    setMatchesLoading(true);
    setMatchesError(null);
    try {
      const resp = await api.postMatches({
        profileVersion: state.profileVersion,
        confirmedFacts: state.facts,
        preferences: state.preferences,
        filters: overrideFilters ?? state.filters,
      });
      setMatches(resp);
    } catch (err) {
      setMatchesError(err instanceof Error ? err.message : 'Unable to compute matches.');
    } finally {
      setMatchesLoading(false);
    }
  };

  const saveDraft = (draft: WorkspaceDraftState) => {
    setState((prev) => ({
      ...prev,
      draftsByAff: { ...prev.draftsByAff, [draft.affiliationId]: draft },
    }));
  };

  const setDraftApproval = (affiliationId: string, approval: DraftReviewResponse | null) => {
    setState((prev) => {
      const current = prev.draftsByAff[affiliationId];
      if (!current) return prev;
      return {
        ...prev,
        draftsByAff: {
          ...prev.draftsByAff,
          [affiliationId]: { ...current, approval },
        },
      };
    });
  };

  const recordCapturedEvent = (evt: OutreachEvent) => {
    setState((prev) => {
      const filtered = prev.outreachEvents.filter((e) => e.captureId !== evt.captureId);
      return { ...prev, outreachEvents: [evt, ...filtered] };
    });
  };

  const updateOutreachEvent = (captureId: string, patch: Partial<OutreachEvent>) => {
    setState((prev) => ({
      ...prev,
      outreachEvents: prev.outreachEvents.map((e) =>
        e.captureId === captureId ? { ...e, ...patch } : e,
      ),
    }));
  };

  const resetWorkspace = () => {
    try {
      window.sessionStorage.removeItem(SESSION_KEY);
    } catch {
      // ignore
    }
    setMatches(null);
    setMatchesError(null);
    setActiveDrawerMatch(null);
    setState({
      profileMode: 'custom',
      candidateName: 'Candidate',
      profileVersion: 1,
      facts: EMPTY_FACTS,
      preferences: {},
      filters: { city: null, sector: null, nonBengaluruOnly: false, nonYcOnly: false, limit: 15 },
      pendingProposals: [],
      draftsByAff: {},
      outreachEvents: [],
      persistPersonalSession: false,
    });
  };

  return (
    <WorkspaceContext.Provider
      value={{
        ...state,
        health,
        matches,
        matchesLoading,
        matchesError,
        activeDrawerMatch,
        setActiveDrawerMatch,
        setPersistPersonalSession,
        loadSampleProfile,
        startCustomProfile,
        setCandidateName,
        updateFacts,
        updatePreferences,
        updateFilters,
        setPendingProposals,
        confirmProposal,
        dismissProposal,
        runMatches,
        saveDraft,
        setDraftApproval,
        recordCapturedEvent,
        updateOutreachEvent,
        resetWorkspace,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace() {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) throw new Error('useWorkspace must be used inside WorkspaceProvider');
  return ctx;
}
