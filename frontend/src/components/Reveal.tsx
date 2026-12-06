import { useEffect, useRef, useState, type ReactNode } from 'react';

export const prefersReducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;

/** Fades children up once when they first scroll into view; renders them as-is when motion is reduced. */
export function Reveal({ children, delay = 0, className = '' }: { children: ReactNode; delay?: number; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [still] = useState(prefersReducedMotion);
  const [shown, setShown] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (still || !el) return;
    if (!('IntersectionObserver' in window)) return setShown(true);
    const obs = new IntersectionObserver(
      ([entry]) => {
        if (entry?.isIntersecting) {
          setShown(true);
          obs.disconnect();
        }
      },
      { threshold: 0.15 },
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, [still]);

  if (still) return <div className={className}>{children}</div>;
  return (
    <div ref={ref} className={`reveal ${shown ? 'is-shown' : ''} ${className}`} style={delay ? { transitionDelay: `${delay}ms` } : undefined}>
      {children}
    </div>
  );
}
