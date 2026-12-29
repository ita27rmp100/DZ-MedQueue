"""ORM models and declarative base (import all so Base.metadata is complete)."""

from app.models.base import NAMING_CONVENTION, Base
from app.models.consultation_day import ConsultationDay
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.models.specialty import Specialty
from app.models.ticket import Ticket
from app.models.user import User

__all__ = [
    "NAMING_CONVENTION",
    "Base",
    "ConsultationDay",
    "Doctor",
    "Patient",
    "Specialty",
    "Ticket",
    "User",
]
