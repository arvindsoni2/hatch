"""Round-trip and backfill test for the L1-A label provenance migration.

The full chain from an empty database fails at a pre-existing revision, so the
disposable database is built from the ORM metadata, the two new columns are
dropped to simulate the parent revision, and synthetic rows are seeded before
stamping the parent. All data is synthetic.
"""
from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine

import app.models  # noqa: F401  (registers every table on Base.metadata)
from app.database import Base
from app.models.job import JobPosting
from app.models.job_score import JobScore

BACKEND_DIR = Path(__file__).resolve().parents[2]
REVISION_MESSAGE = "add label provenance to job postings"
PARENT_REVISION = "6e209652647a"
NEW_COLUMNS = {"label_sources", "classified_at"}

T1 = datetime(2026, 12, 1, 10, 0, 0)
T2 = datetime(2026, 12, 1, 11, 0, 0)
T3 = datetime(2026, 12, 1, 12, 0, 0)
T4 = datetime(2026, 12, 1, 13, 0, 0)


def _scripts() -> ScriptDirectory:
    return ScriptDirectory.from_config(Config(str(BACKEND_DIR / "alembic.ini")))


def _alembic(database: Path, *arguments: str) -> None:
    env = {**os.environ, "DATABASE_URL": f"sqlite+aiosqlite:///{database}"}
    completed = subprocess.run(
        [sys.executable, "-m", "alembic", *arguments],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr[-2000:]


def _columns(connection: sqlite3.Connection) -> dict[str, tuple]:
    return {
        row[1]: row
        for row in connection.execute("PRAGMA table_info(job_postings)")
    }


def _seed(database: Path) -> None:
    engine = create_engine(f"sqlite:///{database}")
    try:
        with engine.begin() as connection:
            insert = JobPosting.__table__.insert()
            connection.execute(
                insert.values(
                    id="job-classified-1",
                    title="Synthetic classified job one",
                    url="https://example.com/synthetic/classified-1",
                    source="test",
                    scraped_at=T1,
                    created_at=T1,
                    updated_at=T1,
                    employment_type="contract",
                    working_pattern="remote",
                    ir35_status="outside",
                    match_score=0.82,
                )
            )
            connection.execute(
                insert.values(
                    id="job-classified-2",
                    title="Synthetic classified job two",
                    url="https://example.com/synthetic/classified-2",
                    source="test",
                    scraped_at=T2,
                    created_at=T2,
                    updated_at=T2,
                    employment_type="contract",
                    working_pattern="hybrid",
                    ir35_status="outside",
                    match_score=0.64,
                )
            )
            connection.execute(
                insert.values(
                    id="job-scored",
                    title="Synthetic scored job",
                    url="https://example.com/synthetic/scored",
                    source="test",
                    scraped_at=T3,
                    created_at=T3,
                    updated_at=T3,
                    employment_type="permanent",
                    match_score=0.9,
                )
            )
            connection.execute(
                insert.values(
                    id="job-unclassified",
                    title="Synthetic unclassified job",
                    url="https://example.com/synthetic/unclassified",
                    source="test",
                    scraped_at=T4,
                    created_at=T4,
                    updated_at=T4,
                    employment_type="unknown",
                    match_score=None,
                )
            )
            connection.execute(
                JobScore.__table__.insert().values(
                    id="score-scored",
                    job_id="job-scored",
                    overall_score=0.9,
                )
            )
    finally:
        engine.dispose()


def _rows(database: Path) -> dict[str, sqlite3.Row]:
    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT id, match_score, classified_at, updated_at, label_sources "
            "FROM job_postings"
        ).fetchall()
        return {row["id"]: row for row in rows}
    finally:
        connection.close()


def test_migration_round_trip_and_backfill(tmp_path: Path) -> None:
    scripts = _scripts()
    heads = scripts.get_heads()
    assert len(heads) == 1, heads

    matches = [
        revision
        for revision in scripts.walk_revisions()
        if (revision.doc or "").strip().lower() == REVISION_MESSAGE
    ]
    assert len(matches) == 1, f"expected one revision named {REVISION_MESSAGE!r}"
    revision = matches[0]
    assert revision.down_revision == PARENT_REVISION

    database = tmp_path / "label-provenance.db"
    engine = create_engine(f"sqlite:///{database}")
    Base.metadata.create_all(engine)
    engine.dispose()

    connection = sqlite3.connect(database)
    try:
        connection.execute("ALTER TABLE job_postings DROP COLUMN label_sources")
        connection.execute("ALTER TABLE job_postings DROP COLUMN classified_at")
        connection.commit()
        assert NEW_COLUMNS.isdisjoint(_columns(connection))
    finally:
        connection.close()

    _seed(database)
    _alembic(database, "stamp", PARENT_REVISION)
    _alembic(database, "upgrade", revision.revision)

    connection = sqlite3.connect(database)
    try:
        columns = _columns(connection)
        assert NEW_COLUMNS <= set(columns)
        for name in NEW_COLUMNS:
            assert columns[name][3] == 0, f"{name} must be nullable"
        backfilled = connection.execute(
            "SELECT count(*) FROM job_postings WHERE classified_at IS NOT NULL"
        ).fetchone()[0]
        assert backfilled == 2
    finally:
        connection.close()

    rows = _rows(database)
    first = rows["job-classified-1"]
    assert first["match_score"] is None
    assert first["classified_at"] == first["updated_at"]
    second = rows["job-classified-2"]
    assert second["match_score"] is None
    assert second["classified_at"] == second["updated_at"]
    scored = rows["job-scored"]
    assert scored["match_score"] == pytest.approx(0.9)
    assert scored["classified_at"] is None
    unclassified = rows["job-unclassified"]
    assert unclassified["match_score"] is None
    assert unclassified["classified_at"] is None

    _alembic(database, "downgrade", PARENT_REVISION)
    connection = sqlite3.connect(database)
    try:
        assert NEW_COLUMNS.isdisjoint(_columns(connection))
    finally:
        connection.close()

    _alembic(database, "upgrade", revision.revision)
    connection = sqlite3.connect(database)
    try:
        assert NEW_COLUMNS <= set(_columns(connection))
        second_pass = connection.execute(
            "SELECT count(*) FROM job_postings WHERE classified_at IS NOT NULL"
        ).fetchone()[0]
        assert second_pass == 0
    finally:
        connection.close()
    rows = _rows(database)
    assert rows["job-scored"]["match_score"] == pytest.approx(0.9)
    assert rows["job-classified-1"]["match_score"] is None
