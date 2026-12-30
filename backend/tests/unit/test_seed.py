"""Unit tests for the idempotent seed (no database connection)."""

from __future__ import annotations

import secrets
import uuid
from pathlib import Path

import pytest

from app.core.config import Settings
from app.core.security import hash_password, verify_password
from app.models import Doctor, Patient, Specialty, User
from app.repositories import user_repository
from scripts import seed
from tests.unit.fakes import RecordingSession

DEV_DSN = "postgresql+psycopg://test:test@localhost:5432/medqueue_dev"


def _settings(environment: str) -> Settings:
    return Settings(
        _env_file=None,
        database_url=DEV_DSN,
        jwt_secret=secrets.token_urlsafe(32),
        environment=environment,
    )


def _specialty(row: seed.SpecialtyRow) -> Specialty:
    return Specialty(
        id=uuid.uuid4(),
        code=row.code,
        name_fr=row.name_fr,
        name_ar=row.name_ar,
        default_reason=row.default_reason,
        default_duration_minutes=row.default_duration_minutes,
    )


def _patch_empty_lookups(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(seed, "_find_specialty", lambda _s, _code: None)
    monkeypatch.setattr(seed, "_find_doctor", lambda _s, _name, _sid: None)
    monkeypatch.setattr(user_repository, "get_by_email_lower", lambda _s, _email: None)


def test_specialties_csv_matches_frontend_reference() -> None:
    rows = seed.load_specialties_csv()
    assert [(r.code, r.default_reason, r.default_duration_minutes) for r in rows] == [
        ("MG", "CONSULTATION", 20),
        ("CARDIO", "CONSULTATION", 20),
        ("PED", "CONTROLE", 10),
        ("DERM", "CONSULTATION", 20),
        ("OPHTA", "CONTROLE", 10),
        ("ORTHO", "CONSULTATION", 20),
    ]
    assert rows[0].name_fr == "Médecine Générale"
    assert rows[0].name_ar == "الطب العام"


def test_parse_specialties_csv_accepts_trailing_blank_lines() -> None:
    text = (
        "code,name_fr,name_ar,default_reason,duration_minutes\n"
        "MG,Médecine Générale,الطب العام,CONSULTATION,20\n\n"
    )
    assert len(seed.parse_specialties_csv(text)) == 1


@pytest.mark.parametrize(
    "text",
    [
        "",
        "code,name_fr,name_ar,default_reason\nMG,Med,طب,CONSULTATION\n",
        "code,name_fr,name_ar,default_reason,duration_minutes,extra\nMG,Med,طب,CONSULTATION,20,x\n",
        "code,name_fr,name_ar,default_reason,duration_minutes\nMG,Med,طب,CONSULTATION\n",
        "code,name_fr,name_ar,default_reason,duration_minutes\nMG,Med,طب,CONSULTATION,20,extra\n",
        "code,name_fr,name_ar,default_reason,duration_minutes\n",
        "code,name_fr,name_ar,default_reason,duration_minutes\nmg,Med,طب,CONSULTATION,20\n",
        "code,name_fr,name_ar,default_reason,duration_minutes\n"
        "BAD CODE!,Med,طب,CONSULTATION,20\n",
        "code,name_fr,name_ar,default_reason,duration_minutes\n"
        "A" * 17 + ",Med,طب,CONSULTATION,20\n",
        "code,name_fr,name_ar,default_reason,duration_minutes\nMG,Med,طب,CONSULTATION,20\nMG,Med2,طب,CONSULTATION,10\n",
        "code,name_fr,name_ar,default_reason,duration_minutes\nMG,,طب,CONSULTATION,20\n",
        "code,name_fr,name_ar,default_reason,duration_minutes\nMG,Med,طب,URGENCE,20\n",
        "code,name_fr,name_ar,default_reason,duration_minutes\nMG,Med,طب,CONSULTATION,0\n",
        "code,name_fr,name_ar,default_reason,duration_minutes\nMG,Med,طب,CONSULTATION,-5\n",
        "code,name_fr,name_ar,default_reason,duration_minutes\nMG,Med,طب,CONSULTATION,abc\n",
        "code,name_fr,name_ar,default_reason,duration_minutes\nMG,Med,طب,CONSULTATION,32768\n",
        "code,name_fr,name_ar,default_reason,duration_minutes\nMG,"
        + "x" * 121
        + ",طب,CONSULTATION,20\n",
    ],
)
def test_parse_specialties_csv_rejects_invalid_rows(text: str) -> None:
    with pytest.raises(seed.SeedValidationError):
        seed.parse_specialties_csv(text)


def test_demo_data_matches_frontend_mock() -> None:
    assert [(d.full_name, d.specialty_code, d.room) for d in seed.DEMO_DOCTORS] == [
        ("Dr. Amine Benali", "MG", "Salle 1"),
        ("Dr. Salma Haddad", "CARDIO", "Salle 2"),
        ("Dr. Karim Mansouri", "PED", "Salle 3"),
        ("Dr. Nadia Boudiaf", "DERM", "Salle 4"),
    ]
    assert [(a.email, a.password, a.role, a.full_name) for a in seed.DEMO_ACCOUNTS] == [
        ("patient@medqueue.dz", "patient123", "PATIENT", "Yasmine Bouzid"),
        ("secretariat@medqueue.dz", "secretariat123", "SECRETARY", "Meriem Cherif"),
        ("docteur@medqueue.dz", "docteur123", "DOCTOR", "Dr. Amine Benali"),
    ]


def test_seed_database_inserts_full_reference_graph(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_empty_lookups(monkeypatch)
    session = RecordingSession()

    report = seed.seed_database(session)

    assert report == seed.SeedReport(
        specialties_inserted=6,
        specialties_existing=0,
        doctors_inserted=4,
        doctors_existing=0,
        users_inserted=3,
        users_existing=0,
        patients_inserted=1,
    )
    assert session.commits == 1
    assert session.rollbacks == 0

    specialties = [o for o in session.added if isinstance(o, Specialty)]
    doctors = [o for o in session.added if isinstance(o, Doctor)]
    patients = [o for o in session.added if isinstance(o, Patient)]
    users = [o for o in session.added if isinstance(o, User)]
    assert len(specialties) == 6
    assert len(doctors) == 4
    assert len(patients) == 1
    assert len(users) == 3

    codes_by_id = {s.id: s.code for s in specialties}
    assert {(d.full_name, codes_by_id[d.specialty_id], d.room) for d in doctors} == {
        (d.full_name, d.specialty_code, d.room) for d in seed.DEMO_DOCTORS
    }

    by_email = {u.email: u for u in users}
    assert set(by_email) == {a.email for a in seed.DEMO_ACCOUNTS}
    patient_user = by_email["patient@medqueue.dz"]
    secretary = by_email["secretariat@medqueue.dz"]
    doctor_user = by_email["docteur@medqueue.dz"]
    assert patient_user.role == "PATIENT"
    assert patient_user.patient is patients[0]
    assert patient_user.patient_id == patients[0].id
    assert patients[0].full_name == "Yasmine Bouzid"
    assert patients[0].phone == "+213 555 41 28 90"
    assert secretary.role == "SECRETARY"
    assert secretary.patient_id is None and secretary.doctor_id is None
    assert doctor_user.role == "DOCTOR"
    assert doctor_user.doctor is not None
    assert doctor_user.doctor.full_name == "Dr. Amine Benali"
    assert doctor_user.doctor_id == doctor_user.doctor.id

    for account in seed.DEMO_ACCOUNTS:
        assert verify_password(account.password, by_email[account.email].password_hash)
        assert by_email[account.email].password_hash != account.password


def test_seed_database_is_idempotent(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = seed.load_specialties_csv()
    existing_specialties = {row.code: _specialty(row) for row in rows}
    existing_doctors = {
        (d.full_name, existing_specialties[d.specialty_code].id): Doctor(
            id=uuid.uuid4(),
            full_name=d.full_name,
            specialty_id=existing_specialties[d.specialty_code].id,
            room=d.room,
        )
        for d in seed.DEMO_DOCTORS
    }
    original_hash = hash_password("unchanged")
    existing_users = {
        account.email: User(
            id=uuid.uuid4(),
            full_name=account.full_name,
            email=account.email,
            password_hash=original_hash,
            role=account.role,
        )
        for account in seed.DEMO_ACCOUNTS
    }

    monkeypatch.setattr(
        seed,
        "_find_specialty",
        lambda _s, code: existing_specialties.get(code),
    )
    monkeypatch.setattr(
        seed,
        "_find_doctor",
        lambda _s, full_name, specialty_id: existing_doctors.get(
            (full_name, specialty_id)
        ),
    )
    monkeypatch.setattr(
        user_repository,
        "get_by_email_lower",
        lambda _s, email: existing_users.get(email.strip().lower()),
    )
    session = RecordingSession()

    report = seed.seed_database(session)

    assert report == seed.SeedReport(
        specialties_inserted=0,
        specialties_existing=6,
        doctors_inserted=0,
        doctors_existing=4,
        users_inserted=0,
        users_existing=3,
        patients_inserted=0,
    )
    assert session.added == []
    assert session.commits == 1
    assert all(u.password_hash == original_hash for u in existing_users.values())


def test_seed_database_inserts_only_missing_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rows = seed.load_specialties_csv()
    existing_specialties = {row.code: _specialty(row) for row in rows[:2]}
    existing_doctors = {
        (seed.DEMO_DOCTORS[0].full_name, existing_specialties["MG"].id): Doctor(
            id=uuid.uuid4(),
            full_name=seed.DEMO_DOCTORS[0].full_name,
            specialty_id=existing_specialties["MG"].id,
            room="Salle 1",
        )
    }
    existing_user = User(
        id=uuid.uuid4(),
        full_name="Yasmine Bouzid",
        email="patient@medqueue.dz",
        password_hash=hash_password("patient123"),
        role="PATIENT",
    )

    monkeypatch.setattr(
        seed,
        "_find_specialty",
        lambda _s, code: existing_specialties.get(code),
    )
    monkeypatch.setattr(
        seed,
        "_find_doctor",
        lambda _s, full_name, specialty_id: existing_doctors.get(
            (full_name, specialty_id)
        ),
    )
    monkeypatch.setattr(
        user_repository,
        "get_by_email_lower",
        lambda _s, email: existing_user if email == "patient@medqueue.dz" else None,
    )
    session = RecordingSession()

    report = seed.seed_database(session)

    assert report == seed.SeedReport(
        specialties_inserted=4,
        specialties_existing=2,
        doctors_inserted=3,
        doctors_existing=1,
        users_inserted=2,
        users_existing=1,
        patients_inserted=0,
    )


def test_seed_database_rolls_back_on_commit_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_empty_lookups(monkeypatch)
    session = RecordingSession(commit_error=RuntimeError("boom"))

    with pytest.raises(RuntimeError):
        seed.seed_database(session)
    assert session.rollbacks == 1


def test_seed_database_does_not_touch_session_on_invalid_csv(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text("code,name_fr\nMG,Med\n", encoding="utf-8")
    monkeypatch.setattr(
        seed, "_find_specialty", lambda *_a: pytest.fail("CSV must be validated first")
    )
    session = RecordingSession()

    with pytest.raises(seed.SeedValidationError):
        seed.seed_database(session, csv_path=bad_csv)
    assert session.added == []
    assert session.commits == 0
    assert session.rollbacks == 0


@pytest.mark.parametrize(
    ("environment", "apply", "allow_production", "render", "allowed"),
    [
        ("development", False, False, False, True),
        ("development", True, False, False, True),
        ("production", False, False, False, True),  # dry-run never writes
        ("production", True, False, False, False),
        ("prod", True, False, False, False),
        ("production", True, True, False, True),
        ("development", True, False, True, False),
        ("development", True, True, True, True),
        ("development", False, True, False, False),
    ],
)
def test_production_guard(
    monkeypatch: pytest.MonkeyPatch,
    environment: str,
    apply: bool,
    allow_production: bool,
    render: bool,
    allowed: bool,
) -> None:
    if render:
        monkeypatch.setenv("RENDER", "true")
    else:
        monkeypatch.delenv("RENDER", raising=False)

    settings = _settings(environment)
    if allowed:
        seed.guard_production(settings, apply=apply, allow_production=allow_production)
    else:
        with pytest.raises(seed.SeedGuardError):
            seed.guard_production(
                settings, apply=apply, allow_production=allow_production
            )


def test_main_refuses_production_apply_without_explicit_opt_in(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setattr(seed, "get_settings", lambda: _settings("production"))
    called: list[object] = []
    monkeypatch.setattr(seed, "seed_database", lambda _s: called.append("write"))

    assert seed.main(["--apply"]) == 2
    assert called == []
    assert "REFUSE" in capsys.readouterr().out
    assert "medqueue_dev" not in capsys.readouterr().out


def test_main_allows_production_with_both_flags_without_db(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setattr(seed, "get_settings", lambda: _settings("production"))
    session = RecordingSession()
    monkeypatch.setattr(seed, "get_session_factory", lambda: (lambda: session))
    monkeypatch.setattr(seed, "dispose_engines", lambda: None)
    called: list[object] = []
    report = seed.SeedReport(6, 0, 4, 0, 3, 0, 1)
    monkeypatch.setattr(
        seed,
        "seed_database",
        lambda given: called.append(given) or report,
    )

    assert seed.main(["--apply", "--allow-production"]) == 0
    assert called == [session]


def test_main_dry_run_never_writes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setattr(seed, "get_settings", lambda: _settings("production"))
    monkeypatch.setattr(
        seed, "seed_database", lambda *_a, **_k: pytest.fail("dry-run must not write")
    )

    assert seed.main([]) == 0
    assert seed.main(["--dry-run"]) == 0
