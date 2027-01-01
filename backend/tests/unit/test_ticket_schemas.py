"""Unit tests for ticket/bootstrap schemas (no database)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from app.schemas.consultation_day import DayPublic, DayStats
from app.schemas.ticket import (
    BootstrapResponse,
    ClinicPublic,
    DoctorPublic,
    PatientPublic,
    SpecialtyPublic,
    TicketCreate,
    TicketCreateResponse,
    TicketListResponse,
    TicketPublic,
)


def _ticket(**overrides):
    base = dict(
        id=uuid.uuid4(),
        number="MQ-2401",
        day_id=uuid.uuid4(),
        patient_id=uuid.uuid4(),
        doctor_id=uuid.uuid4(),
        specialty_id=uuid.uuid4(),
        reason_key="CONSULTATION",
        status="EN_ATTENTE",
        is_emergency=False,
        delay_minutes=0,
        created_at=datetime(2026, 1, 1, 8, 0, tzinfo=UTC),
        called_at=None,
        consultation_started_at=None,
        completed_at=None,
        absence_marked_at=None,
        sequence=2401,
        patient_name="Yasmine Bouzid",
        patient_phone="+213555000000",
        doctor_name="Dr. Amine Benali",
        room="Salle 1",
        specialty_name_fr="Médecine générale",
        specialty_name_ar="الطب العام",
        estimated_duration_minutes=20,
        estimated_at=None,
        estimated_wait_minutes=None,
        patients_ahead=0,
        queue_progress=None,
    )
    base.update(overrides)
    return TicketPublic(**base)


def test_ticket_public_serializes_camel_case() -> None:
    data = _ticket().model_dump(by_alias=True)
    assert data["patientName"] == "Yasmine Bouzid"
    assert data["doctorId"] is not None
    assert data["specialtyNameFr"] == "Médecine générale"
    assert data["estimatedDurationMinutes"] == 20
    assert data["estimatedAt"] is None
    assert data["estimatedWaitMinutes"] is None
    assert data["patientsAhead"] == 0
    assert data["queueProgress"] is None
    assert data["delayMinutes"] == 0
    assert "patient_name" not in data


def test_ticket_defaults_for_22_1() -> None:
    # #22.1: estimatedAt null; wait/progress depend on status; delay defaults 0.
    waiting = _ticket(
        status="EN_ATTENTE", estimated_wait_minutes=None, queue_progress=None
    )
    called = _ticket(status="APPELE", estimated_wait_minutes=0, queue_progress=0)
    in_consult = _ticket(
        status="EN_CONSULTATION", estimated_wait_minutes=0, queue_progress=0
    )
    done = _ticket(status="TERMINE", estimated_wait_minutes=None, queue_progress=100)
    assert waiting.estimated_at is None
    assert called.estimated_wait_minutes == 0
    assert in_consult.queue_progress == 0
    assert done.queue_progress == 100


def test_ticket_list_response_uses_snake_case_top_level_keys() -> None:
    response = TicketListResponse(
        tickets=[_ticket()],
        stats=DayStats(total=1, waiting=1),
        server_time=datetime(2026, 1, 1, 9, 0, tzinfo=UTC),
    )
    data = response.model_dump(by_alias=True)
    assert set(data.keys()) == {"tickets", "stats", "server_time"}
    assert data["server_time"] == datetime(2026, 1, 1, 9, 0, tzinfo=UTC)
    assert data["tickets"][0]["patientName"] == "Yasmine Bouzid"


def test_bootstrap_response_uses_snake_case_top_level_keys() -> None:
    day = DayPublic(
        id=uuid.uuid4(),
        date=date(2026, 1, 1),
        status="OUVERTE",
        label="Journée en cours",
        stats=DayStats(),
    )
    response = BootstrapResponse(
        clinic=ClinicPublic(
            id="clinic-el-djazair",
            name="Cabinet Médical El Djazair",
            address="12, Rue Didouche Mourad — Alger Centre",
            phone="+213 21 63 42 10",
        ),
        specialties=[
            SpecialtyPublic(
                id=uuid.uuid4(),
                code="MG",
                name_fr="Médecine générale",
                name_ar="الطب العام",
                default_reason="CONSULTATION",
                default_duration_minutes=20,
            )
        ],
        doctors=[
            DoctorPublic(
                id=uuid.uuid4(),
                full_name="Dr. Amine Benali",
                specialty_id=uuid.uuid4(),
                room="Salle 1",
            )
        ],
        patients=[
            PatientPublic(id=uuid.uuid4(), full_name="Yasmine Bouzid", phone="+213")
        ],
        days=[day],
        active_day_id=day.id,
        tickets=[],
        server_time=datetime(2026, 1, 1, 9, 0, tzinfo=UTC),
    )
    data = response.model_dump(by_alias=True)
    assert "active_day_id" in data
    assert "server_time" in data
    assert "activeDayId" not in data
    assert "serverTime" not in data
    assert data["active_day_id"] == day.id
    assert data["days"][0]["openedAt"] is None  # nested camelCase kept


def test_ticket_create_accepts_camel_case_and_ignores_specialty_id() -> None:
    doctor_id = uuid.uuid4()
    payload = TicketCreate.model_validate(
        {
            "doctorId": str(doctor_id),
            "reasonKey": "CONTROLE",
            "specialtyId": str(uuid.uuid4()),  # sent by frontend, must be ignored
        }
    )
    assert payload.doctor_id == doctor_id
    assert payload.reason_key == "CONTROLE"
    assert payload.patient_id is None
    # specialty_id is accepted but never used by the service
    assert payload.specialty_id is not None


def test_ticket_create_accepts_patient_id_for_secretary() -> None:
    payload = TicketCreate.model_validate(
        {
            "doctorId": str(uuid.uuid4()),
            "patientId": str(uuid.uuid4()),
            "reasonKey": "URGENCE",
        }
    )
    assert payload.patient_id is not None
    assert payload.reason_key == "URGENCE"


def test_ticket_create_rejects_invalid_reason() -> None:
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        TicketCreate.model_validate(
            {"doctorId": str(uuid.uuid4()), "reasonKey": "NOPE"}
        )


def test_ticket_create_response_shape() -> None:
    response = TicketCreateResponse(ticket=_ticket(), tickets=[_ticket()])
    data = response.model_dump(by_alias=True)
    assert set(data.keys()) == {"ticket", "tickets"}
    assert data["ticket"]["patientsAhead"] == 0


def test_ticket_status_update_accepts_valid_status() -> None:
    from app.schemas.ticket import TicketStatusUpdate

    payload = TicketStatusUpdate.model_validate({"status": "APPELE"})
    assert payload.status == "APPELE"


def test_ticket_status_update_rejects_invalid_status() -> None:
    import pytest
    from pydantic import ValidationError

    from app.schemas.ticket import TicketStatusUpdate

    with pytest.raises(ValidationError):
        TicketStatusUpdate.model_validate({"status": "EN_ATTENTE"})


def test_ticket_delay_update_accepts_snake_case_total() -> None:
    from app.schemas.ticket import TicketDelayUpdate

    payload = TicketDelayUpdate.model_validate({"delay_minutes": 15})
    assert payload.delay_minutes == 15


def test_ticket_delay_update_rejects_out_of_range_and_extra() -> None:
    import pytest
    from pydantic import ValidationError

    from app.schemas.ticket import TicketDelayUpdate

    with pytest.raises(ValidationError):
        TicketDelayUpdate.model_validate({"delay_minutes": -1})
    with pytest.raises(ValidationError):
        TicketDelayUpdate.model_validate({"delay_minutes": 121})
    with pytest.raises(ValidationError):
        TicketDelayUpdate.model_validate({"delay_minutes": 10, "delayMinutes": 10})
