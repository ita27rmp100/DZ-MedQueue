"""Patient persistence queries (no commit: the service owns the transaction)."""

from sqlalchemy.orm import Session

from app.models import Patient


def add(session: Session, patient: Patient) -> Patient:
    session.add(patient)
    return patient
