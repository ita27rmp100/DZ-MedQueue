import { Link, Navigate } from 'react-router-dom';
import { FileQuestion } from 'lucide-react';
import { ROLE_HOME } from '../utils/constants.js';
import { useAuthStore } from '../store/authStore.js';
import { useI18n } from '../hooks/useI18n.js';
import { Button } from '../components/common/Button.jsx';

export function NotFoundPage() {
  const { t } = useI18n();
  const user = useAuthStore((state) => state.user);

  if (!user) return <Navigate to="/login" replace />;

  return (
    <div className="surface mx-auto max-w-lg p-10 text-center">
      <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-md bg-canvas text-ink-subtle">
        <FileQuestion className="h-5 w-5" />
      </div>
      <h1 className="mt-4 text-lg font-semibold text-navy-900">{t('notFound.title')}</h1>
      <p className="mt-2 text-sm text-ink-muted">{t('notFound.body')}</p>
      <Button className="mt-5" as={Link} to={ROLE_HOME[user.role]}>
        {t('notFound.home')}
      </Button>
    </div>
  );
}

export function RoleHomeRedirect() {
  const user = useAuthStore((state) => state.user);
  return <Navigate to={user ? ROLE_HOME[user.role] : '/login'} replace />;
}
