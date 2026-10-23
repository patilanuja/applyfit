"""Demo data for the shared guest account, so a visitor finds a board to explore.

Every date is relative to when the seed runs, so the board, the follow-ups and
the weekly stats look current after each nightly reset. The people and
companies are made up.
"""

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.auth import get_or_create_guest
from app.config import get_settings
from app.db import create_engine, create_sessionmaker
from app.llm import LLMProvider, create_provider
from app.models import (
    AnalysisStatus,
    Application,
    ApplicationStatus,
    FitAnalysis,
    Resume,
    ResumeChunk,
    StatusEvent,
    User,
)
from app.services.chunking import chunk_text
from app.services.fit import input_hash

RESUME_FILENAME = "jordan-lee-resume.pdf"
RESUME = """\
Jordan Lee
Backend Engineer · jordan.lee@example.com · Remote (US)

Summary
Backend engineer with 6 years of experience building Python APIs and data \
pipelines on Postgres, Redis and AWS.

Experience
Senior Software Engineer, Ridgeway Commerce (2022–present)
- Built FastAPI services handling 2,000 requests per second for checkout and payments.
- Moved order processing to a Redis job queue, cutting p95 checkout latency from \
1.8 s to 400 ms.
- Ran PostgreSQL schema migrations with Alembic across 40 tables with zero downtime.
- Defined AWS infrastructure (ECS, RDS, S3) in Terraform and deployed it through \
GitHub Actions.

Software Engineer, Brightline Analytics (2019–2022)
- Wrote Django REST APIs and Celery workers for a reporting product used by \
300 customers.
- Built ETL pipelines in Python and SQL that loaded 50 million rows a day.
- Added OpenTelemetry tracing and Grafana dashboards, which halved incident \
triage time.
- Mentored two junior engineers and led code reviews for a team of six.

Skills
Python, FastAPI, Django, PostgreSQL, Redis, Docker, AWS, Terraform, GitHub Actions, \
OpenTelemetry, SQL, TypeScript (basic)

Education
B.S. Computer Science, 2019
"""


def _line(start: str) -> str:
    """The resume line that starts with `start`, quoted as evidence."""
    return next(line for line in RESUME.splitlines() if line.startswith(start))


FASTAPI = _line("- Built FastAPI")
REDIS = _line("- Moved order processing")
POSTGRES = _line("- Ran PostgreSQL")
TERRAFORM = _line("- Defined AWS")
DJANGO = _line("- Wrote Django")
ETL = _line("- Built ETL")
TELEMETRY = _line("- Added OpenTelemetry")
SKILLS = _line("Python, FastAPI")


@dataclass(frozen=True)
class SeedFit:
    score: int
    matched: list[tuple[str, str]]
    missing: list[str]
    bullets: list[str]


@dataclass(frozen=True)
class SeedApplication:
    company: str
    role: str
    job_description: str
    # Each status the application entered, with how many days ago.
    history: list[tuple[ApplicationStatus, int]]
    # Days from today; negative is overdue.
    follow_up_in: int | None = None
    notes: str | None = None
    fit: SeedFit | None = None
    job_url: str | None = field(default=None)


S = ApplicationStatus

APPLICATIONS = [
    SeedApplication(
        company="Larkspur Robotics",
        role="Senior Backend Engineer",
        job_description=(
            "Larkspur builds fleet software for warehouse robots. You'll design "
            "the services that plan and track robot missions.\n\n"
            "Must have: Python, gRPC, PostgreSQL, Kubernetes, 5+ years of "
            "backend experience.\nNice to have: ROS, Rust."
        ),
        history=[(S.saved, 2)],
        notes="Analyze this one to see a live fit score.",
    ),
    SeedApplication(
        company="Glasswing Data",
        role="Data Platform Engineer",
        job_description=(
            "Join the team that runs Glasswing's data platform.\n\n"
            "Must have: Python, SQL, Airflow, Spark.\n"
            "Nice to have: dbt, Snowflake, Terraform."
        ),
        history=[(S.saved, 5)],
    ),
    SeedApplication(
        company="Fernhill Software",
        role="Backend Engineer (Python)",
        job_description=(
            "Fernhill makes scheduling software for clinics. You'll build the "
            "Python APIs behind it.\n\n"
            "Must have: Python, FastAPI or Django, PostgreSQL, REST API design, "
            "4+ years of experience.\nNice to have: Redis, Kubernetes."
        ),
        history=[(S.saved, 15), (S.applied, 12)],
        follow_up_in=0,
        notes="Recruiter said they'd reply within two weeks.",
        fit=SeedFit(
            score=84,
            matched=[
                ("Python", FASTAPI),
                ("FastAPI", FASTAPI),
                ("Django", DJANGO),
                ("PostgreSQL", POSTGRES),
                ("REST API design", DJANGO),
                ("Redis", REDIS),
            ],
            missing=["Kubernetes"],
            bullets=[
                "Built FastAPI services for checkout and payments that handle "
                "2,000 requests per second.",
                "Designed Django REST APIs for a reporting product used by "
                "300 customers.",
                "Ran zero-downtime PostgreSQL migrations with Alembic across "
                "40 tables.",
            ],
        ),
    ),
    SeedApplication(
        company="Oakline Logistics",
        role="Platform Engineer",
        job_description=(
            "Oakline's platform team runs the infrastructure for our freight "
            "network.\n\n"
            "Must have: Kubernetes, Terraform, AWS, Go or Python, CI/CD.\n"
            "Nice to have: Prometheus, Helm."
        ),
        history=[(S.saved, 23), (S.applied, 20)],
        follow_up_in=-2,
        fit=SeedFit(
            score=61,
            matched=[
                ("Terraform", TERRAFORM),
                ("AWS", TERRAFORM),
                ("Python", ETL),
                ("CI/CD", TERRAFORM),
            ],
            missing=["Kubernetes", "Helm", "Prometheus"],
            bullets=[
                "Defined AWS infrastructure (ECS, RDS, S3) in Terraform, deployed "
                "through GitHub Actions.",
                "Added OpenTelemetry tracing and Grafana dashboards that halved "
                "incident triage time.",
                "Moved order processing to a Redis job queue, cutting p95 latency "
                "from 1.8 s to 400 ms.",
            ],
        ),
    ),
    SeedApplication(
        company="Brightwater Bank",
        role="Software Engineer, Payments",
        job_description=(
            "Build the systems that move money for Brightwater's customers.\n\n"
            "Must have: Java or Python, PostgreSQL, payment systems, message "
            "queues.\nNice to have: Kafka, PCI DSS."
        ),
        history=[(S.saved, 10), (S.applied, 9)],
        follow_up_in=4,
        fit=SeedFit(
            score=73,
            matched=[
                ("Python", FASTAPI),
                ("PostgreSQL", POSTGRES),
                ("Payment systems", FASTAPI),
                ("Message queues", REDIS),
            ],
            missing=["Kafka", "PCI DSS"],
            bullets=[
                "Built the FastAPI checkout and payment services, at 2,000 "
                "requests per second.",
                "Moved order processing to a Redis job queue, cutting p95 "
                "checkout latency to 400 ms.",
                "Ran zero-downtime PostgreSQL migrations across 40 tables.",
            ],
        ),
    ),
    SeedApplication(
        company="Cinderpeak Games",
        role="Backend Engineer, Live Services",
        job_description=(
            "Keep millions of players online. You'll build the services behind "
            "matchmaking and player profiles.\n\n"
            "Must have: Python or Go, Redis, PostgreSQL, high-traffic services.\n"
            "Nice to have: Docker, WebSockets, observability."
        ),
        history=[(S.saved, 36), (S.applied, 34), (S.interview, 21)],
        follow_up_in=1,
        notes="Second round with the platform lead.",
        fit=SeedFit(
            score=80,
            matched=[
                ("Python", FASTAPI),
                ("Redis", REDIS),
                ("PostgreSQL", POSTGRES),
                ("High-traffic services", FASTAPI),
                ("Docker", SKILLS),
                ("Observability", TELEMETRY),
            ],
            missing=["WebSockets"],
            bullets=[
                "Built FastAPI services that serve 2,000 requests per second.",
                "Cut p95 latency from 1.8 s to 400 ms by moving work to a Redis "
                "job queue.",
                "Added OpenTelemetry tracing and Grafana dashboards that halved "
                "incident triage time.",
            ],
        ),
    ),
    SeedApplication(
        company="Mossgate Health",
        role="Python Developer",
        job_description=(
            "Mossgate turns clinical data into reports for hospitals.\n\n"
            "Must have: Python, Django, PostgreSQL, ETL pipelines.\n"
            "Nice to have: AWS, HIPAA."
        ),
        history=[(S.saved, 43), (S.applied, 41), (S.interview, 30), (S.offer, 6)],
        notes="Offer deadline is Friday.",
        fit=SeedFit(
            score=90,
            matched=[
                ("Python", ETL),
                ("Django", DJANGO),
                ("PostgreSQL", POSTGRES),
                ("ETL pipelines", ETL),
                ("AWS", TERRAFORM),
            ],
            missing=["HIPAA"],
            bullets=[
                "Built Python and SQL ETL pipelines that load 50 million rows a day.",
                "Wrote Django REST APIs and Celery workers for a reporting "
                "product used by 300 customers.",
                "Ran zero-downtime PostgreSQL migrations with Alembic across "
                "40 tables.",
            ],
        ),
    ),
    SeedApplication(
        company="Tallgrass Energy",
        role="Full-Stack Engineer",
        job_description=(
            "Build the customer portal for Tallgrass's solar installs.\n\n"
            "Must have: TypeScript, React, Node.js, PostgreSQL.\n"
            "Nice to have: Python, AWS."
        ),
        history=[(S.saved, 47), (S.applied, 45), (S.rejected, 25)],
        fit=SeedFit(
            score=48,
            matched=[
                ("TypeScript", SKILLS),
                ("PostgreSQL", POSTGRES),
                ("Python", FASTAPI),
                ("AWS", TERRAFORM),
            ],
            missing=["React", "Node.js"],
            bullets=[
                "Built FastAPI services handling 2,000 requests per second.",
                "Ran zero-downtime PostgreSQL migrations across 40 tables.",
                "Defined AWS infrastructure in Terraform, deployed through "
                "GitHub Actions.",
            ],
        ),
    ),
    SeedApplication(
        company="Quillmark",
        role="API Engineer",
        job_description=(
            "Quillmark's public API serves thousands of publishers.\n\n"
            "Must have: Python, REST API design, PostgreSQL, OAuth.\n"
            "Nice to have: GraphQL."
        ),
        history=[(S.saved, 29), (S.applied, 27), (S.rejected, 15)],
    ),
]


async def seed_guest(
    sessionmaker: async_sessionmaker[AsyncSession],
    llm: LLMProvider,
    now: datetime | None = None,
) -> None:
    """Replace everything the guest account holds with fresh demo data."""
    now = now or datetime.now(UTC)
    today = now.date()
    chunks = chunk_text(RESUME)
    # First, so a model that's down leaves the old data in place.
    embeddings = await llm.embed(chunks)

    async with sessionmaker() as session:
        guest = await get_or_create_guest(session)
        # Locks the guest, so a resume uploaded meanwhile waits for the reset.
        await session.execute(
            select(User.id).where(User.id == guest.id).with_for_update()
        )
        # Status events, analyses and chunks go with them (ON DELETE CASCADE).
        for model in (Application, Resume):
            await session.execute(delete(model).where(model.user_id == guest.id))

        resume = Resume(
            user_id=guest.id,
            filename=RESUME_FILENAME,
            raw_text=RESUME,
            created_at=now - timedelta(days=50),
        )
        session.add(resume)
        await session.flush()
        session.add_all(
            ResumeChunk(
                resume_id=resume.id, chunk_index=i, content=content, embedding=vector
            )
            for i, (content, vector) in enumerate(zip(chunks, embeddings, strict=True))
        )
        for seed in APPLICATIONS:
            await _add_application(session, guest, resume, seed, now, today)
        await session.commit()


async def _add_application(
    session: AsyncSession,
    guest: User,
    resume: Resume,
    seed: SeedApplication,
    now: datetime,
    today: date,
) -> None:
    times = [(status, now - timedelta(days=days)) for status, days in seed.history]
    application = Application(
        user_id=guest.id,
        company=seed.company,
        role=seed.role,
        job_url=seed.job_url,
        job_description=seed.job_description,
        status=times[-1][0],
        follow_up_on=(
            today + timedelta(days=seed.follow_up_in)
            if seed.follow_up_in is not None
            else None
        ),
        notes=seed.notes,
        created_at=times[0][1],
        updated_at=times[-1][1],
    )
    session.add(application)
    # Events and analyses refer to it, so it's inserted first.
    await session.flush()
    previous = [None, *(status for status, _ in times)]
    session.add_all(
        StatusEvent(
            application_id=application.id,
            from_status=from_status,
            to_status=status,
            changed_at=changed_at,
        )
        for (status, changed_at), from_status in zip(times, previous, strict=False)
    )
    if seed.fit:
        session.add(
            FitAnalysis(
                application_id=application.id,
                resume_id=resume.id,
                # Analyzing it again reuses this result, with no model call.
                input_hash=input_hash(resume.id, seed.job_description),
                status=AnalysisStatus.done,
                score=seed.fit.score,
                matched_skills=[
                    {"skill": skill, "evidence": evidence}
                    for skill, evidence in seed.fit.matched
                ],
                missing_skills=seed.fit.missing,
                suggested_bullets=seed.fit.bullets,
                model="demo data",
                latency_ms=0,
                created_at=times[0][1] + timedelta(hours=1),
            )
        )


async def main() -> None:
    """Seed the guest account of the database DATABASE_URL names."""
    settings = get_settings()
    engine = create_engine(settings.database_url)
    llm = create_provider(settings)
    try:
        await seed_guest(create_sessionmaker(engine), llm)
    finally:
        await llm.aclose()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
