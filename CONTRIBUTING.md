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

## Tests

```bash
uv run pytest
```

The default run skips `real_app` tests (those drive the real player with VLC).

## Local Windows package

The Win64 portable zip and the Inno Setup installer are built on a Windows
machine or by the `win64-installer` GitHub Actions workflow. The steps,
what the smoke test checks, and what still needs a hand test are in
[Building the installer](docs/dev/installer.md). `just build-win-package`
remains the older PyInstaller layout.

## License

Contributions are under the GNU General Public License version 3 or later,
the same as the project. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
