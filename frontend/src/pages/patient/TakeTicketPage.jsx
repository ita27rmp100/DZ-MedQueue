import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowLeft,
  CheckCircle2,
  Clock3,
  MapPin,
  Stethoscope,
  Ticket as TicketIcon,
} from 'lucide-react';
import { DAY_STATUS, REASONS } from '../../utils/constants.js';
import { formatDuration } from '../../utils/format.js';
import { useClinicStore } from '../../store/clinicStore.js';
import { useI18n } from '../../hooks/useI18n.js';
import { useToast } from '../../hooks/useToast.js';
import { useAsyncAction } from '../../hooks/useAsyncAction.js';
import { PageHeader } from '../../components/common/PageHeader.jsx';
import { Card, CardBody, CardHeader } from '../../components/common/Card.jsx';
import { Button } from '../../components/common/Button.jsx';
import { EmptyState } from '../../components/common/EmptyState.jsx';
import { EstimateNote } from '../../components/dashboard/EstimateNote.jsx';
import { ConsultationReasonPicker } from '../../components/tickets/ConsultationReasonPicker.jsx';
import { TicketCard } from '../../components/tickets/TicketCard.jsx';

export function TakeTicketPage() {
  const { t, language } = useI18n();
  const { notify } = useToast();
  const { execute, pending } = useAsyncAction();
  const doctors = useClinicStore((state) => state.doctors);
  const specialties = useClinicStore((state) => state.specialties);
  const days = useClinicStore((state) => state.days);
  const activeDayId = useClinicStore((state) => state.activeDayId);
  const clinic = useClinicStore((state) => state.clinic);
  const createTicket = useClinicStore((state) => state.createTicket);

  const [doctorId, setDoctorId] = useState(doctors[0]?.id ?? '');
  const [reasonKey, setReasonKey] = useState('CONSULTATION');
  const [createdTicket, setCreatedTicket] = useState(null);

  const activeDay = days.find((day) => day.id === activeDayId);
  const isDayOpen = activeDay?.status === DAY_STATUS.OUVERTE;
  const selectedDoctor = doctors.find((doctor) => doctor.id === doctorId);
  const selectedSpecialty = specialties.find(
    (specialty) => specialty.id === selectedDoctor?.specialtyId,
  );
  const selectedReason = REASONS[reasonKey];

  const handleConfirm = async () => {
    const ticket = await execute(
      () =>
        createTicket({
          doctorId,
          specialtyId: selectedDoctor?.specialtyId,
          reasonKey,
        }),
      t('patient.ticketCreated'),
    );
    if (ticket) {
      setCreatedTicket(ticket);
      notify(t('patient.ticketCreatedSubtitle'), 'info');
    }
  };

  if (!isDayOpen) {
    return (
      <>
        <PageHeader title={t('patient.takeTicketTitle')} />
        <Card>
          <EmptyState
            icon={Clock3}
            title={t('patient.noActiveDay')}
            description={t('secretary.noOpenDay')}
            action={
              <Button as={Link} to="/patient" variant="secondary">
                {t('common.back')}
              </Button>
            }
          />
        </Card>
      </>
    );
  }

  if (createdTicket) {
    return (
      <div className="space-y-5">
        <PageHeader
          title={t('patient.ticketCreated')}
          subtitle={t('patient.ticketCreatedSubtitle')}
        />
        <div className="flex items-start gap-3 rounded-card border border-clinical-green/25 bg-clinical-greenBg px-4 py-3">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-clinical-green" />
          <p className="text-xs font-medium text-clinical-green">{t('patient.trackTicket')}</p>
        </div>
        <TicketCard ticket={createdTicket} day={activeDay} clinicName={clinic?.name} />
        <EstimateNote />
        <div className="flex flex-wrap gap-2">
          <Button as={Link} to="/patient/ticket" icon={TicketIcon}>
            {t('patient.trackTicket')}
          </Button>
          <Button as={Link} to="/patient" variant="secondary">
            {t('nav.patientDashboard')}
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title={t('patient.takeTicketTitle')}
        subtitle={t('patient.takeTicketSubtitle')}
        actions={
          <Button as={Link} to="/patient" variant="secondary" icon={ArrowLeft}>
            {t('common.back')}
          </Button>
        }
      />

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-5">
          <Card>
            <CardHeader title={t('patient.stepDoctor')} />
            <CardBody className="p-3">
              <div className="grid gap-2 sm:grid-cols-2" role="radiogroup">
                {doctors.map((doctor) => {
                  const specialty = specialties.find((item) => item.id === doctor.specialtyId);
                  const selected = doctor.id === doctorId;
                  return (
                    <button
                      key={doctor.id}
                      type="button"
                      role="radio"
                      aria-checked={selected}
                      onClick={() => setDoctorId(doctor.id)}
                      className={`flex items-start gap-3 rounded-md border p-3.5 text-start transition-colors ${
                        selected
                          ? 'border-teal-600 bg-teal-50/60 ring-1 ring-teal-600'
                          : 'border-line bg-white hover:border-navy-600/40'
                      }`}
                    >
                      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-navy-900/5 text-navy-800">
                        <Stethoscope className="h-4 w-4" />
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-semibold text-navy-900">{doctor.fullName}</p>
                        <p className="mt-0.5 text-xs text-ink-muted">
                          {language === 'ar' ? specialty?.nameAr : specialty?.nameFr}
                        </p>
                        <p className="mt-1 flex items-center gap-1 text-[11px] text-ink-subtle">
                          <MapPin className="h-3 w-3" />
                          {doctor.room}
                        </p>
                      </div>
                    </button>
                  );
                })}
              </div>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title={t('patient.stepReason')} />
            <CardBody>
              <ConsultationReasonPicker
                value={reasonKey}
                onChange={setReasonKey}
                includeEmergency={false}
              />
              {selectedReason.priority ? (
                <p className="mt-3 text-xs text-clinical-red">{t('patient.priorityNote')}</p>
              ) : null}
            </CardBody>
          </Card>
        </div>

        <Card className="self-start">
          <CardHeader title={t('patient.stepConfirm')} />
          <CardBody className="space-y-4">
            <dl className="divide-y divide-line text-xs">
              <div className="flex justify-between gap-3 pb-3">
                <dt className="text-ink-muted">{t('common.doctor')}</dt>
                <dd className="text-end font-medium text-navy-900">
                  {selectedDoctor?.fullName}
                </dd>
              </div>
              <div className="flex justify-between gap-3 py-3">
                <dt className="text-ink-muted">{t('common.specialty')}</dt>
                <dd className="text-end font-medium text-navy-900">
                  {language === 'ar' ? selectedSpecialty?.nameAr : selectedSpecialty?.nameFr}
                </dd>
              </div>
              <div className="flex justify-between gap-3 py-3">
                <dt className="text-ink-muted">{t('common.reason')}</dt>
                <dd className="text-end font-medium text-navy-900">
                  {t(selectedReason.labelKey)}
                </dd>
              </div>
              <div className="flex justify-between gap-3 pt-3">
                <dt className="text-ink-muted">{t('patient.standardDuration')}</dt>
                <dd className="text-end font-semibold text-teal-700">
                  {formatDuration(selectedReason.durationMinutes)}
                </dd>
              </div>
            </dl>

            <Button
              className="w-full"
              size="lg"
              icon={TicketIcon}
              loading={pending}
              onClick={handleConfirm}
            >
              {t('patient.confirmTicket')}
            </Button>
            <EstimateNote />
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
