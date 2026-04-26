#!/usr/bin/env bash
# Run phantom on any git repository you point it at.
# Usage: ./run_on_repo.sh /path/to/repo [output.html]
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "usage: $0 <git-repo-path> [output.html]" >&2
  exit 64
fi

REPO=$1
OUT=${2:-"phantom-$(basename "$REPO").html"}

cd "$(dirname "$0")/.."
python -m phantom "$REPO" --output "$OUT" --open
