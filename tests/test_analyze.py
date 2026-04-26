"""End-to-end test: build a tiny repo with a real ghost, then analyze it."""

from __future__ import annotations

import os
import subprocess
import textwrap
from datetime import datetime, timezone
from pathlib import Path

import pytest

from phantom.analyze import analyze
from phantom.render import render_html, render_terminal


def _git(repo: Path, *args: str) -> str:
    env = os.environ.copy()
    env.update(
        {
            "GIT_AUTHOR_NAME": "Test Author",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test Author",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
    )
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    return proc.stdout


@pytest.fixture
def repo_with_ghost(tmp_path: Path) -> Path:
    repo = tmp_path / "demo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "commit.gpgsign", "false")
    _git(repo, "config", "user.name", "Test Author")
    _git(repo, "config", "user.email", "test@example.com")

    (repo / "main.txt").write_text("hello\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "initial")

    _git(repo, "checkout", "-q", "-b", "experiment")
    (repo / "experiment.txt").write_text("trying something\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "experiment: try the wild idea")

    _git(repo, "checkout", "-q", "main")
    _git(repo, "branch", "-q", "-D", "experiment")  # ghosts the experiment commit

    (repo / "main.txt").write_text("hello world\n")
    _git(repo, "commit", "-q", "-am", "follow up")

    (repo / "main.txt").write_text("hello world!\n")
    _git(repo, "commit", "-q", "-am", "to be reverted")
    revert_target = _git(repo, "rev-parse", "HEAD").strip()
    _git(repo, "revert", "--no-edit", revert_target)

    for i in range(3):
        (repo / "main.txt").write_text(f"hello world v{i}\n")
        _git(repo, "commit", "-q", "-am", f"churn {i}")

    return repo


def test_analyze_finds_ghost_and_revert(repo_with_ghost: Path) -> None:
    report = analyze(repo_with_ghost)
    assert report.total_reachable_commits >= 6
    assert any("wild idea" in g.subject for g in report.ghosts), (
        f"expected ghost commit from deleted branch, got: {[g.subject for g in report.ghosts]}"
    )
    assert any("Revert" in r.subject for r in report.reverts), (
        f"expected revert, got: {[r.subject for r in report.reverts]}"
    )
    churn_paths = {f.path for f in report.churn}
    assert "main.txt" in churn_paths


def test_render_terminal_runs(repo_with_ghost: Path) -> None:
    report = analyze(repo_with_ghost)
    out = render_terminal(report)
    assert "phantom" in out
    assert "ghost commits" in out


def test_render_html_runs(repo_with_ghost: Path) -> None:
    report = analyze(repo_with_ghost)
    html = render_html(report)
    assert "<html" in html
    assert "phantom" in html
    assert "wild idea" in html
