# aleksitepponen.com

Static personal portfolio, published with GitHub Pages.

- `./scripts/check.sh` — the quality gate (HTML validation, links, site rules, deploy allow-list). CI runs the same.
- `python3 -m http.server 8000` — local preview.
- Deploy: the manual `deploy` workflow publishes only the files listed in `scripts/build.sh`.

After cloning: `git config core.hooksPath .githooks` (the pre-push hook refuses pushes to main; changes go through PRs).
