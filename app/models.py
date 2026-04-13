from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Optional

from pydantic import field_validator, model_validator
from sqlmodel import Field, SQLModel


class ApplicationStatus(str, Enum):
    """Lifecycle stages of a job application."""

    APPLIED = "applied"
    SCREENING = "screening"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class ApplicationBase(SQLModel):
    """Shared fields for all application schemas.

    Stays unchanged when swapping persistence layers — the split between
    ApplicationBase / Application / ApplicationCreate establishes the pattern
    reused throughout the course.
    """

    company: str = Field(min_length=1, max_length=200)
    position: str = Field(min_length=1, max_length=200)
    status: ApplicationStatus = ApplicationStatus.APPLIED
    applied_date: date
    notes: Optional[str] = Field(default=None, max_length=2000)


class Application(ApplicationBase, table=True):
    """Database table model.

    When SQLModel sees `table=True` it generates the CREATE TABLE statement.
    Routes and tests use ApplicationRead for responses so the primary-key
    optionality here doesn't leak into the HTTP contract.
    """

    __tablename__ = "applications"

    id: Optional[int] = Field(default=None, primary_key=True)


class ApplicationCreate(ApplicationBase):
    """Incoming payload for POST /applications.

    Validators carry forward unchanged when the persistence layer swaps,
    demonstrating how validation rules survive storage changes.
    """

    @field_validator("company")
    @classmethod
    def normalize_company(cls, v: str) -> str:
        """Strip surrounding whitespace from company name."""
        return v.strip()

    @field_validator("position")
    @classmethod
    def normalize_position(cls, v: str) -> str:
        """Strip surrounding whitespace from position title."""
        return v.strip()

    @model_validator(mode="after")
    def applied_date_not_in_future(self) -> "ApplicationCreate":
        """Reject application dates that are in the future."""
        if self.applied_date > date.today():
            raise ValueError("applied_date cannot be in the future")
        return self


class ApplicationRead(ApplicationBase):
    """Response schema — always includes the server-assigned ID."""

    id: int


class ApplicationUpdate(SQLModel):
    """Incoming payload for PATCH /applications/{id}.

    All fields are optional; only supplied fields are written to the database.
    """

    company: Optional[str] = Field(default=None, min_length=1, max_length=200)
    position: Optional[str] = Field(default=None, min_length=1, max_length=200)
    status: Optional[ApplicationStatus] = None
    applied_date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("company")
    @classmethod
    def normalize_company(cls, v: Optional[str]) -> Optional[str]:
        return v.strip() if v else v

    @field_validator("position")
    @classmethod
    def normalize_position(cls, v: Optional[str]) -> Optional[str]:
        return v.strip() if v else v
