#!/usr/bin/env bash
# Builds the deploy set in _site/ from an allow-list (path + extension): only these files ever reach
# aleksitepponen.com. Everything else in the repo (scripts, workflows, README, notes, dotfiles) stays out.
# Keep in step with DEPLOY_OK in scripts/check_site.py, which re-checks the result.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf _site && mkdir _site
shopt -s nullglob   # case-sensitive: file names must be lowercase (check_site.py enforces)
copy() { [[ -f "$1" && ! -L "$1" ]] && { mkdir -p "_site/$(dirname "$1")"; cp "$1" "_site/$1"; }; return 0; }
for f in *.html CNAME robots.txt favicon.ico favicon.svg favicon.png apple-touch-icon.png; do copy "$f"; done
for f in css/*.css; do copy "$f"; done
for f in js/*.js; do copy "$f"; done
for f in images/*.{jpg,jpeg,png,webp,svg}; do copy "$f"; done
for f in media/*.{mp4,webm,jpg,jpeg,png,webp,vtt}; do copy "$f"; done
echo "build: _site/ ($(find _site -type f | wc -l | tr -d ' ') files, $(du -sh _site | cut -f1))"
