---
description: Workspace Git branching (dev-first) and single-core build verification rules for jw-ai-plugins.
---

# jw-ai-plugins Workspace Rules

## 1. Git Branch Discipline (`dev` First & Protected `main`)
- **Default Development Branch**: Before making edits or creating commits, check `git branch --show-current` and ensure you are working on the `dev` branch (`git checkout dev`). `origin/dev` enforces non-fast-forward and deletion protection (never `git push --force`).
- **No Direct Pushes to `main` (PR + CI Required)**: Commit and push ongoing changes to `dev` (`git push origin dev`). Never commit or push directly to `main` (`origin/main` is protected by a GitHub Ruleset requiring a Pull Request and passing `test (3.10)` / `test (3.12)` CI checks).
- **Release / Align `main` Workflow**: Only when the user explicitly asks to release or align `main`:
  1. Ensure `dev` is pushed (`git push origin dev`).
  2. Open a PR via `gh pr create --base main --head dev --title "<release title>" --body "<notes>"`, wait for CI checks (`gh pr checks <num> --watch`), and merge with `gh pr merge <num> --merge` (do not use `--squash` or `--rebase`, so `dev` commit SHAs are preserved).
  3. Re-align local `main` and fast-forward `dev` to the merged `origin/main` commit so both branches point to the exact same SHA:
     `git fetch origin && git checkout main && git merge --ff-only origin/main && git checkout dev && git merge --ff-only origin/main && git push origin dev`

## 2. Single-Source Core & 20-Target Sync
- **Edit Only Source Files**: Never manually edit generated plugin directories (`gzdc-sdlc-*`), `.claude-plugin/marketplace.json`, or `.agents/plugins/marketplace.json`. Make all changes in `core/gzdc-sdlc/` or `scripts/build_targets.py`.
- **Mandatory Pre-Commit Verification**: After modifying `core/gzdc-sdlc/` or `scripts/build_targets.py`, always rebuild and verify before committing:
  1. `python3 scripts/build_targets.py`
  2. `python3 scripts/build_targets.py --check`
  3. `python3 -m unittest discover -s tests -v`
