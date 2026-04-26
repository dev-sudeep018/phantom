"""Render a phantom Report as a self-contained HTML file."""

from __future__ import annotations

from datetime import datetime, timezone
from importlib import resources
from pathlib import Path

from jinja2 import Environment, BaseLoader, select_autoescape

from phantom.analyze import Report


def _load_template() -> str:
    return resources.files("phantom").joinpath("template.html").read_text(encoding="utf-8")


def _humanize_age(dt: datetime, now: datetime) -> str:
    delta = now - dt
    days = delta.days
    if days <= 0:
        hours = max(0, delta.seconds // 3600)
        if hours == 0:
            mins = max(1, delta.seconds // 60)
            return f"{mins}m ago"
        return f"{hours}h ago"
    if days < 30:
        return f"{days}d ago"
    if days < 365:
        return f"{days // 30}mo ago"
    return f"{days // 365}y ago"


def _bar(value: int, max_value: int, width: int = 24) -> str:
    if max_value <= 0:
        return ""
    filled = max(1, round((value / max_value) * width)) if value else 0
    return "█" * filled + "░" * (width - filled)


def _ascii_bar(value: int, max_value: int, width: int = 16) -> str:
    if max_value <= 0:
        return ""
    filled = max(1, round((value / max_value) * width)) if value else 0
    return "#" * filled + "-" * (width - filled)


def render_html(report: Report) -> str:
    env = Environment(loader=BaseLoader(), autoescape=select_autoescape(["html"]))
    env.filters["age"] = lambda dt: _humanize_age(dt, report.generated_at)
    env.filters["bar"] = _bar
    env.filters["isoformat"] = lambda dt: dt.replace(microsecond=0).isoformat()
    template = env.from_string(_load_template())

    max_churn = max((r.touch_count for r in report.churn), default=0)
    max_bedrock = max((r.days_since_touched for r in report.bedrock), default=0)

    return template.render(
        report=report,
        max_churn=max_churn,
        max_bedrock=max_bedrock,
        ghost_visible=report.ghosts[:50],
        ghost_overflow=max(0, len(report.ghosts) - 50),
        revert_visible=report.reverts[:25],
        revert_overflow=max(0, len(report.reverts) - 25),
    )


def render_terminal(report: Report) -> str:
    lines: list[str] = []
    lines.append("")
    lines.append(f"  phantom · {report.repo_name}")
    lines.append(f"  HEAD {report.head_sha[:12]}  {report.head_subject}")
    lines.append("")
    lines.append(
        f"  reachable={report.total_reachable_commits}   "
        f"ghosts={len(report.ghosts)}   "
        f"reverts={len(report.reverts)}   "
        f"branches={report.branches_active}"
    )
    lines.append("")
    if report.ghosts:
        lines.append("  ghost commits (abandoned, no longer reachable)")
        for g in report.ghosts[:10]:
            lines.append(f"    {g.short_sha}  {_humanize_age(g.date, report.generated_at):>8}  {g.subject[:70]}")
        if len(report.ghosts) > 10:
            lines.append(f"    … +{len(report.ghosts) - 10} more")
        lines.append("")
    if report.churn:
        lines.append("  churn — files most rewritten (doubt)")
        max_c = report.churn[0].touch_count
        for f in report.churn[:8]:
            lines.append(
                f"    {_ascii_bar(f.touch_count, max_c, 16)}  {f.touch_count:>4}  {f.path[:60]}"
            )
        lines.append("")
    if report.bedrock:
        lines.append("  bedrock — files quietest longest (conviction)")
        for f in report.bedrock[:8]:
            lines.append(f"    {f.days_since_touched:>5}d quiet  {f.path[:60]}")
        lines.append("")
    return "\n".join(lines)


def write_report(report: Report, out_path: Path) -> Path:
    html = render_html(report)
    out_path.write_text(html, encoding="utf-8")
    return out_path


def now_utc() -> datetime:  # pragma: no cover - convenience
    return datetime.now(tz=timezone.utc)
