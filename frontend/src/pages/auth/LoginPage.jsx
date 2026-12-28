import { Link, Navigate } from 'react-router-dom';
import { BellRing, QrCode, Timer } from 'lucide-react';
import brandMark from '../../assets/brand-mark.svg';
import { ROLE_HOME } from '../../utils/constants.js';
import { useAuthStore } from '../../store/authStore.js';
import { useI18n } from '../../hooks/useI18n.js';
import { LanguageSwitch } from '../../components/common/LanguageSwitch.jsx';
import { LoginForm } from '../../components/forms/LoginForm.jsx';

const HIGHLIGHTS = [
  { Icon: QrCode, key: 'patient.takeTicketTitle' },
  { Icon: Timer, key: 'common.estimatedWait' },
  { Icon: BellRing, key: 'status.APPELE' },
];

export function LoginPage() {
  const { t } = useI18n();
  const user = useAuthStore((state) => state.user);
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);

  if (isAuthenticated && user) {
    return <Navigate to={ROLE_HOME[user.role] ?? '/'} replace />;
  }

  return (
    <div className="flex min-h-screen bg-white">
      {/* Brand panel */}
      <div className="hidden w-[46%] flex-col justify-between bg-navy-900 px-12 py-12 text-white lg:flex">
        <div className="flex items-center gap-3">
          <img src={brandMark} alt="" className="h-10 w-10" />
          <div>
            <p className="text-lg font-semibold tracking-tight">{t('common.appName')}</p>
            <p className="text-xs text-teal-200/80">{t('common.tagline')}</p>
          </div>
        </div>

        <div className="max-w-md">
          <h2 className="text-[28px] font-semibold leading-tight tracking-[-0.02em]">
            {t('patient.welcomeSubtitle')}
          </h2>
          <div className="mt-8 space-y-3">
            {HIGHLIGHTS.map(({ Icon, key }) => (
              <div key={key} className="flex items-center gap-3 text-sm text-white/80">
                <span className="flex h-8 w-8 items-center justify-center rounded-md bg-white/10 text-teal-200">
                  <Icon className="h-4 w-4" />
                </span>
                {t(key)}
              </div>
            ))}
          </div>
        </div>

        <p className="text-[11px] text-white/45">{t('auth.roleAccessNote')}</p>
      </div>

      {/* Form panel */}
      <div className="flex flex-1 flex-col px-5 py-6 sm:px-10 lg:px-16">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5 lg:hidden">
            <img src={brandMark} alt="" className="h-8 w-8" />
            <span className="text-sm font-semibold text-navy-900">{t('common.appName')}</span>
          </div>
          <div className="ms-auto">
            <LanguageSwitch />
          </div>
        </div>

        <div className="mx-auto my-auto w-full max-w-md py-10">
          <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-navy-900">
            {t('auth.loginTitle')}
          </h1>
          <p className="mt-1 text-sm text-ink-muted">{t('auth.loginSubtitle')}</p>

          <div className="mt-7">
            <LoginForm />
          </div>

          <p className="mt-6 text-center text-xs text-ink-muted">
            {t('auth.noAccount')}{' '}
            <Link to="/register" className="font-medium text-teal-700 hover:underline">
              {t('auth.createAccount')}
            </Link>
          </p>
        </div>

        <p className="text-center text-[11px] text-ink-subtle">{t('auth.roleAccessNote')}</p>
      </div>
    </div>
  );
}
