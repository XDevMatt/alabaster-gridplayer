# Security review, 7 December 2026

Independent pass before the next public Windows portable release.
Scope is the tree on this branch: locked runtime dependencies, Bandit on
`gridplayer/`, gitleaks over the full git history, the libVLC pin, and a
manual read of the instance pipe, playlist parser, URL resolution,
subprocess calls, network clients, and file-association / command-line
handling.

Playback behavior was left alone except for narrow guards: stream probes
no longer open `file://` or follow a redirect off http, a playlist
user-agent or referrer cannot carry a newline, and a playlist or list
entry on another computer is dropped instead of opened. A drive letter
mapped to a share still plays. There is no switch that puts UNC entries
back. That trade-off is also in `docs/KNOWN-LIMITATIONS.md`.

## Tools

| Tool | Version | What it covered |
| --- | --- | --- |
| pip-audit | 2.10.1 | `uv export --frozen --no-dev` from `uv.lock`, plus `pyinstaller==6.22.3` |
| bandit | 1.9.4 | `gridplayer/` (80,639 lines). Every rule left on |
| gitleaks | 8.30.1 | 1,102 commits, `--log-opts=--all` |

yt-dlp 2026.10.21 and streamlink 8.6.1 are locked dependencies. There is
no copied source tree of either under the repo. PyInstaller is not in
`uv.lock`; both `scripts/pyinstaller/build_win.sh` and `build_mac.sh`
pin 6.22.3.

## Counts

After the 11 December follow-up. The first pass had counted UNC-LIST as
Medium and left it open; that row is High and fixed.

| Severity | Count | Fixed | Left |
| --- | --- | --- | --- |
| High | 4 | 2 | 2 |
| Medium | 2 | 2 | 0 |
| Low | 8 | 6 | 2, both accepted with no code change |
| Info | 8 | 0 | 8, accepted or false positive |

## Findings

| ID | Severity | File | Status |
| --- | --- | --- | --- |
| BROTLI | High | `uv.lock`, `pyproject.toml`, `justfile` | Fixed |
| QT-WIN | High | `pyproject.toml` | Recommendation |
| VLC-FLATPAK | High | `scripts/flatpak/libvlc/libvlc.yml` | Recommendation |
| UNC-LIST | High | `gridplayer/models/video_uri.py`, `gridplayer/utils/list_files.py` | Fixed |
| PROBE | Medium | `gridplayer/utils/url_resolve/stream_detect.py` | Fixed |
| PIPE-SID | Medium | `gridplayer/utils/single_instance.py` | Fixed |
| HEADER | Low | `gridplayer/models/media_list.py`, `gridplayer/vlc_player/player_base.py` | Fixed |
| PROXY | Low | `gridplayer/utils/stream_proxy/server.py` | Accepted |
| VLC-OPT | Low | `gridplayer/vlc_player/player_base.py` | Accepted |
| VLC-BOX | Low | `gridplayer/utils/vlc_options_filter.py` | Fixed |
| PIPE-READ | Low | `gridplayer/utils/single_instance.py` | Fixed |
| PROBE-REDIRECT | Low | `gridplayer/utils/url_resolve/stream_detect.py` | Fixed |
| PLAYLIST-SIZE | Low | `gridplayer/models/playlist.py` | Fixed |
| HYGIENE | Low | `scripts/pyinstaller/build_win.sh`, `.github/workflows/security.yml` | Fixed |
| VLC-WIN | Info | `scripts/pyinstaller/build_win.sh` | Accepted |
| PYINST | Info | `scripts/pyinstaller/build_win.sh`, `build_mac.sh` | Accepted |
| DEPS | Info | `uv.lock` | Accepted |
| PIPE | Info | `gridplayer/utils/single_instance.py` | Accepted |
| IDENTITY | Info | `gridplayer/version.py`, git history | Accepted |
| SECRETS | Info | git history | False positive |
| XML | Info | `gridplayer/utils/list_files.py`, `gridplayer/utils/stream_proxy/mpd.py` | Accepted |
| BIND | Info | `gridplayer/utils/network.py` | False positive |

### BROTLI, fixed

`brotli` 1.2.0 (pulled in by yt-dlp) is CVE-2026-111497 / GHSA-9v8h-qqgm-4m35,
an out-of-bounds write in the decoder, fixed in 1.2.1. A site the player
fetches can send a Brotli body. `pyproject.toml` requires `brotli>=1.2.1`,
the lock pins 1.2.1, and the Windows build installs `uv export --frozen`
of that lock, with hashes. `brotlicffi` is the same decoder for
non-CPython (`implementation_name != 'cpython'`), so the Windows
portable build does not install it. GitLab lists the same advisory
against `brotlicffi` 1.2.0.2. The lock now pins `brotlicffi` 1.2.1.0.
pip-audit did not report `brotlicffi` on its own.

### QT-WIN, recommendation

The Windows build installs `PyQt5-Qt5==5.15.2` because that is the only
release PyPI publishes a Windows wheel for. 5.15.19, which Linux and
macOS already pin, has wheels for macOS and manylinux only. Qt's own
list marks CVE-2025-4211 (temporary-path resolution on Windows) and
CVE-2025-5455 (data-URL handling) as fixed in 5.15.19. Public 5.15
backport notes also cover later issues, including CVE-2026-105943
(NTLM target name in `QAuthenticator` on Windows). Swapping Qt is a
playback and UI change, and there is no drop-in Windows wheel. Leave
the pin until a Windows build of a later 5.15 exists. The follow-up
read found no QtNetwork use. `QImageReader`, `QPixmap`, and
`QSvgWidget` are used, so image parsers are the relevant surface.
Whether the 5.15.2 wheel bundles OpenSSL 1.1.1 was not checked.

### VLC-FLATPAK, recommendation

VideoLAN's September 2026 bulletin for 3.0.24
(`https://www.videolan.org/security/sb-vlc3024.html`) covers 3.0.23 and
earlier, including CVE-2026-56711 (picture-allocation overflow) and
CVE-2026-73324 (RealRTSP / SAT>IP memory disclosure), plus a long list
of demuxer, codec, and bundled-library fixes. The Windows and macOS
build scripts download 3.0.24. The Flatpak manifest still builds
3.0.23 from source. Point that manifest at 3.0.24 (new tarball hash,
RealRTSP left disabled) when the Flatpak is next built. This pass did
not find a VLC release after 3.0.24.

### VLC-WIN, accepted

`scripts/pyinstaller/build_win.sh` sets
`https://get.videolan.org/vlc/3.0.24/$BUILD_ARCH/vlc-3.0.24-$BUILD_ARCH.zip`.
That is the release the bulletin above tells people to upgrade to.
`scripts/windows/build_portable.py` records the same version in the
portable zip's third-party note. The executable manifest asks for
`asInvoker`.

### UNC-LIST, fixed

Paste, drag-and-drop, and the single-instance pipe already refuse a
path on another computer (`is_remote_share`) without stating it, because
stating `\\host\share` on Windows can send a credential. A `.gpls`,
M3U, PLS, or XSPF entry was not held to that rule, and list walking
called `Path.is_file()` on it. The first pass called this Medium and
suggested still handing the played item to VLC. Lists auto-advance, so
that would still contact the host. `parse_uri` now allows only
`URL_ALLOWED_SCHEMES`, plus a local path or a `file://` URL on this
computer. `\\host\share`, `//host/...`, `file://host/...`, and
`smb://` are dropped at parse time. Loading and walking a list do not
stat them. A mapped drive letter still plays. A NAS reached only by a
UNC path in a playlist or list no longer opens. That is recorded in
`docs/KNOWN-LIMITATIONS.md`. The 15 December re-review found that
`\\.\UNC\...` and `\\?\GLOBALROOT\Device\Mup\...` still passed. Those
forms are refused too.

### PROBE, fixed

`urllib.request.urlopen` in the stream probe accepted any scheme, so a
`file://` URL was read as a local file while deciding whether a stream
was live. The probe now allows only `http` and `https`. A direct
`file://` URL is reported as not live and is still handed to VLC as a
direct stream, which is what a local file with a length already did.
`rtp://` and the other non-HTTP schemes still fail that live check, so
they are not newly treated as playable HTTP.

### HEADER, fixed

A channel list can set the user agent and the referrer. Those strings
were copied into HTTP headers and into `:http-user-agent=` /
`:http-referrer=` VLC options unchanged. A CR, LF, or NUL is now
removed and the value stays one line, in `HttpHeaders` and again at the
VLC option. Ordinary values, including a referrer that contains `:`,
are unchanged.

### PROXY, accepted

The stream proxy listens on `127.0.0.1` and an ephemeral port. Simple
streams put the upstream URL in the query string beside a session id.
The id is `uuid3` of a random namespace and `hash(obj)`, so another
process cannot guess it. There is no Host-header check. The socket is
bound to loopback, so the Host header does not decide who can connect.
A process that can already read the URL VLC was given can change the
`url` parameter and reuse that session. Registering every upstream URL
would be a playback change, and it was not made. The follow-up read
agreed with that conclusion.

### VLC-OPT, accepted

Header values are one line after HEADER. The follow-up read found
nothing further to exploit: each `add_option` is one string, and the
newline and NUL are already gone. Quoting the value was not done,
because a quote this libVLC stored literally would break referrer URLs.

### VLC-BOX, fixed

`misc/vlc_options` drops listeners, `--sout`, and Lua, and the instance
is started with `--no-lua`. `-I` (including `-I=http` and `-Ihttp`) and
`--vlm-conf` are dropped too. An allowlist was not used: owners already
set decoder flags such as `--avcodec-hw`, `--freetype-color`, and
`--aout`, and an allowlist would have dropped those. Flags that write a
file (`--demuxdump-file` and similar) are still accepted. The box is
the owner's own settings, and it is not a playlist field.

### PYINST and DEPS, accepted

pip-audit 2.10.1 reports no known vulnerabilities for PyInstaller
6.22.3, or for the locked runtime set once `brotli` is 1.2.1. That set
includes yt-dlp 2026.10.21, yt-dlp-ejs 0.8.0, streamlink 8.6.1,
requests 2.34.2, urllib3 2.8.0, lxml 6.1.3, curl-cffi 0.16.3, pydantic
2.13.5, PyQt5 5.15.11, and certifi 2026.10.19. Dependabot is configured
for the `uv` ecosystem, which tracks `uv.lock`. PyInstaller stays a
build-script pin and is audited by `.github/workflows/security.yml`.

### PIPE, accepted

The instance channel is `\\.\pipe\gridplayer-alabaster-fileopen` on
Windows and a socket under `XDG_RUNTIME_DIR` (mode 0600, directory
0700) elsewhere. The Windows pipe is created with a protected DACL for
the current user only and `PIPE_REJECT_REMOTE_CLIENTS`. Messages are
length-prefixed JSON, version 1, at most 1 MiB. A leading pickle opcode
is rejected. Commands are `ping`, `shutdown`, and a file list. Each
entry must be an allowed URL scheme or an existing local file or
folder; remote shares are dropped and not stated. Any process of the
same user can shut the listener down or ask it to open a local file.
That is the single-instance design.

### IDENTITY, accepted

The fork's own commits and `pyproject.toml` maintainers are XDevMatt
(`341465779+XDevMatt@users.noreply.github.com`). `version.py` still
names vzhd1701 and `vzhd1701@gmail.com` as the upstream author, which
this tree's comments say stays for the app id and the GPL credit. Git
history also contains the upstream GridPlayer authors. A few of those
commits use personal addresses. They are already in the public upstream
history, they are not repeated here, and the history was not rewritten.
A search of the tree found no `C:\Users\...` path. `tests/test_portable_version_txt.py`
asserts the portable version text does not contain that prefix.
`scripts/init_app_vars.sh` still sets `APP_REPO_SLUG` to
`vzhd1701/gridplayer` for AppStream screenshot URLs on jsDelivr. The
app does not check for updates or download builds. Point the slug at
this repository when those screenshot URLs are next regenerated.

### SECRETS, false positive

gitleaks reported two `generic-api-key` hits, both in
`gridplayer/params/actions.py` in older commits, both keyboard
shortcuts (`Shift+PgDown`, `Shift+Alt+Down`), entropy about 3.5.
`.gitleaks.toml` allowlists a line that is a shortcut definition. The
rule stays on for every other line. A re-scan of the full history is
clean. No secret value was found.

### XML, accepted

XSPF lists and DASH manifests are parsed with the stdlib ElementTree.
On Python 3.10 and later that parser does not expand external entities,
and libexpat caps entity expansion. A huge document is still work the
player does because the user opened it. `defusedxml` was not added.

### BIND, false positive

`IPV4_SOURCE_ADDRESS = "0.0.0.0"` is the address a client socket binds
so the connect stays on IPv4. Nothing listens on it. The proxy listens
on `127.0.0.1` and port 0.

## Other surfaces, reviewed

Playlist `.gpls` is JSON (`format` must be `gridplayer-playlist`) or the
legacy `#GRIDPLAYER` text. Unknown keys are dropped by the model.
Settings stored in a playlist are the playlist and video-default keys
in `params/settings_bindings.py`. That set does not include the yt-dlp
path, the JavaScript runtime, the proxy, or cookies, so a playlist
cannot point the external yt-dlp setting at a program.

Relative paths are resolved against the playlist's folder, and `..` is
allowed, which is how a playlist sits beside its videos. That is the
owner opening a file they chose.

URL resolution goes through yt-dlp (in process, or a user-chosen
program) and a direct handoff. The external program is an argv list
with `--` before the URL, no shell, and only when
`streaming/ytdlp_external_path` is set. JavaScript engines on PATH
beyond deno stay off until `streaming/js_runtime_allow_path` is on.
Streamlink's M3U8 parser still refuses `file://`; the HTTP-in-HTTPS
exception is the user's `network/allow_http_in_playlists` setting and
applies to `http` only.

Network clients are the resolvers, the stream proxy, SponsorBlock, an
optional SubtitleCat session (host allowlist, redirects that leave
subtitlecat.com refused before the cookie is copied, nothing stored),
and the network checkup. There is no update check. Flatpak's VLC build
passes `--disable-update-check`. TLS verification is on unless the user
turns it off.

File associations quote `"%1"`, use ProgIDs that differ from upstream
GridPlayer, and the command line is argparse. `--user-data-dir` is the
supported way to put settings somewhere else. `--` keeps later
arguments as files.

`os.startfile`, `open`, and `xdg-open` run only for a folder the user
asked to show, or for an `http`/`https` URL the user asked to open.
The macOS second-instance path runs `open -n` with a fixed argv.

## Bandit triage

19 findings before this pass: 0 high, 5 medium, 14 low. Each one is
marked `# nosec` on its line for the reason in the table. The probe's
`urlopen` stays in that list because the scheme check is the line
above it. `.github/workflows/security.yml` runs Bandit with every rule
enabled, so a new finding fails the job.

| Rule | Where | Status |
| --- | --- | --- |
| B310 `urlopen` | `stream_detect.py` | Fixed by the http/https check, then `# nosec` |
| B314 / B405 XML | `list_files.py`, `mpd.py` | Accepted, see XML |
| B323 unverified TLS | `plugins/subtitlecat/client.py` | Accepted: only when the user turns verification off |
| B104 `0.0.0.0` | `network.py` | False positive, see BIND |
| B404 / B603 / B607 subprocess | `macos_fileopen.py`, `ytdlp_provenance.py` | Accepted: argv list, no shell |
| B606 `os.startfile` | `show_in_folder.py` | Accepted: the folder the user asked to see |
| B110 `except/pass` | `media_shape.py` | Accepted: hooking quit when no Qt app exists yet |
| B311 `random` | `vlc_player/static.py`, `widgets/video_block.py`, `widgets/video_frame_dummy.py` | False positive: a random seek or a placeholder color |

## CI

`.github/workflows/security.yml` runs pip-audit (the locked runtime set,
and the PyInstaller pin from the two build scripts, which must match),
Bandit, gitleaks over full history, and CodeQL for Python.
`.github/dependabot.yml` opens weekly updates for the `uv` ecosystem and
for GitHub Actions, five pull requests at a time.

## Follow-up, 11 December 2026

Claude (Anthropic) reviewed this pull request read-only, through GitHub
read access. Claude provides QA assurance only and contributes no code
directly. The findings in that read are Claude's. The code that followed
was written here, not by Claude.

Agreed and fixed: UNC and `smb://` entries dropped at parse time, with
no stat while loading or walking a list; the Windows pipe server's user
SID checked after connect, a mismatch treated as no primary; one read
deadline for a pipe client's whole message; stream-probe redirects
re-checked and kept on http or https; `-I` and `--vlm-conf` added to the
VLC options deny list; `brotli>=1.2.1` and a frozen hashed export so the
Windows build installs the lock CI audits; SHA-256 on the VLC zip, the
PyInstaller artifacts, and the gitleaks tarball, with checkout pinned by
commit; `SECURITY.md`; a 512 MB cap on `Playlist.read` before the file
is read; the Inkscape export path in `playlist_src.svg` no longer names
a home directory. Upstream author credit was left as it is.

Disagreed, and left: an allowlist of every VLC option, because it would
drop decoder flags owners already use (see VLC-BOX). Quoting VLC header
values, because the follow-up itself found no remaining exploit once
each option is one string (see VLC-OPT). The stream-proxy conclusion
stands (see PROXY). Qt 5.15.2 on Windows stays a recommendation (see
QT-WIN). Flatpak libVLC 3.0.23 stays a recommendation (see VLC-FLATPAK).

## Re-review, 15 December 2026

Claude reviewed commit a12eeed, again read-only. The findings are
Claude's. The code below was written here.

Agreed and fixed:

- `\\.\` and `\\?\` are local only when they name a drive letter
  (`X:\`). `UNC\`, `GLOBALROOT`, `Device\Mup`, a leading `\??\`, and
  `file:////./UNC/...` are refused. A named pipe under `\\.\` is refused
  too: the rule is "drive letter only", not "anything that is not a
  share". The old paste test that treated `\\.\pipe\x` as local was
  updated to that rule.
- `file://[abc` makes `urlparse` raise `ValueError`. That drops the one
  entry in an M3U and in a `.gpls`. The rest of the list stays.
- A playlist opened from a UNC path has its relative entries refused.
  That is written in `docs/KNOWN-LIMITATIONS.md`.
- PyInstaller's dependencies are in the hashed requirements file.
  `pip install --require-hashes` of PyInstaller alone fails in a clean
  environment.   CI installs the full list in a new venv on Linux,
  Windows, and macOS.
- `build.yml` and `test.yml` pin every action to a commit, with the tag
  in a comment.
- The VLC zip SHA-256 values were compared again on 15 December 2026
  with `vlc-3.0.24-win64.zip.sha256` and `vlc-3.0.24-win32.zip.sha256`
  on get.videolan.org. They match. Those files are served from the same
  host as the zip, so they are not a second source. The 64-bit zip
  itself was downloaded and its SHA-256 matches the pin. Its detached
  signature `vlc-3.0.24-win64.zip.asc` verifies against the VideoLAN
  Release Signing Key 2026 (`A341 FD76 84DB C1FF D69B C25A 1D77 C0AE
  835B 911E`), fetched from the Ubuntu keyserver. That key has no
  trusted certification here, so the check shows the zip matches the
  signature of that key, not that the key is VideoLAN's. The 32-bit zip
  was compared with its `.sha256` file only. `build_win.sh` checks the
  SHA-256, not the signature.
- The README no longer says the December follow-up "is Claude's".
  `KNOWN-LIMITATIONS` no longer says UNC entries are "not looked at".
  They are left out, and the path is not queried.

`CreateFileW` on the pipe client sets
`SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION`, so a squatter cannot
impersonate this process. That was the optional hardening in the
re-review. Nothing in the re-review was rejected. Qt 5.15.2 on Windows
and Flatpak libVLC 3.0.23 stay recommendations.
