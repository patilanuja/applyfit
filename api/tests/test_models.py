from app.models import Base


def test_all_tables_are_registered() -> None:
    assert set(Base.metadata.tables) == {
        "users",
        "resumes",
        "resume_chunks",
        "applications",
        "status_events",
        "fit_analyses",
    }
