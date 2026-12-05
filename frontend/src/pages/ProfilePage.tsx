import { useState } from 'react';
import { Link } from 'react-router-dom';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { extractPdfLocally, extractProposalsFromPastedText } from '../services/pdfClient';
import { useWorkspace } from '../state/workspaceContext';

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
    dismissProposal,
    updateFacts,
    updatePreferences,
    loadSampleProfile,
  } = useWorkspace();

  const [pdfStatusMsg, setPdfStatusMsg] = useState<string | null>(null);
  const [pdfStatusTone, setPdfStatusTone] = useState<'info' | 'warning' | 'success'>('info');
  const [extracting, setExtracting] = useState(false);
  const [pasteText, setPasteText] = useState('');

  const [skillInput, setSkillInput] = useState('');
  const [projTitle, setProjTitle] = useState('');
  const [projSummary, setProjSummary] = useState('');
  const [instInput, setInstInput] = useState('');
  const [empInput, setEmpInput] = useState('');
  const [interestInput, setInterestInput] = useState('');
  const [roleInput, setRoleInput] = useState('');

  const completeness = Math.min(
    100,
    Math.round(
      (facts.skills.length > 0 ? 35 : 0) +
        (facts.projects.length > 0 ? 35 : 0) +
        (Object.values(preferences).some(Boolean) ? 20 : 0) +
        (facts.interests.length > 0 || facts.institutions.length > 0 || facts.pastEmployers.length > 0 ? 10 : 0),
    ),
  );

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const input = e.currentTarget;
    const file = input.files?.[0];
    // Clear the selection so choosing the same file again still fires a change event.
    input.value = '';
    if (!file) return;
    setExtracting(true);
    setPdfStatusTone('info');
    setPdfStatusMsg(`Extracting "${file.name}" inside browser worker...`);
    const out = await extractPdfLocally(file);
    setExtracting(false);
    setPdfStatusMsg(out.message);
    setPdfStatusTone(out.status === 'ok' ? 'success' : 'warning');
    if (out.proposals.length > 0) {
      setPendingProposals((prev) => [...out.proposals, ...prev]);
    }
  };

  const handleParsePaste = () => {
    const props = extractProposalsFromPastedText(pasteText);
    if (props.length === 0) {
      setPdfStatusTone('warning');
      setPdfStatusMsg('No structured keywords detected in pasted text. Add skills or projects directly below.');
      return;
    }
    setPendingProposals((prev) => [...props, ...prev]);
    setPdfStatusTone('success');
    setPdfStatusMsg(`Proposed ${props.length} fact(s) from pasted text. Confirm each item below.`);
  };

  return (
    <WorkspaceLayout breadcrumb="Workspace / My profile" stagePill={`Stage 1: Profile · v${profileVersion}`}>
      <div className="flex flex-col gap-unit-6">
        <div className="flex flex-wrap items-center justify-between gap-unit-4">
          <div>
            <h1 className="font-headline text-headline-lg">Candidate profile</h1>
            <p className="font-body text-body-md text-light-on-surface-variant">
              Mode: <strong>{profileMode === 'sample' ? 'Sample profile' : 'Custom profile'}</strong> · Evidence readiness:{' '}
              <strong className="text-light-primary">{completeness}%</strong>
            </p>
          </div>
          <div className="flex flex-wrap gap-unit-3">
            {profileMode !== 'sample' && (
              <button
                type="button"
                onClick={loadSampleProfile}
                className="px-unit-4 py-unit-2.5 rounded border border-light-outline-variant font-label text-label-md hover:bg-light-surface-container"
              >
                Load sample profile
              </button>
            )}
            <Link
              to="/discover"
              className="px-unit-5 py-unit-2.5 rounded bg-light-primary text-light-on-primary font-label text-label-md"
            >
              Discover my matches →
            </Link>
          </div>
        </div>

        {/* Name + Local PDF Worker Upload */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-unit-6">
          <div className="lg:col-span-6 bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-4">
            <h2 className="font-title text-title-md">Local PDF CV extraction (Browser Worker)</h2>
            <p className="font-body text-body-sm text-light-on-surface-variant">
              Files (&le; 5 MB, &le; 10 pages) parse strictly in a local Web Worker. Scanned or encrypted PDFs safely fall back to manual input.
            </p>
            <label className="flex flex-col gap-unit-1">
              <span className="font-label text-label-sm">Your display name (for draft sign-off)</span>
              <input
                type="text"
                value={candidateName}
                onChange={(e) => setCandidateName(e.target.value)}
                className="rounded px-unit-3 py-unit-2 bg-light-surface border border-light-outline-variant text-body-sm"
              />
            </label>
            <label className="block">
              <span className="sr-only">Upload PDF resume</span>
              <input
                type="file"
                accept="application/pdf,.pdf"
                disabled={extracting}
                onChange={handleFileChange}
                className="block w-full text-body-sm text-light-on-surface-variant file:mr-unit-3 file:py-unit-2 file:px-unit-4 file:rounded file:border file:border-light-outline-variant file:bg-light-surface-container file:font-label file:text-label-sm"
              />
            </label>
            {pdfStatusMsg && (
              <div
                className={`p-unit-3 rounded text-body-sm ${
                  pdfStatusTone === 'success'
                    ? 'bg-success-container/50 text-on-success-container'
                    : pdfStatusTone === 'warning'
                      ? 'bg-warning-container/60 text-on-warning-container'
                      : 'bg-info-container/60 text-on-info-container'
                }`}
              >
                {pdfStatusMsg}
              </div>
            )}
          </div>

          <div className="lg:col-span-6 bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-3">
            <h2 className="font-title text-title-md">Or paste resume / project text manually</h2>
            <textarea
              rows={4}
              value={pasteText}
              onChange={(e) => setPasteText(e.target.value)}
              placeholder="Paste bullet points (e.g., Built a Python + FastAPI telemetry service...)"
              className="w-full rounded px-unit-3 py-unit-2 bg-light-surface border border-light-outline-variant text-body-sm"
            />
            <button
              type="button"
              onClick={handleParsePaste}
              className="self-start px-unit-4 py-unit-2 rounded border border-light-outline-variant bg-light-surface-container font-label text-label-sm hover:bg-light-surface-container-high"
            >
              Extract proposed facts
            </button>
          </div>
        </div>

        {/* Pending Proposed Extractions */}
        {pendingProposals.length > 0 && (
          <div className="flex flex-col gap-unit-3">
            <h2 className="font-title text-title-md">Pending review ({pendingProposals.length})</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-unit-3">
              {pendingProposals.map((item) => (
                <div
                  key={item.id}
                  className="bg-light-surface-container-low border border-warning/40 rounded-md p-unit-4 flex items-center justify-between gap-unit-3"
                >
                  <div className="min-w-0">
                    <span className="px-unit-2 py-unit-0.5 rounded-full bg-warning-container text-on-warning-container font-mono text-mono-sm">
                      {item.kind} · p.{item.page}
                    </span>
                    <p className="font-title text-title-md mt-unit-1 truncate">{item.label}</p>
                    <p className="font-mono text-mono-sm text-light-on-surface-variant truncate">{item.excerpt}</p>
                  </div>
                  <div className="flex gap-unit-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => confirmProposal(item)}
                      className="px-unit-3 py-unit-1.5 rounded bg-light-primary text-light-on-primary font-label text-label-sm"
                    >
                      Confirm
                    </button>
                    <button
                      type="button"
                      onClick={() => dismissProposal(item.id)}
                      className="px-unit-2.5 py-unit-1.5 rounded border border-light-outline-variant font-label text-label-sm"
                    >
                      Ignore
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Confirmed Skills, Background & Projects */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-unit-6">
          <div className="lg:col-span-5 bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-4">
            <h2 className="font-title text-title-lg">Confirmed skills ({facts.skills.length})</h2>
            <div className="flex flex-wrap gap-unit-2">
              {facts.skills.map((s) => (
                <span
                  key={s}
                  className="inline-flex items-center gap-unit-1.5 px-unit-3 py-unit-1 rounded-full bg-light-surface-container border border-light-outline-variant font-label text-label-sm"
                >
                  {s}
                  <button
                    type="button"
                    aria-label={`Remove ${s}`}
                    onClick={() =>
                      updateFacts((prev) => ({
                        ...prev,
                        skills: prev.skills.filter((x) => x !== s),
                      }))
                    }
                    className="text-light-on-surface-variant hover:text-error"
                  >
                    ×
                  </button>
                </span>
              ))}
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const val = skillInput.trim();
                if (val && !facts.skills.includes(val)) {
                  updateFacts((prev) => ({ ...prev, skills: [...prev.skills, val] }));
                  setSkillInput('');
                }
              }}
              className="flex gap-unit-2"
            >
              <input
                type="text"
                value={skillInput}
                onChange={(e) => setSkillInput(e.target.value)}
                placeholder="Add skill (e.g. Rust, FastAPI)..."
                className="flex-1 rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
              />
              <button
                type="submit"
                className="px-unit-4 py-unit-1.5 rounded bg-light-surface-container border border-light-outline-variant font-label text-label-sm"
              >
                Add
              </button>
            </form>

            <div className="pt-unit-3 border-t border-light-outline-variant flex flex-col gap-unit-3">
              <h3 className="font-title text-title-md">Background &amp; interests (5% Common Ground)</h3>
              <div className="flex flex-wrap gap-unit-2">
                {facts.institutions.map((i) => (
                  <span key={i} className="px-unit-2.5 py-unit-1 rounded bg-info-container/50 text-on-info-container font-mono text-mono-sm">
                    Edu: {i}
                    <button
                      type="button"
                      className="ml-unit-1.5"
                      onClick={() =>
                        updateFacts((p) => ({ ...p, institutions: p.institutions.filter((x) => x !== i) }))
                      }
                    >
                      ×
                    </button>
                  </span>
                ))}
                {facts.pastEmployers.map((emp) => (
                  <span key={emp} className="px-unit-2.5 py-unit-1 rounded bg-success-container/40 text-on-success-container font-mono text-mono-sm">
                    Org: {emp}
                    <button
                      type="button"
                      className="ml-unit-1.5"
                      onClick={() =>
                        updateFacts((p) => ({ ...p, pastEmployers: p.pastEmployers.filter((x) => x !== emp) }))
                      }
                    >
                      ×
                    </button>
                  </span>
                ))}
                {facts.interests.map((intr) => (
                  <span key={intr} className="px-unit-2.5 py-unit-1 rounded bg-light-surface-container font-mono text-mono-sm">
                    {intr}
                    <button
                      type="button"
                      className="ml-unit-1.5"
                      onClick={() =>
                        updateFacts((p) => ({ ...p, interests: p.interests.filter((x) => x !== intr) }))
                      }
                    >
                      ×
                    </button>
                  </span>
                ))}
              </div>
              <div className="grid grid-cols-1 gap-unit-2">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const v = instInput.trim();
                    if (v && !facts.institutions.includes(v)) {
                      updateFacts((p) => ({ ...p, institutions: [...p.institutions, v] }));
                      setInstInput('');
                    }
                  }}
                  className="flex gap-unit-1.5"
                >
                  <input
                    type="text"
                    value={instInput}
                    onChange={(e) => setInstInput(e.target.value)}
                    placeholder="Institution (e.g. IIT Bombay)..."
                    className="w-full rounded px-unit-2.5 py-unit-1 bg-light-surface border border-light-outline-variant text-body-sm"
                  />
                  <button
                    type="submit"
                    className="px-unit-2.5 py-unit-1 rounded border border-light-outline-variant text-label-sm shrink-0"
                  >
                    + Edu
                  </button>
                </form>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const v = empInput.trim();
                    if (v && !facts.pastEmployers.includes(v)) {
                      updateFacts((p) => ({ ...p, pastEmployers: [...p.pastEmployers, v] }));
                      setEmpInput('');
                    }
                  }}
                  className="flex gap-unit-1.5"
                >
                  <input
                    type="text"
                    value={empInput}
                    onChange={(e) => setEmpInput(e.target.value)}
                    placeholder="Prior company (e.g. Freshworks, Meta)..."
                    className="w-full rounded px-unit-2.5 py-unit-1 bg-light-surface border border-light-outline-variant text-body-sm"
                  />
                  <button
                    type="submit"
                    className="px-unit-2.5 py-unit-1 rounded border border-light-outline-variant text-label-sm shrink-0"
                  >
                    + Org
                  </button>
                </form>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const v = interestInput.trim();
                    if (v && !facts.interests.includes(v)) {
                      updateFacts((p) => ({ ...p, interests: [...p.interests, v] }));
                      setInterestInput('');
                    }
                  }}
                  className="flex gap-unit-1.5"
                >
                  <input
                    type="text"
                    value={interestInput}
                    onChange={(e) => setInterestInput(e.target.value)}
                    placeholder="Domain interest (e.g. finops, voice ai)..."
                    className="w-full rounded px-unit-2.5 py-unit-1 bg-light-surface border border-light-outline-variant text-body-sm"
                  />
                  <button
                    type="submit"
                    className="px-unit-2.5 py-unit-1 rounded border border-light-outline-variant text-label-sm shrink-0"
                  >
                    + Tag
                  </button>
                </form>
              </div>
            </div>
          </div>

          <div className="lg:col-span-7 bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-4">
            <h2 className="font-title text-title-lg">Confirmed projects ({facts.projects.length})</h2>
            <div className="flex flex-col gap-unit-3">
              {facts.projects.map((p) => (
                <div key={p.id} className="p-unit-4 rounded bg-light-surface border border-light-outline-variant flex justify-between gap-unit-3">
                  <div>
                    <strong className="font-title text-title-md block">{p.title}</strong>
                    <p className="font-body text-body-sm text-light-on-surface-variant mt-unit-1">{p.summary}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      updateFacts((prev) => ({
                        ...prev,
                        projects: prev.projects.filter((x) => x.id !== p.id),
                      }))
                    }
                    className="text-label-sm text-light-on-surface-variant hover:text-error shrink-0 self-start"
                  >
                    Remove
                  </button>
                </div>
              ))}
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (projTitle.trim() && projSummary.trim()) {
                  updateFacts((prev) => ({
                    ...prev,
                    projects: [
                      ...prev.projects,
                      {
                        id: `prj_${Date.now()}`,
                        title: projTitle.trim(),
                        summary: projSummary.trim(),
                      },
                    ],
                  }));
                  setProjTitle('');
                  setProjSummary('');
                }
              }}
              className="flex flex-col gap-unit-2 pt-unit-3 border-t border-light-outline-variant"
            >
              <input
                type="text"
                value={projTitle}
                onChange={(e) => setProjTitle(e.target.value)}
                placeholder="Project title..."
                className="rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
              />
              <textarea
                rows={2}
                value={projSummary}
                onChange={(e) => setProjSummary(e.target.value)}
                placeholder="One-sentence factual summary of what you built..."
                className="rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
              />
              <button
                type="submit"
                className="self-start px-unit-4 py-unit-1.5 rounded bg-light-surface-container border border-light-outline-variant font-label text-label-sm"
              >
                Add project
              </button>
            </form>
          </div>
        </div>

        {/* Target Roles & Preferences */}
        <div className="bg-light-surface-container-low border border-light-outline-variant rounded-md p-unit-6 flex flex-col gap-unit-4">
          <h2 className="font-title text-title-lg">Preferences &amp; hard filters (15% ranking slice)</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-unit-4">
            <div className="flex flex-col gap-unit-1.5 text-label-sm">
              <span>Preferred sector</span>
              <input
                type="text"
                value={preferences.sector?.value || ''}
                onChange={(e) =>
                  updatePreferences({
                    ...preferences,
                    sector: e.target.value.trim()
                      ? { value: e.target.value, hard: preferences.sector?.hard ?? false }
                      : null,
                  })
                }
                placeholder="e.g. Fintech, AI"
                className="rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
              />
              {preferences.sector && (
                <label className="inline-flex items-center gap-unit-1.5 font-mono text-mono-sm text-light-on-surface-variant">
                  <input
                    type="checkbox"
                    checked={preferences.sector.hard}
                    onChange={(e) =>
                      updatePreferences({
                        ...preferences,
                        sector: preferences.sector
                          ? { ...preferences.sector, hard: e.target.checked }
                          : null,
                      })
                    }
                    className="rounded border-light-outline text-light-primary"
                  />
                  <span>Hard requirement</span>
                </label>
              )}
            </div>

            <div className="flex flex-col gap-unit-1.5 text-label-sm">
              <span>Preferred location</span>
              <input
                type="text"
                value={preferences.locationOrRemote?.value || ''}
                onChange={(e) =>
                  updatePreferences({
                    ...preferences,
                    locationOrRemote: e.target.value.trim()
                      ? { value: e.target.value, hard: preferences.locationOrRemote?.hard ?? false }
                      : null,
                  })
                }
                placeholder="e.g. Hyderabad, Mumbai, India"
                className="rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
              />
              {preferences.locationOrRemote && (
                <label className="inline-flex items-center gap-unit-1.5 font-mono text-mono-sm text-light-on-surface-variant">
                  <input
                    type="checkbox"
                    checked={preferences.locationOrRemote.hard}
                    onChange={(e) =>
                      updatePreferences({
                        ...preferences,
                        locationOrRemote: preferences.locationOrRemote
                          ? { ...preferences.locationOrRemote, hard: e.target.checked }
                          : null,
                      })
                    }
                    className="rounded border-light-outline text-light-primary"
                  />
                  <span>Hard requirement</span>
                </label>
              )}
            </div>

            <div className="flex flex-col gap-unit-1.5 text-label-sm">
              <span>Preferred stage</span>
              <input
                type="text"
                value={preferences.stage?.value || ''}
                onChange={(e) =>
                  updatePreferences({
                    ...preferences,
                    stage: e.target.value.trim()
                      ? { value: e.target.value, hard: preferences.stage?.hard ?? false }
                      : null,
                  })
                }
                placeholder="e.g. Seed, Series A"
                className="rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
              />
              {preferences.stage && (
                <label className="inline-flex items-center gap-unit-1.5 font-mono text-mono-sm text-light-on-surface-variant">
                  <input
                    type="checkbox"
                    checked={preferences.stage.hard}
                    onChange={(e) =>
                      updatePreferences({
                        ...preferences,
                        stage: preferences.stage
                          ? { ...preferences.stage, hard: e.target.checked }
                          : null,
                      })
                    }
                    className="rounded border-light-outline text-light-primary"
                  />
                  <span>Hard requirement</span>
                </label>
              )}
            </div>

            <div className="flex flex-col gap-unit-1.5 text-label-sm">
              <span>Target role</span>
              <input
                type="text"
                value={preferences.role?.value || roleInput}
                onChange={(e) => {
                  const val = e.target.value;
                  setRoleInput(val);
                  updatePreferences({
                    ...preferences,
                    role: val.trim() ? { value: val, hard: preferences.role?.hard ?? false } : null,
                  });
                  updateFacts((p) => ({
                    ...p,
                    targetRoles: val.trim() ? [val.trim()] : [],
                  }));
                }}
                placeholder="e.g. Backend Engineer"
                className="w-full rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
              />
              {preferences.role && (
                <label className="inline-flex items-center gap-unit-1.5 font-mono text-mono-sm text-light-on-surface-variant">
                  <input
                    type="checkbox"
                    checked={preferences.role.hard}
                    onChange={(e) =>
                      updatePreferences({
                        ...preferences,
                        role: preferences.role ? { ...preferences.role, hard: e.target.checked } : null,
                      })
                    }
                    className="rounded border-light-outline text-light-primary"
                  />
                  <span>Hard requirement</span>
                </label>
              )}
            </div>
          </div>
        </div>
      </div>
    </WorkspaceLayout>
  );
}
