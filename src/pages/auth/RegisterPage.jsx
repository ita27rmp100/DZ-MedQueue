import { Navigate } from 'react-router-dom';
import brandMark from '../../assets/brand-mark.svg';
import { ROLE_HOME } from '../../utils/constants.js';
import { useAuthStore } from '../../store/authStore.js';
import { useI18n } from '../../hooks/useI18n.js';
import { LanguageSwitch } from '../../components/common/LanguageSwitch.jsx';
import { RegisterForm } from '../../components/forms/RegisterForm.jsx';

export function RegisterPage() {
  const { t } = useI18n();
  const user = useAuthStore((state) => state.user);
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);

  if (isAuthenticated && user) {
    return <Navigate to={ROLE_HOME[user.role] ?? '/'} replace />;
  }

  return (
    <div className="flex min-h-screen flex-col bg-canvas">
      <header className="flex items-center justify-between border-b border-line bg-white px-5 py-4 sm:px-8">
        <div className="flex items-center gap-2.5">
          <img src={brandMark} alt="" className="h-8 w-8" />
          <span className="text-sm font-semibold text-navy-900">{t('common.appName')}</span>
        </div>
        <LanguageSwitch />
      </header>

      <main className="mx-auto w-full max-w-xl flex-1 px-4 py-10">
        <div className="surface p-6 sm:p-8">
          <h1 className="text-[22px] font-semibold tracking-[-0.02em] text-navy-900">
            {t('auth.registerTitle')}
          </h1>
          <p className="mt-1 text-sm text-ink-muted">{t('auth.registerSubtitle')}</p>
          <div className="mt-7">
            <RegisterForm />
          </div>
        </div>
      </main>
    </div>
  );
}
