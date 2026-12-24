"""Run deployment migrations and seeding before starting the web process."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def run(command: list[str]) -> None:
    subprocess.run(command, cwd=BACKEND_ROOT, check=True)


def main() -> None:
    # Both operations are safe to retry: Alembic is incremental and the seed
    # script upserts the canonical catalogue by its original IDs.
    run([sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"])
    run([sys.executable, "-m", "scripts.seed"])

    os.execv(sys.executable, [sys.executable, "run_server.py"])


if __name__ == "__main__":
    main()
