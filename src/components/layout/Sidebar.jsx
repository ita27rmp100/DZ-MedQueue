import { NavLink } from 'react-router-dom';
import { LogOut, X } from 'lucide-react';
import brandMark from '../../assets/brand-mark.svg';
import { NAV_BY_ROLE, ROLE_LABEL_KEY } from '../../routes/routeConfig.js';
import { useAuthStore } from '../../store/authStore.js';
import { useUiStore } from '../../store/uiStore.js';
import { useI18n } from '../../hooks/useI18n.js';
import { getInitials } from '../../utils/format.js';
import { LanguageSwitch } from '../common/LanguageSwitch.jsx';

export function Sidebar({ mobileOpen, onClose }) {
  const { t } = useI18n();
  const user = useAuthStore((state) => state.user);
  const logout = useAuthStore((state) => state.logout);
  const setMobileMenuOpen = useUiStore((state) => state.setMobileMenuOpen);

  if (!user) return null;
  const items = NAV_BY_ROLE[user.role] ?? [];

  return (
    <>
      {mobileOpen ? (
        <div className="fixed inset-0 z-40 bg-navy-950/50 lg:hidden" onClick={onClose} />
      ) : null}

      <aside
        data-open={mobileOpen}
        className="sidebar-panel fixed inset-y-0 start-0 z-50 flex w-[248px] flex-col bg-navy-900 text-white transition-transform duration-200"
      >
        <div className="flex items-center justify-between border-b border-white/10 px-5 py-5">
          <div className="flex items-center gap-3">
            <img src={brandMark} alt="" className="h-9 w-9" />
            <div>
              <p className="text-[15px] font-semibold tracking-tight">{t('common.appName')}</p>
              <p className="text-[10px] text-teal-200/80">{t('common.tagline')}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-white/70 hover:bg-white/10 lg:hidden"
            aria-label={t('common.close')}
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-5" aria-label="Navigation">
          <p className="section-label px-2.5 pb-2 text-white/45">
            {t(ROLE_LABEL_KEY[user.role])}
          </p>
          {items.map(({ to, labelKey, Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => setMobileMenuOpen(false)}
              className={({ isActive }) =>
                `relative flex items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-white/10 text-white'
                    : 'text-white/65 hover:bg-white/5 hover:text-white'
                }`
              }
            >
              {({ isActive }) => (
                <>
                  {isActive ? (
                    <span className="absolute inset-y-1.5 start-0 w-0.5 rounded-full bg-teal-200" />
                  ) : null}
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{t(labelKey)}</span>
                </>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="space-y-4 border-t border-white/10 px-4 py-4">
          <LanguageSwitch dark />

          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-teal-600/30 text-xs font-semibold text-teal-100">
              {getInitials(user.fullName)}
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-medium text-white">{user.fullName}</p>
              <p className="truncate text-[11px] text-white/50">{user.email}</p>
            </div>
            <button
              type="button"
              onClick={logout}
              title={t('common.logout')}
              aria-label={t('common.logout')}
              className="rounded p-1.5 text-white/60 hover:bg-white/10 hover:text-white"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}
