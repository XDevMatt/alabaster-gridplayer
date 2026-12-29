# Release checklist

Steps from the `gridplayer/BUILD.json` version bump to the git tag.
Only the maintainer (XDevMatt) approves merging, tagging and releasing.
An agent may prepare a branch and a pull request. It does not merge, tag
or publish a release.

[`docs/RELEASE-CHECKLIST.md`](../RELEASE-CHECKLIST.md) is a snapshot of
remaining 0.2beta work. Use that file for those open items. This page is
the repeatable path for a later tag.

The current prerelease tags are `v0.2beta_rc1` and `v0.2beta_rc2`. Each
tag name is `v` plus the release label. The published artifact so far is
the Windows portable zip
`GridPlayer-Alabaster-<commit>-win64-portable.zip`.

## Who decides

The maintainer (XDevMatt) is the only person who approves:

- merging a pull request to `main`
- bumping the release label for a tag
- creating or pushing a tag
- publishing a GitHub release

Wait for that approval in the maintainer's own words before any of those
steps.

## Version labels

Two version strings live in the tree. They are not the same field.

| Label | Where | What reads it |
| --- | --- | --- |
| Fork release label | `gridplayer/BUILD.json` `version` | About, `--version`, the startup log, `NOTICE` "Fork version", and the portable zip `BUILD.json` |
| Upstream base | `gridplayer/version.py` `__version__` (`0.5.5`) and `pyproject.toml` `version` | `scripts/init_app_vars.sh`, the Inno installer, Windows file version, `just stamp-dev-version` |

A release bump starts in `gridplayer/BUILD.json`. `gridplayer/version.py`
loads that field as `__fork_version__`. About, `--version` and the
startup log read it from there.

`tests/test_about_dialog.py` asserts that the checked-in `BUILD.json`
`version` is the current label. After a bump, update that assertion in
the same change, or `uv run pytest` fails.

`just stamp-dev-version` rewrites `__version__` in `version.py` to
`X.Y.Z.dev.<short sha>`. That recipe is for a CI dev snapshot. Leave it
alone on a release commit.

`just release` and `just release-dry` run `commit-and-tag-version`, which
is not a project dependency and does not read `BUILD.json`. Do not use
those recipes for an Alabaster tag.

## 1. Bump the release label

On a branch from `main`:

1. Set `version` in `gridplayer/BUILD.json` to the new label.
2. Set `NOTICE` "Fork version" to the same string.
3. Update the pinned label in `tests/test_about_dialog.py`.
4. Move the `CHANGELOG.md` `[Unreleased]` notes into a section named for
   the new label, and point the `[Unreleased]` compare link at the new
   tag name.
5. Confirm the label the program will show:

```bash
uv sync
uv run python -c "import json; from pathlib import Path; print(json.loads(Path('gridplayer/BUILD.json').read_text(encoding='utf-8'))['version'])"
uv run gridplayer --version
```

`--version` prints `GridPlayer Alabaster` and the `BUILD.json` label.

Open a pull request against `main`. The maintainer (XDevMatt) approves
the merge.

## 2. Lint and tests

CI is `.github/workflows/test.yml`. It runs on pull requests. Run the
same checks on the release commit after `uv sync`:

```bash
uv run ruff check .
uv run ruff format --check .
uv run rumdl check .
uv run python tests/test_repo_guardrails.py
uv run pytest
uv run pytest -m real_app
```

`just test-real-app` is the same `real_app` run. CI uses the locked
forms: `uv run --locked pytest` and
`uv run --locked pytest -m real_app`.

The default `uv run pytest` leaves `real_app` out (`pyproject.toml`
`addopts = "-m 'not real_app'"`). A release needs both runs.

`tests/test_repo_guardrails.py` fails if the tree bundles ffmpeg,
ffprobe, the yt-dlp program or Deno, commits a personal home path, or
adds `pytest.mark.skip` / `skipif` / `xfail` without an allowlist entry.
Do not add skips, `xfail`, retries, or loosened checks to make a run
pass.

`.github/workflows/build.yml` is a reusable workflow (`workflow_call`).
It is not started by a tag. Its "Get version" step reads `__version__`
from `version.py`, which stays the upstream base `0.5.5`.

## 3. Build the Windows portable

Alabaster ships Windows 10 and 11, 64-bit. Build the portable on Windows
from the merged release commit.

`scripts/windows/build_portable.py` is the script that matches the
published zips. It needs a Windows Python with the project dependencies
and PyInstaller, and a VLC directory that contains `libvlc.dll`:

```bash
uv run python scripts/windows/build_portable.py --vlc-dir <VLC_DIR>
```

It writes `dist/GridPlayer-Alabaster-<commit>-win64-portable.zip` and a
matching `.zip.sha256` file. The zip holds `GridPlayer-Alabaster-portable`
with `Alabaster.exe`, bundled `libVLC`, `LICENSE`, `NOTICE`,
`version.txt` and a `BUILD.json` whose `version` is the fork label and
whose `source_commit` is the commit that was built.

Check the zip hash against that `.sha256` file (`sha256sum` on Linux).

`just build-win-package` runs `scripts/pyinstaller/build_win.sh` and
`scripts/windows/build_packages.sh`. Those recipes name files from
`version.py` `__version__` (`GridPlayer-0.5.5-win64-install` and
`GridPlayer-0.5.5-win64-portable.zip`). The installer and that zip are
not released yet. See [Building from source](../building.md).

`packaging/chocolatey/README.md` is the Chocolatey notes. That package is
unpublished. Do not run `just build-win-chocolatey`: that recipe is
upstream's `scripts/chocolatey/build.sh`.

The tree has no PyPI release workflow. Do not publish this fork as
`gridplayer`.

## 4. Hand-test gate

This gate must pass on Windows 10 or 11, 64-bit, before anyone tags.
Use the portable zip built from the release commit. Automated tests do
not replace it.

1. Check the zip SHA256 against the `.sha256` file from the build.
2. Unzip into a new folder. Run
   `GridPlayer-Alabaster-portable\Alabaster.exe`.
3. Confirm About and `Alabaster.exe --version` show the new
   `BUILD.json` label.
4. Confirm `version.txt` names the release commit, and the zip
   `BUILD.json` `version` and `source_commit` match that label and
   commit.
5. Confirm `libVLC` is in the folder, and that `ffmpeg`, `ffprobe`,
   the yt-dlp program and Deno are not bundled.
6. Play local video files in a grid. Press Next and Previous. Drop a
   folder and confirm cells open.
7. Confirm settings stay in `portable_data` beside `Alabaster.exe`.
8. If upstream GridPlayer is installed, start both. Alabaster uses the
   `GridPlayer-Alabaster` settings folder and the
   `gridplayer-alabaster-fileopen` pipe, and leaves upstream's files
   alone.

If any step fails, stop. Fix the failure on a new pull request, rebuild
from the new commit, and run this gate again. Do not tag a failed build.

## 5. Tag

Tag only after:

- the release-label pull request is merged to `main` with the
  maintainer's approval
- lint and both test runs passed on that commit
- the Windows portable was built from that commit
- the hand-test gate passed

The maintainer (XDevMatt) creates the tag. The name is `v` plus the
`BUILD.json` label, matching `v0.2beta_rc2`:

```bash
git fetch origin main
git checkout main
git pull origin main
git rev-parse HEAD
git tag v<BUILD.json version>
git tag -l
```

Push the tag only when the maintainer says to. Publishing the GitHub
release, with the portable zip and its `.sha256` file, is a separate
step and also needs that approval.

After the tag is published, user-facing pages that name the current
release (`README.md`, `docs/install.md`, `docs/quick-start.md` and the
same links elsewhere) can be updated in a follow-up pull request.
