from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.domain.queue_estimation import (
    EstimatableTicket,
    TicketEstimate,
    compute_queue_estimates,
    duration_for_reason,
)
from app.domain.ticket_position import QueueTicket, compute_patients_ahead
from app.domain.ticket_state_machine import Actor, plan_transition
from app.models import Ticket, User
from app.repositories import consultation_day_repository as day_repo
from app.repositories import ticket_repository as ticket_repo
from app.schemas.consultation_day import DayPublic, DayStats, day_label
from app.schemas.ticket import (
    BootstrapResponse,
    ClinicPublic,
    DoctorPublic,
    PatientPublic,
    SpecialtyPublic,
    TicketCreate,
    TicketCreateResponse,
    TicketDelayUpdate,
    TicketListResponse,
    TicketMutationResponse,
    TicketPublic,
    TicketStatusUpdate,
)

SEQUENCE_FLOOR = 2401
ACTIVE_TICKET_CONSTRAINT = "uq_active_patient_ticket"
DAY_SEQUENCE_CONSTRAINT = "uq_ticket_day_sequence"
ONE_CONSULTATION_CONSTRAINT = "uq_one_consultation"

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

DELAYABLE_STATUSES = {"EN_ATTENTE", "APPELE", "EN_CONSULTATION"}


def _server_time() -> datetime:
    return datetime.now(UTC)


def _queue_progress_static(status: str) -> int | None:
    if status == "TERMINE":
        return 100
    if status in {"APPELE", "EN_CONSULTATION"}:
        return 0
    # EN_ATTENTE / ABSENT
    return None


def _static_estimate(ticket: Ticket) -> TicketEstimate:
    # Non-open day (closed/planned history): no live recalculation.
    return TicketEstimate(
        estimated_duration_minutes=duration_for_reason(ticket.reason_key),
        estimated_at=None,
        estimated_wait_minutes=None,
        queue_progress=_queue_progress_static(ticket.status),
    )


def _to_ticket_public(
    row: ticket_repo.TicketRow,
    *,
    patients_ahead: int | None,
    estimate: TicketEstimate,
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
        estimated_duration_minutes=estimate.estimated_duration_minutes,
        estimated_at=estimate.estimated_at,
        estimated_wait_minutes=estimate.estimated_wait_minutes,
        patients_ahead=patients_ahead,
        queue_progress=estimate.queue_progress,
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


def _estimates_for_rows(
    rows: list[ticket_repo.TicketRow],
    *,
    now: datetime,
    day_status_by_id: dict[uuid.UUID, str],
) -> dict[uuid.UUID, TicketEstimate]:
    open_rows: list[EstimatableTicket] = []
    estimates: dict[uuid.UUID, TicketEstimate] = {}
    for row in rows:
        ticket = row.ticket
        if day_status_by_id.get(ticket.day_id) == "OUVERTE":
            open_rows.append(
                EstimatableTicket(
                    id=ticket.id,
                    day_id=ticket.day_id,
                    doctor_id=ticket.doctor_id,
                    status=ticket.status,
                    is_emergency=bool(ticket.is_emergency),
                    created_at=ticket.created_at,
                    sequence=int(ticket.sequence),
                    reason_key=ticket.reason_key,
                    delay_minutes=int(ticket.delay_minutes),
                    consultation_started_at=ticket.consultation_started_at,
                    called_at=ticket.called_at,
                )
            )
        else:
            estimates[ticket.id] = _static_estimate(ticket)

    if open_rows:
        estimates.update(compute_queue_estimates(open_rows, now=now))
    return estimates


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
    target_day_status: str | None = None
    if target_day_id is None:
        open_day = ticket_repo.get_open_day(session)
        if open_day is not None:
            target_day_id = open_day.id
            target_day_status = open_day.status
    else:
        target_day = ticket_repo.get_day_by_id(session, target_day_id)
        target_day_status = target_day.status if target_day is not None else None

    if target_day_id is None:
        return TicketListResponse(
            tickets=[], stats=DayStats(), server_time=_server_time()
        )

    now = _server_time()
    # Full day queue (all doctors/statuses) so patientsAhead/estimates are computed
    # on the complete file even when the caller only sees a subset.
    day_rows = ticket_repo.list_tickets_for_day(session, target_day_id)
    positions = _positions_for_rows(day_rows)
    estimates = _estimates_for_rows(
        day_rows,
        now=now,
        day_status_by_id={target_day_id: target_day_status or ""},
    )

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
        _to_ticket_public(
            row,
            patients_ahead=positions.get(row.ticket.id),
            estimate=estimates[row.ticket.id],
        )
        for row in filtered
    ]
    return TicketListResponse(tickets=tickets, stats=stats, server_time=now)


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


def _bootstrap_tickets(
    session: Session,
    viewer: User,
    *,
    active_day_id: uuid.UUID | None,
    day_status_by_id: dict[uuid.UUID, str],
    now: datetime,
) -> list[TicketPublic]:
    # Same visibility as /bootstrap (includes patient history across all days).
    if viewer.role == "PATIENT":
        if viewer.patient_id is None:
            return []
        own_rows = ticket_repo.list_patient_tickets_all_days(session, viewer.patient_id)
        concerned_day_ids = sorted({row.ticket.day_id for row in own_rows})
        full_rows = ticket_repo.list_tickets_for_days(session, concerned_day_ids)
        positions = _positions_for_rows(full_rows)
        estimates = _estimates_for_rows(
            full_rows, now=now, day_status_by_id=day_status_by_id
        )
        visible_rows = own_rows
    else:
        if active_day_id is None:
            return []
        day_rows = ticket_repo.list_tickets_for_day(session, active_day_id)
        positions = _positions_for_rows(day_rows)
        estimates = _estimates_for_rows(
            day_rows, now=now, day_status_by_id=day_status_by_id
        )
        visible_rows = [
            row for row in day_rows if ticket_repo.is_visible_to(row.ticket, viewer)
        ]

    return [
        _to_ticket_public(
            row,
            patients_ahead=positions.get(row.ticket.id),
            estimate=estimates[row.ticket.id],
        )
        for row in visible_rows
    ]


def get_bootstrap(session: Session, viewer: User) -> BootstrapResponse:
    now = _server_time()
    days = ticket_repo.list_days_ordered(session)
    open_day = next((day for day in days if day.status == "OUVERTE"), None)
    active_day_id = open_day.id if open_day is not None else None
    day_status_by_id = {day.id: day.status for day in days}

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

    tickets = _bootstrap_tickets(
        session,
        viewer,
        active_day_id=active_day_id,
        day_status_by_id=day_status_by_id,
        now=now,
    )

    return BootstrapResponse(
        clinic=CLINIC,
        specialties=specialties,
        doctors=doctors,
        patients=patients,
        days=day_public,
        active_day_id=active_day_id,
        tickets=tickets,
        server_time=now,
    )


def _is_constraint(exc: IntegrityError, name: str) -> bool:
    diag = getattr(exc.orig, "diag", None)
    constraint = getattr(diag, "constraint_name", None)
    if constraint == name:
        return True
    primary = getattr(exc, "orig", None)
    if primary is not None and name in str(primary):
        return True
    return name in str(exc)


def create_ticket(
    session: Session, viewer: User, payload: TicketCreate
) -> TicketCreateResponse:
    if viewer.role == "DOCTOR":
        raise AppError(status_code=403, detail="FORBIDDEN")
    if viewer.role not in {"SECRETARY", "PATIENT"}:
        raise AppError(status_code=403, detail="FORBIDDEN")

    # Resolve patient (role rules).
    if viewer.role == "PATIENT":
        if viewer.patient_id is None:
            raise AppError(status_code=403, detail="FORBIDDEN")
        if payload.patient_id is not None and payload.patient_id != viewer.patient_id:
            raise AppError(status_code=403, detail="FORBIDDEN")
        if payload.reason_key == "URGENCE":
            raise AppError(status_code=403, detail="FORBIDDEN")
        patient_id = viewer.patient_id
    else:
        # SECRETARY
        if payload.patient_id is None:
            raise AppError(status_code=404, detail="NOT_FOUND")
        patient_id = payload.patient_id
        patient = ticket_repo.get_patient_by_id(session, patient_id)
        if patient is None:
            raise AppError(status_code=404, detail="NOT_FOUND")

    doctor = ticket_repo.get_doctor_by_id(session, payload.doctor_id)
    if doctor is None:
        raise AppError(status_code=404, detail="NOT_FOUND")

    # specialty is derived from doctor (payload.specialty_id accepted but ignored).

    # Lock open day to serialize global sequence allocation.
    day = ticket_repo.get_open_day_for_update(session)
    if day is None:
        raise AppError(status_code=409, detail="DAY_NOT_OPEN")

    if ticket_repo.has_active_ticket_for_patient_day(
        session, day_id=day.id, patient_id=patient_id
    ):
        raise AppError(status_code=409, detail="TICKET_ALREADY_ACTIVE")

    # GLOBAL sequence across all days, floor 2401.
    max_seq = ticket_repo.get_max_sequence_global(session)
    next_sequence = max(SEQUENCE_FLOOR, max_seq + 1)

    ticket = Ticket(
        day_id=day.id,
        patient_id=patient_id,
        doctor_id=doctor.id,
        specialty_id=doctor.specialty_id,
        reason_key=payload.reason_key,
        status="EN_ATTENTE",
        delay_minutes=0,
        sequence=next_sequence,
    )
    ticket_repo.add_ticket(session, ticket)

    try:
        session.flush()  # materialize generated number/is_emergency
    except IntegrityError as exc:
        session.rollback()
        if _is_constraint(exc, ACTIVE_TICKET_CONSTRAINT):
            raise AppError(status_code=409, detail="TICKET_ALREADY_ACTIVE") from exc
        if _is_constraint(exc, DAY_SEQUENCE_CONSTRAINT):
            # extremely unlikely given day lock; surface as conflict
            raise AppError(status_code=409, detail="TICKET_ALREADY_ACTIVE") from exc
        raise

    created_row = ticket_repo.get_ticket_row_by_id(session, ticket.id)
    if created_row is None:  # pragma: no cover - defensive
        session.rollback()
        raise AppError(status_code=500, detail="INTERNAL_ERROR")

    # Position/estimate for the created ticket: compute on full day queue.
    now = _server_time()
    day_rows = ticket_repo.list_tickets_for_day(session, day.id)
    positions = _positions_for_rows(day_rows)
    estimates = _estimates_for_rows(
        day_rows, now=now, day_status_by_id={day.id: day.status}
    )
    created_public = _to_ticket_public(
        created_row,
        patients_ahead=positions.get(ticket.id),
        estimate=estimates[ticket.id],
    )

    tickets = _bootstrap_tickets(
        session,
        viewer,
        active_day_id=day.id,
        day_status_by_id={day.id: day.status},
        now=now,
    )

    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if _is_constraint(exc, ACTIVE_TICKET_CONSTRAINT):
            raise AppError(status_code=409, detail="TICKET_ALREADY_ACTIVE") from exc
        raise

    return TicketCreateResponse(ticket=created_public, tickets=tickets)


def transition_ticket(
    session: Session,
    viewer: User,
    ticket_id: uuid.UUID,
    payload: TicketStatusUpdate,
) -> TicketMutationResponse:
    # Lightweight lookup (day_id only) so we know which day to lock first.
    day_id = ticket_repo.get_ticket_day_id(session, ticket_id)
    if day_id is None:
        raise AppError(status_code=404, detail="NOT_FOUND")

    # Lock day first, then ticket (both FOR UPDATE). Ticket read refreshes state.
    day = day_repo.get_by_id_for_update(session, day_id)
    if day is None:
        raise AppError(status_code=404, detail="NOT_FOUND")
    if day.status != "OUVERTE":
        raise AppError(status_code=409, detail="DAY_NOT_OPEN")

    ticket = ticket_repo.get_ticket_by_id_for_update(session, ticket_id)
    if ticket is None:
        raise AppError(status_code=404, detail="NOT_FOUND")

    actor = Actor(role=viewer.role, doctor_id=viewer.doctor_id, user_id=viewer.id)
    plan = plan_transition(
        ticket.status,
        payload.status,
        actor,
        ticket_doctor_id=ticket.doctor_id,
        at=_server_time(),
    )

    if plan.target_status == "EN_CONSULTATION":
        if ticket_repo.has_active_consultation_for_doctor(
            session,
            day_id=day.id,
            doctor_id=ticket.doctor_id,
            exclude_ticket_id=ticket.id,
        ):
            raise AppError(status_code=409, detail="CONSULTATION_IN_PROGRESS")

    ticket.status = plan.target_status
    setattr(ticket, plan.timestamp_field, plan.timestamp_at)

    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        if _is_constraint(exc, ONE_CONSULTATION_CONSTRAINT):
            raise AppError(status_code=409, detail="CONSULTATION_IN_PROGRESS") from exc
        raise

    updated_row = ticket_repo.get_ticket_row_by_id(session, ticket.id)
    if updated_row is None:  # pragma: no cover - defensive
        session.rollback()
        raise AppError(status_code=500, detail="INTERNAL_ERROR")

    now = _server_time()
    day_rows = ticket_repo.list_tickets_for_day(session, day.id)
    positions = _positions_for_rows(day_rows)
    estimates = _estimates_for_rows(
        day_rows, now=now, day_status_by_id={day.id: day.status}
    )
    updated_public = _to_ticket_public(
        updated_row,
        patients_ahead=positions.get(ticket.id),
        estimate=estimates[ticket.id],
    )

    tickets = _bootstrap_tickets(
        session,
        viewer,
        active_day_id=day.id,
        day_status_by_id={day.id: day.status},
        now=now,
    )

    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if _is_constraint(exc, ONE_CONSULTATION_CONSTRAINT):
            raise AppError(status_code=409, detail="CONSULTATION_IN_PROGRESS") from exc
        raise

    return TicketMutationResponse(ticket=updated_public, tickets=tickets)


def update_ticket_delay(
    session: Session,
    viewer: User,
    ticket_id: uuid.UUID,
    payload: TicketDelayUpdate,
) -> TicketMutationResponse:
    # Lightweight lookup (day_id only) so we know which day to lock first.
    day_id = ticket_repo.get_ticket_day_id(session, ticket_id)
    if day_id is None:
        raise AppError(status_code=404, detail="NOT_FOUND")

    # Lock day first, then ticket (same pattern as status transition).
    day = day_repo.get_by_id_for_update(session, day_id)
    if day is None:
        raise AppError(status_code=404, detail="NOT_FOUND")
    if day.status != "OUVERTE":
        raise AppError(status_code=409, detail="DAY_NOT_OPEN")

    ticket = ticket_repo.get_ticket_by_id_for_update(session, ticket_id)
    if ticket is None:
        raise AppError(status_code=404, detail="NOT_FOUND")

    if viewer.role == "DOCTOR":
        if (
            viewer.doctor_id is None
            or ticket.doctor_id is None
            or viewer.doctor_id != ticket.doctor_id
        ):
            raise AppError(status_code=403, detail="FORBIDDEN")
    elif viewer.role != "SECRETARY":
        # Defensive: route already restricts to SECRETARY/DOCTOR.
        raise AppError(status_code=403, detail="FORBIDDEN")

    if ticket.status not in DELAYABLE_STATUSES:
        raise AppError(status_code=409, detail="TICKET_NOT_DELAYABLE")

    ticket.delay_minutes = payload.delay_minutes

    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise

    updated_row = ticket_repo.get_ticket_row_by_id(session, ticket.id)
    if updated_row is None:  # pragma: no cover - defensive
        session.rollback()
        raise AppError(status_code=500, detail="INTERNAL_ERROR")

    now = _server_time()
    day_rows = ticket_repo.list_tickets_for_day(session, day.id)
    positions = _positions_for_rows(day_rows)
    estimates = _estimates_for_rows(
        day_rows, now=now, day_status_by_id={day.id: day.status}
    )
    updated_public = _to_ticket_public(
        updated_row,
        patients_ahead=positions.get(ticket.id),
        estimate=estimates[ticket.id],
    )

    tickets = _bootstrap_tickets(
        session,
        viewer,
        active_day_id=day.id,
        day_status_by_id={day.id: day.status},
        now=now,
    )

    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise

    return TicketMutationResponse(ticket=updated_public, tickets=tickets)
