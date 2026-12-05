import { Link } from 'react-router-dom';

interface BrandMarkProps {
  variant?: 'dark' | 'light';
  to?: string;
}

export function BrandMark({ variant = 'dark', to = '/' }: BrandMarkProps) {
  const isDark = variant === 'dark';
  return (
    <Link to={to} className="inline-flex items-center gap-unit-2.5 rounded group">
      <svg
        width={isDark ? 26 : 24}
        height={isDark ? 26 : 24}
        viewBox="0 0 28 28"
        fill="none"
        aria-hidden="true"
      >
        <rect
          x="2"
          y="2"
          width="24"
          height="24"
          rx="6"
          fill={isDark ? '#171E1B' : '#FFFFFF'}
          stroke={isDark ? '#2A322E' : '#E2E6E0'}
          strokeWidth="1"
        />
        <rect
          x="6"
          y="8.5"
          width="6"
          height="2"
          rx="1"
          fill={isDark ? '#F8F8F3' : '#111614'}
          opacity={isDark ? 0.3 : 0.28}
        />
        <rect
          x="6"
          y="13"
          width="6"
          height="2"
          rx="1"
          fill={isDark ? '#F8F8F3' : '#111614'}
          opacity="0.5"
        />
        <rect
          x="6"
          y="17.5"
          width="6"
          height="2"
          rx="1"
          fill={isDark ? '#F8F8F3' : '#111614'}
          opacity={isDark ? 0.3 : 0.28}
        />
        <path
          d="M12 14H15.2L20.5 8.5"
          stroke={isDark ? '#B8F4D1' : '#194B3B'}
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <circle cx="21" cy="8" r="2.75" fill={isDark ? '#B8F4D1' : '#194B3B'} />
        <circle
          cx="21"
          cy="8"
          r="4.75"
          stroke={isDark ? '#B8F4D1' : '#194B3B'}
          strokeOpacity={isDark ? 0.32 : 0.25}
          strokeWidth="1"
        />
      </svg>
      <span
        className={`font-headline font-bold text-title-lg tracking-tight ${
          isDark ? 'text-dark-on-surface' : 'text-light-on-surface'
        }`}
      >
        unqueued<span className={isDark ? 'text-signal-mint' : 'text-light-primary'}>.</span>
      </span>
    </Link>
  );
}
