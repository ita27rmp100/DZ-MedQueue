import { useState } from 'react';
import { useI18n } from '../../hooks/useI18n.js';
import { Button } from '../common/Button.jsx';
import { Field, SelectInput } from '../common/Field.jsx';

export function EmergencyTicketForm({ patients, doctors, onSubmit, pending }) {
  const { t } = useI18n();
  const [patientId, setPatientId] = useState('');
  const [doctorId, setDoctorId] = useState(doctors[0]?.id ?? '');
  const [error, setError] = useState('');

  const handleSubmit = (event) => {
    event.preventDefault();
    if (!patientId) {
      setError(t('errors.validation'));
      return;
    }
    setError('');
    onSubmit({ patientId, doctorId, reasonKey: 'URGENCE' });
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <Field
        label={t('secretary.choosePatient')}
        htmlFor="emergency-patient"
        error={error}
        required
      >
        <SelectInput
          id="emergency-patient"
          value={patientId}
          onChange={(event) => setPatientId(event.target.value)}
        >
          <option value="">—</option>
          {patients.map((patient) => (
            <option key={patient.id} value={patient.id}>
              {patient.fullName} · {patient.phone}
            </option>
          ))}
        </SelectInput>
      </Field>

      <Field label={t('common.doctor')} htmlFor="emergency-doctor" required>
        <SelectInput
          id="emergency-doctor"
          value={doctorId}
          onChange={(event) => setDoctorId(event.target.value)}
        >
          {doctors.map((doctor) => (
            <option key={doctor.id} value={doctor.id}>
              {doctor.fullName} · {doctor.room}
            </option>
          ))}
        </SelectInput>
      </Field>

      <div className="rounded-md border border-clinical-red/20 bg-clinical-redBg px-3.5 py-3 text-xs text-clinical-red">
        {t('secretary.emergencySubtitle')}
      </div>

      <div className="flex justify-end gap-2">
        <Button type="submit" variant="danger" loading={pending}>
          {t('secretary.insertEmergency')}
        </Button>
      </div>
    </form>
  );
}
