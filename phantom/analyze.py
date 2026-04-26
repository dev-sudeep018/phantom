"""Extract the negative space of a git repository.

Reads only what git already tracks: reflog, dangling objects, log history.
No remote calls, no external services. Pure local read-only analysis.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

REVERTS_RE = re.compile(r"This reverts commit ([0-9a-f]{7,40})")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


@dataclass
class GhostCommit:
    sha: str
    short_sha: str
    author: str
    date: datetime
    subject: str
    body: str = ""
    parent_reachable: bool = False


@dataclass
class FileRecord:
    path: str
    touch_count: int
    last_touched: datetime
    first_touched: datetime
    days_since_touched: int
    days_alive: int


@dataclass
class Revert:
    sha: str
    short_sha: str
    date: datetime
    subject: str
    reverted_sha: str | None
    reverted_subject: str | None


@dataclass
class Report:
    repo_path: str
    repo_name: str
    head_sha: str
    head_subject: str
    head_date: datetime
    total_reachable_commits: int
    total_known_commits: int
    generated_at: datetime
    ghosts: list[GhostCommit] = field(default_factory=list)
    reverts: list[Revert] = field(default_factory=list)
    churn: list[FileRecord] = field(default_factory=list)
    bedrock: list[FileRecord] = field(default_factory=list)
    branches_active: int = 0
    deleted_branch_count: int = 0


class GitError(RuntimeError):
    pass


def _run(repo: Path, *args: str, check: bool = True) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and proc.returncode != 0:
        raise GitError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout


def _ts(value: str) -> datetime:
    return datetime.fromtimestamp(int(value), tz=timezone.utc)


def is_git_repo(repo: Path) -> bool:
    try:
        out = _run(repo, "rev-parse", "--is-inside-work-tree", check=False)
        return out.strip() == "true"
    except FileNotFoundError as exc:  # pragma: no cover - missing git binary
        raise GitError("git binary not found in PATH") from exc


def head_info(repo: Path) -> tuple[str, str, datetime]:
    out = _run(repo, "log", "-1", "--format=%H%x1f%s%x1f%at", "HEAD")
    sha, subject, ts = out.strip().split("\x1f", 2)
    return sha, subject, _ts(ts)


def reachable_shas(repo: Path) -> set[str]:
    out = _run(repo, "rev-list", "--all")
    return {line.strip() for line in out.splitlines() if SHA_RE.match(line.strip())}


def reflog_shas(repo: Path) -> set[str]:
    out = _run(repo, "log", "-g", "--all", "--format=%H", check=False)
    return {line.strip() for line in out.splitlines() if SHA_RE.match(line.strip())}


def dangling_shas(repo: Path) -> set[str]:
    out = _run(repo, "fsck", "--lost-found", "--no-reflogs", "--unreachable", check=False)
    found = set()
    for line in out.splitlines():
        parts = line.strip().split()
        if len(parts) >= 3 and parts[0] in {"dangling", "unreachable"} and parts[1] == "commit":
            sha = parts[2]
            if SHA_RE.match(sha):
                found.add(sha)
    return found


def fetch_commit(repo: Path, sha: str) -> GhostCommit | None:
    out = _run(
        repo,
        "log",
        "-1",
        "--format=%H%x1f%h%x1f%an%x1f%at%x1f%P%x1f%s%x1f%b%x1e",
        sha,
        check=False,
    )
    if not out.strip():
        return None
    record = out.split("\x1e", 1)[0]
    parts = record.split("\x1f")
    if len(parts) < 7:
        return None
    full, short, author, ts, parents, subject, body = parts[:7]
    return GhostCommit(
        sha=full,
        short_sha=short,
        author=author,
        date=_ts(ts),
        subject=subject.strip(),
        body=body.strip(),
        parent_reachable=False,
    )


def find_ghosts(repo: Path, reachable: set[str]) -> list[GhostCommit]:
    pool = (reflog_shas(repo) | dangling_shas(repo)) - reachable
    ghosts: list[GhostCommit] = []
    for sha in pool:
        commit = fetch_commit(repo, sha)
        if commit is None:
            continue
        ghosts.append(commit)
    parents_out = _run(repo, "log", "-g", "--all", "--format=%H %P", check=False)
    parent_map: dict[str, list[str]] = {}
    for line in parents_out.splitlines():
        toks = line.strip().split()
        if not toks:
            continue
        parent_map[toks[0]] = toks[1:]
    for ghost in ghosts:
        parents = parent_map.get(ghost.sha, [])
        ghost.parent_reachable = any(p in reachable for p in parents)
    ghosts.sort(key=lambda g: g.date, reverse=True)
    return ghosts


def find_reverts(repo: Path) -> list[Revert]:
    out = _run(
        repo,
        "log",
        "--all",
        "--grep=^Revert ",
        "--format=%H%x1f%h%x1f%at%x1f%s%x1f%b%x1e",
        check=False,
    )
    reverts: list[Revert] = []
    for record in out.split("\x1e"):
        record = record.strip("\n")
        if not record.strip():
            continue
        parts = record.split("\x1f")
        if len(parts) < 5:
            continue
        full, short, ts, subject, body = parts[:5]
        match = REVERTS_RE.search(body)
        reverted_sha = match.group(1) if match else None
        reverted_subject = None
        if reverted_sha:
            try:
                rev_subj = _run(
                    repo, "log", "-1", "--format=%s", reverted_sha, check=False
                ).strip()
                reverted_subject = rev_subj or None
            except GitError:
                reverted_subject = None
        reverts.append(
            Revert(
                sha=full,
                short_sha=short,
                date=_ts(ts),
                subject=subject.strip(),
                reverted_sha=reverted_sha,
                reverted_subject=reverted_subject,
            )
        )
    reverts.sort(key=lambda r: r.date, reverse=True)
    return reverts


def collect_file_history(repo: Path) -> dict[str, list[tuple[str, int]]]:
    out = _run(
        repo,
        "log",
        "--all",
        "--name-only",
        "--format=COMMIT%x1f%H%x1f%at",
        "--no-merges",
        check=False,
    )
    history: dict[str, list[tuple[str, int]]] = {}
    cur_sha = ""
    cur_ts = 0
    for line in out.splitlines():
        if not line:
            continue
        if line.startswith("COMMIT\x1f"):
            _, sha, ts = line.split("\x1f", 2)
            cur_sha = sha
            cur_ts = int(ts)
            continue
        history.setdefault(line, []).append((cur_sha, cur_ts))
    return history


def churn_and_bedrock(
    repo: Path,
    history: dict[str, list[tuple[str, int]]],
    now: datetime,
    top_n: int = 25,
) -> tuple[list[FileRecord], list[FileRecord]]:
    tracked = {
        line.strip()
        for line in _run(repo, "ls-files", check=False).splitlines()
        if line.strip()
    }
    records: list[FileRecord] = []
    for path, touches in history.items():
        if path not in tracked:
            continue
        if not touches:
            continue
        timestamps = [ts for _, ts in touches]
        last = max(timestamps)
        first = min(timestamps)
        last_dt = datetime.fromtimestamp(last, tz=timezone.utc)
        first_dt = datetime.fromtimestamp(first, tz=timezone.utc)
        records.append(
            FileRecord(
                path=path,
                touch_count=len(touches),
                last_touched=last_dt,
                first_touched=first_dt,
                days_since_touched=max(0, (now - last_dt).days),
                days_alive=max(1, (now - first_dt).days),
            )
        )
    churn = sorted(records, key=lambda r: (-r.touch_count, -r.days_alive))[:top_n]
    bedrock = sorted(records, key=lambda r: (-r.days_since_touched, r.touch_count))[:top_n]
    return churn, bedrock


def count_branches(repo: Path) -> tuple[int, int]:
    active_out = _run(repo, "branch", "--list", "--format=%(refname:short)", check=False)
    active = sum(1 for line in active_out.splitlines() if line.strip())
    deleted_pattern = re.compile(r"\bbranch:\s+(?:Created from|deleted)\b", re.IGNORECASE)
    reflog_out = _run(repo, "reflog", "--all", check=False)
    deleted_count = 0
    seen_branches: set[str] = set()
    branch_create_re = re.compile(r"branch:\s+Created from", re.IGNORECASE)
    for line in reflog_out.splitlines():
        if branch_create_re.search(line):
            tokens = line.split()
            if tokens:
                seen_branches.add(tokens[0])
    return active, max(0, len(seen_branches) - active) if seen_branches else 0


def analyze(repo: Path) -> Report:
    repo = repo.resolve()
    if not is_git_repo(repo):
        raise GitError(f"{repo} is not a git working tree")
    now = datetime.now(tz=timezone.utc)
    head_sha, head_subject, head_date = head_info(repo)
    reachable = reachable_shas(repo)
    ghosts = find_ghosts(repo, reachable)
    reverts = find_reverts(repo)
    history = collect_file_history(repo)
    churn, bedrock = churn_and_bedrock(repo, history, now)
    active_branches, deleted_branches = count_branches(repo)
    total_known = len(reachable | {g.sha for g in ghosts})
    return Report(
        repo_path=str(repo),
        repo_name=repo.name,
        head_sha=head_sha,
        head_subject=head_subject,
        head_date=head_date,
        total_reachable_commits=len(reachable),
        total_known_commits=total_known,
        generated_at=now,
        ghosts=ghosts,
        reverts=reverts,
        churn=churn,
        bedrock=bedrock,
        branches_active=active_branches,
        deleted_branch_count=deleted_branches,
    )
