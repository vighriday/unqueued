import { lazy, Suspense, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { BrandMark } from '../components/BrandMark';
import { EcosystemMapSection } from '../components/EcosystemMapSection';
import { NarrativeSection } from '../components/NarrativeSection';
import { useCatalogCompanies } from '../hooks/useCatalogCompanies';
import { useWorkspace } from '../state/workspaceContext';

const EarthGlobe = lazy(() => import('../components/EarthGlobe'));

export function LandingPage() {
  const [scrolled, setScrolled] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const navigate = useNavigate();
  const { facts, loadSampleProfile } = useWorkspace();
  const { companies } = useCatalogCompanies();
  const founderCount = companies.reduce((n, c) => n + c.founders.length, 0);
  const cityCount = new Set(companies.map((c) => c.city)).size;

  // The demo always has something to rank: load the sample profile if the workspace is empty.
  const openDemo = (event: React.MouseEvent) => {
    event.preventDefault();
    setMobileMenuOpen(false);
    if (facts.skills.length === 0 && facts.projects.length === 0) loadSampleProfile();
    navigate('/discover');
  };

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 40);
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    const els = document.querySelectorAll('.scroll-reveal');
    if (!('IntersectionObserver' in window)) return;
    const obs = new IntersectionObserver(
      (entries) => {
        entries.forEach((en) => {
          if (en.isIntersecting) {
            en.target.classList.remove('is-pre');
            en.target.classList.add('is-visible');
            obs.unobserve(en.target);
          }
        });
      },
      { threshold: 0.12 },
    );
    els.forEach((el) => {
      if (el.getBoundingClientRect().top > window.innerHeight * 0.95) {
        el.classList.add('is-pre');
      }
      obs.observe(el);
    });
    return () => obs.disconnect();
  }, []);

  return (
    <div className="min-h-screen bg-light-surface text-light-on-surface overflow-x-clip">
      <header
        className={`fixed top-0 inset-x-0 z-50 transition-all duration-transition ease-transition ${
          scrolled ? 'bg-dark-surface/90 backdrop-blur-md border-b border-dark-outline-variant' : ''
        }`}
      >
        <div
          className={`max-w-[1280px] mx-auto px-unit-4 sm:px-unit-8 flex items-center justify-between gap-unit-4 transition-all duration-transition ${
            scrolled ? 'py-unit-3' : 'py-unit-5'
          }`}
        >
          <BrandMark variant="dark" to="/" />

          <nav aria-label="Primary navigation" className="hidden md:flex items-center gap-unit-8">
            <a href="#narrative" className="font-label text-label-md text-dark-on-surface-variant hover:text-dark-on-surface transition-colors">
              How it works
            </a>
            <a href="#ecosystem" className="font-label text-label-md text-dark-on-surface-variant hover:text-dark-on-surface transition-colors">
              Discover
            </a>
            <a href="#principles" className="font-label text-label-md text-dark-on-surface-variant hover:text-dark-on-surface transition-colors">
              Our approach
            </a>
            <Link to="/data" className="font-label text-label-md text-dark-on-surface-variant hover:text-dark-on-surface transition-colors">
              Data transparency
            </Link>
          </nav>

          <div className="hidden md:flex items-center gap-unit-3">
            <Link to="/discover" onClick={openDemo} className="px-unit-3 py-unit-2 rounded font-label text-label-md text-dark-on-surface-variant hover:text-dark-on-surface">
              Try the demo
            </Link>
            <Link to="/welcome" className="px-unit-4 py-unit-2 rounded bg-signal-mint text-obsidian hover:bg-signal-mint/90 font-label text-label-md">
              Get started
            </Link>
          </div>

          <button
            type="button"
            onClick={() => setMobileMenuOpen((v) => !v)}
            aria-expanded={mobileMenuOpen}
            aria-label="Open menu"
            className="md:hidden inline-flex items-center justify-center w-unit-10 h-unit-10 rounded border border-dark-outline-variant text-dark-on-surface"
          >
            <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
              menu
            </span>
          </button>
        </div>

        {mobileMenuOpen && (
          <div className="md:hidden bg-dark-surface border-t border-dark-outline-variant px-unit-6 py-unit-5 flex flex-col gap-unit-4">
            <a href="#narrative" onClick={() => setMobileMenuOpen(false)} className="font-label text-label-lg text-dark-on-surface">
              How it works
            </a>
            <a href="#ecosystem" onClick={() => setMobileMenuOpen(false)} className="font-label text-label-lg text-dark-on-surface">
              Discover
            </a>
            <a href="#principles" onClick={() => setMobileMenuOpen(false)} className="font-label text-label-lg text-dark-on-surface">
              Our approach
            </a>
            <Link to="/data" onClick={() => setMobileMenuOpen(false)} className="font-label text-label-lg text-dark-on-surface">
              Data transparency
            </Link>
            <Link
              to="/discover"
              onClick={openDemo}
              className="w-full text-center px-unit-4 py-unit-2.5 rounded border border-dark-outline-variant text-dark-on-surface font-label text-label-md"
            >
              Try the demo (sample data)
            </Link>
            <Link
              to="/welcome"
              onClick={() => setMobileMenuOpen(false)}
              className="w-full text-center px-unit-4 py-unit-2.5 rounded bg-signal-mint text-obsidian font-label text-label-md"
            >
              Get started
            </Link>
          </div>
        )}
      </header>

      <main>
        {/* Hero + Lazy 3D Earth */}
        <section className="relative min-h-screen bg-dark-surface text-dark-on-surface hero-atmosphere pt-unit-24 pb-unit-16 flex items-center overflow-hidden">
          <div className="max-w-[1280px] mx-auto px-unit-4 sm:px-unit-8 w-full grid grid-cols-1 lg:grid-cols-12 gap-unit-8 items-center relative z-10">
            <div className="lg:col-span-6 min-w-0 flex flex-col gap-unit-6">
              <p className="font-mono text-mono-sm text-signal-mint tracking-wide">
                00 · PERSONAL OPPORTUNITY INTELLIGENCE
              </p>
              <h1 className="font-headline text-display-xl-mobile sm:text-display-xl text-dark-on-surface text-balance">
                Don&apos;t wait for the opening.
              </h1>
              <p className="font-body text-body-lg text-dark-on-surface-variant max-w-prose text-pretty">
                Discover startups worth working for. Find the people building them. Start conversations that move your career forward.
              </p>
              <div className="flex flex-wrap items-center gap-unit-4 pt-unit-2">
                <Link
                  to="/welcome"
                  className="inline-flex items-center gap-unit-2 px-unit-6 py-unit-3.5 rounded bg-signal-mint text-obsidian hover:bg-signal-mint/90 font-label text-label-lg"
                >
                  <span>Find my opportunities</span>
                  <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                    arrow_forward
                  </span>
                </Link>
                <Link
                  to="/discover"
                  onClick={openDemo}
                  className="inline-flex items-center gap-unit-2 px-unit-5 py-unit-3.5 rounded border border-dark-outline-variant bg-dark-surface-container-low text-dark-on-surface hover:bg-dark-surface-container font-label text-label-lg"
                >
                  <span>Explore live demo</span>
                  <span className="font-mono text-mono-sm text-dark-on-surface-variant">(sample)</span>
                </Link>
              </div>
              <dl className="grid grid-cols-2 sm:grid-cols-4 gap-x-unit-6 gap-y-unit-3 pt-unit-4 border-t border-dark-outline-variant/60 max-w-xl">
                {[
                  { k: 'Curated startups', v: companies.length || '—' },
                  { k: 'Verified founders', v: founderCount || '—' },
                  { k: 'Indian cities', v: cityCount || '—' },
                  { k: 'Founder emails sent', v: 0 },
                ].map((item) => (
                  <div key={item.k} className="flex flex-col justify-between gap-unit-0.5">
                    <dt className="font-mono text-mono-sm text-dark-on-surface-variant">{item.k}</dt>
                    <dd className="font-headline text-title-lg text-dark-on-surface tabular-nums">{item.v}</dd>
                  </div>
                ))}
              </dl>
            </div>

            <Suspense
              fallback={
                <div className="lg:col-span-6 flex items-center justify-center min-h-[360px] font-mono text-mono-sm text-dark-on-surface-variant">
                  Loading India ecosystem globe...
                </div>
              }
            >
              <EarthGlobe />
            </Suspense>
          </div>
        </section>

        <NarrativeSection />

        {/* Problem vs Unqueued Shift */}
        <section className="bg-light-surface text-light-on-surface py-unit-20 border-t border-light-outline-variant">
          <div className="max-w-[1280px] mx-auto px-unit-4 sm:px-unit-8">
            <div className="max-w-2xl mb-unit-10 scroll-reveal">
              <span className="font-mono text-mono-sm text-light-on-surface-variant block mb-unit-2">
                01 · THE SHIFT
              </span>
              <h2 className="font-headline text-display-lg-mobile sm:text-display-lg text-light-on-surface text-balance">
                Escape the application queue.
              </h2>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-unit-8 items-stretch">
              <div className="lg:col-span-5 min-w-0 bg-light-surface-container border border-light-outline-variant rounded-lg p-unit-6 flex flex-col justify-between gap-unit-5 scroll-reveal">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-mono-sm text-light-on-surface-variant">CROWDED PORTAL QUEUE</span>
                  <span className="font-mono text-mono-sm text-light-on-surface-variant">Bottleneck</span>
                </div>
                <div className="flex flex-col gap-unit-2">
                  <div className="flex items-center justify-between gap-unit-2 p-unit-3 rounded bg-light-surface border border-light-outline-variant font-mono text-mono-sm text-light-on-surface-variant">
                    <span>#412 · Generic resume upload</span>
                    <span className="shrink-0">Unreviewed</span>
                  </div>
                  <div className="flex items-center justify-between gap-unit-2 p-unit-3 rounded bg-light-surface border border-light-outline-variant font-mono text-mono-sm text-light-on-surface-variant">
                    <span>#413 · Templated cold email</span>
                    <span className="shrink-0">No context</span>
                  </div>
                  <div className="flex items-center justify-between gap-unit-2 p-unit-3 rounded bg-light-surface border border-light-outline-variant font-mono text-mono-sm text-light-on-surface-variant">
                    <span>#414 · Black-box match score</span>
                    <span className="shrink-0">Opaque</span>
                  </div>
                </div>
                <p className="font-body text-body-sm text-light-on-surface-variant">
                  High volume, zero signal, and no proof of why your work matters.
                </p>
              </div>

              <div className="lg:col-span-7 min-w-0 bg-light-primary text-light-on-primary rounded-lg p-unit-6 sm:p-unit-8 flex flex-col justify-between gap-unit-6 scroll-reveal">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-mono-sm text-signal-mint">THE UNQUEUED PATH</span>
                  <span className="px-unit-2.5 py-unit-0.5 rounded-full bg-dark-surface text-signal-mint font-mono text-mono-sm">
                    Evidence-backed
                  </span>
                </div>

                <svg
                  viewBox="0 0 540 120"
                  className="w-full h-auto"
                  role="img"
                  aria-label="Diagram showing verified candidate proof linking to a dated founder engineering signal"
                >
                  <rect x="4" y="16" width="152" height="88" rx="6" fill="#143D30" stroke="#376756" strokeWidth="1.2" />
                  <text x="18" y="42" fill="#B8F4D1" fontFamily="IBM Plex Mono, monospace" fontSize="10">YOUR PROOF</text>
                  <text x="18" y="64" fill="#FFFFFF" fontFamily="Inter, sans-serif" fontSize="13" fontWeight="600">Ledger Pipeline</text>
                  <text x="18" y="84" fill="#B8F4D1" fontFamily="IBM Plex Mono, monospace" fontSize="11">FastAPI + SQL</text>

                  <path d="M162 60 L218 60" stroke="#B8F4D1" strokeWidth="2" className="anim-dash-flow" />
                  <circle cx="270" cy="60" r="24" fill="#111614" stroke="#B8F4D1" strokeWidth="1.5" />
                  <text x="270" y="64" textAnchor="middle" fill="#B8F4D1" fontFamily="IBM Plex Mono, monospace" fontSize="11">FIT</text>
                  <path d="M300 60 L374 60" stroke="#B8F4D1" strokeWidth="2" className="anim-dash-flow" />

                  <rect x="380" y="16" width="156" height="88" rx="6" fill="#143D30" stroke="#B8F4D1" strokeWidth="1.2" />
                  <text x="394" y="42" fill="#B8F4D1" fontFamily="IBM Plex Mono, monospace" fontSize="10">CURATED SIGNAL</text>
                  <text x="394" y="64" fill="#FFFFFF" fontFamily="Inter, sans-serif" fontSize="13" fontWeight="600">Indian Startups</text>
                  <text x="394" y="84" fill="#B8F4D1" fontFamily="IBM Plex Mono, monospace" fontSize="11">Reviewed evidence</text>
                </svg>

                <div className="flex flex-wrap items-center justify-between gap-unit-4 pt-unit-2 border-t border-signal-mint/25">
                  <p className="font-body text-body-md text-signal-mint">
                    Focused, verifiable connections — never mass outreach.
                  </p>
                  <Link to="/discover" className="px-unit-5 py-unit-2.5 rounded bg-signal-mint text-obsidian font-label text-label-lg shrink-0">
                    Open workspace →
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </section>

        <EcosystemMapSection />

        {/* Principles */}
        <section id="principles" className="bg-light-surface py-unit-20 border-t border-light-outline-variant">
          <div className="max-w-[1280px] mx-auto px-unit-4 sm:px-unit-8">
            <h2 className="font-headline text-headline-lg-mobile sm:text-headline-lg text-light-on-surface mb-unit-8">
              Four non-negotiable rules
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 border-t border-l border-light-outline-variant bg-light-surface-container-low scroll-reveal">
              <article className="p-unit-6 border-r border-b border-light-outline-variant flex flex-col gap-unit-3">
                <span className="font-mono text-mono-sm text-light-primary">01 · EVIDENCE</span>
                <h3 className="font-title text-title-md">Dated sources only.</h3>
                <p className="font-body text-body-sm text-light-on-surface-variant">
                  Unknown data stays labeled unknown — never disguised as a match score.
                </p>
              </article>
              <article className="p-unit-6 border-r border-b border-light-outline-variant flex flex-col gap-unit-3">
                <span className="font-mono text-mono-sm text-light-primary">02 · PRECISION</span>
                <h3 className="font-title text-title-md">Quality over volume.</h3>
                <p className="font-body text-body-sm text-light-on-surface-variant">
                  Built for ten thoughtful conversations, never automated bulk blasts.
                </p>
              </article>
              <article className="p-unit-6 border-r border-b border-light-outline-variant flex flex-col gap-unit-3">
                <span className="font-mono text-mono-sm text-light-primary">03 · CONTROL</span>
                <h3 className="font-title text-title-md">Human approval.</h3>
                <p className="font-body text-body-sm text-light-on-surface-variant">
                  Every factual clause is cited and reviewed by you before a test capture.
                </p>
              </article>
              <article className="p-unit-6 border-r border-b border-light-outline-variant flex flex-col gap-unit-3">
                <span className="font-mono text-mono-sm text-light-primary">04 · PRIVACY</span>
                <h3 className="font-title text-title-md">Local by default.</h3>
                <p className="font-body text-body-sm text-light-on-surface-variant">
                  CVs extract in your browser worker; public catalogs contain zero personal emails.
                </p>
              </article>
            </div>
          </div>
        </section>

        {/* Final CTA */}
        <section className="bg-dark-surface text-dark-on-surface py-unit-20">
          <div className="max-w-[1280px] mx-auto px-unit-4 sm:px-unit-8 text-center flex flex-col items-center gap-unit-6">
            <h2 className="font-headline text-display-lg-mobile sm:text-display-lg max-w-3xl text-balance">
              Your next opportunity might not have a job description yet.
            </h2>
            <div className="flex flex-wrap justify-center gap-unit-4">
              <Link to="/welcome" className="px-unit-6 py-unit-3.5 rounded bg-signal-mint text-obsidian font-label text-label-lg">
                Find my opportunities
              </Link>
              <Link to="/discover" onClick={openDemo} className="px-unit-5 py-unit-3.5 rounded border border-dark-outline-variant text-dark-on-surface font-label text-label-lg">
                Explore live demo (sample)
              </Link>
            </div>
          </div>
        </section>
      </main>

      <footer className="bg-dark-surface text-dark-on-surface-variant border-t border-dark-outline-variant py-unit-10">
        <div className="max-w-[1280px] mx-auto px-unit-4 sm:px-unit-8 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-unit-4">
          <span className="font-mono text-mono-sm">
            unqueued. · Personal opportunity intelligence · Capture-only public demo
          </span>
          <nav aria-label="Footer" className="flex gap-unit-6 font-label text-label-md">
            <Link to="/discover" className="hover:text-dark-on-surface">Discover</Link>
            <Link to="/data" className="hover:text-dark-on-surface">Data transparency</Link>
            <Link to="/settings" className="hover:text-dark-on-surface">Privacy</Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
