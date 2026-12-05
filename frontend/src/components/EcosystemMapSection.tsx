import { useState } from 'react';
import { Link } from 'react-router-dom';

const CITY_META: Record<
  string,
  {
    coords: string;
    cx: number;
    cy: number;
    items: Array<{ name: string; note: string }>;
  }
> = {
  Bengaluru: {
    coords: '12.97° N, 77.59° E',
    cx: 144,
    cy: 202,
    items: [
      { name: 'Infer', note: 'Curated · Applied AI and retrieval workflows (YC S21)' },
      { name: 'TrueFoundry', note: 'Curated · Enterprise AI & MCP Gateway infrastructure' },
    ],
  },
  Hyderabad: {
    coords: '17.38° N, 78.48° E',
    cx: 152,
    cy: 170,
    items: [
      { name: 'Bluecopa', note: 'Curated · AI-native finance observability & reconciliation' },
      { name: 'Equal', note: 'Curated · Consent-based digital identity verification rails' },
    ],
  },
  'Delhi NCR': {
    coords: '28.61° N, 77.20° E',
    cx: 148,
    cy: 76,
    items: [
      { name: 'Bitscale', note: 'Curated · Gurugram GTM data layer & enrichment workflows' },
      { name: 'SquadStack', note: 'Curated · Noida conversational Voice AI agents across 9 languages' },
    ],
  },
  Mumbai: {
    coords: '19.07° N, 72.87° E',
    cx: 112,
    cy: 152,
    items: [
      { name: 'Neysa', note: 'Curated · AI acceleration cloud infrastructure' },
      { name: 'Qure.ai', note: 'Curated · Deep-learning medical imaging pathways' },
    ],
  },
  Pune: {
    coords: '18.52° N, 73.85° E',
    cx: 124,
    cy: 166,
    items: [
      { name: 'CoEdge', note: 'Curated · Distributed AI edge cloud & GPU infrastructure' },
      { name: 'Lentra', note: 'Curated · Cloud-native digital lending APIs' },
    ],
  },
  Chennai: {
    coords: '13.08° N, 80.27° E',
    cx: 162,
    cy: 204,
    items: [
      { name: 'SuperOps', note: 'Curated · Autonomous IT & endpoint management SaaS' },
      { name: 'Freightify', note: 'Curated · AI freight rate management & procurement SaaS' },
    ],
  },
};

export function EcosystemMapSection() {
  const [city, setCity] = useState<string>('Hyderabad');
  const meta = CITY_META[city] || CITY_META.Hyderabad;

  return (
    <section id="ecosystem" className="bg-light-surface-container py-unit-20 border-t border-light-outline-variant">
      <div className="max-w-[1280px] mx-auto px-unit-4 sm:px-unit-8">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-unit-6 mb-unit-8">
          <div>
            <span className="font-mono text-mono-sm text-light-on-surface-variant block mb-unit-2">
              02 · GEOGRAPHIC DISCOVERY · ILLUSTRATIVE MAP
            </span>
            <h2 className="font-headline text-headline-lg-mobile sm:text-headline-lg text-light-on-surface">
              India&apos;s startup hubs
            </h2>
          </div>
          <div className="flex flex-wrap gap-unit-2">
            {Object.keys(CITY_META).map((c) => {
              const active = city === c;
              return (
                <button
                  key={c}
                  type="button"
                  onClick={() => setCity(c)}
                  className={`px-unit-3 py-unit-1.5 rounded font-mono text-mono-sm border transition-colors ${
                    active
                      ? 'bg-light-primary text-light-on-primary border-light-primary'
                      : 'bg-light-surface-container-low border-light-outline-variant text-light-on-surface'
                  }`}
                >
                  {c}
                </button>
              );
            })}
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-unit-6 items-center">
          <div className="lg:col-span-5 min-w-0 bg-dark-surface text-dark-on-surface rounded-lg p-unit-6 border border-dark-outline-variant">
            <div className="flex items-center justify-between mb-unit-3">
              <span className="font-mono text-mono-sm text-signal-mint">HUB · {city.toUpperCase()}</span>
              <span className="font-mono text-mono-sm text-dark-on-surface-variant">{meta.coords}</span>
            </div>
            <svg viewBox="0 0 320 260" className="w-full h-auto" role="img" aria-label="Stylized India startup hub network">
              <defs>
                <pattern id="indiaDots" width="6" height="6" patternUnits="userSpaceOnUse">
                  <circle cx="3" cy="3" r="1" fill="#2D6A54" />
                </pattern>
              </defs>
              <path
                d="M134 22 C152 24 168 34 182 52 C196 68 228 76 244 88 C252 96 238 112 224 126 C206 144 192 172 174 206 C164 226 154 242 148 244 C140 242 130 220 120 194 C110 168 96 146 84 128 C78 118 92 98 102 82 C112 64 122 26 134 22 Z"
                fill="url(#indiaDots)"
                stroke="#376756"
                strokeWidth="1.4"
              />
              <path
                d="M148 76 L112 152 L144 202 M112 152 L124 166 M152 170 L162 204 M144 202 L162 204"
                fill="none"
                stroke="#53947C"
                strokeWidth="1.25"
                className="anim-dash-flow"
              />
              {Object.entries(CITY_META).map(([hubName, hub]) => {
                const isSel = city === hubName;
                const labelX = hubName === 'Mumbai' ? hub.cx - 54 : hub.cx + 10;
                return (
                  <g key={hubName} className="cursor-pointer" onClick={() => setCity(hubName)}>
                    {isSel && (
                      <circle
                        cx={hub.cx}
                        cy={hub.cy}
                        r="12"
                        fill="none"
                        stroke="#B8F4D1"
                        strokeWidth="1.5"
                        className="anim-pulse-ring"
                      />
                    )}
                    <circle
                      cx={hub.cx}
                      cy={hub.cy}
                      r={isSel ? 5.5 : 4.5}
                      fill={isSel ? '#B8F4D1' : '#17241E'}
                      stroke="#B8F4D1"
                      strokeWidth="1.5"
                    />
                    <text
                      x={labelX}
                      y={hub.cy + 3}
                      fill={isSel ? '#B8F4D1' : '#C4CCC7'}
                      fontFamily="IBM Plex Mono, monospace"
                      fontSize="10"
                    >
                      {hubName}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>

          <div className="lg:col-span-7 min-w-0 grid grid-cols-1 gap-unit-4">
            {meta.items.map((item) => (
              <article
                key={item.name}
                className="anim-stage-enter p-unit-5 rounded-md bg-light-surface-container-low border border-light-outline-variant flex items-center justify-between gap-unit-4"
              >
                <div>
                  <h3 className="font-title text-title-md">{item.name}</h3>
                  <p className="font-body text-body-sm text-light-on-surface-variant mt-unit-1">{item.note}</p>
                </div>
                <Link to="/discover" className="font-mono text-mono-sm text-light-primary shrink-0 hover:underline">
                  Inspect →
                </Link>
              </article>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
