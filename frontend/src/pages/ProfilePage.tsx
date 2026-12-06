import { useId, useState } from 'react';
import { Link } from 'react-router-dom';
import { ConfirmDialog } from '../components/Drawer';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { toneClass } from '../lib/labels';
import { extractPdfLocally, extractProposalsFromPastedText } from '../services/pdfClient';
import { MAX_PDF_PAGES } from '../services/pdfProtocol';
import { FACT_LIMITS, useWorkspace } from '../state/workspaceContext';
import type { CandidatePreferences, CandidateProject, ConfirmedFacts, PendingExtractionItem } from '../types/api';

const KIND_LABEL: Record<PendingExtractionItem['kind'], string> = {
  skill: 'Skill',
  project: 'Project',
  institution: 'Education',
  employer: 'Past employer',
  interest: 'Interest',
};

const PENDING_ORDER: Array<PendingExtractionItem['kind']> = ['project', 'employer', 'institution', 'skill', 'interest'];
const KIND_PLURAL: Record<PendingExtractionItem['kind'], string> = {
  skill: 'Skills',
  project: 'Projects',
  institution: 'Education',
  employer: 'Past employers',
  interest: 'Interests',
};

const FACT_FIELD: Record<Exclude<PendingExtractionItem['kind'], 'project'>, 'skills' | 'institutions' | 'pastEmployers' | 'interests'> = {
  skill: 'skills',
  institution: 'institutions',
  employer: 'pastEmployers',
  interest: 'interests',
};

const INPUT = 'rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm';
const SECONDARY_BTN =
  'px-unit-3 py-unit-1.5 rounded border border-light-outline-variant bg-light-surface-container font-label text-label-sm hover:bg-light-surface-container-high disabled:opacity-50';

type TagField = 'skills' | 'institutions' | 'pastEmployers' | 'interests';

function TagEditor({
  field,
  listLabel,
  label,
  placeholder,
  chipPrefix,
}: {
  field: TagField;
  listLabel: string;
  label: string;
  placeholder: string;
  chipPrefix?: string;
}) {
  const { facts, updateFacts } = useWorkspace();
  const [value, setValue] = useState('');
  const inputId = useId();
  const items = facts[field];
  const max = FACT_LIMITS[field];
  const full = items.length >= max;

  const add = (e: React.FormEvent) => {
    e.preventDefault();
    const v = value.trim();
    if (!v || full) return;
    if (!items.some((x) => x.toLowerCase() === v.toLowerCase())) {
      updateFacts((prev: ConfirmedFacts) => ({ ...prev, [field]: [...prev[field], v] }));
    }
    setValue('');
  };

  return (
    <div className="flex flex-col gap-unit-2">
      {items.length > 0 && (
        <ul className="flex flex-wrap gap-unit-2" aria-label={listLabel}>
          {items.map((item) => (
            <li
              key={item}
              className="inline-flex items-center gap-unit-1.5 pl-unit-3 pr-unit-1 py-unit-0.5 rounded-full bg-light-surface-container border border-light-outline-variant font-label text-label-sm"
            >
              {chipPrefix && <span className="font-mono text-mono-sm text-light-on-surface-variant">{chipPrefix}</span>}
              {item}
              <button
                type="button"
                aria-label={`Remove ${item}`}
                onClick={() => updateFacts((prev) => ({ ...prev, [field]: prev[field].filter((x) => x !== item) }))}
                className="h-6 w-6 rounded-full text-light-on-surface-variant hover:text-error hover:bg-light-surface-container-high"
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
      <form onSubmit={add} className="flex flex-col gap-unit-1">
        <label htmlFor={inputId} className="font-label text-label-sm text-light-on-surface-variant">
          {label} <span className="font-mono text-mono-sm">({items.length}/{max})</span>
        </label>
        <div className="flex gap-unit-2">
          <input
            id={inputId}
            type="text"
            value={value}
            maxLength={FACT_LIMITS.tagChars}
            disabled={full}
            onChange={(e) => setValue(e.target.value)}
            placeholder={full ? 'Limit reached; remove one to add another' : placeholder}
            className={`flex-1 min-w-0 ${INPUT}`}
          />
          <button type="submit" disabled={full || !value.trim()} className={SECONDARY_BTN}>
            Add
          </button>
        </div>
      </form>
    </div>
  );
}

function ProjectCard({ project }: { project: CandidateProject }) {
  const { updateFacts } = useWorkspace();
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState(project.title);
  const [summary, setSummary] = useState(project.summary);
  const titleId = useId();
  const summaryId = useId();

  const save = (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !summary.trim()) return;
    updateFacts((prev) => ({
      ...prev,
      projects: prev.projects.map((p) => (p.id === project.id ? { ...p, title: title.trim(), summary: summary.trim() } : p)),
    }));
    setEditing(false);
  };

  if (editing) {
    return (
      <li className="p-unit-4 rounded bg-light-surface border border-light-primary">
        <form onSubmit={save} className="flex flex-col gap-unit-2">
          <label htmlFor={titleId} className="font-label text-label-sm text-light-on-surface-variant">
            Project title
          </label>
          <input id={titleId} value={title} maxLength={FACT_LIMITS.projectTitleChars} onChange={(e) => setTitle(e.target.value)} className={INPUT} />
          <label htmlFor={summaryId} className="font-label text-label-sm text-light-on-surface-variant">
            What you built (one factual sentence)
          </label>
          <textarea
            id={summaryId}
            rows={3}
            value={summary}
            maxLength={FACT_LIMITS.projectSummaryChars}
            onChange={(e) => setSummary(e.target.value)}
            className={INPUT}
          />
          <div className="flex gap-unit-2">
            <button type="submit" disabled={!title.trim() || !summary.trim()} className="px-unit-4 py-unit-1.5 rounded bg-light-primary text-light-on-primary font-label text-label-sm disabled:opacity-50">
              Save project
            </button>
            <button
              type="button"
              onClick={() => {
                setTitle(project.title);
                setSummary(project.summary);
                setEditing(false);
              }}
              className={SECONDARY_BTN}
            >
              Cancel
            </button>
          </div>
        </form>
      </li>
    );
  }

  return (
    <li className="p-unit-4 rounded bg-light-surface border border-light-outline-variant flex justify-between gap-unit-3">
      <div className="min-w-0">
        <strong className="font-title text-title-md block">{project.title}</strong>
        <p className="font-body text-body-sm text-light-on-surface-variant mt-unit-1">{project.summary}</p>
      </div>
      <div className="flex flex-col items-end gap-unit-1 shrink-0 font-label text-label-sm">
        <button type="button" onClick={() => setEditing(true)} aria-label={`Edit ${project.title}`} className="text-light-primary hover:underline">
          Edit
        </button>
        <button
          type="button"
          aria-label={`Remove ${project.title}`}
          onClick={() => updateFacts((prev) => ({ ...prev, projects: prev.projects.filter((x) => x.id !== project.id) }))}
          className="text-light-on-surface-variant hover:text-error"
        >
          Remove
        </button>
      </div>
    </li>
  );
}

type PrefKey = keyof CandidatePreferences;

function PreferenceField({ prefKey, label, placeholder }: { prefKey: PrefKey; label: string; placeholder: string }) {
  const { preferences, updateProfile } = useWorkspace();
  const inputId = useId();
  const clause = preferences[prefKey];

  const setValue = (raw: string) => {
    const value = raw.slice(0, FACT_LIMITS.preferenceChars);
    const next: CandidatePreferences = {
      ...preferences,
      [prefKey]: value.trim() ? { value, hard: clause?.hard ?? false } : null,
    };
    // The target role is both a preference and a confirmed fact; update both in one profile revision.
    updateProfile({
      preferences: next,
      facts: prefKey === 'role' ? (prev) => ({ ...prev, targetRoles: value.trim() ? [value.trim()] : [] }) : undefined,
    });
  };

  return (
    <div className="flex flex-col gap-unit-1.5">
      <label htmlFor={inputId} className="font-label text-label-sm">
        {label}
      </label>
      <input
        id={inputId}
        type="text"
        value={clause?.value ?? ''}
        maxLength={FACT_LIMITS.preferenceChars}
        onChange={(e) => setValue(e.target.value)}
        placeholder={placeholder}
        className={INPUT}
      />
      {clause && (
        <label className="inline-flex items-center gap-unit-1.5 font-mono text-mono-sm text-light-on-surface-variant">
          <input
            type="checkbox"
            checked={clause.hard}
            onChange={(e) => updateProfile({ preferences: { ...preferences, [prefKey]: { ...clause, hard: e.target.checked } } })}
            className="rounded-[4px] border-light-outline text-light-primary"
          />
          Hard filter: exclude startups that clearly don&apos;t match
        </label>
      )}
    </div>
  );
}

export function ProfilePage() {
  const {
    candidateName,
    setCandidateName,
    profileMode,
    profileVersion,
    facts,
    preferences,
    pendingProposals,
    setPendingProposals,
    confirmProposal,
    confirmAllProposals,
    dismissProposal,
    updateFacts,
    loadSampleProfile,
    draftsByAff,
  } = useWorkspace();
  const [confirmingSample, setConfirmingSample] = useState(false);

  const [status, setStatus] = useState<{ tone: 'info' | 'warning' | 'success'; message: string } | null>(null);
  const [extracting, setExtracting] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [pasteText, setPasteText] = useState('');
  const [projTitle, setProjTitle] = useState('');
  const [projSummary, setProjSummary] = useState('');
  const nameId = useId();
  const pasteId = useId();
  const projTitleId = useId();
  const projSummaryId = useId();

  // Readiness mirrors the ranking weights the candidate controls; timing (15) comes from each startup's signals.
  const readiness = [
    { label: 'Skills & role', weight: 35, done: facts.skills.length > 0 || facts.targetRoles.length > 0 },
    { label: 'Projects', weight: 30, done: facts.projects.length > 0 },
    { label: 'Preferences', weight: 15, done: Object.values(preferences).some(Boolean) },
    {
      label: 'Common ground',
      weight: 5,
      done: facts.institutions.length > 0 || facts.pastEmployers.length > 0 || facts.interests.length > 0,
    },
  ];
  const readinessPct = Math.round((readiness.reduce((sum, r) => sum + (r.done ? r.weight : 0), 0) / 85) * 100);

  const proposalKey = (p: PendingExtractionItem) => `${p.kind}:${p.label.toLowerCase()}`;
  const alreadyConfirmed = (p: PendingExtractionItem) => {
    const label = p.label.toLowerCase();
    const existing = p.kind === 'project' ? facts.projects.map((x) => x.title) : facts[FACT_FIELD[p.kind]];
    return existing.some((x) => x.toLowerCase() === label);
  };

  /** Queue only proposals that are neither confirmed nor already pending; returns how many were skipped. */
  const queueProposals = (incoming: PendingExtractionItem[]) => {
    const pending = new Set(pendingProposals.map(proposalKey));
    const fresh = incoming.filter((p) => !alreadyConfirmed(p) && !pending.has(proposalKey(p)));
    setPendingProposals((prev) => [...fresh, ...prev]);
    return incoming.length - fresh.length;
  };

  const skippedNote = (skipped: number) => (skipped > 0 ? ` ${skipped} already in your profile or awaiting review were skipped.` : '');

  const extractFile = async (file: File) => {
    setExtracting(true);
    setStatus({ tone: 'info', message: `Reading "${file.name}" in a browser worker…` });
    const out = await extractPdfLocally(file);
    setExtracting(false);
    if (out.status !== 'ok' || out.proposals.length === 0) {
      setStatus({ tone: out.status === 'ok' ? 'info' : 'warning', message: out.message });
      return;
    }
    const skipped = queueProposals(out.proposals);
    setStatus({
      tone: 'success',
      message: `Read ${Math.min(out.pageCount, MAX_PDF_PAGES)} page(s) in your browser and found ${out.proposals.length - skipped} new fact(s) to review.${skippedNote(skipped)}`,
    });
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const input = e.currentTarget;
    const file = input.files?.[0];
    // Clear the selection so choosing the same file again still fires a change event.
    input.value = '';
    if (file) void extractFile(file);
  };

  const handleDrop = (e: React.DragEvent<HTMLLabelElement>) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file && !extracting) void extractFile(file);
  };

  const handleParsePaste = () => {
    const props = extractProposalsFromPastedText(pasteText);
    if (props.length === 0) {
      setStatus({ tone: 'warning', message: 'No skills, employers or projects recognised in that text. Add them directly below.' });
      return;
    }
    const skipped = queueProposals(props);
    setStatus({
      tone: 'success',
      message: `Proposed ${props.length - skipped} new fact(s) from pasted text. Review them below.${skippedNote(skipped)}`,
    });
  };

  const addProject = (e: React.FormEvent) => {
    e.preventDefault();
    if (!projTitle.trim() || !projSummary.trim() || facts.projects.length >= FACT_LIMITS.projects) return;
    updateFacts((prev) => ({
      ...prev,
      projects: [...prev.projects, { id: `prj_${Date.now()}`, title: projTitle.trim(), summary: projSummary.trim() }],
    }));
    setProjTitle('');
    setProjSummary('');
  };

  return (
    <WorkspaceLayout breadcrumb="Workspace / My profile" stagePill={`Step 1 · Profile · rev ${profileVersion}`}>
      <div className="flex flex-col gap-unit-6">
        <div className="flex flex-wrap items-start justify-between gap-unit-4">
          <div className="max-w-2xl">
            <h1 className="font-headline text-headline-lg-mobile sm:text-headline-lg">Candidate profile</h1>
            <p className="font-body text-body-md text-light-on-surface-variant mt-unit-1">
              {profileMode === 'sample' ? 'Sample profile (Aarav Mehta).' : 'Your own profile.'} Only facts you confirm here are used to
              rank startups and write drafts.
            </p>
          </div>
          <div className="flex flex-wrap gap-unit-3">
            {profileMode !== 'sample' && (
              <button type="button" onClick={() => setConfirmingSample(true)} className={SECONDARY_BTN}>
                Load sample profile
              </button>
            )}
            <Link to="/discover" className="px-unit-5 py-unit-2.5 rounded bg-light-primary text-light-on-primary font-label text-label-md">
              Discover my matches →
            </Link>
          </div>
        </div>

        <section aria-labelledby="readiness-title" className="p-unit-5 rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-unit-3">
          <div className="flex flex-wrap items-baseline justify-between gap-unit-2">
            <h2 id="readiness-title" className="font-title text-title-md">
              Evidence readiness
            </h2>
            <span className="font-headline text-headline-md tabular-nums text-light-primary">{readinessPct}%</span>
          </div>
          <div
            className="h-2 rounded-full bg-light-surface-container overflow-hidden"
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={readinessPct}
            aria-labelledby="readiness-title"
          >
            <div className="h-full bg-light-primary transition-[width] duration-500" style={{ width: `${readinessPct}%` }} />
          </div>
          <ul className="grid grid-cols-2 lg:grid-cols-4 gap-unit-2 font-body text-body-sm">
            {readiness.map((r) => (
              <li key={r.label} className="flex items-center gap-unit-1.5">
                <span aria-hidden className={r.done ? 'text-success' : 'text-light-outline'}>
                  {r.done ? '●' : '○'}
                </span>
                {r.label} <span className="font-mono text-mono-sm text-light-on-surface-variant">· {r.weight}</span>
                <span className="sr-only">{r.done ? 'provided' : 'missing'}</span>
              </li>
            ))}
          </ul>
          <p className="font-body text-body-sm text-light-on-surface-variant">
            The remaining 15 points (timing) come from each startup&apos;s hiring signals. Missing inputs count as <em>unknown</em>,
            never zero: they widen a startup&apos;s fit range instead of lowering it.
          </p>
        </section>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-unit-6">
          <section className="lg:col-span-6 bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-4">
            <h2 className="font-title text-title-md">Read your CV in this browser</h2>
            <div className="flex flex-col gap-unit-1">
              <label htmlFor={nameId} className="font-label text-label-sm">
                Your name (used to sign drafts)
              </label>
              <input
                id={nameId}
                type="text"
                autoComplete="name"
                value={candidateName}
                maxLength={80}
                onChange={(e) => setCandidateName(e.target.value)}
                className={INPUT}
              />
            </div>
            <label
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={handleDrop}
              className={`flex flex-col items-center justify-center gap-unit-2 p-unit-6 rounded-md border-2 border-dashed text-center cursor-pointer transition-colors focus-within:ring-2 focus-within:ring-light-primary ${
                dragging ? 'border-light-primary bg-light-primary/5' : 'border-light-outline-variant hover:border-light-primary'
              } ${extracting ? 'opacity-60 cursor-wait' : ''}`}
            >
              <span className="font-title text-title-md">{extracting ? 'Reading PDF…' : 'Drop a PDF CV or choose a file'}</span>
              <span className="font-body text-body-sm text-light-on-surface-variant">Up to 5 MB; the first {MAX_PDF_PAGES} pages are read. Text-based PDFs only.</span>
              <input type="file" accept="application/pdf,.pdf" disabled={extracting} onChange={handleFileChange} className="sr-only" />
              <span className={SECONDARY_BTN}>Choose PDF</span>
            </label>
            <p className="p-unit-3 rounded bg-light-surface-container font-body text-body-sm text-light-on-surface-variant">
              <strong className="text-light-on-surface">Your file stays on this device.</strong> PDF.js reads it inside a Web Worker and
              nothing is uploaded. Only facts you confirm are sent to the ranking API, which stores nothing. Scanned or encrypted PDFs fall
              back to manual entry.
            </p>
          </section>

          <section className="lg:col-span-6 bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-3">
            <h2 className="font-title text-title-md">Or paste CV text</h2>
            <label htmlFor={pasteId} className="font-label text-label-sm text-light-on-surface-variant">
              Experience, project bullets or a skills line
            </label>
            <textarea
              id={pasteId}
              rows={6}
              value={pasteText}
              onChange={(e) => setPasteText(e.target.value)}
              placeholder={'Backend Intern at Razorpay\nLedger Lens: Built a PostgreSQL-backed reconciliation service in Python'}
              className={`w-full ${INPUT}`}
            />
            <button type="button" onClick={handleParsePaste} disabled={!pasteText.trim()} className={`self-start ${SECONDARY_BTN}`}>
              Propose facts
            </button>
          </section>
        </div>

        <div role="status" aria-live="polite">
          {status && <p className={`p-unit-3 rounded text-body-sm ${toneClass(status.tone)}`}>{status.message}</p>}
        </div>

        {pendingProposals.length > 0 && (
          <section aria-labelledby="pending-title" className="flex flex-col gap-unit-3">
            <div className="flex flex-wrap items-center justify-between gap-unit-3">
              <div>
                <h2 id="pending-title" className="font-title text-title-md">
                  Review proposed facts ({pendingProposals.length})
                </h2>
                <p className="font-body text-body-sm text-light-on-surface-variant">Nothing is used until you confirm it. Each item shows where it came from.</p>
              </div>
              <div className="flex gap-unit-2">
                <button type="button" onClick={confirmAllProposals} className="px-unit-4 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-sm">
                  Confirm all
                </button>
                <button type="button" onClick={() => setPendingProposals([])} className={SECONDARY_BTN}>
                  Dismiss all
                </button>
              </div>
            </div>
            {PENDING_ORDER.map((kind) => {
              const items = pendingProposals.filter((p) => p.kind === kind);
              if (items.length === 0) return null;
              return (
                <div key={kind} className="flex flex-col gap-unit-2">
                  <div className="flex items-center justify-between gap-unit-2 border-b border-light-outline-variant pb-unit-1">
                    <h3 className="font-label text-label-lg">
                      {KIND_PLURAL[kind]} <span className="font-mono text-mono-sm text-light-on-surface-variant">({items.length})</span>
                    </h3>
                    {items.length > 1 && (
                      <button
                        type="button"
                        onClick={() => items.forEach(confirmProposal)}
                        className="font-label text-label-sm text-light-primary hover:underline"
                      >
                        Confirm {items.length} {KIND_PLURAL[kind].toLowerCase()}
                      </button>
                    )}
                  </div>
                  <ul className={`grid grid-cols-1 gap-unit-2 ${kind === 'project' ? 'md:grid-cols-2' : 'sm:grid-cols-2 xl:grid-cols-3'}`}>
                    {items.map((item) => (
                      <li
                        key={item.id}
                        className="bg-light-surface-container-low border border-warning/40 rounded-md px-unit-3 py-unit-2.5 flex items-start justify-between gap-unit-2"
                      >
                        <div className="min-w-0">
                          <p className={`${kind === 'project' ? 'font-title text-title-md' : 'font-label text-label-lg'} break-words`}>{item.label}</p>
                          <p
                            className={`font-mono text-mono-sm text-light-on-surface-variant ${kind === 'project' ? 'line-clamp-3' : 'truncate'}`}
                            title={item.excerpt}
                          >
                            p.{item.page} {item.excerpt}
                          </p>
                        </div>
                        <div className="flex gap-unit-1 shrink-0">
                          <button
                            type="button"
                            onClick={() => confirmProposal(item)}
                            aria-label={`Confirm ${KIND_LABEL[item.kind].toLowerCase()} ${item.label}`}
                            title="Confirm"
                            className="h-8 w-8 rounded bg-light-primary text-light-on-primary font-label text-label-md"
                          >
                            ✓
                          </button>
                          <button
                            type="button"
                            onClick={() => dismissProposal(item.id)}
                            aria-label={`Ignore ${item.label}`}
                            title="Ignore"
                            className="h-8 w-8 rounded border border-light-outline-variant text-light-on-surface-variant hover:text-error font-label text-label-md"
                          >
                            ×
                          </button>
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </section>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-unit-6">
          <section className="lg:col-span-5 bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-5">
            <div className="flex flex-col gap-unit-3">
              <h2 className="font-title text-title-lg">Skills · 35%</h2>
              <TagEditor field="skills" listLabel="Confirmed skills" label="Add a skill" placeholder="e.g. Rust, FastAPI" />
            </div>
            <div className="pt-unit-4 border-t border-light-outline-variant flex flex-col gap-unit-4">
              <div>
                <h3 className="font-title text-title-md">Common ground · 5%</h3>
                <p className="font-body text-body-sm text-light-on-surface-variant">Shared colleges, past companies and interests with a founder.</p>
              </div>
              <TagEditor field="institutions" listLabel="Confirmed colleges" label="College or university" placeholder="e.g. IIT Bombay" chipPrefix="Edu" />
              <TagEditor field="pastEmployers" listLabel="Confirmed past employers" label="Past employer" placeholder="e.g. Razorpay, Freshworks" chipPrefix="Org" />
              <TagEditor field="interests" listLabel="Confirmed interests" label="Domain interest" placeholder="e.g. fintech, voice ai" />
            </div>
          </section>

          <section className="lg:col-span-7 bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-4">
            <h2 className="font-title text-title-lg">
              Projects · 30% <span className="font-mono text-mono-sm text-light-on-surface-variant">({facts.projects.length}/{FACT_LIMITS.projects})</span>
            </h2>
            {facts.projects.length === 0 ? (
              <p className="font-body text-body-sm text-light-on-surface-variant">
                No projects yet. One factual sentence per project is enough; drafts quote only what you write here.
              </p>
            ) : (
              <ul className="flex flex-col gap-unit-3">
                {facts.projects.map((p) => (
                  <ProjectCard key={p.id} project={p} />
                ))}
              </ul>
            )}
            <form onSubmit={addProject} className="flex flex-col gap-unit-2 pt-unit-3 border-t border-light-outline-variant">
              <label htmlFor={projTitleId} className="font-label text-label-sm text-light-on-surface-variant">
                New project title
              </label>
              <input
                id={projTitleId}
                type="text"
                value={projTitle}
                maxLength={FACT_LIMITS.projectTitleChars}
                onChange={(e) => setProjTitle(e.target.value)}
                placeholder="e.g. Ledger Lens"
                className={INPUT}
              />
              <label htmlFor={projSummaryId} className="font-label text-label-sm text-light-on-surface-variant">
                New project: what you built (one factual sentence)
              </label>
              <textarea
                id={projSummaryId}
                rows={2}
                value={projSummary}
                maxLength={FACT_LIMITS.projectSummaryChars}
                onChange={(e) => setProjSummary(e.target.value)}
                placeholder="Built a PostgreSQL-backed reconciliation service in Python for settlement files."
                className={INPUT}
              />
              <button
                type="submit"
                disabled={!projTitle.trim() || !projSummary.trim() || facts.projects.length >= FACT_LIMITS.projects}
                className={`self-start ${SECONDARY_BTN}`}
              >
                Add project
              </button>
            </form>
          </section>
        </div>

        <section className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-4">
          <div>
            <h2 className="font-title text-title-lg">Preferences · 15%</h2>
            <p className="font-body text-body-sm text-light-on-surface-variant">
              Soft preferences adjust the score. A hard filter removes startups that clearly don&apos;t match and flags ones where the
              catalog can&apos;t tell.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-unit-4">
            <PreferenceField prefKey="role" label="Target role" placeholder="e.g. Backend Engineer" />
            <PreferenceField prefKey="sector" label="Preferred sector" placeholder="e.g. Fintech, AI" />
            <PreferenceField prefKey="locationOrRemote" label="Preferred location" placeholder="e.g. Hyderabad, Remote" />
            <PreferenceField prefKey="stage" label="Preferred stage" placeholder="e.g. Seed, Series A" />
          </div>
        </section>
      </div>

      <ConfirmDialog
        open={confirmingSample}
        title="Replace your profile with the sample?"
        body={`Your confirmed facts, preferences and ${Object.keys(draftsByAff).length} draft(s) are replaced by the sample candidate. Tracker entries are kept.`}
        confirmLabel="Load sample"
        tone="danger"
        onCancel={() => setConfirmingSample(false)}
        onConfirm={() => {
          setConfirmingSample(false);
          loadSampleProfile();
        }}
      />
    </WorkspaceLayout>
  );
}
