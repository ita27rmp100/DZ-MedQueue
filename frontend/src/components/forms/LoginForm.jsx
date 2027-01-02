import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { ROLE_HOME } from '../../utils/constants.js';
import { errorToTranslationKey } from '../../utils/errors.js';
import { useAuthStore } from '../../store/authStore.js';
import { useI18n } from '../../hooks/useI18n.js';
import { useToast } from '../../hooks/useToast.js';
import { Button } from '../common/Button.jsx';
import { Field, PasswordInput, TextInput } from '../common/Field.jsx';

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
    </form>
  );
}
