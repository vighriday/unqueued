import { parseMime } from '../lib/mime';

interface MimeViewerProps {
  mime: string;
  maxHeight?: string;
}

const HIGHLIGHT = /^(From|To|Subject|Date|Message-ID|X-Unqueued-[\w-]+)$/i;

/** RFC 5322 message with its headers separated, routing headers emphasised and the body decoded for reading. */
export function MimeViewer({ mime, maxHeight = 'max-h-80' }: MimeViewerProps) {
  const { headerLines, body, encoding } = parseMime(mime);
  const headers = headerLines.map((line) => {
    const idx = line.indexOf(':');
    return idx > 0 && !/^\s/.test(line) ? { name: line.slice(0, idx), value: line.slice(idx + 1) } : { name: '', value: line };
  });

  return (
    <div className={`rounded bg-dark-surface text-dark-on-surface font-mono text-mono-sm overflow-auto ${maxHeight}`}>
      <dl className="p-unit-4 border-b border-dark-outline-variant grid grid-cols-[auto_1fr] gap-x-unit-3 gap-y-unit-0.5">
        {headers.map((h, i) =>
          h.name ? (
            <div key={i} className="contents">
              <dt className={HIGHLIGHT.test(h.name) ? 'text-signal-mint' : 'text-dark-on-surface-variant'}>{h.name}:</dt>
              <dd className="break-all">{h.value.trim()}</dd>
            </div>
          ) : (
            <dd key={i} className="col-start-2 break-all text-dark-on-surface-variant">
              {h.value.trim()}
            </dd>
          ),
        )}
      </dl>
      <pre className="p-unit-4 whitespace-pre-wrap break-words font-mono">{body}</pre>
      {encoding !== '7bit' && encoding !== '8bit' && (
        <p className="px-unit-4 pb-unit-3 text-dark-on-surface-variant">Body shown decoded from {encoding}; the .eml file keeps the exact bytes.</p>
      )}
    </div>
  );
}
