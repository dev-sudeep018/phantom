#!/usr/bin/env bash
# Run phantom on the phantom repository itself.
set -euo pipefail
cd "$(dirname "$0")/.."
python -m phantom . --open
