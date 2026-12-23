"""Establish the Slice 0 migration chain without business tables.

The catalogue migration is intentionally deferred to Slice 1. This revision is
an immutable, no-op baseline used to verify Alembic connectivity and upgrade
discipline from a clean database.
"""

from typing import Sequence, Union


revision: str = "0000_slice0_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
