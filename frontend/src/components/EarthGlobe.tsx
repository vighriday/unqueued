import { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { useCatalogCompanies } from '../hooks/useCatalogCompanies';
import { decodeLandMask, formatCoordinates, HUBS, INDIA_RINGS } from '../lib/geo';
import { IndiaHubMap, type HubStat } from './IndiaHubMap';

const TEX_W = 2048;
const TEX_H = 1024;
const INDIA_CENTER = { lat: 22, lon: 79 };

const toTex = (lon: number, lat: number): [number, number] => [
  ((lon + 180) / 360) * TEX_W,
  ((90 - lat) / 180) * TEX_H,
];

/** Equirectangular texture: dim world land dots, India in brighter, denser dots with its outline. */
function buildEarthTexture(): HTMLCanvasElement {
  const canvas = document.createElement('canvas');
  canvas.width = TEX_W;
  canvas.height = TEX_H;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('2D canvas unavailable');

  ctx.fillStyle = '#0F1512';
  ctx.fillRect(0, 0, TEX_W, TEX_H);

  ctx.strokeStyle = 'rgba(55, 103, 86, 0.14)';
  ctx.lineWidth = 1;
  for (let lon = -180; lon <= 180; lon += 30) {
    const [x] = toTex(lon, 0);
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, TEX_H);
    ctx.stroke();
  }
  for (let lat = -60; lat <= 60; lat += 30) {
    const [, y] = toTex(0, lat);
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(TEX_W, y);
    ctx.stroke();
  }

  const india = new Path2D();
  for (const ring of INDIA_RINGS) {
    ring.forEach(([lon, lat], i) => {
      const [x, y] = toTex(lon, lat);
      if (i === 0) india.moveTo(x, y);
      else india.lineTo(x, y);
    });
    india.closePath();
  }

  const mask = decodeLandMask();
  ctx.fillStyle = '#2B5E4A';
  for (let row = 0; row < mask.rows; row += 1) {
    for (let col = 0; col < mask.cols; col += 1) {
      if (!mask.isLand(col, row)) continue;
      const lon = -180 + (col + 0.5) * mask.step;
      const lat = 90 - (row + 0.5) * mask.step;
      const [x, y] = toTex(lon, lat);
      if (ctx.isPointInPath(india, x, y)) continue;
      ctx.beginPath();
      ctx.arc(x, y, 2.1, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  ctx.save();
  ctx.clip(india);
  ctx.fillStyle = '#7FD8AE';
  for (let lat = 38; lat >= 6; lat -= 0.45) {
    for (let lon = 68; lon <= 98; lon += 0.45) {
      const [x, y] = toTex(lon, lat);
      ctx.beginPath();
      ctx.arc(x, y, 1.15, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  ctx.restore();
  ctx.strokeStyle = '#B8F4D1';
  ctx.lineWidth = 1.6;
  ctx.stroke(india);
  return canvas;
}

const toVec = (lat: number, lon: number, r: number) => {
  const phi = (90 - lat) * (Math.PI / 180);
  const theta = (lon + 180) * (Math.PI / 180);
  return new THREE.Vector3(-Math.sin(phi) * Math.cos(theta) * r, Math.cos(phi) * r, Math.sin(phi) * Math.sin(theta) * r);
};

/** Yaw/pitch that bring a latitude/longitude to the centre of the camera's view. */
function facing(lat: number, lon: number): { yaw: number; pitch: number } {
  const v = toVec(lat, 0, 1);
  const around = toVec(lat, lon, 1);
  const yaw = Math.atan2(-around.x, around.z);
  return { yaw, pitch: Math.atan2(v.y, Math.hypot(v.x, v.z)) };
}

function ReducedMotionMap({ stats, active, onSelect }: { stats: Record<string, HubStat>; active: string; onSelect: (h: string) => void }) {
  return (
    <div className="w-full max-w-[380px] mx-auto">
      <IndiaHubMap stats={stats} selected={active} onSelect={onSelect} />
    </div>
  );
}

export default function EarthGlobe() {
  const stageRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const controlRef = useRef<{ nudge: (dYaw: number, dPitch: number) => void } | null>(null);
  const [useFallback, setUseFallback] = useState(false);
  const [activeHub, setActiveHub] = useState(0);
  const { companies } = useCatalogCompanies();

  const stats = useMemo(() => {
    const out: Record<string, HubStat> = {};
    for (const c of companies) {
      const entry = (out[c.hub] ??= { companies: 0, hiring: 0 });
      entry.companies += 1;
      if (c.primarySignal?.kind === 'open_role' && !c.primarySignal.isStale) entry.hiring += 1;
    }
    return out;
  }, [companies]);

  // Cycle the readout through hubs so the globe narrates the catalog.
  useEffect(() => {
    const id = window.setInterval(() => setActiveHub((i) => (i + 1) % HUBS.length), 3200);
    return () => window.clearInterval(id);
  }, []);

  useEffect(() => {
    const stage = stageRef.current;
    const canvas = canvasRef.current;
    if (!stage || !canvas) return;
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      setUseFallback(true);
      return;
    }

    let animId = 0;
    let renderer: THREE.WebGLRenderer | null = null;
    let earthTex: THREE.CanvasTexture | null = null;
    let observer: IntersectionObserver | null = null;
    let resizeObs: ResizeObserver | null = null;
    const disposables: Array<{ dispose: () => void }> = [];

    const home = facing(INDIA_CENTER.lat, INDIA_CENTER.lon);
    let yawOffset = 0;
    let pitchOffset = 0;
    let dragging = false;
    let lastX = 0;
    let lastY = 0;
    let lastInteraction = 0;

    const onPointerDown = (e: PointerEvent) => {
      dragging = true;
      lastX = e.clientX;
      lastY = e.clientY;
      lastInteraction = performance.now();
      stage.setPointerCapture?.(e.pointerId);
    };
    const onPointerMove = (e: PointerEvent) => {
      if (!dragging) return;
      yawOffset += (e.clientX - lastX) * 0.007;
      pitchOffset = Math.max(-0.9, Math.min(0.9, pitchOffset + (e.clientY - lastY) * 0.005));
      lastX = e.clientX;
      lastY = e.clientY;
      lastInteraction = performance.now();
    };
    const onPointerUp = () => {
      dragging = false;
      lastInteraction = performance.now();
    };
    controlRef.current = {
      nudge: (dYaw, dPitch) => {
        yawOffset += dYaw;
        pitchOffset = Math.max(-0.9, Math.min(0.9, pitchOffset + dPitch));
        lastInteraction = performance.now();
      },
    };

    try {
      renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      const initSize = Math.max(240, Math.min(stage.clientWidth || 320, 500));
      renderer.setSize(initSize, initSize, false);

      earthTex = new THREE.CanvasTexture(buildEarthTexture());
      earthTex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
      earthTex.colorSpace = THREE.SRGBColorSpace;

      const scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 100);
      camera.position.z = 3.6;
      const group = new THREE.Group();
      scene.add(group);

      const sphereGeo = new THREE.SphereGeometry(1, 72, 72);
      const sphereMat = new THREE.MeshBasicMaterial({ map: earthTex });
      group.add(new THREE.Mesh(sphereGeo, sphereMat));
      const ringGeo = new THREE.RingGeometry(1.012, 1.04, 96);
      const ringMat = new THREE.MeshBasicMaterial({ color: 0x2e735a, side: THREE.DoubleSide, transparent: true, opacity: 0.45 });
      scene.add(new THREE.Mesh(ringGeo, ringMat));
      disposables.push(sphereGeo, sphereMat, ringGeo, ringMat);

      const pinGeo = new THREE.SphereGeometry(0.018, 14, 14);
      const pinMat = new THREE.MeshBasicMaterial({ color: 0xb8f4d1 });
      const arcMat = new THREE.LineBasicMaterial({ color: 0xb8f4d1, transparent: true, opacity: 0.55 });
      disposables.push(pinGeo, pinMat, arcMat);
      const hubVecs = HUBS.map((h) => {
        const v = toVec(h.lat, h.lon, 1.012);
        const pin = new THREE.Mesh(pinGeo, pinMat);
        pin.position.copy(v);
        group.add(pin);
        return v;
      });
      const hubIndex = HUBS.findIndex((h) => h.name === 'Bengaluru');
      hubVecs.forEach((v, i) => {
        if (i === hubIndex) return;
        const mid = hubVecs[hubIndex].clone().add(v).normalize().multiplyScalar(1.12);
        const geo = new THREE.BufferGeometry().setFromPoints(new THREE.QuadraticBezierCurve3(hubVecs[hubIndex], mid, v).getPoints(32));
        disposables.push(geo);
        group.add(new THREE.Line(geo, arcMat));
      });

      stage.addEventListener('pointerdown', onPointerDown);
      window.addEventListener('pointerup', onPointerUp);
      window.addEventListener('pointermove', onPointerMove);

      let visible = true;
      observer = new IntersectionObserver((entries) => {
        visible = entries[0]?.isIntersecting ?? true;
      });
      observer.observe(stage);

      resizeObs = new ResizeObserver((entries) => {
        const rect = entries[0]?.contentRect;
        if (rect && rect.width > 0 && renderer) {
          const size = Math.min(rect.width, rect.height || rect.width);
          renderer.setSize(size, size, false);
        }
      });
      resizeObs.observe(stage);

      const start = performance.now();
      const animate = (now: number) => {
        animId = requestAnimationFrame(animate);
        if (!visible || !renderer) return;
        const idle = !dragging && now - lastInteraction > 2400;
        if (idle) {
          // Ease back towards India, then sway gently so it stays in view.
          yawOffset *= 0.965;
          pitchOffset *= 0.965;
        }
        const sway = idle ? Math.sin((now - start) / 4200) * 0.22 : 0;
        group.rotation.order = 'XYZ';
        group.rotation.y = home.yaw + yawOffset + sway;
        group.rotation.x = home.pitch + pitchOffset;
        renderer.render(scene, camera);
      };
      animId = requestAnimationFrame(animate);
    } catch {
      setUseFallback(true);
    }

    return () => {
      cancelAnimationFrame(animId);
      controlRef.current = null;
      observer?.disconnect();
      resizeObs?.disconnect();
      stage.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('pointerup', onPointerUp);
      window.removeEventListener('pointermove', onPointerMove);
      disposables.forEach((d) => d.dispose());
      earthTex?.dispose();
      renderer?.dispose();
    };
  }, []);

  const hub = HUBS[activeHub];
  const hubCount = stats[hub.name]?.companies ?? 0;

  const onKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    const step = 0.18;
    const moves: Record<string, [number, number]> = {
      ArrowLeft: [-step, 0],
      ArrowRight: [step, 0],
      ArrowUp: [0, -step],
      ArrowDown: [0, step],
    };
    const move = moves[e.key];
    if (move && controlRef.current) {
      e.preventDefault();
      controlRef.current.nudge(move[0], move[1]);
    }
  };

  return (
    <div className="lg:col-span-6 min-w-0 w-full relative flex flex-col items-center justify-center gap-unit-4">
      <div
        ref={stageRef}
        tabIndex={useFallback ? -1 : 0}
        onKeyDown={onKeyDown}
        role="img"
        aria-label="Globe centred on India with the six startup hubs in the catalog. Drag or use arrow keys to rotate."
        className="relative w-full max-w-[360px] sm:max-w-[500px] aspect-square flex items-center justify-center cursor-grab active:cursor-grabbing touch-none rounded-full focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-signal-mint"
      >
        <div className="absolute inset-8 rounded-full bg-light-primary/25 blur-3xl pointer-events-none" />
        {useFallback ? (
          <ReducedMotionMap stats={stats} active={hub.name} onSelect={(name) => setActiveHub(Math.max(0, HUBS.findIndex((h) => h.name === name)))} />
        ) : (
          <canvas ref={canvasRef} className="w-full max-w-full h-full block relative z-10" aria-hidden="true" />
        )}
      </div>
      <div
        className="w-full max-w-[460px] flex items-center justify-between gap-unit-3 px-unit-4 py-unit-2 rounded bg-dark-surface-container-low border border-dark-outline-variant"
        aria-live="off"
      >
        <span className="font-mono text-mono-sm text-dark-on-surface-variant truncate">
          {hub.name}
          {hubCount > 0 ? ` · ${hubCount} startup${hubCount === 1 ? '' : 's'}` : ''}
          <span className="hidden sm:inline">{useFallback ? '' : ' · drag to orbit'}</span>
        </span>
        <span className="font-mono text-mono-sm text-signal-mint tabular-nums shrink-0">
          {formatCoordinates(hub.lat, hub.lon)}
        </span>
      </div>
    </div>
  );
}
