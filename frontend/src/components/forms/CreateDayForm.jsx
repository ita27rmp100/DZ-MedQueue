import { useState } from 'react';
import { useI18n } from '../../hooks/useI18n.js';
import { Button } from '../common/Button.jsx';
import { Field, TextInput } from '../common/Field.jsx';

export function CreateDayForm({ onSubmit, pending, existingDates = [] }) {
  const { t } = useI18n();
  const today = new Date().toISOString().slice(0, 10);
  const [date, setDate] = useState(today);
  const [error, setError] = useState('');

  const handleSubmit = (event) => {
    event.preventDefault();
    if (!date) {
      setError(t('errors.validation'));
      return;
    }
    if (existingDates.includes(date)) {
      setError(t('errors.conflict'));
      return;
    }
    setError('');
    onSubmit({ date });
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <Field label={t('secretary.dayDate')} htmlFor="day-date" error={error} required>
        <TextInput
          id="day-date"
          type="date"
          value={date}
          onChange={(event) => setDate(event.target.value)}
        />
      </Field>
      <div className="flex justify-end gap-2 pt-1">
        <Button type="submit" loading={pending}>
          {t('secretary.createDay')}
        </Button>
      </div>
    </form>
  );
}
