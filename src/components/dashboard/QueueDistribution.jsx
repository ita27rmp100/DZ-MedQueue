import { useI18n } from '../../hooks/useI18n.js';

const SEGMENTS = [
  { key: 'waiting', color: 'bg-clinical-slate', label: 'status.EN_ATTENTE' },
  { key: 'called', color: 'bg-clinical-amber', label: 'status.APPELE' },
  {
    key: 'inConsultation',
    color: 'bg-teal-600',
    label: 'status.EN_CONSULTATION',
  },
  { key: 'completed', color: 'bg-clinical-green', label: 'status.TERMINE' },
  { key: 'absent', color: 'bg-clinical-red', label: 'status.ABSENT' },
];

export function QueueDistribution({ stats }) {
  const { t } = useI18n();
  const total = Math.max(stats?.total ?? 0, 1);

  return (
    <div>
      <div className="flex h-2 overflow-hidden rounded-full bg-canvas">
        {SEGMENTS.map((segment) => {
          const count = stats?.[segment.key] ?? 0;
          if (!count) return null;
          return (
            <div
              key={segment.key}
              className={segment.color}
              style={{ width: `${(count / total) * 100}%` }}
              title={`${t(segment.label)}: ${count}`}
            />
          );
        })}
      </div>
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-2">
        {SEGMENTS.map((segment) => (
          <div key={segment.key} className="flex items-center gap-1.5 text-xs">
            <span className={`h-2 w-2 rounded-full ${segment.color}`} />
            <span className="text-ink-muted">{t(segment.label)}</span>
            <span className="font-semibold text-navy-900">{stats?.[segment.key] ?? 0}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
