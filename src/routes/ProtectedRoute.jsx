import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import { ROLE_HOME } from '../utils/constants.js';
import { useAuthStore } from '../store/authStore.js';
import { useI18n } from '../hooks/useI18n.js';
import { Button } from '../components/common/Button.jsx';

export function ProtectedRoute({ allowedRoles, children }) {
  const { t } = useI18n();
  const user = useAuthStore((state) => state.user);
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const location = useLocation();
  const navigate = useNavigate();

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return (
      <div className="surface mx-auto mt-12 max-w-md p-8 text-center">
        <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-md bg-clinical-redBg text-clinical-red">
          <ShieldAlert className="h-5 w-5" />
        </div>
        <h1 className="mt-4 text-lg font-semibold text-navy-900">{t('forbidden.title')}</h1>
        <p className="mt-2 text-sm text-ink-muted">{t('forbidden.body')}</p>
        <Button
          className="mt-5"
          onClick={() => navigate(ROLE_HOME[user.role], { replace: true })}
        >
          {t('forbidden.home')}
        </Button>
      </div>
    );
  }

  return children;
}
