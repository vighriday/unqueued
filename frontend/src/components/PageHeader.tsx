import type { ReactNode } from 'react';

interface PageHeaderProps {
  /** Mono label above the title. */
  eyebrow: string;
  /** Serif title. */
  title: string;
  /** Optional last words of the title, set in the italic brand accent. */
  accent?: string;
  /** One plain line under the title. */
  description?: ReactNode;
  /** Link shown above the eyebrow, such as a way back. */
  back?: ReactNode;
  /** Buttons aligned to the right of the title on wide screens. */
  actions?: ReactNode;
  /** Extra lines under the description. */
  children?: ReactNode;
}

// Forest, not mint, for the accent: the workspace is ivory and mint on ivory fails contrast.
export function PageHeader({ eyebrow, title, accent, description, back, actions, children }: PageHeaderProps) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-x-unit-6 gap-y-unit-4">
      <div className="min-w-0 max-w-3xl flex flex-col gap-unit-2">
        {back}
        <p className="font-mono text-mono-sm text-light-on-surface-variant">{eyebrow}</p>
        <h1 className="font-display text-serif-md text-light-on-surface text-balance break-words">
          {title}
          {accent && (
            <>
              {' '}
              <em className="text-light-primary">{accent}</em>
            </>
          )}
        </h1>
        {description && <div className="font-body text-body-md text-light-on-surface-variant text-pretty">{description}</div>}
        {children}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-unit-2 sm:gap-unit-3">{actions}</div>}
    </header>
  );
}
