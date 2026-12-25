import { QRCodeSVG } from 'qrcode.react';
import { buildQrPayload } from '../../utils/format.js';
import { useI18n } from '../../hooks/useI18n.js';

/** QR encodes only the opaque ticket identifier — never patient data. */
export function TicketQr({ ticketId, size = 132 }) {
  const { t } = useI18n();
  return (
    <div className="flex flex-col items-center gap-2">
      <div className="rounded-md border border-line bg-white p-2.5">
        <QRCodeSVG value={buildQrPayload(ticketId)} size={size} level="M" marginSize={0} />
      </div>
      <span className="text-[11px] text-ink-subtle">{t('common.qrCode')}</span>
    </div>
  );
}
