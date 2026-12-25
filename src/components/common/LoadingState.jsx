import { ServerCog } from 'lucide-react';
import { useI18n } from '../../hooks/useI18n.js';

export function Spinner({ className = 'h-4 w-4' }) {
  return (
    <span
      role="status"
      className={`inline-block animate-spin rounded-full border-2 border-current border-t-transparent ${className}`}
    />
  );
}

export function Skeleton({ className = 'h-4 w-full' }) {
  return <div className={`skeleton rounded ${className}`} />;
}

export function TableSkeleton({ rows = 6 }) {
  return (
    <div className="divide-y divide-line">
      {Array.from({ length: rows }).map((_, index) => (
        <div key={index} className="flex items-center gap-4 px-5 py-4">
          <Skeleton className="h-5 w-16" />
          <Skeleton className="h-4 w-36" />
          <Skeleton className="h-5 w-20" />
          <Skeleton className="hidden h-4 w-24 sm:block" />
          <Skeleton className="ms-auto h-7 w-24" />
        </div>
      ))}
    </div>
  );
}

export function DashboardSkeleton() {
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {Array.from({ length: 4 }).map((_, index) => (
          <div key={index} className="surface p-4">
            <Skeleton className="h-3 w-24" />
            <Skeleton className="mt-3 h-7 w-14" />
          </div>
        ))}
      </div>
      <div className="surface">
        <div className="border-b border-line px-5 py-4">
          <Skeleton className="h-4 w-40" />
        </div>
        <TableSkeleton rows={5} />
      </div>
    </div>
  );
}

export function ColdStartBanner({ visible }) {
  const { t } = useI18n();
  if (!visible) return null;

  return (
    <div
      role="status"
      className="flex items-start gap-3 rounded-card border border-clinical-amber/25 bg-clinical-amberBg px-4 py-3"
    >
      <ServerCog className="mt-0.5 h-4 w-4 shrink-0 text-clinical-amber" />
      <div>
        <p className="text-sm font-semibold text-navy-900">{t('common.coldStartTitle')}</p>
        <p className="mt-0.5 text-xs leading-5 text-ink-muted">
          {t('common.coldStartBody')} {t('common.coldStartHint')}
        </p>
      </div>
    </div>
  );
}
