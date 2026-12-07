# Building from source

## Requirements

- [uv](https://docs.astral.sh/uv/) (the project uses the `uv_build` backend and `uv.lock`)
- Python 3.10 or newer
- [VLC](https://www.videolan.org/)
- Optional: [just](https://github.com/casey/just) for the build recipes
- Builds bundle VLC only. Deno, the yt-dlp program and ffmpeg/ffprobe
  are not bundled; see [Requirements](quick-start.md#requirements).

## Run from source

```bash
uv sync
uv run gridplayer
```

On Windows you can also start `.\.venv\Scripts\gridplayer.exe`.

## Packages

The `justfile` has the build recipes, for example:

| Recipe | Builds |
| --- | --- |
| `just build` | wheel and sdist (`uv build`) |
| `just build-win-package` | Older Windows PyInstaller layout, then the installer |
| `scripts/windows/build_portable.py` then `build_installer.py` | Win64 portable zip and the Inno Setup installer CI publishes as artifacts |
| `just build-linux-appimage` | Linux AppImage |
| `just build-macos-package` | macOS DMG (x86_64) |

See `CONTRIBUTING.md` for the extra tools each one needs.

The step-by-step Win64 portable and installer build, and what the Windows
smoke test covers, is [Building the installer](dev/installer.md).

## Docs

This site uses MkDocs Material. It is not a project dependency; install it in
a separate environment:

```bash
python -m venv /tmp/mkdocs-venv
/tmp/mkdocs-venv/bin/pip install mkdocs-material
/tmp/mkdocs-venv/bin/mkdocs serve
```

The hotkeys page is generated: `python tools/gen_hotkeys_md.py`.
