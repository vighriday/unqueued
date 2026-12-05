import { useId, useMemo, useState, type KeyboardEvent } from 'react';
import { createIndiaProjection, HUBS } from '../lib/geo';

export interface HubStat {
  companies: number;
  hiring: number;
}

interface IndiaHubMapProps {
  stats: Record<string, HubStat>;
  selected: string | null;
  onSelect: (hub: string) => void;
  /** Accessible description of what the map shows. */
  title?: string;
  className?: string;
  interactive?: boolean;
}

const projection = createIndiaProjection(400, 18);

/**
 * India at its official boundary (Natural Earth, India point of view) with startup hubs pinned at
 * their real coordinates. Pins are keyboard-focusable buttons; pin size reflects how many curated
 * startups the hub holds, and the selected hub draws arcs to the others.
 */
export function IndiaHubMap({
  stats,
  selected,
  onSelect,
  title = 'Map of India showing startup hubs in the catalog',
  className = '',
  interactive = true,
}: IndiaHubMapProps) {
  const uid = useId().replace(/:/g, '');
  const [hovered, setHovered] = useState<string | null>(null);

  const pins = useMemo(
    () =>
      HUBS.map((hub) => {
        const [x, y] = projection.project(hub.lon, hub.lat);
        const count = stats[hub.name]?.companies ?? 0;
        return { hub, x, y, count, r: count > 0 ? 4.5 + Math.sqrt(count) * 1.7 : 3.5 };
      }),
    [stats],
  );
  const selectedPin = pins.find((p) => p.hub.name === selected) ?? null;

  const handleKey = (event: KeyboardEvent<SVGGElement>, hub: string) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      onSelect(hub);
    }
  };

  return (
    <svg
      viewBox={`0 0 ${projection.width} ${projection.height}`}
      className={`w-full h-auto select-none ${className}`}
      role="group"
      aria-labelledby={`${uid}-title`}
    >
      <title id={`${uid}-title`}>{title}</title>
      <defs>
        <pattern id={`${uid}-dots`} width="5" height="5" patternUnits="userSpaceOnUse">
          <circle cx="2.5" cy="2.5" r="0.95" fill="#3B7A62" />
        </pattern>
        <radialGradient id={`${uid}-glow`} cx="50%" cy="55%" r="60%">
          <stop offset="0%" stopColor="#194B3B" stopOpacity="0.55" />
          <stop offset="100%" stopColor="#111614" stopOpacity="0" />
        </radialGradient>
      </defs>

      <rect x="0" y="0" width={projection.width} height={projection.height} fill={`url(#${uid}-glow)`} />
      <path d={projection.path} fill="#15211C" />
      <path d={projection.path} fill={`url(#${uid}-dots)`} />
      <path d={projection.path} fill="none" stroke="#53947C" strokeWidth="1.1" strokeLinejoin="round" />

      {selectedPin &&
        pins
          .filter((p) => p !== selectedPin && p.count > 0)
          .map((p) => {
            const mx = (selectedPin.x + p.x) / 2;
            const my = (selectedPin.y + p.y) / 2 - Math.hypot(p.x - selectedPin.x, p.y - selectedPin.y) * 0.18;
            return (
              <path
                key={`arc-${p.hub.name}`}
                d={`M${selectedPin.x},${selectedPin.y} Q${mx},${my} ${p.x},${p.y}`}
                fill="none"
                stroke="#B8F4D1"
                strokeOpacity="0.38"
                strokeWidth="1"
                className="anim-dash-flow"
              />
            );
          })}

      {pins.map(({ hub, x, y, count, r }) => {
        const isSelected = hub.name === selected;
        const isHot = isSelected || hub.name === hovered;
        const hiring = stats[hub.name]?.hiring ?? 0;
        const label = count > 0 ? `${hub.name} · ${count}` : hub.name;
        // Side labels clear the pin's own radius so large hubs never overlap their text.
        const dx = hub.label.anchor === 'middle' ? hub.label.dx : Math.sign(hub.label.dx) * (r + 9);
        // Centred labels sit above (dy < 0) or below (dy > 0) the pin, clear of its radius.
        const dy =
          hub.label.anchor === 'middle' ? (hub.label.dy < 0 ? -(r + 7) : r + 14) : hub.label.dy;
        return (
          <g
            key={hub.name}
            role={interactive ? 'button' : undefined}
            tabIndex={interactive ? 0 : undefined}
            aria-pressed={interactive ? isSelected : undefined}
            aria-label={`${hub.name}: ${count} curated startup${count === 1 ? '' : 's'}${hiring ? `, ${hiring} with fresh hiring signals` : ''}`}
            className={interactive ? 'cursor-pointer outline-none map-pin' : undefined}
            onClick={interactive ? () => onSelect(hub.name) : undefined}
            onKeyDown={interactive ? (e) => handleKey(e, hub.name) : undefined}
            onMouseEnter={() => setHovered(hub.name)}
            onMouseLeave={() => setHovered(null)}
            onFocus={() => setHovered(hub.name)}
            onBlur={() => setHovered(null)}
          >
            {/* Generous invisible hit target for touch. */}
            <circle cx={x} cy={y} r={Math.max(14, r + 8)} fill="transparent" />
            {isSelected && (
              <circle cx={x} cy={y} r={r + 7} fill="none" stroke="#B8F4D1" strokeWidth="1.4" className="anim-pulse-ring" />
            )}
            <circle
              cx={x}
              cy={y}
              r={r}
              fill={isSelected ? '#B8F4D1' : isHot ? '#2E6650' : '#17241E'}
              stroke="#B8F4D1"
              strokeWidth={isHot ? 2 : 1.4}
              className="transition-all duration-feedback"
            />
            <circle className="map-pin-focus" cx={x} cy={y} r={r + 4} fill="none" stroke="#F8F8F3" strokeWidth="1.5" />
            <text
              x={x + dx}
              y={y + dy}
              textAnchor={hub.label.anchor}
              fill={isHot ? '#B8F4D1' : '#D7DED9'}
              fontFamily="IBM Plex Mono, monospace"
              fontSize="11"
              fontWeight={isSelected ? 600 : 500}
              stroke="#111614"
              strokeWidth="3"
              paintOrder="stroke"
              style={{ pointerEvents: 'none' }}
            >
              {label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
