"""Idempotent seed: validated specialties CSV, demo doctors and demo accounts.

Default mode is --dry-run (no writes). Production is refused unless both
--apply and --allow-production are given explicitly. No DSN or secret is printed.
"""

from __future__ import annotations

import argparse
import csv
import io
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import dispose_engines, get_session_factory
from app.core.security import hash_password
from app.models import Doctor, Patient, Specialty, User
from app.repositories import patient_repository, user_repository

CSV_PATH = Path(__file__).resolve().parent / "specialties.csv"
CSV_HEADERS = ("code", "name_fr", "name_ar", "default_reason", "duration_minutes")
VALID_REASONS = frozenset({"CONTROLE", "CONSULTATION"})
MAX_DURATION_MINUTES = 32767  # SmallInteger upper bound
SPECIALTY_CODE_RE = re.compile(r"^[A-Z0-9_-]{1,16}$")
MAX_NAME_LENGTH = 120
PRODUCTION_ENVIRONMENTS = frozenset({"production", "prod"})


class SeedValidationError(ValueError):
    """The specialties CSV is malformed; nothing may be written."""


class SeedGuardError(RuntimeError):
    """Production guard or incompatible CLI options."""


@dataclass(frozen=True)
class SpecialtyRow:
    code: str
    name_fr: str
    name_ar: str
    default_reason: str
    default_duration_minutes: int


@dataclass(frozen=True)
class DemoDoctor:
    full_name: str
    specialty_code: str
    room: str


@dataclass(frozen=True)
class DemoAccount:
    email: str
    password: str
    full_name: str
    role: str
    phone: str = ""
    doctor_full_name: str | None = None
    doctor_specialty_code: str | None = None


@dataclass(frozen=True)
class SeedReport:
    specialties_inserted: int
    specialties_existing: int
    doctors_inserted: int
    doctors_existing: int
    users_inserted: int
    users_existing: int
    patients_inserted: int


# Reference data mirrored from frontend/src/mocks/seedData.js and specialties.csv.
DEMO_DOCTORS = (
    DemoDoctor("Dr. Amine Benali", "MG", "Salle 1"),
    DemoDoctor("Dr. Salma Haddad", "CARDIO", "Salle 2"),
    DemoDoctor("Dr. Karim Mansouri", "PED", "Salle 3"),
    DemoDoctor("Dr. Nadia Boudiaf", "DERM", "Salle 4"),
)

DEMO_ACCOUNTS = (
    DemoAccount(
        email="patient@medqueue.dz",
        password="patient123",
        full_name="Yasmine Bouzid",
        role="PATIENT",
        phone="+213 555 41 28 90",
    ),
    DemoAccount(
        email="secretariat@medqueue.dz",
        password="secretariat123",
        full_name="Meriem Cherif",
        role="SECRETARY",
    ),
    DemoAccount(
        email="docteur@medqueue.dz",
        password="docteur123",
        full_name="Dr. Amine Benali",
        role="DOCTOR",
        doctor_full_name="Dr. Amine Benali",
        doctor_specialty_code="MG",
    ),
)


def parse_specialties_csv(csv_text: str) -> list[SpecialtyRow]:
    """Validate every row before returning typed specialty definitions."""
    if not csv_text.strip():
        raise SeedValidationError("Le CSV des spécialités est vide")

    reader = csv.DictReader(io.StringIO(csv_text))
    if reader.fieldnames != list(CSV_HEADERS):
        raise SeedValidationError(
            f"En-tête CSV invalide (attendu : {','.join(CSV_HEADERS)})"
        )

    rows: list[SpecialtyRow] = []
    seen_codes: set[str] = set()
    for raw in reader:
        if None in raw or any(value is None for value in raw.values()):
            raise SeedValidationError(
                f"Ligne {reader.line_num} : colonnes manquantes ou surnuméraires"
            )
        if all(not value.strip() for value in raw.values()):
            continue

        values = {key: value.strip() for key, value in raw.items()}
        code = values["code"]
        line = reader.line_num
        if not SPECIALTY_CODE_RE.fullmatch(code):
            raise SeedValidationError(f"Ligne {line} : code de spécialité invalide")
        if code in seen_codes:
            raise SeedValidationError(
                f"Ligne {line} : code de spécialité dupliqué ({code})"
            )
        seen_codes.add(code)

        for field in ("name_fr", "name_ar"):
            if not values[field] or len(values[field]) > MAX_NAME_LENGTH:
                raise SeedValidationError(f"Ligne {line} : {field} invalide")
        if values["default_reason"] not in VALID_REASONS:
            raise SeedValidationError(f"Ligne {line} : default_reason invalide")

        raw_duration = values["duration_minutes"]
        if not raw_duration.isdigit():
            raise SeedValidationError(
                f"Ligne {line} : duration_minutes doit être un entier positif"
            )
        duration = int(raw_duration)
        if not 1 <= duration <= MAX_DURATION_MINUTES:
            raise SeedValidationError(f"Ligne {line} : duration_minutes hors limites")

        rows.append(
            SpecialtyRow(
                code=code,
                name_fr=values["name_fr"],
                name_ar=values["name_ar"],
                default_reason=values["default_reason"],
                default_duration_minutes=duration,
            )
        )

    if not rows:
        raise SeedValidationError("Le CSV des spécialités ne contient aucune ligne")
    return rows


def load_specialties_csv(path: Path = CSV_PATH) -> list[SpecialtyRow]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise SeedValidationError(f"Impossible de lire le CSV : {path.name}") from exc
    return parse_specialties_csv(text)


def _find_specialty(session: Session, code: str) -> Specialty | None:
    return session.scalar(select(Specialty).where(Specialty.code == code))


def _find_doctor(session: Session, full_name: str, specialty_id: UUID) -> Doctor | None:
    return session.scalar(
        select(Doctor).where(
            Doctor.full_name == full_name, Doctor.specialty_id == specialty_id
        )
    )


def is_production_environment(settings: Settings) -> bool:
    """Production means ENVIRONMENT=production/prod or a Render runtime."""
    return (
        settings.environment.strip().lower() in PRODUCTION_ENVIRONMENTS
        or os.getenv("RENDER") == "true"
    )


def guard_production(
    settings: Settings, *, apply: bool, allow_production: bool
) -> None:
    if allow_production and not apply:
        raise SeedGuardError("--allow-production nécessite --apply")
    if apply and is_production_environment(settings) and not allow_production:
        raise SeedGuardError(
            "Seed refusé en production : utiliser --apply --allow-production "
            "pour l'autoriser explicitement."
        )


def seed_database(session: Session, *, csv_path: Path = CSV_PATH) -> SeedReport:
    """Insert missing reference rows and demo accounts; never overwrite existing."""
    rows = load_specialties_csv(csv_path)
    counts = {
        "specialties_inserted": 0,
        "specialties_existing": 0,
        "doctors_inserted": 0,
        "doctors_existing": 0,
        "users_inserted": 0,
        "users_existing": 0,
        "patients_inserted": 0,
    }

    try:
        specialties_by_code: dict[str, Specialty] = {}
        for row in rows:
            existing = _find_specialty(session, row.code)
            if existing is not None:
                specialties_by_code[row.code] = existing
                counts["specialties_existing"] += 1
                continue
            specialty = Specialty(
                code=row.code,
                name_fr=row.name_fr,
                name_ar=row.name_ar,
                default_reason=row.default_reason,
                default_duration_minutes=row.default_duration_minutes,
            )
            session.add(specialty)
            specialties_by_code[row.code] = specialty
            counts["specialties_inserted"] += 1
        session.flush()

        doctors_by_key: dict[tuple[str, str], Doctor] = {}
        for demo in DEMO_DOCTORS:
            specialty = specialties_by_code[demo.specialty_code]
            key = (demo.full_name, demo.specialty_code)
            existing = _find_doctor(session, demo.full_name, specialty.id)
            if existing is not None:
                doctors_by_key[key] = existing
                counts["doctors_existing"] += 1
                continue
            doctor = Doctor(
                full_name=demo.full_name, specialty=specialty, room=demo.room
            )
            session.add(doctor)
            doctors_by_key[key] = doctor
            counts["doctors_inserted"] += 1
        session.flush()

        for account in DEMO_ACCOUNTS:
            if user_repository.get_by_email_lower(session, account.email) is not None:
                counts["users_existing"] += 1
                continue

            patient: Patient | None = None
            doctor: Doctor | None = None
            if account.role == "PATIENT":
                patient = Patient(full_name=account.full_name, phone=account.phone)
                patient_repository.add(session, patient)
                session.flush()
                counts["patients_inserted"] += 1
            elif account.role == "DOCTOR":
                doctor = doctors_by_key[
                    (
                        account.doctor_full_name or "",
                        account.doctor_specialty_code or "",
                    )
                ]

            user = User(
                full_name=account.full_name,
                email=account.email.strip().lower(),
                password_hash=hash_password(account.password),
                role=account.role,
                patient=patient,
                doctor=doctor,
            )
            user_repository.add(session, user)
            counts["users_inserted"] += 1

        session.commit()
    except Exception:
        session.rollback()
        raise

    return SeedReport(**counts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed idempotent de DZ-MedQueue")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run", action="store_true", help="Affiche le plan sans écrire (défaut)"
    )
    mode.add_argument(
        "--apply", action="store_true", help="Applique le seed dans la base configurée"
    )
    parser.add_argument(
        "--allow-production",
        action="store_true",
        help="Autorise explicitement --apply en production",
    )
    args = parser.parse_args(argv)

    try:
        guard_production(
            get_settings(),
            apply=args.apply,
            allow_production=args.allow_production,
        )
        rows = load_specialties_csv(CSV_PATH)
    except (SeedGuardError, SeedValidationError) as exc:
        print(f"REFUSE : {exc}")
        return 2 if isinstance(exc, SeedGuardError) else 1

    if not args.apply:
        print(
            f"DRY-RUN : {len(rows)} spécialités, {len(DEMO_DOCTORS)} médecins, "
            f"{len(DEMO_ACCOUNTS)} comptes démo (aucune écriture)"
        )
        return 0

    session = get_session_factory()()
    try:
        report = seed_database(session)
    finally:
        session.close()
        dispose_engines()

    print(
        f"SEED : spécialités {report.specialties_inserted} insérées / "
        f"{report.specialties_existing} existantes ; "
        f"médecins {report.doctors_inserted} / {report.doctors_existing} ; "
        f"comptes {report.users_inserted} / {report.users_existing} ; "
        f"patients {report.patients_inserted}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
