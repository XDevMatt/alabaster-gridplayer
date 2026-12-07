# Security review, 7 December 2026

Independent pass before the next public Windows portable release.
Scope is the tree on this branch: locked runtime dependencies, Bandit on
`gridplayer/`, gitleaks over the full git history, the libVLC pin, and a
manual read of the instance pipe, playlist parser, URL resolution,
subprocess calls, network clients, and file-association / command-line
handling.

Playback behavior was left alone except for two narrow guards (stream
probes no longer open `file://`, and a playlist user-agent or referrer
cannot carry a newline). Everything else below that would change
playback is a recommendation.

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

| Severity | Count | Fixed in this pass | Left |
| --- | --- | --- | --- |
| High | 3 | 1 | 2 |
| Medium | 2 | 1 | 1 |
| Low | 4 | 1 | 3 |
| Info | 8 | 0 | 8, all accepted or false positive |

## Findings

| ID | Severity | File | Status |
| --- | --- | --- | --- |
| BROTLI | High | `uv.lock` (`brotli`) | Fixed |
| QT-WIN | High | `pyproject.toml` | Recommendation |
| VLC-FLATPAK | High | `scripts/flatpak/libvlc/libvlc.yml` | Recommendation |
| UNC-LIST | Medium | `gridplayer/utils/list_navigator.py`, `gridplayer/utils/list_files.py` | Recommendation |
| PROBE | Medium | `gridplayer/utils/url_resolve/stream_detect.py` | Fixed |
| HEADER | Low | `gridplayer/models/media_list.py`, `gridplayer/vlc_player/player_base.py` | Fixed |
| PROXY | Low | `gridplayer/utils/stream_proxy/server.py` | Recommendation |
| VLC-OPT | Low | `gridplayer/vlc_player/player_base.py` | Recommendation |
| VLC-BOX | Low | `gridplayer/utils/vlc_options_filter.py` | Recommendation |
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
fetches can send a Brotli body. The lock now pins 1.2.1. `brotlicffi`
1.2.0.2 is the non-CPython build of the same library; the Windows
portable build is CPython and installs `brotli`, and pip-audit did not
report `brotlicffi`.

### QT-WIN, recommendation

The Windows build installs `PyQt5-Qt5==5.15.2` because that is the only
release PyPI publishes a Windows wheel for. 5.15.19, which Linux and
macOS already pin, has wheels for macOS and manylinux only. Qt's own
list marks CVE-2025-4211 (temporary-path resolution on Windows) and
CVE-2025-5455 (data-URL handling) as fixed in 5.15.19. Public 5.15
backport notes also cover later issues, including CVE-2026-105943
(NTLM target name in `QAuthenticator` on Windows). Swapping Qt is a
playback and UI change, and there is no drop-in Windows wheel. Leave
the pin until a Windows build of a later 5.15 exists.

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

### UNC-LIST, recommendation

Paste, drag-and-drop, and the single-instance pipe already refuse a
path on another computer (`is_remote_share`) without stating it, because
stating `\\host\share` on Windows can send a credential. A `.gpls`,
M3U, PLS, or XSPF entry is not held to that rule. `entry_uri` turns
`file://host/...` into a UNC path, and `is_item_there` /
`Path.is_file()` runs while a cell walks a list. Skipping those paths
would also skip a list the owner pointed at a NAS. Decide that on
purpose: treat remote shares like links (do not stat them while
searching for a missing file) and still hand the one the user plays to
VLC, or keep today's behavior and document it.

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

### PROXY, recommendation

The stream proxy listens on `127.0.0.1` and an ephemeral port. Simple
streams put the upstream URL in the query string beside a session id.
The id is a UUID derived from the process-local hash of the session
object, so it is not something another process can guess. A process
that can already read the URL VLC was given can change the `url`
parameter and reuse that session, cookies included. Closing that means
registering every upstream URL and refusing a query URL that was not
registered. That is a playback path; it was not changed here.

### VLC-OPT, recommendation

Header values are one line after HEADER, and `:` is left in them
because a referrer is a URL. VLC's chain parser treats an unquoted
comma, and in some call paths an unquoted colon, as syntax. Quoting
the value would close that only if this libVLC unquotes it. A quote
that VLC stores literally would break referrers. Confirm against the
bundled 3.0.24 with a real-app run before quoting.

### VLC-BOX, recommendation

`misc/vlc_options` drops listeners, `--sout`, and Lua, and the instance
is started with `--no-lua`. Flags that write a file (`--demuxdump-file`
and similar) are still accepted. The box is the owner's own settings.
Extending the deny list needs a pass over the flags people actually
use for decoding, so a real-app run should come with it.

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
