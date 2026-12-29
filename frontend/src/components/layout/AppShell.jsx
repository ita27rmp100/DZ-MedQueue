import { useEffect, useRef } from 'react';
import { Outlet } from 'react-router-dom';
import { useAuthStore } from '../../store/authStore.js';
import { useClinicStore } from '../../store/clinicStore.js';
import { useUiStore } from '../../store/uiStore.js';
import { useLiveQueue, useServerHealth } from '../../hooks/useLiveQueue.js';
import { useI18n } from '../../hooks/useI18n.js';
import { ColdStartBanner, DashboardSkeleton } from '../common/LoadingState.jsx';
import { ErrorState } from '../common/ErrorState.jsx';
import { Sidebar } from './Sidebar.jsx';
import { Topbar } from './Topbar.jsx';

export function AppShell() {
  const { t } = useI18n();
  const user = useAuthStore((state) => state.user);
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const initialized = useClinicStore((state) => state.initialized);
  const loading = useClinicStore((state) => state.loading);
  const error = useClinicStore((state) => state.error);
  const bootstrap = useClinicStore((state) => state.bootstrap);
  const mobileMenuOpen = useUiStore((state) => state.mobileMenuOpen);
  const setMobileMenuOpen = useUiStore((state) => state.setMobileMenuOpen);
  const isWaitingForServer = useUiStore((state) => state.isWaitingForServer);

  const bootstrappedFor = useRef(null);

  useLiveQueue({ enabled: isAuthenticated });
  useServerHealth();

  useEffect(() => {
    if (!isAuthenticated) {
      bootstrappedFor.current = null;
      return;
    }
    if (bootstrappedFor.current !== user?.id) {
      bootstrappedFor.current = user?.id;
      bootstrap().catch(() => {
        // Error is displayed below via the store's error field.
      });
    }
  }, [isAuthenticated, user?.id, bootstrap]);

  const showSkeleton = !initialized && loading;
  const showError = Boolean(error) && !initialized;

  return (
    <div className="min-h-screen bg-canvas">
      <Sidebar mobileOpen={mobileMenuOpen} onClose={() => setMobileMenuOpen(false)} />
      <div className="min-h-screen lg:ps-[248px]">
        <Topbar />
        <main className="mx-auto max-w-[1360px] space-y-6 px-4 py-6 lg:px-6">
          <ColdStartBanner visible={isWaitingForServer} />
          {showSkeleton ? (
            <DashboardSkeleton />
          ) : showError ? (
            <ErrorState error={error} onRetry={() => bootstrap().catch(() => {})} />
          ) : (
            <Outlet />
          )}
        </main>
        <footer className="px-4 pb-6 text-center text-[11px] text-ink-subtle lg:px-6">
          {t('common.estimateDisclaimer')}
        </footer>
      </div>
    </div>
  );
}
