import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';

const CHAPTERS = [
  {
    badge: '01 · BEFORE POSTINGS',
    title: "Opportunity isn't limited to job boards.",
    desc: 'Early-stage teams hire through direct technical conversations months before a role goes public.',
  },
  {
    badge: '02 · HUB SIGNALS',
    title: "Find the companies shaping what's next.",
    desc: 'Surface dated engineering notes across Bengaluru, Delhi NCR, Mumbai, Pune, Hyderabad, and Chennai.',
  },
  {
    badge: '03 · TRANSPARENT FIT',
    title: 'Discover where your skills belong.',
    desc: 'Link verified projects directly to startup technical needs — never opaque black-box scores.',
  },
  {
    badge: '04 · HUMAN APPROVAL',
    title: 'Turn a signal into a conversation.',
    desc: 'Draft grounded notes with explicit claim citations and approve every test capture yourself.',
  },
];

export function NarrativeSection() {
  const [scene, setScene] = useState(0);
  const refs = useRef<Array<HTMLDivElement | null>>([]);

  useEffect(() => {
    if (!('IntersectionObserver' in window)) return;
    const obs = new IntersectionObserver(
      (entries) => {
        entries.forEach((en) => {
          if (en.isIntersecting) {
            const idx = Number(en.target.getAttribute('data-scene'));
            if (!Number.isNaN(idx)) setScene(idx);
          }
        });
      },
      { rootMargin: '-35% 0px -45% 0px' },
    );
    refs.current.forEach((el) => {
      if (el) obs.observe(el);
    });
    return () => obs.disconnect();
  }, []);

  return (
    <section id="narrative" className="bg-dark-surface text-dark-on-surface border-t border-dark-outline-variant py-unit-20">
      <div className="max-w-[1280px] mx-auto px-unit-4 sm:px-unit-8 grid grid-cols-1 lg:grid-cols-12 gap-unit-10 items-start">
        <div className="lg:col-span-5 min-w-0 flex flex-col gap-unit-8 lg:py-unit-4">
          {CHAPTERS.map((ch, idx) => {
            const active = scene === idx;
            return (
              <div
                key={ch.badge}
                ref={(el) => {
                  refs.current[idx] = el;
                }}
                data-scene={idx}
                role="button"
                tabIndex={0}
                aria-pressed={active}
                onClick={() => setScene(idx)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    setScene(idx);
                  }
                }}
                className={`border-l-2 pl-unit-5 py-unit-2 cursor-pointer transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-signal-mint ${
                  active ? 'border-signal-mint' : 'border-dark-outline-variant'
                }`}
              >
                <span
                  className={`font-mono text-mono-sm block mb-unit-1 ${
                    active ? 'text-signal-mint' : 'text-dark-on-surface-variant'
                  }`}
                >
                  {ch.badge}
                </span>
                <h2 className="font-headline text-headline-md text-dark-on-surface mb-unit-1">{ch.title}</h2>
                <p className="font-body text-body-sm text-dark-on-surface-variant">{ch.desc}</p>
              </div>
            );
          })}
        </div>

        <div className="lg:col-span-7 min-w-0 w-full lg:sticky lg:top-24 bg-dark-surface-container-low border border-dark-outline-variant rounded-lg p-unit-6 sm:p-unit-8 min-h-[420px] flex flex-col justify-between gap-unit-6">
          <div className="flex items-center justify-between border-b border-dark-outline-variant pb-unit-3">
            <span className="font-mono text-mono-md text-signal-mint">{CHAPTERS[scene].badge}</span>
            <span className="font-mono text-mono-sm text-dark-on-surface-variant">Interactive visual</span>
          </div>

          <div className="flex-1 flex flex-col justify-center gap-unit-4">
            {scene === 0 && (
              <div className="anim-stage-enter flex flex-col gap-unit-5">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-unit-4">
                  <div className="p-unit-4 rounded bg-dark-surface border border-dark-outline-variant">
                    <span className="font-mono text-mono-sm text-dark-on-surface-variant block">PUBLIC JOB BOARDS</span>
                    <strong className="font-mono text-headline-md text-dark-on-surface-variant mt-unit-1 block">0 listings</strong>
                    <span className="font-body text-body-sm text-dark-on-surface-variant mt-unit-1 block">No formal role posted yet</span>
                  </div>
                  <div className="p-unit-4 rounded bg-dark-surface border border-signal-mint/60">
                    <span className="font-mono text-mono-sm text-signal-mint block">DIRECT SIGNALS</span>
                    <strong className="font-mono text-headline-md text-signal-mint mt-unit-1 block">Active teams</strong>
                    <span className="font-body text-body-sm text-dark-on-surface mt-unit-1 block">Engineering notes &amp; early hiring</span>
                  </div>
                </div>
                <svg viewBox="0 0 460 110" className="w-full h-auto" aria-hidden="true">
                  <line x1="20" y1="55" x2="440" y2="55" stroke="#2A322E" strokeWidth="1.5" />
                  <circle cx="70" cy="55" r="7" fill="#B8F4D1" />
                  <circle cx="70" cy="55" r="14" fill="none" stroke="#B8F4D1" strokeWidth="1.2" className="anim-pulse-ring" />
                  <text x="42" y="88" fill="#B8F4D1" fontFamily="IBM Plex Mono, monospace" fontSize="10">T-90d · Signal</text>
                  <circle cx="230" cy="55" r="6" fill="#376756" />
                  <text x="192" y="88" fill="#C4CCC7" fontFamily="IBM Plex Mono, monospace" fontSize="10">T-30d · Outreach</text>
                  <circle cx="390" cy="55" r="5" fill="#57605C" />
                  <text x="352" y="88" fill="#C4CCC7" fontFamily="IBM Plex Mono, monospace" fontSize="10">T-0 · Job Board</text>
                </svg>
              </div>
            )}

            {scene === 1 && (
              <div className="anim-stage-enter grid grid-cols-1 sm:grid-cols-2 gap-unit-3">
                <div className="p-unit-4 rounded bg-dark-surface border border-signal-mint/50">
                  <div className="flex justify-between font-mono text-mono-sm"><span className="text-signal-mint">HYDERABAD</span><span className="text-dark-on-surface-variant">Curated</span></div>
                  <strong className="font-title text-title-md text-dark-on-surface block mt-unit-1">Bluecopa</strong>
                  <span className="font-body text-body-sm text-dark-on-surface-variant">AI-native finance observability</span>
                </div>
                <div className="p-unit-4 rounded bg-dark-surface border border-dark-outline-variant">
                  <div className="flex justify-between font-mono text-mono-sm"><span className="text-signal-mint">PUNE</span><span className="text-dark-on-surface-variant">Curated</span></div>
                  <strong className="font-title text-title-md text-dark-on-surface block mt-unit-1">CoEdge</strong>
                  <span className="font-body text-body-sm text-dark-on-surface-variant">Distributed edge GPU cloud</span>
                </div>
                <div className="p-unit-4 rounded bg-dark-surface border border-dark-outline-variant">
                  <div className="flex justify-between font-mono text-mono-sm"><span className="text-signal-mint">GURUGRAM</span><span className="text-dark-on-surface-variant">Curated</span></div>
                  <strong className="font-title text-title-md text-dark-on-surface block mt-unit-1">Bitscale</strong>
                  <span className="font-body text-body-sm text-dark-on-surface-variant">Programmable GTM data layer</span>
                </div>
                <div className="p-unit-4 rounded bg-dark-surface border border-dark-outline-variant">
                  <div className="flex justify-between font-mono text-mono-sm"><span className="text-signal-mint">MUMBAI</span><span className="text-dark-on-surface-variant">Curated</span></div>
                  <strong className="font-title text-title-md text-dark-on-surface block mt-unit-1">Neysa</strong>
                  <span className="font-body text-body-sm text-dark-on-surface-variant">AI acceleration cloud infrastructure</span>
                </div>
              </div>
            )}

            {scene === 2 && (
              <div className="anim-stage-enter flex flex-col gap-unit-4">
                <div className="flex items-center justify-between p-unit-4 rounded bg-dark-surface border border-dark-outline-variant">
                  <div>
                    <span className="font-mono text-mono-sm text-signal-mint block">HYBRID SEMANTIC + STRUCTURED FIT</span>
                    <strong className="font-title text-title-md text-dark-on-surface">Automated Ledger &amp; Retrieval Pipeline</strong>
                  </div>
                  <span className="font-mono text-title-lg text-signal-mint">68.5 / 100</span>
                </div>
                <div className="flex flex-col gap-unit-2 font-mono text-mono-sm">
                  <div className="flex items-center gap-unit-3"><span className="w-32 text-dark-on-surface-variant">Skills (35%)</span><div className="flex-1 h-2 rounded bg-dark-surface overflow-hidden"><div className="h-full bg-signal-mint" style={{ width: '80%' }} /></div><span className="text-signal-mint">28.0/35</span></div>
                  <div className="flex items-center gap-unit-3"><span className="w-32 text-dark-on-surface-variant">Projects (30%)</span><div className="flex-1 h-2 rounded bg-dark-surface overflow-hidden"><div className="h-full bg-signal-mint" style={{ width: '60%' }} /></div><span className="text-signal-mint">18.0/30</span></div>
                  <div className="flex items-center gap-unit-3"><span className="w-32 text-dark-on-surface-variant">Timing (15%)</span><div className="flex-1 h-2 rounded bg-dark-surface overflow-hidden"><div className="h-full bg-signal-mint/85" style={{ width: '100%' }} /></div><span className="text-dark-on-surface">15.0/15</span></div>
                  <div className="flex items-center gap-unit-3"><span className="w-32 text-dark-on-surface-variant">Prefs (15%)</span><div className="flex-1 h-2 rounded bg-dark-surface overflow-hidden"><div className="h-full bg-signal-mint/70" style={{ width: '50%' }} /></div><span className="text-dark-on-surface">7.5/15</span></div>
                  <div className="flex items-center gap-unit-3"><span className="w-32 text-dark-on-surface-variant">Common (5%)</span><div className="flex-1 h-2 rounded bg-dark-surface overflow-hidden"><div className="h-full bg-dark-outline" style={{ width: '0%' }} /></div><span className="text-dark-on-surface-variant">Unknown</span></div>
                </div>
              </div>
            )}

            {scene === 3 && (
              <div className="anim-stage-enter flex flex-col gap-unit-4">
                <div className="p-unit-4 rounded bg-dark-surface border border-dark-outline-variant flex flex-col gap-unit-2">
                  <div className="flex justify-between font-mono text-mono-sm text-dark-on-surface-variant">
                    <span>Draft to a Bluecopa co-founder</span>
                    <span className="text-signal-mint">rev 1 · [1] catalog · [2] you</span>
                  </div>
                  <p className="font-body text-body-sm text-dark-on-surface">
                    &ldquo;I saw that Bluecopa is hiring for engineering &amp; product roles <span className="text-signal-mint font-mono">[1]</span>. For my ledger project, I built a Python + FastAPI reconciliation service <span className="text-signal-mint font-mono">[2]</span>.&rdquo;
                  </p>
                </div>
                <div className="flex items-center justify-between p-unit-3 rounded bg-dark-surface border border-signal-mint/50">
                  <span className="font-mono text-mono-sm text-signal-mint">Test capture only · signed approval required</span>
                  <Link to="/discover" className="px-unit-3 py-unit-1 rounded bg-signal-mint text-obsidian font-label text-label-sm">
                    Open studio →
                  </Link>
                </div>
              </div>
            )}
          </div>

          <div className="flex items-center justify-between pt-unit-3 border-t border-dark-outline-variant">
            <div className="flex items-center gap-unit-2">
              {CHAPTERS.map((ch, idx) => (
                <button
                  key={ch.badge}
                  type="button"
                  onClick={() => setScene(idx)}
                  aria-label={`Show chapter ${idx + 1}: ${ch.title}`}
                  aria-pressed={scene === idx}
                  className={`h-1.5 rounded-full transition-all ${
                    scene === idx ? 'w-6 bg-signal-mint' : 'w-2.5 bg-dark-outline-variant'
                  }`}
                />
              ))}
            </div>
            <Link to="/welcome" className="font-label text-label-md text-signal-mint hover:underline">
              Open workspace →
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
