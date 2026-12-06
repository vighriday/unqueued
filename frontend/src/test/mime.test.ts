import { describe, expect, it } from 'vitest';
import { gmailComposeLink, mailtoLink, parseMime } from '../lib/mime';

const QP_MIME = [
  'From: Unqueued Capture <capture@unqueued.invalid>',
  'To: capture-sink@example.invalid',
  'Subject: Lab0: a work sample',
  'Content-Type: text/plain; charset="utf-8"',
  'Content-Transfer-Encoding: quoted-printable',
  '',
  'Hi Onkar,',
  '',
  'I have been following the AI accelerators automating complex ERP implementati=',
  'on at Lab0. It=E2=80=99s great.',
  '',
  'Best,',
  'Aarav',
  '',
].join('\r\n');

describe('parseMime', () => {
  it('decodes quoted-printable soft breaks and UTF-8 escapes', () => {
    const { body, encoding, headerLines } = parseMime(QP_MIME);
    expect(encoding).toBe('quoted-printable');
    expect(headerLines[2]).toBe('Subject: Lab0: a work sample');
    expect(body).toBe('Hi Onkar,\n\nI have been following the AI accelerators automating complex ERP implementation at Lab0. It’s great.\n\nBest,\nAarav');
  });

  it('decodes base64 and passes 7bit through', () => {
    const b64 = btoa(String.fromCharCode(...new TextEncoder().encode('Namaste — hello')));
    expect(parseMime(`Content-Transfer-Encoding: base64\n\n${b64}\n`).body).toBe('Namaste — hello');
    expect(parseMime('Subject: x\n\nplain body\n').body).toBe('plain body');
  });
});

describe('mail links', () => {
  it('builds a mailto link with CRLF line breaks and encoded fields', () => {
    const link = mailtoLink('me@example.com', 'Hi & bye', 'a\nb');
    expect(link).toBe('mailto:me%40example.com?subject=Hi%20%26%20bye&body=a%0D%0Ab');
  });

  it('prefills Gmail compose', () => {
    const url = new URL(gmailComposeLink('me@example.com', 'Subject', 'Body'));
    expect(url.hostname).toBe('mail.google.com');
    expect(url.searchParams.get('to')).toBe('me@example.com');
    expect(url.searchParams.get('su')).toBe('Subject');
    expect(url.searchParams.get('body')).toBe('Body');
  });
});
