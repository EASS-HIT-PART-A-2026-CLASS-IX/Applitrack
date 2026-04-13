"""
Seed the database with sample job applications.

Safe to run multiple times — skips if data already exists.

    uv run python -m scripts.seed_db
"""

from datetime import date, timedelta

from sqlmodel import Session, select

from app.database import engine, init_db
from app.models import Application, ApplicationCreate, ApplicationStatus
from app.repository_db import ApplicationRepository


def seed() -> None:
    init_db()  # ensure tables exist before seeding

    today = date.today()

    sample: list[ApplicationCreate] = [
        ApplicationCreate(
            company="Stripe",
            position="Backend Engineer",
            status=ApplicationStatus.INTERVIEW,
            applied_date=today - timedelta(days=14),
            notes="Referred by a friend on the payments team.",
        ),
        ApplicationCreate(
            company="Notion",
            position="Software Engineer – Infrastructure",
            status=ApplicationStatus.SCREENING,
            applied_date=today - timedelta(days=10),
            notes="Applied via LinkedIn. Heard back within 2 days.",
        ),
        ApplicationCreate(
            company="Linear",
            position="Full-Stack Engineer",
            status=ApplicationStatus.APPLIED,
            applied_date=today - timedelta(days=5),
        ),
        ApplicationCreate(
            company="Vercel",
            position="Platform Engineer",
            status=ApplicationStatus.REJECTED,
            applied_date=today - timedelta(days=21),
            notes="No feedback provided.",
        ),
        ApplicationCreate(
            company="Anthropic",
            position="Software Engineer",
            status=ApplicationStatus.OFFER,
            applied_date=today - timedelta(days=30),
            notes="Offer letter received. Deciding by end of week.",
        ),
    ]

    with Session(engine) as session:
        existing = session.exec(select(Application)).first()
        if existing:
            print("Database already contains data — skipping seed.")
            return

        repo = ApplicationRepository(session)
        for app_data in sample:
            created = repo.create(app_data)
            print(f"  #{created.id:>2}  {created.company:<20}  {created.position:<40}  [{created.status}]")

    print(f"\nSeeded {len(sample)} applications successfully.")


if __name__ == "__main__":
    seed()
