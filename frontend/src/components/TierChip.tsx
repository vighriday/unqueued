import { TIER_BADGE, TIER_LABEL } from '../lib/labels';
import type { ContactTier } from '../types/api';

/** How sure we are of a founder's address, in words. Renders nothing for older data without a tier. */
export function TierChip({ tier, large = false }: { tier: ContactTier | null | undefined; large?: boolean }) {
  if (!tier || !TIER_LABEL[tier]) return null;
  return (
    <span
      className={`inline-block max-w-full rounded ${large ? 'px-unit-3 py-unit-1 font-label text-label-lg' : 'px-unit-2 py-unit-0.5 font-mono text-mono-sm'} ${TIER_BADGE[tier]}`}
    >
      {TIER_LABEL[tier]}
    </span>
  );
}
