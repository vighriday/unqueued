/** Split a captured RFC 5322 message into unfolded header lines and its decoded text body. */
export function parseMime(mime: string): { headerLines: string[]; body: string; encoding: string } {
  const text = mime.replace(/\r\n/g, '\n');
  const split = text.indexOf('\n\n');
  const head = split === -1 ? text : text.slice(0, split);
  const raw = split === -1 ? '' : text.slice(split + 2);
  const headerLines = head.split('\n');
  const unfolded = head.replace(/\n[ \t]+/g, ' ');
  const encoding = (/^content-transfer-encoding:\s*([\w-]+)/im.exec(unfolded)?.[1] ?? '7bit').toLowerCase();

  let bytes: Uint8Array | null = null;
  if (encoding === 'quoted-printable') {
    const soft = raw.replace(/=\n/g, '');
    const out: number[] = [];
    for (let i = 0; i < soft.length; i++) {
      const hex = soft.slice(i + 1, i + 3);
      if (soft[i] === '=' && /^[0-9A-F]{2}$/i.test(hex)) {
        out.push(parseInt(hex, 16));
        i += 2;
      } else {
        out.push(soft.charCodeAt(i));
      }
    }
    bytes = Uint8Array.from(out);
  } else if (encoding === 'base64') {
    const bin = atob(raw.replace(/\s+/g, ''));
    bytes = Uint8Array.from(bin, (ch) => ch.charCodeAt(0));
  }
  const body = bytes ? new TextDecoder('utf-8').decode(bytes) : raw;
  return { headerLines, body: body.replace(/\n+$/, ''), encoding };
}

/** A `mailto:` link that opens the user's own mail app; the app itself never sends anything. */
export function mailtoLink(to: string, subject: string, body: string): string {
  // RFC 6068: line breaks in the body are CRLF.
  return `mailto:${encodeURIComponent(to)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body.replace(/\n/g, '\r\n'))}`;
}

/** Gmail's compose screen, prefilled, for people who use Gmail in the browser. */
export function gmailComposeLink(to: string, subject: string, body: string): string {
  const q = new URLSearchParams({ view: 'cm', fs: '1', to, su: subject, body });
  return `https://mail.google.com/mail/?${q.toString()}`;
}

export const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
