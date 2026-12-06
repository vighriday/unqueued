import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import type { EmailEngineSummary } from '../types/api';
import { prefersReducedMotion, Reveal } from './Reveal';

// Fictional founder at a reserved .example domain: nothing here is a real person or address.
const STEPS = [
  {
    title: 'Company pages',
    caption: "We read the company's own website: the team page, the contact page and the press kit.",
    detail: '3 pages read, 1 shared inbox listed, no founder address',
  },
  {
    title: 'DNS records',
    caption: "Public DNS records name the company's mail server and sometimes list a contact address.",
    detail: 'saltpan.example: mail runs on Google Workspace',
  },
  {
    title: 'Address format learned',
    caption: 'Addresses the company has published for other staff often follow one pattern, so we test that pattern.',
    detail: 'pattern {first name}, seen in 2 of 2 staff addresses',
  },
  {
    title: "Company's mail server asked, nothing sent",
    caption: 'We ask the mail server whether that mailbox exists, then hang up before any message is written.',
    detail: 'mailbox exists: yes, messages sent: 0',
  },
  {
    title: 'Mailbox confirmed',
    caption: "Meher's route is marked Mailbox confirmed. You see that label in the app; the address itself is never shown.",
    detail: 'tier: Mailbox confirmed, address kept private',
  },
];

const STEP_MS = 650;

export function FounderTrailSection({ engine }: { engine: EmailEngineSummary | null | undefined }) {
  const live = engine?.isMeasured && engine.attempted > 0 ? engine : null;
  const trailRef = useRef<HTMLOListElement>(null);
  const [done, setDone] = useState(() => (prefersReducedMotion() ? STEPS.length : 0));

  // Light the trail one step at a time, once, when it first scrolls into view.
  useEffect(() => {
    const el = trailRef.current;
    if (!el || done > 0) return;
    if (!('IntersectionObserver' in window)) return setDone(STEPS.length);
    const obs = new IntersectionObserver(
      ([entry]) => {
        if (entry?.isIntersecting) {
          obs.disconnect();
          setDone(1);
        }
      },
      { threshold: 0, rootMargin: '0px 0px -15% 0px' },
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, [done]);

  useEffect(() => {
    if (done === 0 || done >= STEPS.length) return;
    const t = window.setTimeout(() => setDone(done + 1), STEP_MS);
    return () => window.clearTimeout(t);
  }, [done]);

  return (
    <section
      id="founder-email"
      aria-labelledby="founder-email-title"
      className="relative bg-dark-surface text-dark-on-surface py-unit-24 border-t border-dark-outline-variant overflow-hidden scroll-mt-20 trail-atmosphere"
    >
      {/* DOM order is header, trail, numbers so phones read the trail first; desktop moves the numbers under the header. */}
      <div className="relative max-w-[1280px] mx-auto px-unit-4 sm:px-unit-8 grid grid-cols-1 lg:grid-cols-12 lg:grid-rows-[auto_1fr] gap-x-unit-8 gap-y-unit-12">
        <Reveal className="lg:col-span-5 lg:row-start-1 min-w-0 flex flex-col gap-unit-5">
          <p className="font-mono text-mono-sm text-dark-on-surface-variant">Contact research, step by step</p>
          <h2 id="founder-email-title" className="font-display text-serif-lg text-dark-on-surface text-balance">
            How we find <em className="text-signal-mint whitespace-nowrap">a founder&apos;s email</em>
          </h2>
          <p className="font-body text-body-lg text-dark-on-surface-variant max-w-[34rem] text-pretty">
            No bought lists. For every founder, the engine checks the company&apos;s pages, its DNS records and its mail server, then labels how
            sure it is. Some results are still best guesses, and the label says so.
          </p>
        </Reveal>

        <div className="lg:col-span-6 lg:col-start-7 lg:row-start-1 lg:row-span-2 min-w-0">
          <div className="material-dark rounded-xl p-unit-5 sm:p-unit-8">
            <div className="flex flex-col gap-unit-3 pb-unit-5 mb-unit-6 border-b border-dashed border-warm-ivory/15">
              <span className="self-start px-unit-3 py-unit-1 rounded-full border border-signal-mint/35 font-mono text-mono-sm text-signal-mint">
                Illustrative example
              </span>
              <div>
                <p className="font-display text-[1.75rem] leading-tight text-dark-on-surface">Meher Rao</p>
                <p className="font-body text-body-sm text-dark-on-surface-variant">Co-founder of Saltpan Robotics, a fictional company</p>
              </div>
            </div>

            <ol ref={trailRef} aria-label="Steps for the illustrative founder" className="flex flex-col gap-unit-5">
              {STEPS.map((step, i) => {
                const lit = i < done;
                const last = i === STEPS.length - 1;
                return (
                  <li key={step.title} className="trail-step relative grid grid-cols-[32px_1fr] gap-unit-4" data-lit={lit}>
                    {!last && (
                      <span aria-hidden="true" className="absolute left-[15px] top-9 -bottom-unit-4 w-px bg-warm-ivory/10 overflow-hidden">
                        <span className="trail-link block h-full w-full bg-signal-mint origin-top" />
                      </span>
                    )}
                    <span
                      aria-hidden="true"
                      className="trail-node relative z-10 flex items-center justify-center w-8 h-8 rounded-full border font-mono text-mono-sm tabular-nums"
                    >
                      {last && lit ? <span className="material-symbols-outlined text-[18px]">check</span> : i + 1}
                    </span>
                    <div className="trail-body min-w-0 flex flex-col gap-unit-1 pt-unit-1">
                      <h3 className="font-title text-title-md text-dark-on-surface">{step.title}</h3>
                      <p className="font-body text-body-sm text-dark-on-surface-variant text-pretty">{step.caption}</p>
                      <p className="self-start max-w-full mt-unit-1.5 px-unit-2.5 py-unit-1 rounded-md bg-obsidian/70 border border-warm-ivory/[0.06] font-mono text-mono-sm text-signal-mint/90 break-words">
                        {step.detail}
                      </p>
                    </div>
                  </li>
                );
              })}
            </ol>
          </div>
        </div>

        {live && (
          <div className="lg:col-span-5 lg:row-start-2 lg:self-start min-w-0 flex flex-col gap-unit-6">
            <ul aria-label="From the latest contact search" className="grid grid-cols-2 gap-x-unit-6 gap-y-unit-8">
              {[
                {
                  value: live.found,
                  of: live.attempted,
                  label: 'founders have a confirmed or published address',
                  name: `${live.found} of ${live.attempted} founders have a confirmed or published address`,
                },
                { value: live.tiers.verified, label: 'mailboxes confirmed by the company’s own mail server', mint: true },
                { value: 0, label: `emails sent in ${live.smtpSessions} mail server checks` },
                { value: `₹${live.cashInr.toLocaleString('en-IN')}`, label: 'spent on paid APIs' },
              ].map((f) => (
                <li key={f.label} aria-label={f.name} className="flex flex-col gap-unit-2 pt-unit-4 border-t border-warm-ivory/10">
                  <p className={`font-display text-[2.75rem] leading-none tabular-nums ${f.mint ? 'text-signal-mint' : 'text-dark-on-surface'}`}>
                    <span>{f.value}</span>
                    {f.of !== undefined && <span className="font-display text-[1.5rem] text-dark-on-surface-variant"> of {f.of}</span>}
                  </p>
                  <p className="font-body text-body-sm text-dark-on-surface-variant text-pretty">{f.label}</p>
                </li>
              ))}
            </ul>
            <Link
              to="/data"
              className="self-start rounded font-label text-label-md text-signal-mint underline decoration-signal-mint/40 underline-offset-4 hover:decoration-signal-mint"
            >
              See the full breakdown on the data page
            </Link>
          </div>
        )}
      </div>
    </section>
  );
}
