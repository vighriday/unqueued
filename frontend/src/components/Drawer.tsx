import { useEffect, useId, useRef, type ReactNode } from 'react';

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/** Focus trap, Escape-to-close, scroll lock and focus restoration shared by modal surfaces. */
export function useModalBehaviour(open: boolean, onClose: () => void) {
  const panelRef = useRef<HTMLDivElement | null>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!open) return;
    const previouslyFocused = document.activeElement as HTMLElement | null;
    const panel = panelRef.current;
    const initial = panel?.querySelector<HTMLElement>('[data-autofocus]') ?? panel?.querySelector<HTMLElement>(FOCUSABLE);
    initial?.focus();
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.stopPropagation();
        onCloseRef.current();
        return;
      }
      if (event.key !== 'Tab' || !panel) return;
      const items = Array.from(panel.querySelectorAll<HTMLElement>(FOCUSABLE)).filter((el) => el.offsetParent !== null || el === document.activeElement);
      if (items.length === 0) return;
      const first = items[0];
      const last = items[items.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      document.body.style.overflow = previousOverflow;
      previouslyFocused?.focus?.();
    };
  }, [open]);

  return panelRef;
}

interface DrawerProps {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  eyebrow?: string;
  subtitle?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  width?: 'md' | 'lg';
}

/** Right-hand sheet used for explanations and artifact inspection. */
export function Drawer({ open, onClose, title, eyebrow, subtitle, children, footer, width = 'md' }: DrawerProps) {
  const titleId = useId();
  const panelRef = useModalBehaviour(open, onClose);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <button
        type="button"
        aria-label="Close panel"
        tabIndex={-1}
        className="absolute inset-0 bg-obsidian/45 cursor-default"
        onClick={onClose}
      />
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className={`relative h-full w-full ${width === 'lg' ? 'max-w-2xl' : 'max-w-lg'} bg-light-surface-container-low border-l border-light-outline-variant shadow-2xl flex flex-col anim-drawer-in`}
      >
        <header className="flex items-start justify-between gap-unit-4 border-b border-light-outline-variant px-unit-6 py-unit-5">
          <div className="min-w-0">
            {eyebrow && <span className="font-mono text-mono-sm text-light-primary block">{eyebrow}</span>}
            <h2 id={titleId} className="font-headline text-headline-md text-light-on-surface mt-unit-1 break-words">
              {title}
            </h2>
            {subtitle && <div className="font-body text-body-sm text-light-on-surface-variant mt-unit-1">{subtitle}</div>}
          </div>
          <button
            type="button"
            onClick={onClose}
            data-autofocus
            aria-label="Close"
            className="shrink-0 p-unit-2 rounded border border-light-outline-variant hover:bg-light-surface-container focus-visible:outline focus-visible:outline-2 focus-visible:outline-light-primary"
          >
            <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
              close
            </span>
          </button>
        </header>
        <div className="flex-1 overflow-y-auto px-unit-6 py-unit-5 flex flex-col gap-unit-5">{children}</div>
        {footer && <footer className="border-t border-light-outline-variant px-unit-6 py-unit-4">{footer}</footer>}
      </div>
    </div>
  );
}

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  body: ReactNode;
  confirmLabel: string;
  tone?: 'danger' | 'primary';
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmDialog({ open, title, body, confirmLabel, tone = 'primary', onConfirm, onCancel }: ConfirmDialogProps) {
  const titleId = useId();
  const panelRef = useModalBehaviour(open, onCancel);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center p-unit-4">
      <button type="button" tabIndex={-1} aria-label="Cancel" className="absolute inset-0 bg-obsidian/45 cursor-default" onClick={onCancel} />
      <div
        ref={panelRef}
        role="alertdialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className="relative w-full max-w-md rounded-lg bg-light-surface-container-low border border-light-outline-variant shadow-2xl p-unit-6 flex flex-col gap-unit-4"
      >
        <h2 id={titleId} className="font-title text-title-lg">
          {title}
        </h2>
        <div className="font-body text-body-sm text-light-on-surface-variant">{body}</div>
        <div className="flex justify-end gap-unit-3">
          <button
            type="button"
            data-autofocus
            onClick={onCancel}
            className="px-unit-4 py-unit-2 rounded border border-light-outline-variant font-label text-label-md hover:bg-light-surface-container"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            className={`px-unit-4 py-unit-2 rounded font-label text-label-md ${
              tone === 'danger' ? 'bg-error text-on-error' : 'bg-light-primary text-light-on-primary'
            }`}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
