import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Stethoscope, UserRound, Users } from 'lucide-react';
import { ROLE_HOME, ROLES } from '../../utils/constants.js';
import { errorToTranslationKey } from '../../utils/errors.js';
import { useAuthStore } from '../../store/authStore.js';
import { useI18n } from '../../hooks/useI18n.js';
import { useToast } from '../../hooks/useToast.js';
import { Button } from '../common/Button.jsx';
import { Field, PasswordInput, TextInput } from '../common/Field.jsx';

const DEMO_ACCOUNTS = [
  {
    role: ROLES.PATIENT,
    Icon: UserRound,
    labelKey: 'nav.rolePatient',
    email: 'patient@medqueue.dz',
    password: 'patient123',
  },
  {
    role: ROLES.SECRETARY,
    Icon: Users,
    labelKey: 'nav.roleSecretary',
    email: 'secretariat@medqueue.dz',
    password: 'secretariat123',
  },
  {
    role: ROLES.DOCTOR,
    Icon: Stethoscope,
    labelKey: 'nav.roleDoctor',
    email: 'docteur@medqueue.dz',
    password: 'docteur123',
  },
];

export function LoginForm() {
  const { t } = useI18n();
  const { notify } = useToast();
  const navigate = useNavigate();
  const login = useAuthStore((state) => state.login);

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [validationError, setValidationError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!email.trim() || !password) {
      setValidationError(t('errors.validation'));
      return;
    }
    setValidationError('');
    setSubmitting(true);
    try {
      const user = await login({ email, password });
      navigate(ROLE_HOME[user.role] ?? '/', { replace: true });
    } catch (error) {
      notify(t(errorToTranslationKey(error)), 'error');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4" noValidate>
      <Field label={t('auth.email')} htmlFor="login-email" required>
        <TextInput
          id="login-email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          placeholder="nom@medqueue.dz"
        />
      </Field>

      <Field label={t('auth.password')} htmlFor="login-password" required>
        <PasswordInput
          id="login-password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
      </Field>

      {validationError ? <p className="text-xs text-clinical-red">{validationError}</p> : null}

      <Button
        type="submit"
        size="lg"
        className="w-full"
        loading={submitting}
        icon={ArrowRight}
        iconPosition="end"
      >
        {t('auth.loginButton')}
      </Button>

      <div className="border-t border-line pt-4">
        <p className="text-xs font-semibold text-navy-900">{t('auth.demoAccounts')}</p>
        <p className="mt-0.5 text-[11px] text-ink-subtle">{t('auth.demoHint')}</p>
        <div className="mt-3 grid gap-2">
          {DEMO_ACCOUNTS.map((account) => (
            <button
              key={account.role}
              type="button"
              onClick={() => {
                setEmail(account.email);
                setPassword(account.password);
                setValidationError('');
              }}
              className="flex items-center gap-2.5 rounded-md border border-line bg-canvas/50 px-3 py-2 text-start transition-colors hover:border-teal-600/50 hover:bg-teal-50/40"
            >
              <account.Icon className="h-4 w-4 text-teal-700" />
              <span className="flex-1 text-xs font-medium text-navy-900">
                {t(account.labelKey)}
              </span>
              <span className="font-mono text-[11px] text-ink-subtle">{account.email}</span>
            </button>
          ))}
        </div>
      </div>
    </form>
  );
}
