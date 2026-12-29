import { useState } from 'react';
import { CalendarPlus, Lock, Unlock } from 'lucide-react';
import { DAY_STATUS } from '../../utils/constants.js';
import { formatDate, formatTime } from '../../utils/format.js';
import { useClinicStore } from '../../store/clinicStore.js';
import { useI18n } from '../../hooks/useI18n.js';
import { useToast } from '../../hooks/useToast.js';
import { useAsyncAction } from '../../hooks/useAsyncAction.js';
import { PageHeader } from '../../components/common/PageHeader.jsx';
import { Card, CardBody } from '../../components/common/Card.jsx';
import { Button } from '../../components/common/Button.jsx';
import { Dialog, ConfirmationDialog } from '../../components/common/Dialog.jsx';
import { DayStatusBadge } from '../../components/common/Badge.jsx';
import { CreateDayForm } from '../../components/forms/CreateDayForm.jsx';
import { QueueDistribution } from '../../components/dashboard/QueueDistribution.jsx';

export function ConsultationDaysPage() {
  const { t, language } = useI18n();
  const { notify } = useToast();
  const { execute, pending } = useAsyncAction();
  const days = useClinicStore((state) => state.days);
  const activeDayId = useClinicStore((state) => state.activeDayId);
  const createDay = useClinicStore((state) => state.createDay);
  const openDay = useClinicStore((state) => state.openDay);
  const closeDay = useClinicStore((state) => state.closeDay);
  const refresh = useClinicStore((state) => state.refresh);

  const [createOpen, setCreateOpen] = useState(false);
  const [confirmAction, setConfirmAction] = useState(null);

  const handleCreate = async (payload) => {
    const result = await execute(() => createDay(payload), t('secretary.dayCreated'));
    if (result) {
      setCreateOpen(false);
      notify(
        t('secretary.plannedDayCreated', {
          date: formatDate(result.day.date, language),
        }),
        'info',
      );
      await refresh({ silent: true }).catch(() => {});
    }
  };

  const handleConfirm = async () => {
    if (!confirmAction) return;
    const { type, day } = confirmAction;
    const result = await execute(
      () => (type === 'open' ? openDay(day.id) : closeDay(day.id)),
      type === 'open' ? t('secretary.openSuccess') : t('secretary.closeSuccess'),
    );
    if (result) {
      setConfirmAction(null);
      await refresh({ silent: true }).catch(() => {});
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={t('secretary.daysTitle')}
        subtitle={t('secretary.daysSubtitle')}
        actions={
          <Button icon={CalendarPlus} onClick={() => setCreateOpen(true)}>
            {t('secretary.createDay')}
          </Button>
        }
      />

      <div className="grid gap-4 lg:grid-cols-2">
        {days.map((day) => {
          const isActive = day.id === activeDayId;
          const isOpen = day.status === DAY_STATUS.OUVERTE;
          return (
            <Card key={day.id} className={isActive ? 'border-teal-600/50' : ''}>
              <CardBody className="space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-[15px] font-semibold text-navy-900">
                        {formatDate(day.date, language)}
                      </h2>
                      {isActive ? (
                        <span className="rounded bg-teal-50 px-1.5 py-0.5 text-[10px] font-semibold text-teal-700">
                          {t('secretary.activeDayLabel')}
                        </span>
                      ) : null}
                    </div>
                    <p className="mt-1 text-xs text-ink-muted">
                      {day.openedAt
                        ? `${t('common.time')} : ${formatTime(day.openedAt, language)}`
                        : day.date}
                    </p>
                  </div>
                  <DayStatusBadge status={day.status} />
                </div>

                <div className="border-t border-line pt-4">
                  <p className="section-label mb-3">{t('secretary.dayStats')}</p>
                  <QueueDistribution stats={day.stats} />
                </div>

                <div className="flex flex-wrap gap-2 border-t border-line pt-4">
                  {day.status === DAY_STATUS.PLANIFIEE ? (
                    <Button
                      size="sm"
                      icon={Unlock}
                      onClick={() => setConfirmAction({ type: 'open', day })}
                    >
                      {t('secretary.openSession')}
                    </Button>
                  ) : null}
                  {isOpen ? (
                    <Button
                      size="sm"
                      variant="secondary"
                      icon={Lock}
                      onClick={() => setConfirmAction({ type: 'close', day })}
                    >
                      {t('secretary.closeSession')}
                    </Button>
                  ) : null}
                </div>
              </CardBody>
            </Card>
          );
        })}
      </div>

      <Dialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title={t('secretary.createDay')}
        size="sm"
      >
        <CreateDayForm
          onSubmit={handleCreate}
          pending={pending}
          existingDates={days.map((day) => day.date)}
        />
      </Dialog>

      <ConfirmationDialog
        open={Boolean(confirmAction)}
        onClose={() => setConfirmAction(null)}
        onConfirm={handleConfirm}
        loading={pending}
        title={
          confirmAction?.type === 'open'
            ? t('secretary.confirmOpen')
            : t('secretary.confirmClose')
        }
        body={
          confirmAction?.type === 'open'
            ? t('secretary.confirmOpenBody')
            : t('secretary.confirmCloseBody')
        }
        tone={confirmAction?.type === 'close' ? 'danger' : 'primary'}
      />
    </div>
  );
}
