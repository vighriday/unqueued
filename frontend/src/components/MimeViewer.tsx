interface MimeViewerProps {
  mime: string;
  maxHeight?: string;
}

const HIGHLIGHT = /^(From|To|Subject|Date|Message-ID|X-Unqueued-[\w-]+)$/i;

/** Raw RFC 5322 message with its headers separated and the routing headers emphasised. */
export function MimeViewer({ mime, maxHeight = 'max-h-80' }: MimeViewerProps) {
  const normalized = mime.replace(/\r\n/g, '\n');
  const split = normalized.indexOf('\n\n');
  const headerBlock = split === -1 ? normalized : normalized.slice(0, split);
  const body = split === -1 ? '' : normalized.slice(split + 2);
  const headers = headerBlock.split('\n').map((line) => {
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
    </div>
  );
}
