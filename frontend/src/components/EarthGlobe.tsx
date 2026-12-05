import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';

function EarthFallbackSvg() {
  return (
    <svg
      viewBox="0 0 480 480"
      className="w-full h-full relative z-10"
      role="img"
      aria-label="Globe illustration centered on Indian startup hubs"
    >
      <defs>
        <radialGradient id="rimGlow" cx="50%" cy="50%" r="50%">
          <stop offset="72%" stopColor="#194B3B" stopOpacity="0" />
          <stop offset="93%" stopColor="#194B3B" stopOpacity="0.45" />
          <stop offset="100%" stopColor="#B8F4D1" stopOpacity="0.28" />
        </radialGradient>
        <radialGradient id="sphereShade" cx="38%" cy="35%" r="65%">
          <stop offset="0%" stopColor="#17221D" />
          <stop offset="75%" stopColor="#101613" />
          <stop offset="100%" stopColor="#0B0F0D" />
        </radialGradient>
        <pattern id="dotLand" width="8" height="8" patternUnits="userSpaceOnUse">
          <circle cx="4" cy="4" r="1.4" fill="#3B7A62" />
        </pattern>
      </defs>
      <circle cx="240" cy="240" r="204" fill="url(#rimGlow)" />
      <circle cx="240" cy="240" r="186" fill="url(#sphereShade)" stroke="#2E5446" strokeWidth="1.25" />
      <ellipse
        cx="240"
        cy="240"
        rx="186"
        ry="60"
        fill="none"
        stroke="#222B26"
        strokeWidth="0.9"
        strokeDasharray="2 5"
      />
      <ellipse
        cx="240"
        cy="240"
        rx="74"
        ry="186"
        fill="none"
        stroke="#222B26"
        strokeWidth="0.9"
        strokeDasharray="2 5"
      />
      <path
        d="M132 152 C164 134 218 134 268 136 C308 138 334 162 324 188 C312 206 286 196 272 214 C258 232 252 264 242 272 C232 262 224 234 208 214 C188 198 156 194 136 176 Z"
        fill="url(#dotLand)"
        opacity="0.9"
      />
      <path
        d="M112 198 C138 198 156 220 154 252 C152 280 134 294 120 282 C108 264 102 224 112 198 Z"
        fill="url(#dotLand)"
        opacity="0.65"
      />
      <path d="M156 168 Q204 146 244 192" fill="none" stroke="#B8F4D1" strokeWidth="1.25" className="anim-dash-flow" />
      <path d="M244 192 Q226 222 242 256" fill="none" stroke="#B8F4D1" strokeWidth="1.4" className="anim-dash-flow" />
      <circle cx="242" cy="256" r="10" fill="none" stroke="#B8F4D1" strokeWidth="1.2" className="anim-pulse-ring" />
      <circle cx="244" cy="192" r="4" fill="#B8F4D1" />
      <circle cx="222" cy="224" r="3.5" fill="#B8F4D1" />
      <circle cx="254" cy="236" r="3.5" fill="#B8F4D1" />
      <circle cx="242" cy="256" r="4.5" fill="#B8F4D1" />
    </svg>
  );
}

export default function EarthGlobe() {
  const stageRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [useFallback, setUseFallback] = useState(false);

  useEffect(() => {
    const stage = stageRef.current;
    const canvas = canvasRef.current;
    if (!stage || !canvas) return;

    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduced) {
      setUseFallback(true);
      return;
    }

    let animId = 0;
    let renderer: THREE.WebGLRenderer | null = null;
    let earthTex: THREE.CanvasTexture | null = null;
    let observer: IntersectionObserver | null = null;
    let resizeObs: ResizeObserver | null = null;

    const onPointerUp = () => {
      dragging = false;
    };
    let dragging = false;
    let lastX = 0;
    let group: THREE.Group | null = null;

    const onPointerDown = (e: PointerEvent) => {
      dragging = true;
      lastX = e.clientX;
    };
    const onPointerMove = (e: PointerEvent) => {
      if (!dragging || !group) return;
      const dx = e.clientX - lastX;
      lastX = e.clientX;
      group.rotation.y += dx * 0.006;
    };

    try {
      renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      const initSize = Math.max(240, Math.min(stage.clientWidth || 320, stage.clientHeight || 500, 500));
      renderer.setSize(initSize, initSize, false);

      const mask = document.createElement('canvas');
      mask.width = 1024;
      mask.height = 512;
      const mctx = mask.getContext('2d');
      if (!mctx) throw new Error('2D context unavailable');

      mctx.fillStyle = '#000';
      mctx.fillRect(0, 0, 1024, 512);
      mctx.fillStyle = '#fff';

      const regions: number[][][] = [
        [[115, 82], [195, 68], [265, 86], [300, 122], [282, 165], [248, 198], [215, 212], [185, 198], [158, 158], [118, 124]],
        [[245, 236], [288, 248], [318, 284], [306, 348], [275, 408], [252, 422], [238, 365], [232, 295]],
        [[462, 84], [518, 74], [568, 82], [578, 125], [545, 148], [498, 154], [465, 132]],
        [[462, 168], [528, 165], [572, 195], [602, 245], [576, 322], [542, 374], [506, 368], [486, 292], [454, 232], [446, 195]],
        [[565, 82], [685, 68], [815, 84], [878, 126], [852, 175], [810, 210], [768, 205], [742, 228], [705, 215], [655, 218], [608, 188], [568, 152]],
        [[692, 195], [736, 198], [748, 225], [734, 264], [718, 292], [702, 262], [688, 224]],
        [[762, 232], [805, 238], [818, 268], [782, 272], [758, 255]],
        [[775, 302], [848, 308], [868, 352], [842, 382], [784, 368], [768, 332]],
      ];

      regions.forEach((pts) => {
        mctx.beginPath();
        const len = pts.length;
        mctx.moveTo((pts[len - 1][0] + pts[0][0]) / 2, (pts[len - 1][1] + pts[0][1]) / 2);
        for (let i = 0; i < len; i += 1) {
          const p0 = pts[i];
          const p1 = pts[(i + 1) % len];
          mctx.quadraticCurveTo(p0[0], p0[1], (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2);
        }
        mctx.closePath();
        mctx.fill();
      });

      const imgData = mctx.getImageData(0, 0, 1024, 512).data;
      const texCanvas = document.createElement('canvas');
      texCanvas.width = 2048;
      texCanvas.height = 1024;
      const ctx = texCanvas.getContext('2d');
      if (!ctx) throw new Error('Texture context unavailable');

      ctx.fillStyle = '#0F1512';
      ctx.fillRect(0, 0, 2048, 1024);
      ctx.strokeStyle = 'rgba(55, 103, 86, 0.16)';
      ctx.lineWidth = 1;
      for (let x = 0; x <= 2048; x += 128) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, 1024);
        ctx.stroke();
      }
      for (let y = 0; y <= 1024; y += 128) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(2048, y);
        ctx.stroke();
      }
      for (let y = 16; y < 500; y += 5) {
        for (let x = 0; x < 1024; x += 5) {
          if (imgData[(y * 1024 + x) * 4] > 128) {
            ctx.fillStyle = x > 680 && x < 756 && y > 190 && y < 296 ? '#4CA682' : '#2E6650';
            ctx.beginPath();
            ctx.arc(x * 2, y * 2, 2.3, 0, Math.PI * 2);
            ctx.fill();
          }
        }
      }

      earthTex = new THREE.CanvasTexture(texCanvas);
      earthTex.anisotropy = 4;

      const scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 100);
      camera.position.z = 3.65;
      group = new THREE.Group();
      scene.add(group);

      group.add(new THREE.Mesh(new THREE.SphereGeometry(1, 56, 56), new THREE.MeshBasicMaterial({ map: earthTex })));
      scene.add(
        new THREE.Mesh(
          new THREE.RingGeometry(1.01, 1.035, 72),
          new THREE.MeshBasicMaterial({ color: 0x2e735a, side: THREE.DoubleSide, transparent: true, opacity: 0.48 }),
        ),
      );

      const hubs: Array<[number, number]> = [
        [12.97, 77.59],
        [28.61, 77.2],
        [19.07, 72.87],
        [17.38, 78.48],
        [13.08, 80.27],
        [18.52, 73.85],
      ];
      const toVec = (lat: number, lon: number, r: number) => {
        const phi = (90 - lat) * (Math.PI / 180);
        const theta = (lon + 180) * (Math.PI / 180);
        return new THREE.Vector3(
          -Math.sin(phi) * Math.cos(theta) * r,
          Math.cos(phi) * r,
          Math.sin(phi) * Math.sin(theta) * r,
        );
      };

      const hubVecs = hubs.map(([lat, lon], idx) => {
        const v = toVec(lat, lon, 1.016);
        const m = new THREE.Mesh(
          new THREE.SphereGeometry(idx === 0 ? 0.022 : 0.016, 12, 12),
          new THREE.MeshBasicMaterial({ color: 0xb8f4d1 }),
        );
        m.position.copy(v);
        group?.add(m);
        return v;
      });

      for (let i = 1; i < hubVecs.length; i += 1) {
        const mid = hubVecs[0].clone().add(hubVecs[i]).normalize().multiplyScalar(1.16);
        const curve = new THREE.QuadraticBezierCurve3(hubVecs[0], mid, hubVecs[i]);
        group.add(
          new THREE.Line(
            new THREE.BufferGeometry().setFromPoints(curve.getPoints(28)),
            new THREE.LineBasicMaterial({ color: 0xb8f4d1, transparent: true, opacity: 0.55 }),
          ),
        );
      }

      group.rotation.y = -2.92;
      group.rotation.x = 0.22;

      stage.addEventListener('pointerdown', onPointerDown);
      window.addEventListener('pointerup', onPointerUp);
      window.addEventListener('pointermove', onPointerMove);

      let active = true;
      observer = new IntersectionObserver((entries) => {
        active = entries[0]?.isIntersecting ?? true;
      });
      observer.observe(stage);

      if ('ResizeObserver' in window) {
        resizeObs = new ResizeObserver((entries) => {
          const rect = entries[0]?.contentRect;
          if (rect && rect.width > 0 && rect.height > 0 && renderer) {
            const size = Math.min(rect.width, rect.height);
            renderer.setSize(size, size, false);
          }
        });
        resizeObs.observe(stage);
      }

      const animate = () => {
        animId = requestAnimationFrame(animate);
        if (!active || !renderer || !group) return;
        if (!dragging) group.rotation.y += 0.0014;
        renderer.render(scene, camera);
      };
      animate();
    } catch {
      setUseFallback(true);
    }

    return () => {
      cancelAnimationFrame(animId);
      observer?.disconnect();
      resizeObs?.disconnect();
      stage.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('pointerup', onPointerUp);
      window.removeEventListener('pointermove', onPointerMove);
      earthTex?.dispose();
      renderer?.dispose();
    };
  }, []);

  return (
    <div className="lg:col-span-6 min-w-0 w-full relative flex flex-col items-center justify-center gap-unit-4">
      <div
        ref={stageRef}
        className="relative w-full max-w-[360px] sm:max-w-[500px] aspect-square flex items-center justify-center cursor-grab active:cursor-grabbing"
      >
        <div className="absolute inset-8 rounded-full bg-light-primary/25 blur-3xl pointer-events-none" />
        {useFallback ? (
          <EarthFallbackSvg />
        ) : (
          <canvas
            ref={canvasRef}
            className="w-full max-w-full h-full block relative z-10"
            aria-label="Interactive 3D globe highlighting Indian startup ecosystems"
          />
        )}
      </div>
      <div className="w-full max-w-[460px] flex items-center justify-between gap-unit-3 px-unit-4 py-unit-2 rounded bg-dark-surface-container-low border border-dark-outline-variant">
        <span className="font-mono text-mono-sm text-dark-on-surface-variant">
          {useFallback ? 'India hubs · Reduced motion view' : 'India hubs · Drag to orbit'}
        </span>
        <span className="font-mono text-mono-sm text-signal-mint tabular-nums shrink-0">
          12.97° N, 77.59° E
        </span>
      </div>
    </div>
  );
}
