import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react';

const TONE = {
  success: {
    Icon: CheckCircle2,
    className: 'border-clinical-green/25 bg-white text-clinical-green',
  },
  error: {
    Icon: AlertCircle,
    className: 'border-clinical-red/25 bg-white text-clinical-red',
  },
  info: {
    Icon: Info,
    className: 'border-teal-200 bg-white text-teal-700',
  },
};

export function ToastHost({ toasts, onDismiss }) {
  if (!toasts.length) return null;

  return (
    <div
      aria-live="polite"
      className="no-print fixed bottom-4 end-4 z-[60] flex w-[min(360px,calc(100vw-2rem))] flex-col gap-2"
    >
      {toasts.map((toast) => {
        const tone = TONE[toast.type] ?? TONE.info;
        return (
          <div
            key={toast.id}
            className={`flex items-start gap-2.5 rounded-md border px-3.5 py-3 shadow-raised ${tone.className}`}
          >
            <tone.Icon className="mt-0.5 h-4 w-4 shrink-0" />
            <p className="flex-1 text-xs font-medium leading-5 text-navy-900">
              {toast.message}
            </p>
            <button
              type="button"
              onClick={() => onDismiss(toast.id)}
              className="rounded p-0.5 text-ink-subtle hover:text-navy-900"
              aria-label="Fermer"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
