import { AlertCircle, RotateCw } from 'lucide-react';
import { Button } from './Button.jsx';
import { useI18n } from '../../hooks/useI18n.js';
import { errorToTranslationKey } from '../../utils/errors.js';

export function ErrorState({ error, onRetry, className = '' }) {
  const { t } = useI18n();
  const message = error ? t(errorToTranslationKey(error)) : t('errors.server');

  return (
    <div
      className={`flex flex-col items-center justify-center rounded-card border border-clinical-red/20 bg-clinical-redBg/50 px-6 py-10 text-center ${className}`}
    >
      <AlertCircle className="h-6 w-6 text-clinical-red" />
      <h3 className="mt-3 text-sm font-semibold text-navy-900">{t('common.retry')}</h3>
      <p className="mt-1 max-w-md text-xs leading-5 text-ink-muted">{message}</p>
      {onRetry ? (
        <Button
          className="mt-4"
          variant="secondary"
          size="sm"
          icon={RotateCw}
          onClick={onRetry}
        >
          {t('common.retry')}
        </Button>
      ) : null}
    </div>
  );
}
