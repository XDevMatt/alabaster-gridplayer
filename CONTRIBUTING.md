# Contributing

Thanks for considering a contribution to **GridPlayer Alabaster**, a
Windows-only fork of [GridPlayer](https://github.com/vzhd1701/gridplayer)
by Vlad (vzhd1701). Please open issues and pull requests on
[this repository](https://github.com/XDevMatt/alabaster-gridplayer), not
upstream.

Alabaster supports **Windows 10 and 11 (64-bit)** only. The source still
contains upstream's macOS and Linux packaging; those are untested here. If
you need a maintained macOS or Linux build, use
[upstream GridPlayer](https://github.com/vzhd1701/gridplayer).

## Setup

Dependencies:

- [uv](https://docs.astral.sh/uv/)
- [VLC](https://www.videolan.org/) 64-bit 3.0 (packaged builds bundle it;
  a source checkout needs a local install)
- (Optional) [Just](https://github.com/casey/just) for the build recipes
- (Optional) [Deno](https://github.com/yt-dlp/yt-dlp/wiki/EJS) for YouTube's
  JavaScript challenge

## Dev install and run

```bash
git clone https://github.com/XDevMatt/alabaster-gridplayer.git
cd alabaster-gridplayer
uv sync
uv run gridplayer
```

On Windows you can also start `.\.venv\Scripts\gridplayer.exe`. See
[Building from source](docs/building.md).

## Lint

CI runs these checks (see `.github/workflows/test.yml`). Run them locally
after `uv sync`:

```bash
uv run ruff check .
uv run ruff format --check .
uv run rumdl check .
```

`.pre-commit-config.yaml` runs the same tools on commit: `ruff format`,
`ruff check`, and `rumdl fmt`.

## Tests

```bash
uv run pytest
```

The default run skips `real_app` tests (those drive the real player with VLC).
`pyproject.toml` sets that with `addopts = "-m 'not real_app'"`. A later
`-m` on the command line selects those tests instead:

```bash
uv run pytest -m real_app
```

CI runs `uv run --locked pytest` and `uv run --locked pytest -m real_app`.

`tests/test_repo_guardrails.py` is part of that run. It fails if a change
bundles ffmpeg, ffprobe, the yt-dlp program or Deno, commits a personal
home path, or adds `pytest.mark.skip` / `skipif` / `xfail` without an
entry on the audited allowlist in that file.

## Branches and pull requests

Work on a branch. Open a pull request against `main`. Keep the pull
request small and focused.

Do not merge, tag, or release without the maintainer's explicit OK.

The steps from a `gridplayer/BUILD.json` version bump to the tag,
including the hand-test gate, are in
[the release checklist](docs/dev/release-checklist.md).

## No regressions

A change must not break existing behavior. Lint and the full test suite
must pass. Do not add skips, `xfail`, retries, or loosened checks to make
a run pass.

## Local Windows package

The starting point is `just build-win-package`. A tested, step-by-step
Windows package recipe is not written yet; see
[Building from source](docs/building.md).

## License

Contributions are under the GNU General Public License version 3 or later,
the same as the project. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
