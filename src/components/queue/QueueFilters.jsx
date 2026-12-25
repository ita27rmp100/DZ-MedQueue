import { RotateCw, Search } from 'lucide-react';
import { TICKET_STATUS } from '../../utils/constants.js';
import { useI18n } from '../../hooks/useI18n.js';
import { Button } from '../common/Button.jsx';
import { SelectInput, TextInput } from '../common/Field.jsx';

export function QueueFilters({
  search,
  onSearchChange,
  status,
  onStatusChange,
  onRefresh,
  refreshing = false,
}) {
  const { t } = useI18n();

  return (
    <div className="flex flex-wrap items-center gap-2.5 border-b border-line px-4 py-3">
      <div className="relative min-w-[200px] flex-1 sm:max-w-xs">
        <Search className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle" />
        <TextInput
          value={search}
          onChange={(event) => onSearchChange(event.target.value)}
          placeholder={t('secretary.searchPlaceholder')}
          className="ps-9"
          aria-label={t('common.search')}
        />
      </div>
      <SelectInput
        value={status}
        onChange={(event) => onStatusChange(event.target.value)}
        aria-label={t('secretary.statusFilter')}
        className="w-auto min-w-[160px]"
      >
        <option value="">{t('common.all')}</option>
        {Object.values(TICKET_STATUS).map((key) => (
          <option key={key} value={key}>
            {t(`status.${key}`)}
          </option>
        ))}
      </SelectInput>
      <Button variant="secondary" icon={RotateCw} loading={refreshing} onClick={onRefresh}>
        {t('common.refresh')}
      </Button>
    </div>
  );
}
