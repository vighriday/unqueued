import { Fragment, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { TierChip } from '../components/TierChip';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCatalogCompanies } from '../hooks/useCatalogCompanies';
import { HUBS } from '../lib/geo';
import { formatDate, MAILBOX_LABEL, signalLabel, SOURCE_FAMILY_LABEL, TIER_LABEL, toneClass } from '../lib/labels';
import { api } from '../services/api';
import type { CatalogStatsResponse, ContactTier, EmailEngineSummary, MailboxStatus } from '../types/api';

const INR = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 });

/** Keyless cost model: labour per attempt, scaled by measured (or assumed) yield. */
export function costModel(minutesPerAttempt: number, hourlyRate: number, yieldRate: number) {
  const perAttempt = (minutesPerAttempt / 60) * hourlyRate;
  const per1kAttempts = perAttempt * 1000;
  const hoursPer1k = (minutesPerAttempt * 1000) / 60;
  if (!(yieldRate > 0)) {
    return { perAttempt, per1kAttempts, hoursPer1k, attemptsFor1k: null, per1kResults: null, perResult: null };
  }
  const attemptsFor1k = Math.ceil(1000 / yieldRate);
  return {
    perAttempt,
    per1kAttempts,
    hoursPer1k,
    attemptsFor1k,
    per1kResults: attemptsFor1k * perAttempt,
    perResult: (attemptsFor1k * perAttempt) / 1000,
  };
}

function Bar({ label, value, total }: { label: string; value: number; total: number }) {
  const pct = total ? (value / total) * 100 : 0;
  return (
    <div className="flex flex-col gap-unit-0.5">
      <div className="flex justify-between font-mono text-mono-sm">
        <span>{label}</span>
        <span className="text-light-primary tabular-nums">{value}</span>
      </div>
      <div className="h-1.5 rounded-full bg-light-surface-container overflow-hidden">
        <div className="h-full bg-light-primary" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

const MAILBOX_ROWS: Array<[keyof EmailEngineSummary['mailbox'], MailboxStatus]> = [
  ['accepted', 'accepted'],
  ['rejected', 'rejected'],
  ['catchAll', 'catch_all'],
  ['blocked', 'blocked'],
  ['notTested', 'not_tested'],
];

const CARD = 'p-unit-6 rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-unit-4';
const INPUT = 'rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm';

/** How each founder's contact was found: where it came from, how sure we are, and how well the format guess did. */
function EmailEngineSection({ engine }: { engine: EmailEngineSummary }) {
  const { attempted, accuracy } = engine;
  const tiers = (Object.keys(TIER_LABEL) as ContactTier[]).filter((t) => t !== 'stale' || engine.tiers.stale > 0);
  const calibrated =
    engine.calibration?.positive === 'accepted' && engine.calibration.negative === 'rejected' && engine.calibration.ambiguous === 'catch_all';

  return (
    <section className="flex flex-col gap-unit-6" aria-labelledby="engine-title">
      <div className="max-w-3xl flex flex-col gap-unit-2">
        <div className="flex flex-wrap items-center gap-unit-3">
          <h2 id="engine-title" className="font-title text-title-lg">How we found founder contacts</h2>
          <span className={`px-unit-2 py-unit-0.5 rounded font-mono text-mono-sm ${engine.isMeasured ? toneClass('success') : toneClass('warning')}`}>
            {engine.isMeasured ? 'Measured' : 'Not measured'}
          </span>
        </div>
        {engine.isMeasured ? (
          <>
            <p className="font-body text-body-md">
              We have a confirmed or published address for {engine.found} of {attempted} founders.
            </p>
            {engine.baseline && (
              <p className="font-mono text-mono-sm text-light-on-surface-variant">
                {`Before the engine: ${engine.baseline.found} of ${engine.baseline.attempted} (${engine.baseline.method}, ${formatDate(engine.baseline.date)})`}
              </p>
            )}
            <p className="font-body text-body-sm text-light-on-surface-variant">
              For the rest we have a likely address, a best guess, a shared company inbox or nothing. No founder address is shown anywhere in the app.
            </p>
          </>
        ) : (
          <p className="font-body text-body-sm text-light-on-surface-variant">The address search has not been run on this catalog yet.</p>
        )}
      </div>

      {engine.isMeasured && (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-unit-6">
            <div className={`lg:col-span-7 ${CARD}`}>
              <h3 id="waterfall-title" className="font-title text-title-md">Where each founder’s route was first found</h3>
              <p className="font-body text-body-sm text-light-on-surface-variant">
                Steps run in this order. Each founder is counted once, at the first step that found something.
              </p>
              <ol aria-labelledby="waterfall-title" className="flex flex-col gap-unit-3">
                {engine.waterfall.map((s) => (
                  <li key={s.stage}>
                    <Bar label={s.label} value={s.resolved} total={attempted} />
                  </li>
                ))}
              </ol>
            </div>

            <div className={`lg:col-span-5 ${CARD}`}>
              <h3 id="tiers-title" className="font-title text-title-md">Founders by how sure we are of the address</h3>
              <ul aria-labelledby="tiers-title" className="flex flex-col gap-unit-2">
                {tiers.map((t) => (
                  <li key={t} className="flex items-center justify-between gap-unit-3 p-unit-3 rounded bg-light-surface border border-light-outline-variant">
                    <TierChip tier={t} />
                    <span className="font-headline text-title-lg tabular-nums">{engine.tiers[t]}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-unit-6">
            <div className={CARD}>
              <h3 className="font-title text-title-md">What the mail servers told us</h3>
              <p className="font-body text-body-sm text-light-on-surface-variant">
                For founders whose company server answers, we asked the company’s mail server whether the mailbox exists. We never send a message to check.
              </p>
              <dl className="grid grid-cols-[1fr_auto] gap-x-unit-4 gap-y-unit-1.5 font-mono text-mono-sm">
                {MAILBOX_ROWS.map(([key, status]) => (
                  <Fragment key={key}>
                    <dt>{MAILBOX_LABEL[status]}</dt>
                    <dd className="tabular-nums">{engine.mailbox[key]}</dd>
                  </Fragment>
                ))}
              </dl>
              <h4 className="font-label text-label-lg pt-unit-2">Company mail servers</h4>
              <dl className="grid grid-cols-[1fr_auto] gap-x-unit-4 gap-y-unit-1.5 font-mono text-mono-sm">
                {Object.entries(engine.providers).map(([name, count]) => (
                  <Fragment key={name}>
                    <dt>{name.charAt(0).toUpperCase() + name.slice(1)}</dt>
                    <dd className="tabular-nums">{count}</dd>
                  </Fragment>
                ))}
                <dt className="border-t border-light-outline-variant pt-unit-1">Accept every address</dt>
                <dd className="border-t border-light-outline-variant pt-unit-1 tabular-nums">{engine.catchAllDomains}</dd>
                <dt>Refused our check</dt>
                <dd className="tabular-nums">{engine.blockedDomains}</dd>
              </dl>
              <p className="font-mono text-mono-sm text-light-on-surface-variant">{engine.smtpSessions} short mail-server checks · no message sent</p>
            </div>

            <div className={CARD}>
              <h3 className="font-title text-title-md">How well the address format was predicted</h3>
              {accuracy.n > 0 ? (
                <>
                  <p className="font-body text-body-md">
                    {`Format predicted right first time for ${accuracy.top1} of ${accuracy.n} known addresses (${accuracy.top3} of ${accuracy.n} in the top three)`}
                  </p>
                  {accuracy.n < 30 && (
                    <p className="font-body text-body-sm text-light-on-surface-variant">That is a small set, so read it as a rough guide.</p>
                  )}
                </>
              ) : (
                <p className="font-body text-body-sm text-light-on-surface-variant">No known addresses to check the format against.</p>
              )}
              {calibrated && (
                <>
                  <h4 className="font-label text-label-lg pt-unit-2">Demonstration of the check</h4>
                  <p className="font-body text-body-sm text-light-on-surface-variant">
                    Calibration from the same run: a real company inbox was accepted, a made-up address at the same company was rejected, and a catch-all server was recognised.
                  </p>
                </>
              )}
            </div>
          </div>
        </>
      )}
    </section>
  );
}

function NumberField({ label, note, value, min, step, onChange }: { label: string; note: string; value: number; min: number; step: number | 'any'; onChange: (n: number) => void }) {
  return (
    <label className="flex flex-col gap-unit-1">
      <span className="font-label text-label-sm">{label}</span>
      <input type="number" min={min} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} className={INPUT} />
      <span className="font-mono text-mono-sm text-light-on-surface-variant">{note}</span>
    </label>
  );
}

/** Cost per 1,000 founders from the engine's own measurements; every input says whether it was measured or assumed. */
function EngineCostPanel({ engine }: { engine: EmailEngineSummary }) {
  const [minutes, setMinutes] = useState<number | null>(null);
  const [rate, setRate] = useState(300);
  const [host, setHost] = useState(500);

  const measuredMinutes = engine.manualMinutesTotal / engine.attempted;
  const effectiveMinutes = minutes ?? measuredMinutes;
  const foundRate = engine.found / engine.attempted;
  const research = costModel(effectiveMinutes, rate, foundRate).per1kAttempts;
  // The cash spent in the run, scaled to 1,000 founders; the host is one assumed run of 1,000 founders a month.
  const cash = (engine.cashInr / engine.attempted) * 1000;
  const total = research + cash + host;
  const totalFound = foundRate > 0 ? total / foundRate : null;

  const rows = [
    {
      k: 'Research time',
      v: INR.format(research),
      note: `${minutes === null ? `${engine.manualMinutesTotal} min ÷ ${engine.attempted} founders (measured)` : `${minutes} min per founder (your input)`} × ₹${rate}/h (assumption) × 1,000 founders`,
    },
    {
      k: 'Machine time',
      v: INR.format(cash),
      note: `${engine.medianAutomatedSeconds} s (measured) × 1,000 founders = ${Math.round((engine.medianAutomatedSeconds * 1000) / 60)} min on a local machine; ₹${engine.cashInr} paid out in the run (measured)`,
    },
    { k: 'Clean-IP host', v: INR.format(host), note: `₹${host}/month (assumption), one run of 1,000 founders a month` },
    { k: 'Per 1,000 founders researched', v: INR.format(total), note: `${INR.format(research)} + ${INR.format(cash)} + ${INR.format(host)}` },
    {
      k: 'Per 1,000 founders with a confirmed or published address',
      v: totalFound === null ? 'N/A' : INR.format(totalFound),
      note:
        totalFound === null
          ? 'No founder had a confirmed or published address'
          : `${INR.format(total)} ÷ ${(foundRate * 100).toFixed(1)}% found (${engine.found} of ${engine.attempted}, measured), so about ${Math.round(1000 / foundRate).toLocaleString('en-IN')} founders researched`,
    },
  ];

  return (
    <div className={`lg:col-span-7 ${CARD}`}>
      <h2 className="font-title text-title-lg">Cost per 1,000 founders</h2>
      <p className="font-body text-body-sm text-light-on-surface-variant">
        No paid service is used: the cost is research time plus a small always-on host. Every input is marked measured or assumption, and you
        can change them. A confirmed mailbox means the company’s mail server said it exists, not that a message was delivered.
      </p>
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-unit-3">
        <NumberField
          label="Research time (measured wall-clock, includes agent-assisted web research)"
          note={`measured: ${engine.manualMinutesTotal} min ÷ ${engine.attempted} founders`}
          value={Number(effectiveMinutes.toFixed(3))}
          min={0.1}
          step="any"
          onChange={(v) => setMinutes(Math.max(0.1, v || 0.1))}
        />
        <NumberField label="Research cost (₹/hour)" note="assumption" value={rate} min={0} step={50} onChange={(v) => setRate(Math.max(0, v || 0))} />
        <NumberField
          label="Clean-IP host (₹/month)"
          note="assumption · a small server mail servers accept checks from"
          value={host}
          min={0}
          step={50}
          onChange={(v) => setHost(Math.max(0, v || 0))}
        />
      </div>
      <dl className="flex flex-col divide-y divide-light-outline-variant rounded border border-light-outline-variant bg-light-surface">
        {rows.map((r) => (
          <div key={r.k} className="p-unit-4 grid grid-cols-[1fr_auto] gap-x-unit-3 gap-y-unit-1">
            <dt className="font-label text-label-lg">{r.k}</dt>
            <dd className="font-headline text-title-lg tabular-nums text-right">{r.v}</dd>
            <dd className="col-span-2 font-mono text-mono-sm text-light-on-surface-variant">{r.note}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

export function DataTransparencyPage() {
  const [stats, setStats] = useState<CatalogStatsResponse | null>(null);
  const [snapshot, setSnapshot] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const { companies } = useCatalogCompanies();
  const [query, setQuery] = useState('');
  const [hub, setHub] = useState('');

  const [minutes, setMinutes] = useState<number | null>(null);
  const [rate, setRate] = useState(300);
  const [countShared, setCountShared] = useState(false);

  useEffect(() => {
    api
      .getCatalogStats()
      .then(setStats)
      .catch(async () => {
        try {
          setStats(await api.staticFallback.getStats());
          setSnapshot(true);
        } catch (e) {
          setErr(e instanceof Error ? e.message : 'Unable to load catalog statistics.');
        }
      });
  }, []);

  const audit = stats?.contactAuditSummary;
  const engine = stats?.emailEngine?.isMeasured && stats.emailEngine.attempted > 0 ? stats.emailEngine : null;
  const n = audit?.attempted ?? 0;
  const reconciled = audit ? audit.publishedNamed + audit.publishedShared + audit.unresolved + audit.invalid === n : false;
  const measuredMinutes = audit?.medianMinutesPerAttempt ?? 1.2;
  const effectiveMinutes = minutes ?? measuredMinutes;
  const namedYield = n ? (audit!.publishedNamed + (countShared ? audit!.publishedShared : 0)) / n : 0;
  const cost = costModel(effectiveMinutes, rate, namedYield);

  const filtered = useMemo(
    () =>
      companies.filter(
        (c) =>
          (!hub || c.hub === hub) &&
          (!query.trim() || [c.name, c.sector, c.city, ...c.founders.map((f) => f.displayName)].some((v) => v.toLowerCase().includes(query.trim().toLowerCase()))),
      ),
    [companies, hub, query],
  );

  return (
    <WorkspaceLayout breadcrumb="Workspace / Data transparency" stagePill="Catalog & audit">
      <div className="flex flex-col gap-unit-8">
        <div className="max-w-3xl">
          <h1 className="font-headline text-headline-lg-mobile sm:text-headline-lg">Data transparency</h1>
          <p className="font-body text-body-md text-light-on-surface-variant mt-unit-1">
            Every startup here was admitted from official sources and reviewed. Contact research is published only as aggregate
            counts — no email address is stored in the catalog or shown in the app.
          </p>
          {stats && (
            <p className="font-mono text-mono-sm text-light-on-surface-variant mt-unit-2">
              Release {stats.catalogRelease} · built {formatDate(stats.generatedAt)}
              {snapshot ? ' · bundled snapshot (API offline)' : ''}
            </p>
          )}
        </div>

        {err && <div className="p-unit-4 rounded bg-error-container/50 text-on-error-container text-body-sm" role="alert">{err}</div>}
        {!stats && !err && <div className="h-40 rounded-md bg-light-surface-container-low border border-light-outline-variant animate-pulse" aria-busy="true" />}

        {stats && audit && (
          <>
            <dl className="grid grid-cols-2 lg:grid-cols-4 gap-unit-4">
              {[
                { k: 'Active startups', v: stats.counts.companies },
                { k: 'Current founder roles', v: stats.counts.affiliations },
                { k: 'Reviewed evidence rows', v: stats.counts.reviewedEvidence },
                { k: 'Dated signals', v: stats.counts.signals },
                { k: 'Outside Bengaluru', v: `${Math.round(stats.diversityMetrics.nonBengaluruCompanyShare * 100)}%` },
                { k: 'Not from YC', v: `${Math.round(stats.diversityMetrics.nonYcCompanyShare * 100)}%` },
                { k: 'Cities', v: stats.diversityMetrics.distinctCities },
                { k: 'Source families', v: stats.diversityMetrics.distinctSourceFamilies },
              ].map((t) => (
                <div key={t.k} className="p-unit-5 rounded-md bg-light-surface-container-low border border-light-outline-variant">
                  <dt className="font-mono text-mono-sm text-light-on-surface-variant">{t.k}</dt>
                  <dd className="font-headline text-headline-md tabular-nums">{t.v}</dd>
                </div>
              ))}
            </dl>

            {stats.emailEngine && <EmailEngineSection engine={stats.emailEngine} />}

            <section className="grid grid-cols-1 lg:grid-cols-12 gap-unit-6" aria-labelledby="audit-title">
              <div className="lg:col-span-5 p-unit-6 rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-unit-4">
                <div className="flex items-center justify-between gap-unit-3">
                  <h2 id="audit-title" className="font-title text-title-lg">{engine ? 'Where the contact route came from' : 'Founder contact pilot'}</h2>
                  <span className={`px-unit-2 py-unit-0.5 rounded font-mono text-mono-sm ${audit.isMeasured ? toneClass('success') : toneClass('warning')}`}>
                    {audit.isMeasured ? 'Measured' : 'Not measured'}
                  </span>
                </div>
                <p className="font-body text-body-sm text-light-on-surface-variant">
                  {engine
                    ? 'The source of each contact route, apart from how sure we are of it (shown above): a founder-specific address from a public source, a shared company route, or nothing published. Misses are counted, not dropped.'
                    : 'Every current founder role was researched on official pages, then the company mail domain was DNS-checked. Misses are counted, not dropped.'}
                </p>
                <div className="flex h-3 rounded-full overflow-hidden" role="img" aria-label={`Of ${n} attempts: ${audit.publishedNamed} named, ${audit.publishedShared} shared, ${audit.unresolved} unresolved, ${audit.invalid} invalid`}>
                  {[
                    { v: audit.publishedNamed, c: 'bg-light-primary' },
                    { v: audit.publishedShared, c: 'bg-light-secondary' },
                    { v: audit.unresolved, c: 'bg-light-outline-variant' },
                    { v: audit.invalid, c: 'bg-error' },
                  ].map((s, i) => (s.v ? <div key={i} className={s.c} style={{ width: `${(s.v / n) * 100}%` }} /> : null))}
                </div>
                <dl className="grid grid-cols-[1fr_auto] gap-x-unit-4 gap-y-unit-1.5 font-mono text-mono-sm">
                  <dt>A · named work route + domain accepts mail</dt>
                  <dd className="tabular-nums">{audit.publishedNamed}</dd>
                  <dt>S · shared founders/careers route only</dt>
                  <dd className="tabular-nums">{audit.publishedShared}</dd>
                  <dt>U · nothing published (forms only)</dt>
                  <dd className="tabular-nums">{audit.unresolved}</dd>
                  <dt>I · invalid or retired</dt>
                  <dd className="tabular-nums">{audit.invalid}</dd>
                  <dt className="border-t border-light-outline-variant pt-unit-1">N · attempts</dt>
                  <dd className="border-t border-light-outline-variant pt-unit-1 tabular-nums">{n}</dd>
                </dl>
                <p className={`font-mono text-mono-sm ${reconciled ? 'text-success' : 'text-error'}`}>
                  {reconciled ? '✓ A + S + U + I = N reconciles' : '✗ Totals do not reconcile'}
                </p>
              </div>

              {engine ? (
                <EngineCostPanel engine={engine} />
              ) : (
                <div className="lg:col-span-7 p-unit-6 rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-unit-4">
                  <h2 className="font-title text-title-lg">Cost per 1,000 founders</h2>
                  <p className="font-body text-body-sm text-light-on-surface-variant">
                    No paid API is needed, so the cost is research time. Yield comes from the pilot above; time and rate are inputs you can
                    change. A named route is not a delivered inbox.
                  </p>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-unit-3">
                    <label className="flex flex-col gap-unit-1">
                      <span className="font-label text-label-sm">Minutes per attempt</span>
                      <input
                        type="number"
                        min={0.1}
                        step={0.1}
                        value={effectiveMinutes}
                        onChange={(e) => setMinutes(Math.max(0.1, Number(e.target.value) || 0.1))}
                        className="rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
                      />
                      <span className="font-mono text-mono-sm text-light-on-surface-variant">pilot median {measuredMinutes}</span>
                    </label>
                    <label className="flex flex-col gap-unit-1">
                      <span className="font-label text-label-sm">Research cost (₹/hour)</span>
                      <input
                        type="number"
                        min={0}
                        step={50}
                        value={rate}
                        onChange={(e) => setRate(Math.max(0, Number(e.target.value) || 0))}
                        className="rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
                      />
                      <span className="font-mono text-mono-sm text-light-on-surface-variant">assumption</span>
                    </label>
                    <label className="flex items-start gap-unit-2 pt-unit-5 font-label text-label-sm cursor-pointer">
                      <input type="checkbox" checked={countShared} onChange={(e) => setCountShared(e.target.checked)} className="mt-0.5 rounded-[4px] border-light-outline text-light-primary" />
                      <span>Count shared routes as results</span>
                    </label>
                  </div>
                  <dl className="grid grid-cols-1 sm:grid-cols-2 gap-unit-3">
                    {[
                      { k: '1,000 attempts', v: `${INR.format(cost.per1kAttempts)} · ${cost.hoursPer1k.toFixed(0)} h`, note: '₹0 paid API' },
                      { k: 'Measured yield', v: n ? `${(namedYield * 100).toFixed(1)}%` : 'N/A', note: countShared ? '(A + S) / N' : 'A / N' },
                      {
                        k: 'Attempts for 1,000 results',
                        v: cost.attemptsFor1k ? cost.attemptsFor1k.toLocaleString('en-IN') : 'N/A',
                        note: 'misses included',
                      },
                      {
                        k: 'Cost per result',
                        v: cost.perResult !== null ? INR.format(cost.perResult) : 'N/A (zero yield)',
                        note: cost.per1kResults !== null ? `${INR.format(cost.per1kResults)} per 1,000` : '',
                      },
                    ].map((t) => (
                      <div key={t.k} className="p-unit-4 rounded bg-light-surface border border-light-outline-variant">
                        <dt className="font-mono text-mono-sm text-light-on-surface-variant">{t.k}</dt>
                        <dd className="font-headline text-title-lg tabular-nums">{t.v}</dd>
                        {t.note && <dd className="font-mono text-mono-sm text-light-on-surface-variant">{t.note}</dd>}
                      </div>
                    ))}
                  </dl>
                  <p className="font-body text-body-sm text-light-on-surface-variant">
                    At a {(namedYield * 100).toFixed(1)}% yield, keyless public-web research alone is expensive per named route. The scalable
                    plan is to keep this local pass for every founder and buy paid lookups only for the unresolved tail, comparing the full
                    plan price per unique verified result.
                  </p>
                </div>
              )}
            </section>

            <section className="grid grid-cols-1 md:grid-cols-3 gap-unit-6">
              <div className="p-unit-6 rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-unit-3">
                <h2 className="font-title text-title-md">Cities</h2>
                {Object.entries(stats.cities).map(([city, cnt]) => (
                  <Bar key={city} label={city} value={cnt} total={stats.counts.companies} />
                ))}
              </div>
              <div className="p-unit-6 rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-unit-3">
                <h2 className="font-title text-title-md">Evidence sources</h2>
                {Object.entries(stats.sourceFamilies).map(([sf, cnt]) => (
                  <Bar key={sf} label={SOURCE_FAMILY_LABEL[sf] ?? sf} value={cnt} total={stats.counts.reviewedEvidence} />
                ))}
              </div>
              <div className="p-unit-6 rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-unit-3">
                <h2 className="font-title text-title-md">Sectors</h2>
                {Object.entries(stats.sectors)
                  .slice(0, 8)
                  .map(([sec, cnt]) => (
                    <Bar key={sec} label={sec} value={cnt} total={stats.counts.companies} />
                  ))}
              </div>
            </section>
          </>
        )}

        <section className="flex flex-col gap-unit-4" aria-labelledby="catalog-title">
          <div className="flex flex-wrap items-end justify-between gap-unit-3">
            <h2 id="catalog-title" className="font-title text-title-lg">
              The catalog ({filtered.length}
              {filtered.length !== companies.length ? ` of ${companies.length}` : ''})
            </h2>
            <div className="flex flex-wrap gap-unit-2">
              <label className="flex flex-col gap-unit-1">
                <span className="sr-only">Search the catalog</span>
                <input
                  type="search"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search startups or founders"
                  className="rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm"
                />
              </label>
              <label className="flex flex-col gap-unit-1">
                <span className="sr-only">Filter by hub</span>
                <select value={hub} onChange={(e) => setHub(e.target.value)} className="rounded px-unit-3 py-unit-1.5 bg-light-surface border border-light-outline-variant text-body-sm">
                  <option value="">All hubs</option>
                  {HUBS.map((h) => (
                    <option key={h.name} value={h.name}>
                      {h.name}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </div>
          <div className="overflow-x-auto rounded-md border border-light-outline-variant bg-light-surface-container-low">
            <table className="w-full text-left border-collapse min-w-[720px]">
              <caption className="sr-only">Curated startups with location, stage, founders, latest signal and how each was found</caption>
              <thead>
                <tr className="bg-light-surface-container border-b border-light-outline-variant font-label text-label-md">
                  <th scope="col" className="px-unit-4 py-unit-3">Startup</th>
                  <th scope="col" className="px-unit-4 py-unit-3">Where</th>
                  <th scope="col" className="px-unit-4 py-unit-3">Stage</th>
                  <th scope="col" className="px-unit-4 py-unit-3">Founders</th>
                  <th scope="col" className="px-unit-4 py-unit-3">Signal</th>
                  <th scope="col" className="px-unit-4 py-unit-3">Found via</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-light-outline-variant font-body text-body-sm">
                {filtered.map((c) => {
                  const sig = c.primarySignal && !c.primarySignal.isStale ? signalLabel(c.primarySignal.kind) : null;
                  return (
                    <tr key={c.id} className="align-top hover:bg-light-surface-container/60">
                      <td className="px-unit-4 py-unit-3">
                        <a href={`https://${c.canonicalDomain}`} target="_blank" rel="noopener noreferrer" className="font-medium hover:text-light-primary">
                          {c.name}
                        </a>
                        <span className="block text-light-on-surface-variant">{c.sector}</span>
                      </td>
                      <td className="px-unit-4 py-unit-3">{c.city}</td>
                      <td className="px-unit-4 py-unit-3">{c.stage ?? <span className="text-light-on-surface-variant italic">Unknown</span>}</td>
                      <td className="px-unit-4 py-unit-3">
                        <ul className="flex flex-col gap-unit-0.5">
                          {c.founders.map((f) => (
                            <li key={f.affiliationId}>
                              <Link to={`/people/${f.affiliationId}`} className="hover:text-light-primary">
                                {f.displayName}
                              </Link>
                            </li>
                          ))}
                        </ul>
                      </td>
                      <td className="px-unit-4 py-unit-3">
                        {sig ? <span className={`px-unit-2 py-unit-0.5 rounded-full font-mono text-mono-sm ${toneClass(sig.tone)}`}>{sig.label}</span> : '—'}
                      </td>
                      <td className="px-unit-4 py-unit-3">
                        {c.discovery.length ? (
                          c.discovery.map((d) => (
                            <a key={d.sourceUrl} href={d.sourceUrl} target="_blank" rel="noopener noreferrer" className="block hover:text-light-primary">
                              {d.investor ?? SOURCE_FAMILY_LABEL[d.sourceFamily]} ↗
                            </a>
                          ))
                        ) : (
                          <span className="text-light-on-surface-variant">Official site</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </WorkspaceLayout>
  );
}
