from typing import Optional

from sqlmodel import Session, select

from .models import Application, ApplicationCreate, ApplicationUpdate


class ApplicationRepository:
    """SQLite-backed storage for job applications.

    Exposes the same interface as the in-memory repository so that FastAPI
    routes never need to change when the storage layer is swapped.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def list(self, *, skip: int = 0, limit: int = 100) -> list[Application]:
        """Return all applications with optional pagination."""
        statement = select(Application).offset(skip).limit(limit)
        return list(self.session.exec(statement).all())

    def create(self, payload: ApplicationCreate) -> Application:
        """Persist a new application and return the saved record (with ID)."""
        record = Application.model_validate(payload)
        self.session.add(record)
        self.session.commit()
        self.session.refresh(record)
        return record

    def get(self, application_id: int) -> Optional[Application]:
        """Return an application by ID, or None if not found."""
        return self.session.get(Application, application_id)

    def update(self, application_id: int, payload: ApplicationUpdate) -> Optional[Application]:
        """Apply a partial update; return the updated record or None if not found."""
        record = self.get(application_id)
        if record is None:
            return None
        patch = payload.model_dump(exclude_unset=True)
        for key, value in patch.items():
            setattr(record, key, value)
        self.session.add(record)
        self.session.commit()
        self.session.refresh(record)
        return record

    def delete(self, application_id: int) -> bool:
        """Delete an application by ID. Returns True if deleted, False if not found."""
        record = self.get(application_id)
        if record is None:
            return False
        self.session.delete(record)
        self.session.commit()
        return True

    def delete_all(self) -> int:
        """Delete every application row and return the count (tests / resets only)."""
        records = list(self.session.exec(select(Application)).all())
        count = len(records)
        for record in records:
            self.session.delete(record)
        self.session.commit()
        return count
