import { Loader2 } from 'lucide-react';

const VARIANTS = {
  primary: 'bg-teal-600 text-white border-teal-600 hover:bg-teal-700 hover:border-teal-700',
  secondary: 'bg-white text-navy-900 border-line hover:bg-canvas hover:border-navy-600/30',
  ghost: 'bg-transparent text-ink-muted border-transparent hover:bg-canvas hover:text-navy-900',
  danger:
    'bg-clinical-red text-white border-clinical-red hover:bg-red-800 hover:border-red-800',
  subtle: 'bg-teal-50 text-teal-700 border-teal-100 hover:bg-teal-100',
};

const SIZES = {
  sm: 'h-8 px-2.5 text-xs',
  md: 'h-9 px-3.5 text-sm',
  lg: 'h-11 px-5 text-sm',
};

export function Button({
  children,
  variant = 'primary',
  size = 'md',
  loading = false,
  disabled = false,
  icon: Icon,
  iconPosition = 'start',
  className = '',
  as: Component = 'button',
  type = 'button',
  ...props
}) {
  const iconNode = Icon ? <Icon className="h-4 w-4 shrink-0" /> : null;

  return (
    <Component
      type={Component === 'button' ? type : undefined}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-2 rounded-md border font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-55 ${VARIANTS[variant]} ${SIZES[size]} ${className}`}
      {...props}
    >
      {loading ? (
        <Loader2 className="h-4 w-4 animate-spin" />
      ) : iconPosition === 'start' ? (
        iconNode
      ) : null}
      {children}
      {!loading && iconPosition === 'end' ? iconNode : null}
    </Component>
  );
}
