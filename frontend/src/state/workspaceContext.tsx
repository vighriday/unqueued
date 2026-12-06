import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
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
  OutreachStatus,
  PendingExtractionItem,
  WorkspaceDraftState,
} from '../types/api';
import { migrateOutreachEvent } from './outreach';

export const SESSION_KEY = 'unqueued_workspace_v2';
const LEGACY_SESSION_KEYS = ['unqueued_workspace_v1'];

export type ProfileMode = 'sample' | 'custom';
export type HealthStatus = 'checking' | 'waking' | 'online' | 'offline';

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

/** Mirrors the API's ConfirmedFacts limits so the client never builds a request the server rejects. */
export const FACT_LIMITS = {
  skills: 40,
  projects: 12,
  institutions: 12,
  pastEmployers: 12,
  interests: 20,
  targetRoles: 10,
  tagChars: 100,
  projectTitleChars: 120,
  projectSummaryChars: 600,
  preferenceChars: 80,
} as const;

export const EMPTY_FACTS: ConfirmedFacts = {
  skills: [],
  projects: [],
  institutions: [],
  pastEmployers: [],
  interests: [],
  targetRoles: [],
};

export const DEFAULT_FILTERS: MatchFilters = {
  city: null,
  hub: null,
  sector: null,
  nonBengaluruOnly: false,
  nonYcOnly: false,
  limit: 30,
};

const SAMPLE_PENDING: PendingExtractionItem[] = [
  {
    id: 'sample_pending_1',
    kind: 'skill',
    label: 'Kubernetes',
    excerpt: '"...deployed stateless containers via Kubernetes manifests..."',
    page: 1,
  },
];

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
  shortlist: string[];
  persistPersonalSession: boolean;
}

interface WorkspaceContextValue extends PersistedWorkspace {
  health: HealthResponse | null;
  healthStatus: HealthStatus;
  refreshHealth: () => void;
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
  updateProfile: (patch: { facts?: (prev: ConfirmedFacts) => ConfirmedFacts; preferences?: CandidatePreferences }) => void;
  updateFilters: (filters: MatchFilters) => void;
  setPendingProposals: React.Dispatch<React.SetStateAction<PendingExtractionItem[]>>;
  confirmProposal: (item: PendingExtractionItem) => void;
  confirmAllProposals: () => void;
  dismissProposal: (id: string) => void;
  runMatches: (overrideFilters?: MatchFilters) => Promise<void>;
  saveDraft: (draft: WorkspaceDraftState) => void;
  removeDraft: (affiliationId: string) => void;
  setDraftApproval: (affiliationId: string, approval: DraftReviewResponse | null) => void;
  recordCapturedEvent: (evt: Omit<OutreachEvent, 'status' | 'history'>) => void;
  setOutreachStatus: (captureId: string, status: OutreachStatus, note?: string) => void;
  updateOutreachEvent: (captureId: string, patch: Partial<Pick<OutreachEvent, 'note'>>) => void;
  removeOutreachEvent: (captureId: string) => void;
  toggleShortlist: (affiliationId: string) => void;
  resetWorkspace: () => void;
}

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

function freshWorkspace(): PersistedWorkspace {
  return {
    profileMode: 'sample',
    candidateName: 'Aarav Mehta',
    profileVersion: 1,
    facts: SAMPLE_FACTS,
    preferences: SAMPLE_PREFS,
    filters: DEFAULT_FILTERS,
    pendingProposals: SAMPLE_PENDING,
    draftsByAff: {},
    outreachEvents: [],
    shortlist: [],
    persistPersonalSession: false,
  };
}

function readStorage(key: string): Partial<PersistedWorkspace> | null {
  try {
    const raw = window.sessionStorage.getItem(key);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<PersistedWorkspace>;
    return parsed && parsed.facts && typeof parsed.profileVersion === 'number' ? parsed : null;
  } catch {
    return null;
  }
}

/** Restore this tab's workspace, upgrading older storage formats in place. */
function initialWorkspace(): PersistedWorkspace {
  const stored =
    readStorage(SESSION_KEY) ??
    LEGACY_SESSION_KEYS.map(readStorage).find((value): value is Partial<PersistedWorkspace> => value !== null) ??
    null;
  if (!stored) return freshWorkspace();
  const base = freshWorkspace();
  return {
    ...base,
    ...stored,
    filters: { ...DEFAULT_FILTERS, ...(stored.filters ?? {}) },
    shortlist: Array.isArray(stored.shortlist) ? stored.shortlist : [],
    outreachEvents: (stored.outreachEvents ?? []).map((e) => migrateOutreachEvent(e as unknown as Record<string, unknown>)),
  };
}

function nowIso(): string {
  return new Date().toISOString().replace(/\.\d{3}Z$/, 'Z');
}

export function WorkspaceProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<PersistedWorkspace>(initialWorkspace);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthStatus, setHealthStatus] = useState<HealthStatus>('checking');
  const [matches, setMatches] = useState<MatchesResponse | null>(null);
  const [matchesLoading, setMatchesLoading] = useState(false);
  const [matchesError, setMatchesError] = useState<string | null>(null);
  const [activeDrawerMatch, setActiveDrawerMatch] = useState<MatchResultItem | null>(null);
  const matchesRequestId = useRef(0);

  const refreshHealth = useCallback(() => {
    setHealthStatus('checking');
    // Free hosting sleeps when idle; flag a cold start if the first response is slow.
    const wakeTimer = window.setTimeout(() => setHealthStatus((s) => (s === 'checking' ? 'waking' : s)), 2500);
    api
      .getHealth()
      .then((h) => {
        setHealth(h);
        setHealthStatus('online');
      })
      .catch(() => {
        setHealth(null);
        setHealthStatus('offline');
      })
      .finally(() => window.clearTimeout(wakeTimer));
  }, []);

  useEffect(() => {
    refreshHealth();
  }, [refreshHealth]);

  // Persist the non-sensitive sample, or a personal profile only when the user opted in.
  useEffect(() => {
    try {
      LEGACY_SESSION_KEYS.forEach((k) => window.sessionStorage.removeItem(k));
      if (state.profileMode === 'sample' || state.persistPersonalSession) {
        window.sessionStorage.setItem(SESSION_KEY, JSON.stringify(state));
      } else {
        window.sessionStorage.removeItem(SESSION_KEY);
      }
    } catch {
      // Storage may be unavailable (private mode, quota); the workspace keeps working in memory.
    }
  }, [state]);

  const invalidateMatches = () => {
    setMatches(null);
    setMatchesError(null);
  };

  const setPersistPersonalSession = (val: boolean) => setState((prev) => ({ ...prev, persistPersonalSession: val }));

  const loadSampleProfile = () => {
    invalidateMatches();
    setState((prev) => ({
      ...prev,
      profileMode: 'sample',
      candidateName: 'Aarav Mehta',
      profileVersion: prev.profileVersion + 1,
      facts: SAMPLE_FACTS,
      preferences: SAMPLE_PREFS,
      pendingProposals: SAMPLE_PENDING,
      draftsByAff: {},
    }));
  };

  const startCustomProfile = () => {
    invalidateMatches();
    setState((prev) => ({
      ...prev,
      profileMode: 'custom',
      candidateName: '',
      profileVersion: prev.profileVersion + 1,
      facts: EMPTY_FACTS,
      preferences: {},
      pendingProposals: [],
      draftsByAff: {},
    }));
  };

  const setCandidateName = (name: string) => setState((prev) => ({ ...prev, candidateName: name }));

  const updateProfile: WorkspaceContextValue['updateProfile'] = ({ facts, preferences }) => {
    invalidateMatches();
    setState((prev) => ({
      ...prev,
      profileVersion: prev.profileVersion + 1,
      facts: facts ? facts(prev.facts) : prev.facts,
      preferences: preferences ?? prev.preferences,
    }));
  };

  const updateFacts = (updater: (prev: ConfirmedFacts) => ConfirmedFacts) => updateProfile({ facts: updater });
  const updatePreferences = (preferences: CandidatePreferences) => updateProfile({ preferences });
  const updateFilters = (filters: MatchFilters) => setState((prev) => ({ ...prev, filters }));

  const setPendingProposals: React.Dispatch<React.SetStateAction<PendingExtractionItem[]>> = (action) => {
    setState((prev) => ({
      ...prev,
      pendingProposals: typeof action === 'function' ? action(prev.pendingProposals) : action,
    }));
  };

  const applyProposal = (facts: ConfirmedFacts, item: PendingExtractionItem): ConfirmedFacts => {
    const next = { ...facts };
    const label = item.label.trim().slice(0, FACT_LIMITS.tagChars);
    const addUnique = (list: string[], max: number) =>
      list.length >= max || list.some((x) => x.toLowerCase() === label.toLowerCase()) ? list : [...list, label];
    if (item.kind === 'skill') next.skills = addUnique(next.skills, FACT_LIMITS.skills);
    else if (item.kind === 'interest') next.interests = addUnique(next.interests, FACT_LIMITS.interests);
    else if (item.kind === 'institution') next.institutions = addUnique(next.institutions, FACT_LIMITS.institutions);
    else if (item.kind === 'employer') next.pastEmployers = addUnique(next.pastEmployers, FACT_LIMITS.pastEmployers);
    else if (item.kind === 'project') {
      const project: CandidateProject = {
        id: item.id.slice(0, 64),
        title: item.label.trim().slice(0, FACT_LIMITS.projectTitleChars),
        summary: (item.detail || item.label).trim().slice(0, FACT_LIMITS.projectSummaryChars),
      };
      if (
        next.projects.length < FACT_LIMITS.projects &&
        !next.projects.some((p) => p.title.toLowerCase() === project.title.toLowerCase())
      ) {
        next.projects = [...next.projects, project];
      }
    }
    return next;
  };

  const confirmProposal = (item: PendingExtractionItem) => {
    invalidateMatches();
    setState((prev) => ({
      ...prev,
      profileVersion: prev.profileVersion + 1,
      facts: applyProposal(prev.facts, item),
      pendingProposals: prev.pendingProposals.filter((p) => p.id !== item.id),
    }));
  };

  const confirmAllProposals = () => {
    invalidateMatches();
    setState((prev) => ({
      ...prev,
      profileVersion: prev.profileVersion + 1,
      facts: prev.pendingProposals.reduce(applyProposal, prev.facts),
      pendingProposals: [],
    }));
  };

  const dismissProposal = (id: string) =>
    setState((prev) => ({ ...prev, pendingProposals: prev.pendingProposals.filter((p) => p.id !== id) }));

  const runMatches = async (overrideFilters?: MatchFilters) => {
    const requestId = ++matchesRequestId.current;
    setMatchesLoading(true);
    setMatchesError(null);
    try {
      const resp = await api.postMatches({
        profileVersion: state.profileVersion,
        confirmedFacts: state.facts,
        preferences: state.preferences,
        filters: overrideFilters ?? state.filters,
      });
      // Ignore responses that arrive after a newer request (fast filter changes).
      if (requestId === matchesRequestId.current) setMatches(resp);
    } catch (err) {
      if (requestId === matchesRequestId.current) {
        setMatchesError(err instanceof Error ? err.message : 'Unable to compute matches.');
      }
    } finally {
      if (requestId === matchesRequestId.current) setMatchesLoading(false);
    }
  };

  const saveDraft = (draft: WorkspaceDraftState) =>
    setState((prev) => ({ ...prev, draftsByAff: { ...prev.draftsByAff, [draft.affiliationId]: draft } }));

  const removeDraft = (affiliationId: string) =>
    setState((prev) => {
      const { [affiliationId]: _removed, ...rest } = prev.draftsByAff;
      return { ...prev, draftsByAff: rest };
    });

  const setDraftApproval = (affiliationId: string, approval: DraftReviewResponse | null) => {
    setState((prev) => {
      const current = prev.draftsByAff[affiliationId];
      if (!current) return prev;
      return { ...prev, draftsByAff: { ...prev.draftsByAff, [affiliationId]: { ...current, approval } } };
    });
  };

  const recordCapturedEvent: WorkspaceContextValue['recordCapturedEvent'] = (evt) => {
    setState((prev) => {
      const existing = prev.outreachEvents.find((e) => e.captureId === evt.captureId);
      const event: OutreachEvent = existing
        ? { ...existing, ...evt }
        : { ...evt, status: 'captured', history: [{ at: evt.capturedAt, status: 'captured' }] };
      return { ...prev, outreachEvents: [event, ...prev.outreachEvents.filter((e) => e.captureId !== evt.captureId)] };
    });
  };

  const setOutreachStatus = (captureId: string, status: OutreachStatus, note?: string) => {
    setState((prev) => ({
      ...prev,
      outreachEvents: prev.outreachEvents.map((e) =>
        e.captureId === captureId && e.status !== status
          ? { ...e, status, history: [...e.history, { at: nowIso(), status, ...(note ? { note } : {}) }] }
          : e,
      ),
    }));
  };

  const updateOutreachEvent = (captureId: string, patch: Partial<Pick<OutreachEvent, 'note'>>) => {
    setState((prev) => ({
      ...prev,
      outreachEvents: prev.outreachEvents.map((e) => (e.captureId === captureId ? { ...e, ...patch } : e)),
    }));
  };

  const removeOutreachEvent = (captureId: string) =>
    setState((prev) => ({ ...prev, outreachEvents: prev.outreachEvents.filter((e) => e.captureId !== captureId) }));

  const toggleShortlist = (affiliationId: string) =>
    setState((prev) => ({
      ...prev,
      shortlist: prev.shortlist.includes(affiliationId)
        ? prev.shortlist.filter((id) => id !== affiliationId)
        : [...prev.shortlist, affiliationId],
    }));

  const resetWorkspace = () => {
    try {
      window.sessionStorage.removeItem(SESSION_KEY);
      LEGACY_SESSION_KEYS.forEach((k) => window.sessionStorage.removeItem(k));
    } catch {
      // ignore storage failures; in-memory state is cleared below regardless
    }
    invalidateMatches();
    setActiveDrawerMatch(null);
    setState({
      ...freshWorkspace(),
      profileMode: 'custom',
      candidateName: '',
      facts: EMPTY_FACTS,
      preferences: {},
      pendingProposals: [],
    });
  };

  return (
    <WorkspaceContext.Provider
      value={{
        ...state,
        health,
        healthStatus,
        refreshHealth,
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
        updateProfile,
        updateFilters,
        setPendingProposals,
        confirmProposal,
        confirmAllProposals,
        dismissProposal,
        runMatches,
        saveDraft,
        removeDraft,
        setDraftApproval,
        recordCapturedEvent,
        setOutreachStatus,
        updateOutreachEvent,
        removeOutreachEvent,
        toggleShortlist,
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
