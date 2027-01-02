"""Unit tests for the staff account creation script (no database connection)."""

from __future__ import annotations

import secrets
import uuid

import pytest

from app.core.config import Settings
from app.core.security import hash_password, verify_password
from app.models import Doctor, Specialty, User
from app.repositories import user_repository
from scripts import create_staff, seed
from tests.unit.fakes import QueryRecordingSession, RecordingSession

DEV_DSN = "postgresql+psycopg://test:test@localhost:5432/medqueue_dev"


def _settings(environment: str) -> Settings:
    return Settings(
        _env_file=None,
        database_url=DEV_DSN,
        jwt_secret=secrets.token_urlsafe(32),
        environment=environment,
    )


def _doctor() -> tuple[Doctor, Specialty]:
    specialty = Specialty(
        id=uuid.uuid4(),
        code="MG",
        name_fr="Médecine Générale",
        name_ar="الطب العام",
        default_reason="CONSULTATION",
        default_duration_minutes=20,
    )
    doctor = Doctor(
        id=uuid.uuid4(),
        full_name="Dr. Test",
        specialty_id=specialty.id,
        specialty=specialty,
        room="Salle 1",
    )
    return doctor, specialty


def test_normalize_staff_email_strips_and_lowercases() -> None:
    assert create_staff.normalize_staff_email("  Staff.User@Example.COM  ") == (
        "staff.user@example.com"
    )


def test_normalize_staff_email_rejects_invalid() -> None:
    with pytest.raises(create_staff.StaffCreationError):
        create_staff.normalize_staff_email("not-an-email")


def test_validate_password_rejects_too_short() -> None:
    with pytest.raises(create_staff.StaffCreationError):
        create_staff.validate_password("abc12")


def test_validate_password_rejects_too_long_utf8() -> None:
    # 73 ASCII bytes > 72
    with pytest.raises(create_staff.StaffCreationError):
        create_staff.validate_password("a" * 73)


def test_validate_password_accepts_limits() -> None:
    assert create_staff.validate_password("123456") == "123456"
    assert create_staff.validate_password("a" * 72) == "a" * 72


def test_create_staff_account_secretary_hashes_password_and_normalizes_email(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = RecordingSession()
    monkeypatch.setattr(user_repository, "get_by_email_lower", lambda _s, _e: None)
    user = create_staff.create_staff_account(
        session,
        role="SECRETARY",
        email="  Admin@Clinic.DZ ",
        password="secret123",
        full_name="  Alice Admin  ",
    )

    assert isinstance(user, User)
    assert user.role == "SECRETARY"
    assert user.email == "admin@clinic.dz"
    assert user.full_name == "Alice Admin"
    assert user.patient_id is None
    assert user.doctor_id is None
    assert user.password_hash != "secret123"
    assert verify_password("secret123", user.password_hash) is True
    assert session.flushes == 1
    assert session.commits == 0  # caller owns commit


def test_create_staff_account_doctor_links_existing_doctor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    doctor, _specialty = _doctor()
    session = RecordingSession()
    monkeypatch.setattr(
        create_staff,
        "get_doctor_for_staff_creation",
        lambda _s, _id: doctor,
    )
    monkeypatch.setattr(user_repository, "get_by_email_lower", lambda _s, _email: None)

    user = create_staff.create_staff_account(
        session,
        role="DOCTOR",
        email="doctor@clinic.dz",
        password="doctor123",
        doctor_id=doctor.id,
    )

    assert user.role == "DOCTOR"
    assert user.full_name == doctor.full_name
    assert user.doctor is doctor
    assert user.patient is None
    assert verify_password("doctor123", user.password_hash) is True


def test_create_staff_account_rejects_unknown_role() -> None:
    session = RecordingSession()
    with pytest.raises(create_staff.StaffCreationError):
        create_staff.create_staff_account(
            session,
            role="PATIENT",
            email="x@example.com",
            password="secret123",
            full_name="X",
        )


def test_create_staff_account_rejects_duplicate_email(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = RecordingSession()
    existing = User(
        id=uuid.uuid4(),
        full_name="Existing",
        email="taken@example.com",
        password_hash=hash_password("secret123"),
        role="SECRETARY",
    )
    monkeypatch.setattr(
        user_repository, "get_by_email_lower", lambda _s, _email: existing
    )

    with pytest.raises(create_staff.StaffCreationError, match="existe déjà"):
        create_staff.create_staff_account(
            session,
            role="SECRETARY",
            email="taken@example.com",
            password="secret123",
            full_name="Someone",
        )
    assert session.added == []


def test_create_staff_account_rejects_doctor_without_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = RecordingSession()
    monkeypatch.setattr(user_repository, "get_by_email_lower", lambda _s, _e: None)
    with pytest.raises(create_staff.StaffCreationError, match="doctor_id"):
        create_staff.create_staff_account(
            session,
            role="DOCTOR",
            email="doctor@clinic.dz",
            password="doctor123",
            doctor_id=None,
        )


def test_get_doctor_for_staff_creation_refuses_unknown() -> None:
    session = QueryRecordingSession()
    with pytest.raises(create_staff.StaffCreationError, match="introuvable"):
        create_staff.get_doctor_for_staff_creation(session, uuid.uuid4())


def test_get_doctor_for_staff_creation_refuses_already_linked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    doctor, _ = _doctor()
    session = QueryRecordingSession(scalar_result=uuid.uuid4())
    # session.get returns None by default; patch it to return doctor
    monkeypatch.setattr(session, "get", lambda _model, _id: doctor)

    with pytest.raises(create_staff.StaffCreationError, match="déjà lié"):
        create_staff.get_doctor_for_staff_creation(session, doctor.id)


def test_list_doctors_without_account_returns_only_unlinked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    doctor, specialty = _doctor()
    linked_doctor = Doctor(
        id=uuid.uuid4(),
        full_name="Dr. Linked",
        specialty_id=specialty.id,
        specialty=specialty,
        room="Salle 2",
    )

    class _Result:
        def all(self):
            # only the unlinked doctor is returned by the query
            return [(doctor, specialty)]

    class _Session:
        def execute(self, _stmt):
            return _Result()

    result = create_staff.list_doctors_without_account(_Session())
    assert [d.id for d in result] == [doctor.id]
    assert result[0].specialty_code == "MG"
    # sanity: linked_doctor is not in result
    assert linked_doctor.id not in {d.id for d in result}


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
def test_production_guard_same_as_seed(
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
    monkeypatch.setattr(create_staff, "get_settings", lambda: _settings("production"))
    called: list[object] = []
    monkeypatch.setattr(
        create_staff, "get_session_factory", lambda: (lambda: called.append("session"))
    )

    assert create_staff.main(["--role", "SECRETARY", "--apply"]) == 2
    assert called == []
    assert "REFUSE" in capsys.readouterr().out


def test_main_dry_run_doctor_lists_without_password_and_writes_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setattr(create_staff, "get_settings", lambda: _settings("development"))
    doctor, specialty = _doctor()
    available = [
        create_staff.AvailableDoctor(
            id=doctor.id,
            full_name=doctor.full_name,
            specialty_code=specialty.code,
            specialty_name_fr=specialty.name_fr,
            room=doctor.room,
        )
    ]
    session = RecordingSession()
    monkeypatch.setattr(create_staff, "get_session_factory", lambda: (lambda: session))
    monkeypatch.setattr(create_staff, "dispose_engines", lambda: None)
    monkeypatch.setattr(
        create_staff, "list_doctors_without_account", lambda _s: available
    )

    def _no_password() -> str:
        raise AssertionError("password must not be requested during dry-run")

    monkeypatch.setattr(create_staff, "_prompt_password", _no_password)
    monkeypatch.setattr(
        create_staff,
        "_prompt",
        lambda _t: (_ for _ in ()).throw(AssertionError("no prompt")),
    )

    rc = create_staff.main(["--role", "DOCTOR", "--dry-run"])
    out = capsys.readouterr().out

    assert rc == 0
    assert "DRY-RUN" in out
    assert "Dr. Test" in out
    assert "--apply" in out
    assert "DATABASE_URL" in out
    assert session.added == []
    assert session.commits == 0


def test_main_dry_run_secretary_no_password_no_write(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setattr(create_staff, "get_settings", lambda: _settings("development"))
    session = RecordingSession()
    monkeypatch.setattr(create_staff, "get_session_factory", lambda: (lambda: session))
    monkeypatch.setattr(create_staff, "dispose_engines", lambda: None)
    monkeypatch.setattr(
        create_staff,
        "_prompt_password",
        lambda: (_ for _ in ()).throw(AssertionError("no password")),
    )
    monkeypatch.setattr(
        create_staff,
        "_prompt",
        lambda _t: (_ for _ in ()).throw(AssertionError("no prompt")),
    )

    rc = create_staff.main(["--role", "SECRETARY"])
    out = capsys.readouterr().out

    assert rc == 0
    assert "DRY-RUN" in out
    assert "SECRETARY" in out
    assert "--apply" in out
    assert session.commits == 0


def test_main_apply_secretary_creates_account(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setattr(create_staff, "get_settings", lambda: _settings("development"))
    session = RecordingSession()
    monkeypatch.setattr(create_staff, "get_session_factory", lambda: (lambda: session))
    monkeypatch.setattr(create_staff, "dispose_engines", lambda: None)
    monkeypatch.setattr(user_repository, "get_by_email_lower", lambda _s, _e: None)

    answers = iter(["Meriem Cherif", "secretariat2@medqueue.dz"])
    monkeypatch.setattr(create_staff, "_prompt", lambda _t: next(answers))
    monkeypatch.setattr(create_staff, "_prompt_password", lambda: "secret123")

    rc = create_staff.main(["--role", "SECRETARY", "--apply"])
    out = capsys.readouterr().out

    assert rc == 0
    assert session.commits == 1
    users = [o for o in session.added if isinstance(o, User)]
    assert len(users) == 1
    assert users[0].role == "SECRETARY"
    assert users[0].email == "secretariat2@medqueue.dz"
    assert users[0].doctor_id is None
    assert users[0].patient_id is None
    assert verify_password("secret123", users[0].password_hash)
    assert "OK" in out
    assert "secret123" not in out
    assert users[0].password_hash not in out


def test_main_apply_doctor_rejects_already_linked(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setattr(create_staff, "get_settings", lambda: _settings("development"))
    doctor, specialty = _doctor()
    available = [
        create_staff.AvailableDoctor(
            id=doctor.id,
            full_name=doctor.full_name,
            specialty_code=specialty.code,
            specialty_name_fr=specialty.name_fr,
            room=doctor.room,
        )
    ]
    session = RecordingSession()
    monkeypatch.setattr(create_staff, "get_session_factory", lambda: (lambda: session))
    monkeypatch.setattr(create_staff, "dispose_engines", lambda: None)
    monkeypatch.setattr(
        create_staff, "list_doctors_without_account", lambda _s: available
    )
    monkeypatch.setattr(user_repository, "get_by_email_lower", lambda _s, _e: None)

    answers = iter(["1", "doc@medqueue.dz"])
    monkeypatch.setattr(create_staff, "_prompt", lambda _t: next(answers))
    monkeypatch.setattr(create_staff, "_prompt_password", lambda: "doctor123")
    # recheck fails: doctor became linked
    monkeypatch.setattr(
        create_staff,
        "get_doctor_for_staff_creation",
        lambda _s, _id: (_ for _ in ()).throw(
            create_staff.StaffCreationError(
                "Ce médecin est déjà lié à un compte utilisateur"
            )
        ),
    )

    rc = create_staff.main(["--role", "DOCTOR", "--apply"])
    out = capsys.readouterr().out

    assert rc == 1
    assert "déjà lié" in out
    assert session.commits == 0
    assert session.rollbacks >= 1
