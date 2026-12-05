import { INDIA_RINGS, LAND_MASK } from '../data/geo.generated';

export type LonLat = readonly [number, number];

export interface HubDefinition {
  name: string;
  lat: number;
  lon: number;
  /** Catalog cities that roll up into this hub. */
  cities: readonly string[];
  /** Label placement chosen by hand so neighbouring hubs never overlap. */
  label: { dx: number; dy: number; anchor: 'start' | 'end' | 'middle' };
}

/** Metro hubs at their true coordinates (city centres). Delhi NCR groups three catalog cities. */
export const HUBS: readonly HubDefinition[] = [
  { name: 'Delhi NCR', lat: 28.61, lon: 77.21, cities: ['New Delhi', 'Gurugram', 'Noida'], label: { dx: 11, dy: 4, anchor: 'start' } },
  { name: 'Mumbai', lat: 19.08, lon: 72.88, cities: ['Mumbai'], label: { dx: 0, dy: -1, anchor: 'middle' } },
  { name: 'Pune', lat: 18.52, lon: 73.86, cities: ['Pune'], label: { dx: -4, dy: 18, anchor: 'end' } },
  { name: 'Hyderabad', lat: 17.39, lon: 78.49, cities: ['Hyderabad'], label: { dx: 11, dy: 4, anchor: 'start' } },
  { name: 'Bengaluru', lat: 12.97, lon: 77.59, cities: ['Bengaluru'], label: { dx: -11, dy: 4, anchor: 'end' } },
  { name: 'Chennai', lat: 13.08, lon: 80.27, cities: ['Chennai'], label: { dx: 11, dy: 4, anchor: 'start' } },
];

export function hubForCity(city: string): string {
  return HUBS.find((h) => h.cities.includes(city))?.name ?? city;
}

export function formatCoordinates(lat: number, lon: number): string {
  const ns = lat >= 0 ? 'N' : 'S';
  const ew = lon >= 0 ? 'E' : 'W';
  return `${Math.abs(lat).toFixed(2)}° ${ns}, ${Math.abs(lon).toFixed(2)}° ${ew}`;
}

const ALL_POINTS = INDIA_RINGS.flat();
const BOUNDS = {
  minLon: Math.min(...ALL_POINTS.map((p) => p[0])),
  maxLon: Math.max(...ALL_POINTS.map((p) => p[0])),
  minLat: Math.min(...ALL_POINTS.map((p) => p[1])),
  maxLat: Math.max(...ALL_POINTS.map((p) => p[1])),
};
/** Equirectangular projection with a cosine correction at India's mid-latitude. */
const LAT_CORRECTION = Math.cos((22 * Math.PI) / 180);

export interface IndiaProjection {
  width: number;
  height: number;
  padding: number;
  project: (lon: number, lat: number) => [number, number];
  path: string;
}

export function createIndiaProjection(width = 400, padding = 16): IndiaProjection {
  const inner = width - padding * 2;
  const scale = inner / ((BOUNDS.maxLon - BOUNDS.minLon) * LAT_CORRECTION);
  const height = Math.round((BOUNDS.maxLat - BOUNDS.minLat) * scale + padding * 2);
  const project = (lon: number, lat: number): [number, number] => [
    padding + (lon - BOUNDS.minLon) * LAT_CORRECTION * scale,
    padding + (BOUNDS.maxLat - lat) * scale,
  ];
  const path = INDIA_RINGS.map(
    (ring) =>
      `M${ring
        .map(([lon, lat]) => {
          const [x, y] = project(lon, lat);
          return `${x.toFixed(1)},${y.toFixed(1)}`;
        })
        .join('L')}Z`,
  ).join('');
  return { width, height, padding, project, path };
}

/** Decode the 1° land bitmask into a row-major boolean grid (north to south, west to east). */
export function decodeLandMask(): { cols: number; rows: number; step: number; isLand: (col: number, row: number) => boolean } {
  const bytes = Uint8Array.from(atob(LAND_MASK.base64), (c) => c.charCodeAt(0));
  const { cols, rows, step } = LAND_MASK;
  return {
    cols,
    rows,
    step,
    isLand: (col, row) => {
      const i = row * cols + col;
      return ((bytes[i >> 3] >> (7 - (i & 7))) & 1) === 1;
    },
  };
}

export { INDIA_RINGS };
