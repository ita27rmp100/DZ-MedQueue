export function Card({ children, className = '', as: Tag = 'section' }) {
  return <Tag className={`surface ${className}`}>{children}</Tag>;
}

export function CardHeader({ title, subtitle, actions, className = '' }) {
  return (
    <div
      className={`flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4 ${className}`}
    >
      <div>
        <h2 className="text-[15px] font-semibold text-navy-900">{title}</h2>
        {subtitle ? <p className="mt-0.5 text-xs text-ink-muted">{subtitle}</p> : null}
      </div>
      {actions ? <div className="flex items-center gap-2">{actions}</div> : null}
    </div>
  );
}

export function CardBody({ children, className = '' }) {
  return <div className={`p-5 ${className}`}>{children}</div>;
}
