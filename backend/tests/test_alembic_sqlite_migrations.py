"""Verify Alembic migrations apply cleanly from base to head on SQLite."""

import os
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _run_alembic(db_url: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "DATABASE_URL": db_url, "PYTHONPATH": str(BACKEND_DIR)}
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
    )


def test_sqlite_upgrade_head_and_downgrade_player_value_pk(tmp_path: Path) -> None:
    db_path = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{db_path.as_posix()}"

    up = _run_alembic(db_url, "upgrade", "head")
    assert up.returncode == 0, f"alembic upgrade head failed:\n{up.stdout}\n{up.stderr}"

    # Verify downgrade and re-upgrade across d77ee9e7a03c (player_value PK change)
    down = _run_alembic(db_url, "downgrade", "ef313b50121e")
    assert down.returncode == 0, f"alembic downgrade failed:\n{down.stdout}\n{down.stderr}"

    reup = _run_alembic(db_url, "upgrade", "head")
    assert reup.returncode == 0, f"alembic re-upgrade failed:\n{reup.stdout}\n{reup.stderr}"
