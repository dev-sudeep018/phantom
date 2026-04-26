"""phantom command line interface."""

from __future__ import annotations

import argparse
import sys
import webbrowser
from pathlib import Path

from phantom import __version__
from phantom.analyze import GitError, analyze
from phantom.render import render_terminal, write_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="phantom",
        description="Render the negative space of a git repository — what was almost built.",
    )
    parser.add_argument(
        "repo",
        nargs="?",
        default=".",
        help="path to a git working tree (default: current directory)",
    )
    parser.add_argument(
        "-o",
        "--output",
        default="phantom-report.html",
        help="output HTML file (default: phantom-report.html)",
    )
    parser.add_argument(
        "--no-html",
        action="store_true",
        help="skip writing HTML, terminal output only",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="open the HTML report in a browser when finished",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"phantom {__version__}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    try:  # ensure block / unicode chars survive on Windows terminals
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    args = build_parser().parse_args(argv)
    repo = Path(args.repo)
    try:
        report = analyze(repo)
    except GitError as err:
        print(f"phantom: {err}", file=sys.stderr)
        return 2

    print(render_terminal(report))

    if not args.no_html:
        out_path = Path(args.output).resolve()
        write_report(report, out_path)
        print(f"  → wrote {out_path}")
        if args.open:
            webbrowser.open(out_path.as_uri())
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
