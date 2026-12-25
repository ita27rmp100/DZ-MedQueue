import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { errorToTranslationKey } from '../../utils/errors.js';
import { useAuthStore } from '../../store/authStore.js';
import { useI18n } from '../../hooks/useI18n.js';
import { useToast } from '../../hooks/useToast.js';
import { Button } from '../common/Button.jsx';
import { Field, PasswordInput, TextInput } from '../common/Field.jsx';

export function RegisterForm() {
  const { t } = useI18n();
  const { notify } = useToast();
  const navigate = useNavigate();
  const register = useAuthStore((state) => state.register);

  const [form, setForm] = useState({
    fullName: '',
    email: '',
    phone: '',
    password: '',
    confirmPassword: '',
  });
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const update = (key) => (event) =>
    setForm((current) => ({ ...current, [key]: event.target.value }));

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!form.fullName.trim() || !form.email.trim() || form.password.length < 6) {
      setError(t('errors.validation'));
      return;
    }
    if (form.password !== form.confirmPassword) {
      setError(t('auth.passwordMismatch'));
      return;
    }
    setError('');
    setSubmitting(true);
    try {
      await register({
        fullName: form.fullName,
        email: form.email,
        phone: form.phone,
        password: form.password,
      });
      navigate('/patient', { replace: true });
    } catch (registrationError) {
      notify(t(errorToTranslationKey(registrationError)), 'error');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4" noValidate>
      <Field label={t('auth.fullName')} htmlFor="reg-name" required>
        <TextInput
          id="reg-name"
          autoComplete="name"
          value={form.fullName}
          onChange={update('fullName')}
        />
      </Field>
      <Field label={t('auth.email')} htmlFor="reg-email" required>
        <TextInput
          id="reg-email"
          type="email"
          autoComplete="email"
          value={form.email}
          onChange={update('email')}
          placeholder="nom@medqueue.dz"
        />
      </Field>
      <Field label={t('auth.phone')} htmlFor="reg-phone">
        <TextInput
          id="reg-phone"
          type="tel"
          autoComplete="tel"
          value={form.phone}
          onChange={update('phone')}
          placeholder="+213 555 00 00 00"
        />
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t('auth.password')} htmlFor="reg-password" required>
          <PasswordInput
            id="reg-password"
            autoComplete="new-password"
            value={form.password}
            onChange={update('password')}
          />
        </Field>
        <Field label={t('auth.confirmPassword')} htmlFor="reg-confirm" required>
          <PasswordInput
            id="reg-confirm"
            autoComplete="new-password"
            value={form.confirmPassword}
            onChange={update('confirmPassword')}
          />
        </Field>
      </div>

      {error ? <p className="text-xs text-clinical-red">{error}</p> : null}

      <Button
        type="submit"
        size="lg"
        className="w-full"
        loading={submitting}
        icon={ArrowRight}
        iconPosition="end"
      >
        {t('auth.registerButton')}
      </Button>

      <p className="text-center text-xs text-ink-muted">
        {t('auth.alreadyAccount')}{' '}
        <Link to="/login" className="font-medium text-teal-700 hover:underline">
          {t('auth.loginButton')}
        </Link>
      </p>
    </form>
  );
}
