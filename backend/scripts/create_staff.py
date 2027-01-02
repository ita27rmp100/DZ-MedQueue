"""Create a DOCTOR or SECRETARY staff account from the terminal.

Default mode is --dry-run (no writes, no password prompt). Production is refused
unless both --apply and --allow-production are given explicitly (same guard as
scripts/seed.py). No DSN, secret, or password is ever printed.
"""

from __future__ import annotations

import argparse
import getpass
import sys
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import dispose_engines, get_session_factory
from app.core.security import BCRYPT_MAX_PASSWORD_BYTES, hash_password
from app.models import Doctor, Specialty, User
from app.repositories import user_repository
from app.schemas.auth import MIN_PASSWORD_LENGTH, _normalize_email
from scripts.seed import SeedGuardError, guard_production

EMAIL_CONFLICT_CONSTRAINT = "uq_users_email_lower"
DOCTOR_CONFLICT_CONSTRAINT = "uq_user_doctor"
ALLOWED_ROLES = ("DOCTOR", "SECRETARY")


class StaffCreationError(ValueError):
    """Invalid staff-creation input; nothing may be written."""


@dataclass(frozen=True)
class AvailableDoctor:
    id: uuid.UUID
    full_name: str
    specialty_code: str
    specialty_name_fr: str
    room: str


def normalize_staff_email(value: str) -> str:
    try:
        return _normalize_email(value)
    except ValueError as exc:
        raise StaffCreationError(str(exc)) from exc


def validate_password(password: str) -> str:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise StaffCreationError(
            f"Le mot de passe doit contenir au moins {MIN_PASSWORD_LENGTH} caractères"
        )
    if len(password.encode("utf-8")) > BCRYPT_MAX_PASSWORD_BYTES:
        raise StaffCreationError(
            "Le mot de passe ne doit pas dépasser "
            f"{BCRYPT_MAX_PASSWORD_BYTES} octets UTF-8"
        )
    return password


def list_doctors_without_account(session: Session) -> list[AvailableDoctor]:
    """Doctors with no linked User account, ordered by name."""
    rows = session.execute(
        select(Doctor, Specialty)
        .join(Specialty, Doctor.specialty_id == Specialty.id)
        .outerjoin(User, User.doctor_id == Doctor.id)
        .where(User.id.is_(None))
        .order_by(Doctor.full_name.asc(), Doctor.id.asc())
    ).all()
    return [
        AvailableDoctor(
            id=doctor.id,
            full_name=doctor.full_name,
            specialty_code=specialty.code,
            specialty_name_fr=specialty.name_fr,
            room=doctor.room,
        )
        for doctor, specialty in rows
    ]


def get_doctor_for_staff_creation(session: Session, doctor_id: uuid.UUID) -> Doctor:
    doctor = session.get(Doctor, doctor_id)
    if doctor is None:
        raise StaffCreationError("Médecin introuvable")
    linked = session.scalar(select(User.id).where(User.doctor_id == doctor_id))
    if linked is not None:
        raise StaffCreationError("Ce médecin est déjà lié à un compte utilisateur")
    return doctor


def _is_constraint_conflict(exc: IntegrityError, name: str) -> bool:
    diag = getattr(exc.orig, "diag", None)
    constraint = getattr(diag, "constraint_name", None)
    if constraint == name:
        return True
    orig = getattr(exc, "orig", None)
    if orig is not None and name in str(orig):
        return True
    return name in str(exc)


def create_staff_account(
    session: Session,
    *,
    role: str,
    email: str,
    password: str,
    full_name: str | None = None,
    doctor_id: uuid.UUID | None = None,
) -> User:
    """Create a staff User; caller owns the transaction commit/rollback."""
    if role not in ALLOWED_ROLES:
        raise StaffCreationError("Rôle invalide (DOCTOR ou SECRETARY attendu)")

    normalized_email = normalize_staff_email(email)
    validated_password = validate_password(password)

    if user_repository.get_by_email_lower(session, normalized_email) is not None:
        raise StaffCreationError("Un compte existe déjà avec cet email")

    if role == "DOCTOR":
        if doctor_id is None:
            raise StaffCreationError("doctor_id est requis pour un compte DOCTOR")
        doctor = get_doctor_for_staff_creation(session, doctor_id)
        user = User(
            full_name=doctor.full_name,
            email=normalized_email,
            password_hash=hash_password(validated_password),
            role="DOCTOR",
            doctor=doctor,
            patient=None,
        )
    else:
        name = (full_name or "").strip()
        if len(name) < 2:
            raise StaffCreationError("Le nom complet est requis (2 caractères minimum)")
        user = User(
            full_name=name,
            email=normalized_email,
            password_hash=hash_password(validated_password),
            role="SECRETARY",
            doctor=None,
            patient=None,
        )

    try:
        user_repository.add(session, user)
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        if _is_constraint_conflict(exc, EMAIL_CONFLICT_CONSTRAINT):
            raise StaffCreationError("Un compte existe déjà avec cet email") from exc
        if _is_constraint_conflict(exc, DOCTOR_CONFLICT_CONSTRAINT):
            raise StaffCreationError(
                "Ce médecin est déjà lié à un compte utilisateur"
            ) from exc
        raise
    return user


def _prompt(text: str) -> str:
    return input(text).strip()


def _prompt_password() -> str:
    password = getpass.getpass("Mot de passe (non affiché) : ")
    confirmation = getpass.getpass("Confirmer le mot de passe : ")
    if password != confirmation:
        raise StaffCreationError("Les mots de passe ne correspondent pas")
    return password


def _select_doctor(available: list[AvailableDoctor]) -> AvailableDoctor:
    if not available:
        raise StaffCreationError("Aucun médecin sans compte disponible")

    print("Médecins sans compte utilisateur :")
    for index, doctor in enumerate(available, start=1):
        room = f", {doctor.room}" if doctor.room else ""
        print(
            f"  {index}. {doctor.full_name} — {doctor.specialty_name_fr} "
            f"({doctor.specialty_code}){room} [id={doctor.id}]"
        )

    raw = _prompt("Choisir un médecin (numéro) : ")
    try:
        choice = int(raw)
    except ValueError as exc:
        raise StaffCreationError("Sélection invalide : numéro attendu") from exc
    if choice < 1 or choice > len(available):
        raise StaffCreationError("Sélection invalide : médecin inconnu")
    return available[choice - 1]


def _print_dry_run(role: str, available: list[AvailableDoctor] | None = None) -> None:
    print(f"DRY-RUN : aucune écriture (rôle demandé : {role}).")
    if role == "DOCTOR":
        if not available:
            print("Aucun médecin sans compte utilisateur.")
        else:
            print("Médecins sans compte utilisateur :")
            for index, doctor in enumerate(available, start=1):
                room = f", {doctor.room}" if doctor.room else ""
                print(
                    f"  {index}. {doctor.full_name} — {doctor.specialty_name_fr} "
                    f"({doctor.specialty_code}){room} [id={doctor.id}]"
                )
    else:
        print("Compte SECRETARY : aucun profil médecin à associer (doctor_id absent).")
    print(
        "Vérifiez que DATABASE_URL pointe vers la base cible, puis relancez avec "
        "--apply pour créer le compte."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Créer un compte staff DZ-MedQueue (DOCTOR ou SECRETARY)"
    )
    parser.add_argument(
        "--role",
        choices=ALLOWED_ROLES,
        required=True,
        help="Rôle du compte à créer",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Affiche les informations sans écrire (défaut)",
    )
    mode.add_argument(
        "--apply",
        action="store_true",
        help="Crée le compte dans la base configurée",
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
    except SeedGuardError as exc:
        print(f"REFUSE : {exc}")
        return 2

    session = get_session_factory()()
    try:
        if not args.apply:
            available = (
                list_doctors_without_account(session) if args.role == "DOCTOR" else None
            )
            _print_dry_run(args.role, available)
            return 0

        if args.role == "DOCTOR":
            available = list_doctors_without_account(session)
            selected = _select_doctor(available)
            email = normalize_staff_email(_prompt("Email du compte : "))
            password = validate_password(_prompt_password())
            # Re-check just before creation (race / stale list).
            get_doctor_for_staff_creation(session, selected.id)
            if user_repository.get_by_email_lower(session, email) is not None:
                raise StaffCreationError("Un compte existe déjà avec cet email")
            user = create_staff_account(
                session,
                role="DOCTOR",
                email=email,
                password=password,
                doctor_id=selected.id,
            )
            session.commit()
            print(
                "OK : compte DOCTOR créé "
                f"(user_id={user.id}, doctor_id={user.doctor_id}, email={user.email})."
            )
            return 0

        # SECRETARY
        full_name = _prompt("Nom complet : ")
        email = normalize_staff_email(_prompt("Email du compte : "))
        password = validate_password(_prompt_password())
        if user_repository.get_by_email_lower(session, email) is not None:
            raise StaffCreationError("Un compte existe déjà avec cet email")
        user = create_staff_account(
            session,
            role="SECRETARY",
            email=email,
            password=password,
            full_name=full_name,
        )
        session.commit()
        print(f"OK : compte SECRETARY créé (user_id={user.id}, email={user.email}).")
        return 0
    except StaffCreationError as exc:
        session.rollback()
        print(f"REFUSE : {exc}")
        return 1
    except KeyboardInterrupt:
        session.rollback()
        print("\nREFUSE : opération annulée")
        return 1
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        dispose_engines()


if __name__ == "__main__":
    sys.exit(main())
