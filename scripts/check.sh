#!/usr/bin/env bash
# The one quality gate: local hooks and CI both run this. Green = safe to merge (and to deploy).
set -euo pipefail
cd "$(dirname "$0")/.."
echo "▸ html-validate"
npx --yes html-validate@9.4.1 --config .htmlvalidate.json ./*.html
echo "▸ build deploy set"
./scripts/build.sh
echo "▸ site rules"
python3 -I scripts/check_site.py
echo "✓ check.sh green"
