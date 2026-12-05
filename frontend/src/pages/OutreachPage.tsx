import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useWorkspace } from '../state/workspaceContext';
import type { OutreachEvent } from '../types/api';

export function csvSafeCell(value: string): string {
  const s = String(value ?? '');
  const escaped = /^[=+\-@\t\r]/.test(s) ? `'${s}` : s;
  return `"${escaped.replace(/"/g, '""')}"`;
}

export function OutreachPage() {
  const { outreachEvents, updateOutreachEvent } = useWorkspace();
  const [selectedMimeEvent, setSelectedMimeEvent] = useState<OutreachEvent | null>(null);

  useEffect(() => {
    if (!selectedMimeEvent) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setSelectedMimeEvent(null);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [selectedMimeEvent]);

  const exportCsv = () => {
    const header = ['captureId', 'founderName', 'companyName', 'revision', 'state', 'capturedAt', 'sink', 'manualOutcome', 'note'];
    const lines = [
      header.join(','),
      ...outreachEvents.map((ev) =>
        [
          csvSafeCell(ev.captureId),
          csvSafeCell(ev.founderName),
          csvSafeCell(ev.companyName),
          String(ev.revision),
          csvSafeCell(ev.state),
          csvSafeCell(ev.capturedAt),
          csvSafeCell(ev.fixedCaptureSink),
          csvSafeCell(ev.manualOutcome),
          csvSafeCell(ev.note),
        ].join(','),
      ),
    ];
    const blob = new Blob([lines.join('\r\n')], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'unqueued-outreach-tracker.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  const downloadEml = (ev: OutreachEvent) => {
    const blob = new Blob([ev.mime], { type: 'message/rfc822' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = ev.emlFilename;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <WorkspaceLayout breadcrumb="Workspace / Outreach Tracker" stagePill="Stage 4: Track">
      <div className="flex flex-col gap-unit-6">
        <div className="flex flex-wrap items-center justify-between gap-unit-4">
          <div>
            <h1 className="font-headline text-headline-lg">Outreach tracker</h1>
            <p className="font-body text-body-md text-light-on-surface-variant">
              Capture receipts are strictly separated from real outreach outcomes. No founder is ever marked contacted from a test capture.
            </p>
          </div>
          {outreachEvents.length > 0 && (
            <button
              type="button"
              onClick={exportCsv}
              className="px-unit-4 py-unit-2 rounded border border-light-outline-variant bg-light-surface-container-low font-label text-label-sm hover:bg-light-surface-container"
            >
              Export sanitized CSV
            </button>
          )}
        </div>

        {outreachEvents.length === 0 ? (
          <div className="p-unit-8 rounded-md bg-light-surface-container-low border border-light-outline-variant text-center flex flex-col items-center gap-unit-3">
            <h2 className="font-title text-title-lg">No captured test messages yet</h2>
            <p className="font-body text-body-sm text-light-on-surface-variant max-w-md">
              Select a founder in Discover, review your grounded draft, and capture an RFC 5322 <code className="font-mono">.eml</code> test message to inspect it here.
            </p>
            <Link to="/discover" className="px-unit-5 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-md">
              Open Discover →
            </Link>
          </div>
        ) : (
          <div className="bg-light-surface-container-low border border-light-outline-variant rounded-md overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-light-outline-variant bg-light-surface-container">
                  <th className="px-unit-4 py-unit-3 font-label text-label-md">Intended Founder</th>
                  <th className="px-unit-4 py-unit-3 font-label text-label-md">Capture State</th>
                  <th className="px-unit-4 py-unit-3 font-label text-label-md">Manual Status</th>
                  <th className="px-unit-4 py-unit-3 font-label text-label-md">Notes</th>
                  <th className="px-unit-4 py-unit-3 font-label text-label-md">MIME / .eml</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-light-outline-variant font-body text-body-sm">
                {outreachEvents.map((ev) => (
                  <tr key={ev.captureId}>
                    <td className="px-unit-4 py-unit-3">
                      <strong>{ev.founderName}</strong>
                      <span className="block text-light-on-surface-variant">
                        {ev.companyName} · rev_{ev.revision}
                      </span>
                    </td>
                    <td className="px-unit-4 py-unit-3">
                      <span className="px-unit-2.5 py-unit-1 rounded-full bg-info-container text-on-info-container font-mono text-mono-sm">
                        {ev.state}
                      </span>
                      <span className="block font-mono text-mono-sm text-light-on-surface-variant mt-unit-1">
                        {ev.capturedAt.slice(0, 19).replace('T', ' ')}Z
                      </span>
                    </td>
                    <td className="px-unit-4 py-unit-3">
                      <select
                        value={ev.manualOutcome}
                        onChange={(e) =>
                          updateOutreachEvent(ev.captureId, {
                            manualOutcome: e.target.value as OutreachEvent['manualOutcome'],
                          })
                        }
                        className="rounded px-unit-2.5 py-unit-1 bg-light-surface border border-light-outline-variant font-mono text-mono-sm"
                      >
                        <option value="Not contacted (capture only)">Not contacted (capture only)</option>
                        <option value="Self-test confirmed">Self-test confirmed</option>
                        <option value="Follow-up note only">Follow-up note only</option>
                      </select>
                    </td>
                    <td className="px-unit-4 py-unit-3">
                      <input
                        type="text"
                        value={ev.note}
                        onChange={(e) => updateOutreachEvent(ev.captureId, { note: e.target.value })}
                        className="w-full min-w-[160px] rounded px-unit-2.5 py-unit-1 bg-light-surface border border-light-outline-variant text-body-sm"
                      />
                    </td>
                    <td className="px-unit-4 py-unit-3 whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => setSelectedMimeEvent(ev)}
                        className="text-light-primary hover:underline font-label text-label-sm mr-unit-3"
                      >
                        Inspect MIME
                      </button>
                      <button
                        type="button"
                        onClick={() => downloadEml(ev)}
                        className="font-mono text-mono-sm text-light-on-surface-variant hover:text-light-on-surface"
                      >
                        .eml ↓
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selectedMimeEvent && (
        <div
          className="fixed inset-0 z-50 bg-obsidian/40 flex justify-end"
          role="dialog"
          aria-modal="true"
          onClick={() => setSelectedMimeEvent(null)}
        >
          <div
            className="w-full max-w-xl bg-light-surface-container-low border-l border-light-outline-variant p-unit-6 overflow-y-auto flex flex-col gap-unit-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-light-outline-variant pb-unit-3">
              <div>
                <span className="font-mono text-mono-sm text-light-primary">CAPTURED MIME ARTIFACT</span>
                <h2 className="font-title text-title-lg">{selectedMimeEvent.emlFilename}</h2>
              </div>
              <button
                type="button"
                onClick={() => setSelectedMimeEvent(null)}
                className="px-unit-3 py-unit-1 rounded border border-light-outline-variant"
              >
                Close
              </button>
            </div>
            <pre className="p-unit-4 rounded bg-dark-surface text-dark-on-surface font-mono text-mono-sm overflow-x-auto whitespace-pre-wrap">
              {selectedMimeEvent.mime}
            </pre>
            <button
              type="button"
              onClick={() => downloadEml(selectedMimeEvent)}
              className="self-start px-unit-4 py-unit-2 rounded bg-light-primary text-light-on-primary font-label text-label-sm"
            >
              Download {selectedMimeEvent.emlFilename}
            </button>
          </div>
        </div>
      )}
    </WorkspaceLayout>
  );
}
