import { useState } from 'react';
import { useLocation } from 'react-router-dom';
import { FlaskConical, Menu, Radio, RotateCw, ServerCog, Timer, Trash2 } from 'lucide-react';
import { getPageTitleKey } from '../../routes/routeConfig.js';
import { TICKET_STATUS } from '../../utils/constants.js';
import { useI18n } from '../../hooks/useI18n.js';
import { useToast } from '../../hooks/useToast.js';
import { useClinicStore } from '../../store/clinicStore.js';
import { useUiStore } from '../../store/uiStore.js';
import { useAsyncAction } from '../../hooks/useAsyncAction.js';
import { LanguageSwitch } from '../common/LanguageSwitch.jsx';

function SimulationMenu() {
  const { t } = useI18n();
  const { notify } = useToast();
  const [open, setOpen] = useState(false);
  const { execute, pending } = useAsyncAction();
  const tickets = useClinicStore((state) => state.tickets);
  const refresh = useClinicStore((state) => state.refresh);
  const setTicketDelay = useClinicStore((state) => state.setTicketDelay);
  const resetDemo = useClinicStore((state) => state.resetDemo);
  const triggerColdStartDemo = useUiStore((state) => state.triggerColdStartDemo);

  const close = () => setOpen(false);

  const handleRefresh = async () => {
    close();
    await execute(() => refresh(), t('common.refresh'));
  };

  const handleDelay = async () => {
    close();
    const target = tickets.find(
      (ticket) => ticket.status === TICKET_STATUS.EN_ATTENTE && !ticket.isEmergency,
    );
    if (!target) {
      notify(t('errors.conflict'), 'info');
      return;
    }
    const nextDelay = Math.min(120, (target.delayMinutes ?? 0) + 10);
    if (nextDelay === (target.delayMinutes ?? 0)) {
      notify(t('errors.conflict'), 'info');
      return;
    }
    await execute(() => setTicketDelay(target.id, nextDelay), t('secretary.delaySuccess'));
  };

  const handleColdStart = () => {
    close();
    triggerColdStartDemo();
  };

  const handleReset = async () => {
    close();
    await execute(() => resetDemo(), t('common.resetDemo'));
  };

  return (
    <div
      className="relative"
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
    >
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        aria-expanded={open}
        className="inline-flex h-9 items-center gap-1.5 rounded-md border border-line bg-white px-2.5 text-xs font-medium text-ink-muted hover:bg-canvas hover:text-navy-900"
      >
        <FlaskConical className="h-3.5 w-3.5 text-teal-700" />
        <span className="hidden sm:inline">{t('common.simulation')}</span>
      </button>

      {open ? (
        <div className="absolute end-0 z-40 mt-1.5 w-60 rounded-md border border-line bg-white py-1 shadow-raised">
          <p className="section-label px-3 py-2">{t('common.demoBadge')}</p>
          <MenuItem
            Icon={RotateCw}
            label={t('common.refresh')}
            onClick={handleRefresh}
            disabled={pending}
          />
          <MenuItem
            Icon={Timer}
            label={t('common.addDelay')}
            onClick={handleDelay}
            disabled={pending}
          />
          <MenuItem
            Icon={ServerCog}
            label={t('common.coldStartTitle')}
            onClick={handleColdStart}
          />
          <div className="my-1 border-t border-line" />
          <MenuItem
            Icon={Trash2}
            label={t('common.resetDemo')}
            onClick={handleReset}
            disabled={pending}
          />
        </div>
      ) : null}
    </div>
  );
}

function MenuItem({ Icon, label, onClick, disabled }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className="flex w-full items-center gap-2.5 px-3 py-2 text-start text-xs text-ink hover:bg-canvas disabled:opacity-50"
    >
      <Icon className="h-3.5 w-3.5 text-ink-subtle" />
      <span>{label}</span>
    </button>
  );
}

export function Topbar() {
  const { t } = useI18n();
  const location = useLocation();
  const setMobileMenuOpen = useUiStore((state) => state.setMobileMenuOpen);
  const titleKey = getPageTitleKey(location.pathname);

  return (
    <header className="no-print sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-line bg-white px-4 lg:px-6">
      <button
        type="button"
        onClick={() => setMobileMenuOpen(true)}
        className="rounded-md p-1.5 text-ink-muted hover:bg-canvas lg:hidden"
        aria-label="Menu"
      >
        <Menu className="h-5 w-5" />
      </button>

      <h1 className="flex-1 truncate text-[15px] font-semibold text-navy-900">{t(titleKey)}</h1>

      <div className="hidden items-center gap-1.5 rounded-md bg-clinical-greenBg px-2.5 py-1 text-[11px] font-medium text-clinical-green md:inline-flex">
        <Radio className="h-3.5 w-3.5" />
        {t('common.live')}
      </div>

      <SimulationMenu />
      <div className="hidden sm:block">
        <LanguageSwitch />
      </div>
    </header>
  );
}
