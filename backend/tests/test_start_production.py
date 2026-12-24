import sys

from scripts import start_production


def test_startup_runs_seed_as_a_module(monkeypatch) -> None:
    commands: list[list[str]] = []
    exec_calls: list[tuple[str, list[str]]] = []

    monkeypatch.setattr(start_production, "run", commands.append)
    monkeypatch.setattr(
        start_production.os,
        "execv",
        lambda executable, arguments: exec_calls.append((executable, arguments)),
    )

    start_production.main()

    assert commands == [
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"],
        [sys.executable, "-m", "scripts.seed"],
    ]
    assert exec_calls == [(sys.executable, [sys.executable, "run_server.py"])]


def test_startup_subprocesses_use_backend_root(monkeypatch) -> None:
    observed: dict[str, object] = {}

    def fake_run(command, *, cwd, check):
        observed.update(command=command, cwd=cwd, check=check)

    monkeypatch.setattr(start_production.subprocess, "run", fake_run)

    start_production.run([sys.executable, "-m", "scripts.seed"])

    assert observed == {
        "command": [sys.executable, "-m", "scripts.seed"],
        "cwd": start_production.BACKEND_ROOT,
        "check": True,
    }
