import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ConfirmDialog, Drawer } from '../components/Drawer';
import { MimeViewer } from '../components/MimeViewer';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { downloadText } from '../lib/draftText';
import { EMAIL_RE, gmailComposeLink, mailtoLink, parseMime } from '../lib/mime';
import { toneClass } from '../lib/labels';
import { OUTREACH_STATUS, OUTREACH_STATUS_ORDER } from '../state/outreach';
import { useWorkspace } from '../state/workspaceContext';
import type { OutreachEvent, OutreachStatus } from '../types/api';

export function csvSafeCell(value: string): string {
  const s = String(value ?? '');
  const escaped = /^[=+\-@\t\r]/.test(s) ? `'${s}` : s;
  return `"${escaped.replace(/"/g, '""')}"`;
}

function formatWhen(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? iso
    : d.toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
}

const STAGES: Array<{ id: 'test' | 'self_test' | 'outreach' | 'outcome'; label: string }> = [
  { id: 'test', label: 'Test captured' },
  { id: 'self_test', label: 'Self-tested' },
  { id: 'outreach', label: 'Sent by you' },
  { id: 'outcome', label: 'Outcome' },
];

function SelfTestPanel({
  event,
  address,
  onAddressChange,
}: {
  event: OutreachEvent;
  address: string;
  onAddressChange: (value: string) => void;
}) {
  const { setOutreachStatus } = useWorkspace();
  const valid = EMAIL_RE.test(address.trim());
  const subject = event.subject ?? '';
  const body = parseMime(event.mime).body;
  const markSent = () => {
    if (event.status === 'captured') setOutreachStatus(event.captureId, 'self_test_sent');
  };
  const linkClass = 'px-unit-3 py-unit-1.5 rounded font-label text-label-sm';

  return (
    <div className="p-unit-3 rounded bg-light-surface border border-light-outline-variant flex flex-col gap-unit-2">
      <label className="flex flex-col gap-unit-1">
        <span className="font-label text-label-sm">Your own email address</span>
        <input
          type="email"
          autoComplete="email"
          value={address}
          onChange={(e) => onAddressChange(e.target.value)}
          placeholder="you@example.com"
          className="rounded px-unit-2.5 py-unit-1.5 bg-light-surface-container-low border border-light-outline-variant text-body-sm"
        />
      </label>
      <p className="font-body text-body-sm text-light-on-surface-variant">
        Opens your own mail app with this exact note addressed to you. You press send; Unqueued never sends email and never sees your inbox.
      </p>
      {valid ? (
        <div className="flex flex-wrap gap-unit-2">
          <a href={mailtoLink(address.trim(), subject, body)} onClick={markSent} className={`${linkClass} bg-light-primary text-light-on-primary`}>
            Open in my mail app
          </a>
          <a
            href={gmailComposeLink(address.trim(), subject, body)}
            target="_blank"
            rel="noopener noreferrer"
            onClick={markSent}
            className={`${linkClass} border border-light-outline-variant hover:bg-light-surface-container`}
          >
            Open in Gmail
          </a>
        </div>
      ) : (
        <p className="font-mono text-mono-sm text-light-on-surface-variant">Enter a valid address to continue.</p>
      )}
    </div>
  );
}

function EventCard({
  event,
  onInspect,
  onRemove,
  selfAddress,
  onSelfAddressChange,
}: {
  event: OutreachEvent;
  onInspect: () => void;
  onRemove: () => void;
  selfAddress: string;
  onSelfAddressChange: (value: string) => void;
}) {
  const { setOutreachStatus, updateOutreachEvent } = useWorkspace();
  const [showHistory, setShowHistory] = useState(false);
  const [showSelfTest, setShowSelfTest] = useState(false);
  const [note, setNote] = useState(event.note);
  const meta = OUTREACH_STATUS[event.status];

  return (
    <li className="p-unit-5 rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-unit-3">
      <div className="flex flex-wrap items-start justify-between gap-unit-3">
        <div className="min-w-0">
          <h3 className="font-title text-title-md">
            <Link to={`/people/${event.affiliationId}`} className="hover:text-light-primary">
              {event.founderName}
            </Link>{' '}
            <span className="font-body text-body-sm text-light-on-surface-variant">· {event.companyName}</span>
          </h3>
          {event.subject && <p className="font-body text-body-sm truncate" title={event.subject}>“{event.subject}”</p>}
          <p className="font-mono text-mono-sm text-light-on-surface-variant">
            rev {event.revision} · captured {formatWhen(event.capturedAt)} · {event.captureId}
          </p>
        </div>
        <span className={`px-unit-2.5 py-unit-1 rounded-full font-mono text-mono-sm ${toneClass(meta.tone)}`}>{meta.label}</span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-unit-3">
        <label className="flex flex-col gap-unit-1">
          <span className="font-label text-label-sm text-light-on-surface-variant">Status</span>
          <select
            value={event.status}
            onChange={(e) => setOutreachStatus(event.captureId, e.target.value as OutreachStatus)}
            className="rounded px-unit-2.5 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
          >
            {OUTREACH_STATUS_ORDER.map((s) => (
              <option key={s} value={s}>
                {OUTREACH_STATUS[s].label}
              </option>
            ))}
          </select>
          <span className="font-body text-body-sm text-light-on-surface-variant">{meta.description}</span>
        </label>
        <label className="flex flex-col gap-unit-1">
          <span className="font-label text-label-sm text-light-on-surface-variant">Note</span>
          <textarea
            rows={2}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            onBlur={() => note !== event.note && updateOutreachEvent(event.captureId, { note })}
            placeholder="Follow-up date, reply summary, next step…"
            className="rounded px-unit-2.5 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
          />
        </label>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-unit-2 pt-unit-2 border-t border-light-outline-variant">
        <button
          type="button"
          onClick={() => setShowHistory((v) => !v)}
          aria-expanded={showHistory}
          className="font-label text-label-sm text-light-on-surface-variant hover:text-light-primary"
        >
          {showHistory ? 'Hide' : 'Show'} timeline ({event.history.length})
        </button>
        <div className="flex flex-wrap gap-unit-3 font-label text-label-sm">
          <button
            type="button"
            onClick={() => setShowSelfTest((v) => !v)}
            aria-expanded={showSelfTest}
            className="text-light-primary hover:underline"
          >
            Send a test to myself
          </button>
          <button type="button" onClick={onInspect} className="text-light-primary hover:underline">
            Inspect email
          </button>
          <button type="button" onClick={() => downloadText(event.emlFilename, event.mime, 'message/rfc822')} className="text-light-primary hover:underline">
            Download .eml
          </button>
          <button type="button" onClick={onRemove} className="text-light-on-surface-variant hover:text-error">
            Remove
          </button>
        </div>
      </div>
      {showSelfTest && <SelfTestPanel event={event} address={selfAddress} onAddressChange={onSelfAddressChange} />}
      {showHistory && (
        <ol className="border-l-2 border-light-outline-variant pl-unit-4 flex flex-col gap-unit-2">
          {event.history.map((h, i) => (
            <li key={`${h.at}-${i}`} className="font-body text-body-sm">
              <span className="font-mono text-mono-sm text-light-on-surface-variant">{formatWhen(h.at)}</span> ·{' '}
              {OUTREACH_STATUS[h.status]?.label ?? h.status}
              {h.note ? ` — ${h.note}` : ''}
            </li>
          ))}
        </ol>
      )}
    </li>
  );
}

export function OutreachPage() {
  const { outreachEvents, draftsByAff, removeOutreachEvent, profileMode, persistPersonalSession, setPersistPersonalSession } = useWorkspace();
  const [inspecting, setInspecting] = useState<OutreachEvent | null>(null);
  const [removing, setRemoving] = useState<OutreachEvent | null>(null);
  // Kept in memory only, never stored: the address is used to prefill the user's own mail app.
  const [selfAddress, setSelfAddress] = useState('');

  const captured = new Set(outreachEvents.map((e) => e.draftId));
  const inProgress = Object.values(draftsByAff).filter((d) => !captured.has(d.draftId));
  const byStage = STAGES.map((s) => ({ ...s, count: outreachEvents.filter((e) => OUTREACH_STATUS[e.status].stage === s.id).length }));

  const exportCsv = () => {
    const header = ['captureId', 'founder', 'company', 'subject', 'revision', 'capturedAt', 'status', 'statusChanges', 'note'];
    const rows = outreachEvents.map((ev) =>
      [
        csvSafeCell(ev.captureId),
        csvSafeCell(ev.founderName),
        csvSafeCell(ev.companyName),
        csvSafeCell(ev.subject ?? ''),
        String(ev.revision),
        csvSafeCell(ev.capturedAt),
        csvSafeCell(OUTREACH_STATUS[ev.status].label),
        String(ev.history.length),
        csvSafeCell(ev.note),
      ].join(','),
    );
    downloadText('unqueued-outreach-tracker.csv', [header.join(','), ...rows].join('\r\n'), 'text/csv;charset=utf-8');
  };

  return (
    <WorkspaceLayout breadcrumb="Workspace / Outreach tracker" stagePill="Step 4 · Track">
      <div className="flex flex-col gap-unit-6">
        <div className="flex flex-wrap items-end justify-between gap-unit-4">
          <div className="max-w-2xl">
            <h1 className="font-headline text-headline-lg-mobile sm:text-headline-lg">Outreach tracker</h1>
            <p className="font-body text-body-md text-light-on-surface-variant mt-unit-1">
              Test captures and real outcomes stay separate. A founder only counts as contacted when you mark a note{' '}
              <strong>Sent by me</strong> after sending it from your own email.
            </p>
          </div>
          {outreachEvents.length > 0 && (
            <button type="button" onClick={exportCsv} className="px-unit-4 py-unit-2 rounded border border-light-outline-variant bg-light-surface-container-low font-label text-label-sm hover:bg-light-surface-container">
              Export CSV
            </button>
          )}
        </div>

        {profileMode === 'custom' && !persistPersonalSession && outreachEvents.length > 0 && (
          <div className="p-unit-4 rounded bg-info-container/60 text-on-info-container font-body text-body-sm flex flex-wrap items-center justify-between gap-unit-3">
            <span>Your personal tracker lives in memory and clears on reload. Keep it for this tab’s session?</span>
            <button type="button" onClick={() => setPersistPersonalSession(true)} className="px-unit-3 py-unit-1.5 rounded bg-light-surface border border-light-outline-variant font-label text-label-sm text-light-on-surface">
              Keep in this tab
            </button>
          </div>
        )}

        <dl className="grid grid-cols-2 sm:grid-cols-4 gap-unit-3">
          {byStage.map((s) => (
            <div key={s.id} className="p-unit-4 rounded-md bg-light-surface-container-low border border-light-outline-variant">
              <dt className="font-mono text-mono-sm text-light-on-surface-variant">{s.label}</dt>
              <dd className="font-headline text-headline-md tabular-nums">{s.count}</dd>
            </div>
          ))}
        </dl>

        {inProgress.length > 0 && (
          <section className="flex flex-col gap-unit-2">
            <h2 className="font-title text-title-md">In progress ({inProgress.length})</h2>
            <ul className="flex flex-wrap gap-unit-2">
              {inProgress.map((d) => (
                <li key={d.affiliationId}>
                  <Link
                    to={d.approval ? `/drafts/${d.affiliationId}/review` : `/drafts/${d.affiliationId}`}
                    className="inline-flex items-center gap-unit-2 px-unit-3 py-unit-1.5 rounded border border-light-outline-variant bg-light-surface-container-low font-label text-label-sm hover:border-light-primary"
                  >
                    {d.founderName} · {d.companyName}
                    <span className="font-mono text-mono-sm text-light-on-surface-variant">{d.approval ? 'reviewed' : 'draft'}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        )}

        {outreachEvents.length === 0 ? (
          <div className="p-unit-8 rounded-md bg-light-surface-container-low border border-light-outline-variant text-center flex flex-col items-center gap-unit-3">
            <h2 className="font-title text-title-lg">No captured test emails yet</h2>
            <p className="font-body text-body-sm text-light-on-surface-variant max-w-md">
              Review a draft and capture it as a test email. It appears here with its exact MIME, and you can track what happens
              after you send it yourself.
            </p>
            <Link to={inProgress.length ? '/drafts' : '/discover'} className="px-unit-5 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-md">
              {inProgress.length ? 'Go to drafts' : 'Open Discover'}
            </Link>
          </div>
        ) : (
          <ul className="flex flex-col gap-unit-4">
            {outreachEvents.map((ev) => (
              <EventCard
                key={ev.captureId}
                event={ev}
                onInspect={() => setInspecting(ev)}
                onRemove={() => setRemoving(ev)}
                selfAddress={selfAddress}
                onSelfAddressChange={setSelfAddress}
              />
            ))}
          </ul>
        )}
      </div>

      <Drawer
        open={Boolean(inspecting)}
        onClose={() => setInspecting(null)}
        eyebrow="Captured test email"
        title={inspecting?.emlFilename ?? ''}
        subtitle="Exact RFC 5322 message addressed to the .invalid sink. Nothing was sent."
        width="lg"
        footer={
          inspecting && (
            <button
              type="button"
              onClick={() => downloadText(inspecting.emlFilename, inspecting.mime, 'message/rfc822')}
              className="px-unit-4 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-sm"
            >
              Download {inspecting.emlFilename}
            </button>
          )
        }
      >
        {inspecting && <MimeViewer mime={inspecting.mime} maxHeight="max-h-none" />}
      </Drawer>

      <ConfirmDialog
        open={Boolean(removing)}
        title="Remove this tracker entry?"
        body="The captured test email and its timeline are removed from this tab. This can’t be undone."
        confirmLabel="Remove"
        tone="danger"
        onCancel={() => setRemoving(null)}
        onConfirm={() => {
          if (removing) removeOutreachEvent(removing.captureId);
          setRemoving(null);
        }}
      />
    </WorkspaceLayout>
  );
}
