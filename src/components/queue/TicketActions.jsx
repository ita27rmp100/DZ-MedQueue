import { BellRing, Eye, Play, Stethoscope, Timer, UserX } from 'lucide-react';
import { ROLES, TICKET_STATUS } from '../../utils/constants.js';
import { getAllowedNextStates } from '../../utils/ticketStateMachine.js';
import { useI18n } from '../../hooks/useI18n.js';
import { Button } from '../common/Button.jsx';

/**
 * Renders only actions that are valid for the ticket's current state and the
 * active role (preliminary UI validation of the state machine).
 */
export function TicketActions({ ticket, role, onAction, onViewDetails, compact = false }) {
  const { t } = useI18n();
  const allowed = getAllowedNextStates(ticket.status);
  const isSecretary = role === ROLES.SECRETARY;
  const isDoctor = role === ROLES.DOCTOR;
  const size = compact ? 'sm' : 'md';

  const buttons = [];

  if (isSecretary && allowed.includes(TICKET_STATUS.APPELE)) {
    buttons.push(
      <Button key="call" size={size} icon={BellRing} onClick={() => onAction(ticket, 'call')}>
        {t('secretary.callPatient')}
      </Button>,
    );
  }

  if (isDoctor && allowed.includes(TICKET_STATUS.EN_CONSULTATION)) {
    buttons.push(
      <Button key="start" size={size} icon={Play} onClick={() => onAction(ticket, 'start')}>
        {t('doctor.startConsultation')}
      </Button>,
    );
  }

  if (isDoctor && allowed.includes(TICKET_STATUS.TERMINE)) {
    buttons.push(
      <Button
        key="complete"
        size={size}
        icon={Stethoscope}
        onClick={() => onAction(ticket, 'complete')}
      >
        {t('doctor.completeConsultation')}
      </Button>,
    );
  }

  if (isSecretary && allowed.includes(TICKET_STATUS.ABSENT)) {
    buttons.push(
      <Button
        key="absent"
        size={size}
        variant="secondary"
        icon={UserX}
        onClick={() => onAction(ticket, 'absent')}
      >
        {t('secretary.markAbsent')}
      </Button>,
    );
  }

  if (isSecretary && ticket.status === TICKET_STATUS.EN_ATTENTE) {
    buttons.push(
      <Button
        key="delay"
        size={size}
        variant="ghost"
        icon={Timer}
        onClick={() => onAction(ticket, 'delay')}
        title={t('common.addDelay')}
      >
        {compact ? '+10' : t('common.addDelay')}
      </Button>,
    );
  }

  buttons.push(
    <Button
      key="details"
      size={size}
      variant="ghost"
      icon={Eye}
      onClick={() => onViewDetails(ticket)}
      title={t('common.details')}
    >
      {compact ? '' : t('common.details')}
    </Button>,
  );

  return (
    <div className={`flex flex-wrap items-center gap-1.5 ${compact ? 'justify-end' : ''}`}>
      {buttons}
    </div>
  );
}
