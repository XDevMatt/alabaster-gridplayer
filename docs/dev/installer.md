# Building the Win64 installer

The Windows package is two files from one PyInstaller build: the portable zip, and an Inno Setup installer made from that portable tree. GitHub Actions builds both on a `windows-latest` runner (`.github/workflows/win64-installer.yml`) and uploads them as workflow artifacts. The workflow does not create a GitHub Release, a tag, or a PyPI publish.

Linux CI (`.github/workflows/test.yml`) runs Ruff, rumdl, and pytest. It does not run the player. There is no Docker image of Alabaster.

## What the installer does

- Per-user install. It does not ask for an administrator password. The default folder is `%LOCALAPPDATA%\Programs\GridPlayer Alabaster`.
- A Start menu group named `GridPlayer Alabaster`, with a shortcut to `Alabaster.exe` and an uninstall shortcut.
- An optional desktop icon. The checkbox starts cleared.
- Optional file associations. The checkbox starts cleared. When it is selected, Open with and Play with run `Alabaster.exe`. The registry names are `GridPlayerAlabaster`, under `HKCU`, and they do not replace upstream GridPlayer's ProgIDs or set an empty default type that would hide a machine-wide association.
- Uninstall removes the installed files, the Start menu entries, and the association keys the installer added. Settings under `%APPDATA%` are left in place.

It installs beside upstream GridPlayer. The installer id is `{5E9EFBF1-5CB1-4898-BF59-6CA87176891D}`. The folder name is `GridPlayer Alabaster`. The settings folder is `%APPDATA%\vzhd1701\GridPlayer-Alabaster`. Association keys use `GridPlayerAlabaster`, and the program file is `Alabaster.exe`.

`portable_data` is left out of the installer, so the installed app uses that settings folder. The portable zip still ships `portable_data`.

Publisher shown in the installer is XDevMatt. The build is unsigned.

## What is bundled

The installer and the portable zip include `Alabaster.exe`, the Python runtime, PyQt5, and libVLC 3.0.24. They also include the yt-dlp and Streamlink Python modules the app already uses to resolve links.

ffmpeg, ffprobe, `yt-dlp.exe`, and Deno are not in either package. A user who wants them installs them separately.

`BUILD.json` beside `Alabaster.exe` records:

| Field | Value |
| --- | --- |
| `version` | `__fork_version__` from `gridplayer/version.py`, the same text `Alabaster.exe --version` prints |
| `source_commit` | Full git commit of the build |
| `version_numeric` | Four numeric parts derived from `version` (`0.2beta_rc1` becomes `0.2.0.0`), used for the installer's binary version resource |

The packager writes the same version and commit to `gridplayer/BUILD.json` while it builds. That file is gitignored. The installer version resource copies them: the product text version is `version`, and the file description is `GridPlayer Alabaster <version> source_commit <commit>`.

The Windows file-version resource inside `Alabaster.exe` stays the numeric version the existing PyInstaller spec already writes (`__version__` in `gridplayer/version.py`). `--version` and `BUILD.json` carry the fork version.

## Build on Windows

Use Windows 10 or 11, 64-bit, with git, [uv](https://docs.astral.sh/uv/), Python 3.10, and [Inno Setup 6](https://jrsoftware.org/isdl.php). Download the official VLC 3.0.24 64-bit zip from `https://get.videolan.org/vlc/3.0.24/win64/vlc-3.0.24-win64.zip` and extract it. The folder that contains `libvlc.dll` is the `--vlc-dir` argument.

```powershell
uv sync --frozen --no-dev
uv pip install --python .venv\Scripts\python.exe pip pyinstaller==6.22.3
.\.venv\Scripts\python.exe scripts\windows\build_portable.py --vlc-dir C:\src\vlc-3.0.24
.\.venv\Scripts\python.exe scripts\windows\build_installer.py
```

That writes:

- `dist\GridPlayer-Alabaster-<short-commit>-win64-portable.zip` and a matching `.sha256` file
- `dist\GridPlayer-Alabaster-<version>-win64-install.exe`

PyInstaller is pinned to 6.22.3, the same pin as `scripts/pyinstaller/build_win.sh`.

`just build-win-package` still builds the older PyInstaller layout (selective VLC plugins, requirements file) and then calls `scripts/windows/build_installer.py --from-pyinstaller-dist`. The CI artifacts are the portable layout from `build_portable.py`, which copies the VLC plugin tree and writes `BUILD.json`, `version.txt`, and the source zip.

To repeat the CI check on a Windows machine:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\windows\smoke_installer.ps1 -Installer dist\GridPlayer-Alabaster-<version>-win64-install.exe
```

The script installs silently into the default per-user folder, checks the result, uninstalls, installs once more with the association task, uninstalls again, and removes only the canary files it created. Planting the Program Files and HKLM canaries needs an elevated shell. The installer itself does not.

## What the smoke test checks

`scripts/windows/smoke_installer.ps1` runs on the Windows runner after the installer is built.

1. It plants canary files and registry values under upstream GridPlayer names: `Program Files\GridPlayer`, `Program Files (x86)\GridPlayer`, `%LOCALAPPDATA%\Programs\GridPlayer`, `%APPDATA%\vzhd1701\GridPlayer`, `HKCU\Software\GridPlayer`, `HKCU\Software\Classes\Applications\GridPlayer.exe`, `HKCU\Software\Classes\GridPlayer.mp4`, and `HKLM\Software\GridPlayer`.
2. It installs with `/VERYSILENT` and the default directory.
3. It checks that `Alabaster.exe` is in `%LOCALAPPDATA%\Programs\GridPlayer Alabaster`, that `libVLC\libvlc.dll` is present, that `portable_data` is absent, and that `ffmpeg.exe`, `ffprobe.exe`, `yt-dlp.exe`, `deno.exe`, and `GridPlayer.exe` are absent.
4. It checks that the Start menu shortcut targets `Alabaster.exe`.
5. It runs `Alabaster.exe --version` and checks that the printed text contains the `version` field of the installed `BUILD.json`.
6. It checks that the installer file's version resource contains that version and `source_commit`.
7. It checks that the uninstall entry is under HKCU and absent from HKLM, and that the association keys were not written.
8. It uninstalls silently and checks that the install directory, the Start menu shortcut, and the uninstall key are gone.
9. It installs again with `/MERGETASKS=fileassoc`, checks that the `.mp4` and `.gpls` open commands run `Alabaster.exe` and do not run `GridPlayer.exe`, then uninstalls and checks that those keys are gone.
10. It checks that every canary is unchanged, then deletes the canaries it created.

Playback is not part of this check. `--version` loads the frozen app far enough to print the version and then exits.

## What still needs a person on a real Windows PC

The runner has no upstream GridPlayer product installed, and it does not play video. Still to do by hand, from the installer artifact on the workflow run:

- Run the installer window, not only the silent switch. Confirm the default folder and that the file-association checkbox starts cleared.
- Install upstream GridPlayer, then Alabaster. Confirm upstream's folder, Start menu entry, settings, and default file types stay as they were. Select the association checkbox and confirm Play with and Open with start Alabaster while upstream remains the default handler if it already was.
- Open a few local videos in a grid and confirm picture and sound.
- Launch Alabaster from the Start menu. Confirm settings are created in `%APPDATA%\vzhd1701\GridPlayer-Alabaster`.
- Uninstall from Settings, Apps. Confirm the program files are gone. The installer leaves the settings folder in place.
- Expect a SmartScreen warning. The executable is not signed.

Do not tag a release or attach these artifacts to a GitHub Release from this workflow.
