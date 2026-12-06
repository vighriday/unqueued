import { Link } from 'react-router-dom';
import { CONTACT_LABEL } from '../lib/labels';
import { useWorkspace } from '../state/workspaceContext';
import type { FeatureScoreDetail } from '../types/api';
import { Drawer } from './Drawer';
import { FitMeter } from './FitMeter';
import { TierChip } from './TierChip';

const FEATURE_HELP: Record<string, string> = {
  skillsAndRole: 'Confirmed skills overlapping the company’s reviewed stack and fresh role tags.',
  projectRelevance: 'How closely your confirmed project text matches what the company builds.',
  timing: 'A fresh, dated signal: open roles relevant to you score highest.',
  preferences: 'Your stated sector, role, location and stage preferences.',
  commonGround: 'Verified shared school, employer or interest with this founder.',
};

function FeatureRow({ id, label, detail }: { id: string; label: string; detail: FeatureScoreDetail }) {
  const weight = detail.knownWeight ?? detail.weight;
  const known = detail.known && detail.score !== null;
  const points = known ? weight * (detail.score as number) : 0;
  return (
    <div className="flex flex-col gap-unit-1">
      <div className="flex justify-between gap-unit-3 text-body-sm">
        <span className="font-label text-label-lg">{label}</span>
        {known ? (
          <span className="font-mono text-light-primary tabular-nums">
            {points.toFixed(1)} / {weight}
            {detail.knownWeight != null && detail.knownWeight < detail.weight && (
              <span className="text-light-on-surface-variant"> of {detail.weight}</span>
            )}
          </span>
        ) : (
          <span className="font-mono text-light-on-surface-variant">Unknown · {detail.weight} pts open</span>
        )}
      </div>
      <div className="h-1.5 w-full rounded bg-light-surface-container overflow-hidden">
        <div
          className={`h-full ${known ? 'bg-light-primary' : 'bg-light-outline-variant'}`}
          style={{ width: `${known ? Math.round((detail.score as number) * 100) : 0}%` }}
        />
      </div>
      <p className="font-body text-body-sm text-light-on-surface-variant">{FEATURE_HELP[id]}</p>
    </div>
  );
}

export function MatchDrawer() {
  const { activeDrawerMatch: m, setActiveDrawerMatch } = useWorkspace();
  const close = () => setActiveDrawerMatch(null);
  return (
    <Drawer
      open={Boolean(m)}
      onClose={close}
      eyebrow="Why this match"
      title={m ? `${m.founderName} · ${m.companyName}` : ''}
      subtitle={m ? `${m.founderRole} · ${m.city} · ${m.sector}` : null}
      footer={
        m && (
          <div className="flex gap-unit-3">
            <Link
              to={`/drafts/${m.affiliationId}`}
              onClick={close}
              className="flex-1 text-center px-unit-5 py-unit-2.5 rounded bg-light-primary text-light-on-primary font-label text-label-md"
            >
              Draft a note
            </Link>
            <Link
              to={`/people/${m.affiliationId}`}
              onClick={close}
              className="px-unit-4 py-unit-2.5 rounded border border-light-outline-variant font-label text-label-md"
            >
              Founder dossier
            </Link>
          </div>
        )
      }
    >
      {m && (
        <>
          <FitMeter floor={m.floor} upper={m.upper} coverage={m.coverage} />
          <div className="flex flex-col gap-unit-4">
            <FeatureRow id="skillsAndRole" label="Skills & role · 35" detail={m.features.skillsAndRole} />
            <FeatureRow id="projectRelevance" label="Project relevance · 30" detail={m.features.projectRelevance} />
            <FeatureRow id="timing" label="Timing · 15" detail={m.features.timing} />
            <FeatureRow id="preferences" label="Preferences · 15" detail={m.features.preferences} />
            <FeatureRow id="commonGround" label="Common ground · 5" detail={m.features.commonGround} />
          </div>

          {m.reasons.length > 0 && (
            <section>
              <h3 className="font-title text-title-md mb-unit-1">Evidence behind the score</h3>
              <ul className="list-disc pl-unit-5 font-body text-body-sm flex flex-col gap-unit-1">
                {m.reasons.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            </section>
          )}

          {m.commonGround.length > 0 && (
            <section className="p-unit-4 rounded bg-success-container/40 text-on-success-container text-body-sm">
              <h3 className="font-title text-title-md mb-unit-1">Common ground</h3>
              <ul className="list-disc pl-unit-5">
                {m.commonGround.map((c) => (
                  <li key={c}>{c}</li>
                ))}
              </ul>
            </section>
          )}

          {m.hardUnknownFlags.length > 0 && (
            <section className="p-unit-4 rounded bg-warning-container/60 text-on-warning-container text-body-sm">
              <h3 className="font-title text-title-md mb-unit-1">Hard preferences we couldn&apos;t verify</h3>
              <ul className="list-disc pl-unit-5">
                {m.hardUnknownFlags.map((flag) => (
                  <li key={flag}>{flag}</li>
                ))}
              </ul>
            </section>
          )}

          <div className="font-body text-body-sm text-light-on-surface-variant bg-light-surface-container p-unit-4 rounded flex flex-col gap-unit-2">
            <p className="flex flex-wrap items-center gap-x-unit-2 gap-y-unit-1">
              Contact route:
              {m.contactTier ? <TierChip tier={m.contactTier} /> : <strong>{CONTACT_LABEL[m.contactCategory].label}</strong>}
            </p>
            <p>
              Contact availability never affects the score. The score is an evidence bound, not a hiring probability;
              unknown factors widen the range instead of counting as zero.
            </p>
          </div>
        </>
      )}
    </Drawer>
  );
}
