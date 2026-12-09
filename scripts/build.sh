#!/usr/bin/env bash
# Builds the deploy set in _site/ from an allow-list: only these files ever reach aleksitepponen.com.
# Anything else in the repo (scripts, workflows, README, dotfiles) stays out of the published site.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf _site && mkdir _site
shopt -s nullglob
for f in *.html CNAME robots.txt favicon.ico favicon.svg favicon.png apple-touch-icon.png; do
  [[ -f "$f" ]] && cp "$f" _site/
done
for d in css js images media; do
  [[ -d "$d" ]] || continue
  mkdir -p "_site/$d"
  for f in "$d"/*; do
    case "$(basename "$f")" in .*) continue;; esac
    [[ -f "$f" ]] && cp "$f" "_site/$d/"
  done
done
echo "build: _site/ ($(find _site -type f | wc -l | tr -d ' ') files, $(du -sh _site | cut -f1))"
