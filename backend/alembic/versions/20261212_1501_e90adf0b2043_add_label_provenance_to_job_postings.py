"""add label provenance to job postings

Revision ID: e90adf0b2043
Revises: 6e209652647a
Create Date: 2026-12-12 15:01:28.064221+00:00

"""
from __future__ import annotations

import logging
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e90adf0b2043'
down_revision: Union[str, None] = '6e209652647a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

logger = logging.getLogger("alembic.runtime.migration")

# A score without a job_scores row was written by the old classifier, not the scorer.
_CLASSIFIER_SCORES = (
    "match_score IS NOT NULL AND NOT EXISTS ("
    "SELECT 1 FROM job_scores WHERE job_scores.job_id = job_postings.id)"
)


def upgrade() -> None:
    op.add_column(
        "job_postings",
        sa.Column("label_sources", sa.JSON(), nullable=True),
    )
    op.add_column(
        "job_postings",
        sa.Column("classified_at", sa.DateTime(), nullable=True),
    )

    bind = op.get_bind()
    bind.execute(
        sa.text(
            "UPDATE job_postings SET classified_at = updated_at "
            f"WHERE {_CLASSIFIER_SCORES}"
        )
    )
    cleared = bind.execute(
        sa.text(f"SELECT COUNT(*) FROM job_postings WHERE {_CLASSIFIER_SCORES}")
    ).scalar_one()
    bind.execute(
        sa.text(f"UPDATE job_postings SET match_score = NULL WHERE {_CLASSIFIER_SCORES}")
    )
    logger.info("L1-A: cleared %d classifier-written match_score values", cleared)


def downgrade() -> None:
    with op.batch_alter_table("job_postings") as batch_op:
        batch_op.drop_column("classified_at")
        batch_op.drop_column("label_sources")
