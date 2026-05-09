"""Tests for the weekly digest enhancement (scripts/digest.py).

Uses Typer's CliRunner so no subprocess or live database is needed for most paths.
The stdout test hits the real (test) SQLite database via the same engine the app uses.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

from scripts.digest import _build_digest, cli


runner = CliRunner()


# ---------------------------------------------------------------------------
# Unit tests for _build_digest (pure function, no DB)
# ---------------------------------------------------------------------------

def _make_app(company: str, position: str, status: str, notes: str = ""):
    """Return a lightweight namespace that matches the Application field access."""
    from types import SimpleNamespace
    return SimpleNamespace(
        company=company,
        position=position,
        status=SimpleNamespace(value=status),
        applied_date=date.today(),
        notes=notes or None,
    )


def test_build_digest_contains_header():
    content = _build_digest([])
    assert "Job Application Digest" in content
    assert str(date.today().isoformat()) in content


def test_build_digest_shows_total():
    apps = [_make_app("Stripe", "Engineer", "applied")]
    content = _build_digest(apps)  # type: ignore[arg-type]
    assert "1" in content


def test_build_digest_groups_by_status():
    apps = [
        _make_app("A", "Dev", "applied"),
        _make_app("B", "PM", "offer"),
    ]
    content = _build_digest(apps)  # type: ignore[arg-type]
    assert "Applied" in content
    assert "Offer" in content


def test_build_digest_truncates_long_notes():
    long_note = "x" * 200
    apps = [_make_app("Co", "Role", "applied", long_note)]
    content = _build_digest(apps)  # type: ignore[arg-type]
    assert "..." in content


def test_build_digest_escapes_pipe_in_notes():
    apps = [_make_app("Co", "Role", "applied", "note | with | pipes")]
    content = _build_digest(apps)  # type: ignore[arg-type]
    assert "\\|" in content


# ---------------------------------------------------------------------------
# CLI tests via Typer CliRunner
# ---------------------------------------------------------------------------

def test_digest_stdout_exits_ok():
    result = runner.invoke(cli, ["--stdout"])
    assert result.exit_code == 0, result.output


def test_digest_stdout_contains_header():
    result = runner.invoke(cli, ["--stdout"])
    assert "Job Application Digest" in result.output


def test_digest_writes_file(tmp_path: Path):
    out = tmp_path / "digest.md"
    result = runner.invoke(cli, ["--output", str(out)])
    assert result.exit_code == 0
    assert out.exists()
    content = out.read_text(encoding="utf-8")
    assert "Job Application Digest" in content


def test_digest_file_path_creates_parent_dirs(tmp_path: Path):
    nested = tmp_path / "a" / "b" / "digest.md"
    result = runner.invoke(cli, ["--output", str(nested)])
    assert result.exit_code == 0
    assert nested.exists()
