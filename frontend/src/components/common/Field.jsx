import { useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';

const BASE_CONTROL =
  'w-full rounded-md border border-line bg-white px-3 text-sm text-ink placeholder:text-ink-subtle transition-colors focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600 disabled:bg-canvas disabled:text-ink-subtle';

export function Field({ label, htmlFor, hint, error, required, children }) {
  return (
    <div className="space-y-1.5">
      {label ? (
        <label htmlFor={htmlFor} className="block text-xs font-medium text-navy-900">
          {label}
          {required ? <span className="ms-0.5 text-clinical-red">*</span> : null}
        </label>
      ) : null}
      {children}
      {error ? (
        <p className="text-xs text-clinical-red">{error}</p>
      ) : hint ? (
        <p className="text-xs text-ink-subtle">{hint}</p>
      ) : null}
    </div>
  );
}

export function TextInput({ className = '', ...props }) {
  return <input className={`${BASE_CONTROL} h-10 ${className}`} {...props} />;
}

export function SelectInput({ className = '', children, ...props }) {
  return (
    <select className={`${BASE_CONTROL} h-10 pe-8 ${className}`} {...props}>
      {children}
    </select>
  );
}

export function PasswordInput({ className = '', ...props }) {
  const [visible, setVisible] = useState(false);
  return (
    <div className="relative">
      <input
        type={visible ? 'text' : 'password'}
        className={`${BASE_CONTROL} h-10 pe-10 ${className}`}
        {...props}
      />
      <button
        type="button"
        onClick={() => setVisible((current) => !current)}
        aria-label={visible ? 'Masquer le mot de passe' : 'Afficher le mot de passe'}
        className="absolute end-2 top-1/2 -translate-y-1/2 rounded p-1 text-ink-subtle hover:text-navy-900"
      >
        {visible ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
      </button>
    </div>
  );
}
