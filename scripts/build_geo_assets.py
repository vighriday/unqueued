"""Generate frontend geography assets from Natural Earth admin-0 boundaries.

Input: a Natural Earth "admin 0 countries" GeoJSON. Use the India point-of-view edition
(``ne_10m_admin_0_countries_ind.geojson`` from github.com/nvkelso/natural-earth-vector) so
India's boundary follows the official Survey of India depiction.

Output: ``frontend/src/data/geo.generated.ts`` containing
  * ``INDIA_RINGS``  - simplified [lon, lat] rings for mainland India and its island groups
  * ``LAND_MASK``    - base64 bitmask of land cells on a 1-degree world grid (globe dots)

Natural Earth data is in the public domain (https://www.naturalearthdata.com/about/terms-of-use/).

Usage:
  python scripts/build_geo_assets.py --source path/to/ne_10m_admin_0_countries_ind.geojson
"""

from __future__ import annotations

import argparse
import base64
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "frontend" / "src" / "data" / "geo.generated.ts"

Ring = list[tuple[float, float]]


def _perpendicular_distance(
    pt: tuple[float, float], a: tuple[float, float], b: tuple[float, float]
) -> float:
    (x, y), (x1, y1), (x2, y2) = pt, a, b
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 and dy == 0:
        return math.hypot(x - x1, y - y1)
    return abs(dy * x - dx * y + x2 * y1 - y2 * x1) / math.hypot(dx, dy)


def simplify(points: Ring, epsilon: float) -> Ring:
    """Iterative Ramer-Douglas-Peucker simplification (no recursion depth limits)."""
    if len(points) < 3:
        return list(points)
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        start, end = stack.pop()
        max_dist, index = 0.0, -1
        for i in range(start + 1, end):
            dist = _perpendicular_distance(points[i], points[start], points[end])
            if dist > max_dist:
                max_dist, index = dist, i
        if index != -1 and max_dist > epsilon:
            keep[index] = True
            stack.append((start, index))
            stack.append((index, end))
    return [p for p, k in zip(points, keep, strict=True) if k]


def ring_area(ring: Ring) -> float:
    return 0.5 * abs(
        sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1], strict=True))
    )


def polygons_of(feature: dict) -> list[list[Ring]]:
    geom = feature["geometry"]
    raw = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    return [[[(float(x), float(y)) for x, y, *_ in ring] for ring in poly] for poly in raw]


def india_rings(features: list[dict], epsilon: float, min_area: float) -> list[Ring]:
    india = next(f for f in features if f["properties"].get("ADM0_A3") == "IND")
    rings: list[Ring] = []
    for poly in polygons_of(india):
        outer = poly[0]
        if ring_area(outer) < min_area:
            continue
        simplified = simplify(outer, epsilon)
        if len(simplified) >= 4:
            rings.append([(round(x, 2), round(y, 2)) for x, y in simplified])
    rings.sort(key=ring_area, reverse=True)
    return rings


def rasterize_land(features: list[dict], step: float = 1.0) -> bytes:
    """Even-odd point-in-polygon test of every grid-cell centre against all country rings."""
    cols, rows = int(360 / step), int(180 / step)
    lons = -180 + step / 2 + np.arange(cols) * step
    lats = 90 - step / 2 - np.arange(rows) * step
    grid_lon, grid_lat = np.meshgrid(lons, lats)
    land = np.zeros((rows, cols), dtype=bool)
    for feature in features:
        for poly in polygons_of(feature):
            for ring_index, ring in enumerate(poly):
                pts = np.array(simplify(ring, step / 8))
                if len(pts) < 3:
                    continue
                min_lon, min_lat = pts.min(axis=0)
                max_lon, max_lat = pts.max(axis=0)
                mask = (
                    (grid_lon >= min_lon)
                    & (grid_lon <= max_lon)
                    & (grid_lat >= min_lat)
                    & (grid_lat <= max_lat)
                )
                if not mask.any():
                    continue
                px, py = grid_lon[mask], grid_lat[mask]
                inside = np.zeros(px.shape, dtype=bool)
                x1, y1 = pts[:, 0], pts[:, 1]
                x2, y2 = np.roll(x1, -1), np.roll(y1, -1)
                for a, b, c, d in zip(x1, y1, x2, y2, strict=True):
                    crosses = ((b > py) != (d > py)) & (
                        px < (c - a) * (py - b) / ((d - b) if d != b else 1e-12) + a
                    )
                    inside ^= crosses
                # Outer rings add land; holes (lakes, enclaves) remove it.
                land[mask] = (land[mask] | inside) if ring_index == 0 else (land[mask] & ~inside)
    return np.packbits(land.reshape(-1)).tobytes()


def render_module(rings: list[Ring], mask: bytes, step: float) -> str:
    ring_json = json.dumps([[list(p) for p in ring] for ring in rings], separators=(",", ":"))
    total = sum(len(r) for r in rings)
    return f"""// Generated by scripts/build_geo_assets.py from Natural Earth admin-0 boundaries
// (India point-of-view edition). Natural Earth is public domain. Do not edit by hand.

/** Simplified [longitude, latitude] rings: mainland India first, then island groups ({total} points). */
export const INDIA_RINGS: ReadonlyArray<ReadonlyArray<readonly [number, number]>> = {ring_json};

/** Land bitmask on a {step}-degree grid: rows run north to south from 90°N, columns east from 180°W. */
export const LAND_MASK = {{
  step: {step},
  cols: {int(360 / step)},
  rows: {int(180 / step)},
  base64: '{base64.b64encode(mask).decode("ascii")}',
}} as const;
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--epsilon", type=float, default=0.06, help="Simplification tolerance (deg)."
    )
    parser.add_argument(
        "--min-island-area", type=float, default=0.02, help="Smallest ring kept (deg²)."
    )
    parser.add_argument("--step", type=float, default=1.0, help="Land mask resolution (deg).")
    args = parser.parse_args(argv)

    features = json.loads(args.source.read_text(encoding="utf-8"))["features"]
    rings = india_rings(features, args.epsilon, args.min_island_area)
    mask = rasterize_land(features, args.step)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render_module(rings, mask, args.step), encoding="utf-8", newline="\n")
    print(f"Wrote {args.output} ({len(rings)} India rings, {sum(len(r) for r in rings)} points)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
