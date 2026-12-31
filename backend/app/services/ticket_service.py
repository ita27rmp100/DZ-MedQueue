"""Ticket read/bootstrap business logic (no commit; read-only)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.domain.ticket_position import QueueTicket, compute_patients_ahead
from app.models import User
from app.repositories import consultation_day_repository as day_repo
from app.repositories import ticket_repository as ticket_repo
from app.schemas.consultation_day import DayPublic, DayStats, day_label
from app.schemas.ticket import (
    DURATION_MINUTES_BY_REASON,
    BootstrapResponse,
    ClinicPublic,
    DoctorPublic,
    PatientPublic,
    SpecialtyPublic,
    TicketListResponse,
    TicketPublic,
)

CLINIC = ClinicPublic(
    id="clinic-el-djazair",
    name="Cabinet Médical El Djazair",
    address="12, Rue Didouche Mourad — Alger Centre",
    phone="+213 21 63 42 10",
)

STATUS_TO_STAT_FIELD = {
    "EN_ATTENTE": "waiting",
    "APPELE": "called",
    "EN_CONSULTATION": "in_consultation",
    "TERMINE": "completed",
    "ABSENT": "absent",
}


def _server_time() -> datetime:
    return datetime.now(UTC)


def _estimated_wait_minutes(status: str) -> int | None:
    if status in {"APPELE", "EN_CONSULTATION"}:
        return 0
    return None


def _queue_progress(status: str) -> int | None:
    if status == "TERMINE":
        return 100
    if status in {"APPELE", "EN_CONSULTATION"}:
        return 0
    # EN_ATTENTE / ABSENT: unknown before #24
    return None


def _estimated_duration(reason_key: str) -> int:
    return DURATION_MINUTES_BY_REASON.get(reason_key, 20)


def _to_ticket_public(
    row: ticket_repo.TicketRow, *, patients_ahead: int | None
) -> TicketPublic:
    ticket = row.ticket
    return TicketPublic(
        id=ticket.id,
        number=ticket.number,
        day_id=ticket.day_id,
        patient_id=ticket.patient_id,
        doctor_id=ticket.doctor_id,
        specialty_id=ticket.specialty_id,
        reason_key=ticket.reason_key,
        status=ticket.status,
        is_emergency=bool(ticket.is_emergency),
        delay_minutes=int(ticket.delay_minutes),
        created_at=ticket.created_at,
        called_at=ticket.called_at,
        consultation_started_at=ticket.consultation_started_at,
        completed_at=ticket.completed_at,
        absence_marked_at=ticket.absence_marked_at,
        sequence=int(ticket.sequence),
        patient_name=row.patient_name,
        patient_phone=row.patient_phone,
        doctor_name=row.doctor_name,
        room=row.room,
        specialty_name_fr=row.specialty_name_fr,
        specialty_name_ar=row.specialty_name_ar,
        estimated_duration_minutes=_estimated_duration(ticket.reason_key),
        estimated_at=None,  # #24
        estimated_wait_minutes=_estimated_wait_minutes(ticket.status),
        patients_ahead=patients_ahead,
        queue_progress=_queue_progress(ticket.status),
    )


def _positions_for_rows(
    rows: list[ticket_repo.TicketRow],
) -> dict[uuid.UUID, int | None]:
    return compute_patients_ahead(
        [
            QueueTicket(
                id=row.ticket.id,
                day_id=row.ticket.day_id,
                doctor_id=row.ticket.doctor_id,
                status=row.ticket.status,
                is_emergency=bool(row.ticket.is_emergency),
                created_at=row.ticket.created_at,
                sequence=int(row.ticket.sequence),
            )
            for row in rows
        ]
    )


def _stats_for(rows: list[ticket_repo.TicketRow]) -> DayStats:
    counts = dict.fromkeys(STATUS_TO_STAT_FIELD.values(), 0)
    for row in rows:
        field = STATUS_TO_STAT_FIELD.get(row.ticket.status)
        if field is not None:
            counts[field] += 1
    return DayStats(total=sum(counts.values()), **counts)


def _matches_search(row: ticket_repo.TicketRow, search: str | None) -> bool:
    if not search:
        return True
    needle = search.strip().lower()
    if not needle:
        return True
    return needle in row.ticket.number.lower() or needle in row.patient_name.lower()


def _matches_status(row: ticket_repo.TicketRow, status: str | None) -> bool:
    if not status:
        return True
    return row.ticket.status == status


def list_tickets(
    session: Session,
    viewer: User,
    *,
    day_id: uuid.UUID | None = None,
    status: str | None = None,
    search: str | None = None,
) -> TicketListResponse:
    """List tickets for a day with role visibility and pre-filter stats."""
    target_day_id = day_id
    if target_day_id is None:
        open_day = ticket_repo.get_open_day(session)
        target_day_id = open_day.id if open_day is not None else None

    if target_day_id is None:
        return TicketListResponse(
            tickets=[], stats=DayStats(), server_time=_server_time()
        )

    # Full day queue (all doctors/statuses) so patientsAhead is computed on the
    # complete file even when the caller only sees a subset.
    day_rows = ticket_repo.list_tickets_for_day(session, target_day_id)
    positions = _positions_for_rows(day_rows)

    visible_rows = [
        row for row in day_rows if ticket_repo.is_visible_to(row.ticket, viewer)
    ]
    stats = _stats_for(visible_rows)  # before status/search filters

    filtered = [
        row
        for row in visible_rows
        if _matches_status(row, status) and _matches_search(row, search)
    ]
    tickets = [
        _to_ticket_public(row, patients_ahead=positions.get(row.ticket.id))
        for row in filtered
    ]
    return TicketListResponse(tickets=tickets, stats=stats, server_time=_server_time())


def _to_day_public(day, stats: DayStats) -> DayPublic:
    return DayPublic(
        id=day.id,
        date=day.date,
        status=day.status,
        opened_at=day.opened_at,
        closed_at=day.closed_at,
        opened_by=day.opened_by,
        label=day_label(day.status),
        stats=stats,
    )


def get_bootstrap(session: Session, viewer: User) -> BootstrapResponse:
    days = ticket_repo.list_days_ordered(session)
    open_day = next((day for day in days if day.status == "OUVERTE"), None)
    active_day_id = open_day.id if open_day is not None else None

    specialties = [
        SpecialtyPublic.model_validate(s) for s in ticket_repo.list_specialties(session)
    ]
    doctors = [
        DoctorPublic.model_validate(d) for d in ticket_repo.list_doctors(session)
    ]
    patients = (
        [PatientPublic.model_validate(p) for p in ticket_repo.list_patients(session)]
        if viewer.role == "SECRETARY"
        else []
    )

    day_ids = [day.id for day in days]
    # Day stats use the existing grouped query (no N+1).
    stats_by_day = day_repo.get_stats_by_days(session, day_ids=day_ids, viewer=viewer)
    day_public = [
        _to_day_public(day, stats_by_day.get(day.id, DayStats())) for day in days
    ]

    # Tickets payload:
    # - PATIENT: all their own tickets across all days (history), but patientsAhead
    #   must be computed on the full queue of each concerned (day, doctor).
    # - SECRETARY/DOCTOR: tickets of the open day (by visibility).
    if viewer.role == "PATIENT":
        if viewer.patient_id is None:
            visible_rows: list[ticket_repo.TicketRow] = []
            positions: dict[uuid.UUID, int | None] = {}
        else:
            own_rows = ticket_repo.list_patient_tickets_all_days(
                session, viewer.patient_id
            )
            concerned_day_ids = sorted({row.ticket.day_id for row in own_rows})
            full_rows = ticket_repo.list_tickets_for_days(session, concerned_day_ids)
            positions = _positions_for_rows(full_rows)
            visible_rows = own_rows
    else:
        if active_day_id is None:
            visible_rows = []
            positions = {}
        else:
            day_rows = ticket_repo.list_tickets_for_day(session, active_day_id)
            positions = _positions_for_rows(day_rows)
            visible_rows = [
                row for row in day_rows if ticket_repo.is_visible_to(row.ticket, viewer)
            ]

    tickets = [
        _to_ticket_public(row, patients_ahead=positions.get(row.ticket.id))
        for row in visible_rows
    ]

    return BootstrapResponse(
        clinic=CLINIC,
        specialties=specialties,
        doctors=doctors,
        patients=patients,
        days=day_public,
        active_day_id=active_day_id,
        tickets=tickets,
        server_time=_server_time(),
    )
