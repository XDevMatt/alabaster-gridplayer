#!/bin/bash

set -e

SCRIPT_DIR="$( cd "$( dirname $0 )" && pwd )"

. "scripts/init_app_vars.sh"

# Get machine architecture
if [ -z "$BUILD_ARCH" ]; then
    BUILD_ARCH=$(python -c "import platform; print('win32' if platform.architecture()[0] == '32bit' else 'win64')")
fi

VLC_URL="https://get.videolan.org/vlc/3.0.24/$BUILD_ARCH/vlc-3.0.24-$BUILD_ARCH.zip"
PYINSTALLER_VERSION="6.22.3"

mkdir -p "$BUILD_DIR"

init_venv "$BUILD_DIR/venv-pyinstaller"

# Reduce size by installing src version of pydantic
export PIP_NO_BINARY="pydantic"

REQUIREMENTS="$BUILD_DIR/requirements.txt"

# curl-cffi has no 32-bit Windows wheel, and its sdist builds against a
# libcurl DLL that nothing bundles, so yt-dlp goes without browser
# impersonation in that build. The hash lines that belong to it go too,
# or --require-hashes would refuse the file.
if [ "$BUILD_ARCH" = "win32" ]; then
    REQUIREMENTS="$BUILD_DIR/requirements-win32.txt"
    python - "$BUILD_DIR/requirements.txt" "$REQUIREMENTS" << 'PY'
import sys
from pathlib import Path

source, dest = Path(sys.argv[1]), Path(sys.argv[2])
kept = []
skip = False
for line in source.read_text(encoding="utf-8").splitlines(keepends=True):
    stripped = line.strip()
    starts_package = (
        stripped
        and not line.startswith((" ", "\t"))
        and not stripped.startswith("#")
        and not stripped.startswith("--hash")
    )
    if starts_package:
        skip = stripped.startswith("curl-cffi==")
    if not skip:
        kept.append(line)
dest.write_text("".join(kept), encoding="utf-8")
PY
fi

pip install --require-hashes -r "$REQUIREMENTS"
# Windows wheels plus the sdist. pip accepts the file it actually downloads.
cat > "$BUILD_DIR/pyinstaller-req.txt" << EOF
pyinstaller==${PYINSTALLER_VERSION} \\
    --hash=sha256:46a3e30a118341a1ec20667a5a95aa7e0aa8c4fa129893c0151b3eb3f801a722 \\
    --hash=sha256:500bd58c7bf7e584a8435adccbd763a0b918d5c12b08d74ff50fd79b2915458b \\
    --hash=sha256:31df3cc4261e804a53d358b7897c293ec8b88b167a7cca06c78018085c855f97 \\
    --hash=sha256:05eb2f5615503e72939a7224d68b4aff572c6b0438ee4a17d0a4b481f399362d
EOF
pip install --require-hashes -r "$BUILD_DIR/pyinstaller-req.txt"

# Copy icons to build dir
cp "$RESOURCES_DIR/icons/main/sys/windows.ico" "$BUILD_DIR/main.ico"
cp "$RESOURCES_DIR/icons/playlist/sys/windows.ico" "$BUILD_DIR/mime.ico"

# Make version_info
copy_with_app_vars "$SCRIPT_DIR/version_info.py" "$BUILD_DIR"

copy_with_app_vars "$SCRIPT_DIR/pyinstaller_win.spec" "$BUILD_DIR/$APP_NAME.spec"

pyinstaller --clean --noconfirm "$BUILD_DIR/$APP_NAME.spec"

# Post-build
# =============

echo "Embedding VLC"

VLC_EMBED_SRC=$(realpath "$BUILD_DIR/libVLC")

if [ ! -d "$VLC_EMBED_SRC" ]; then
    # Downloaded to a side name first, so a broken download is not kept
    # as the zip by the next run
    if [ ! -f "$BUILD_DIR/vlc.zip" ]; then
        wget -q -O "$BUILD_DIR/vlc.zip.part" "$VLC_URL"
        mv "$BUILD_DIR/vlc.zip.part" "$BUILD_DIR/vlc.zip"
    fi

    # Published beside the zip as vlc-3.0.24-$BUILD_ARCH.zip.sha256
    case "$BUILD_ARCH" in
        win64) VLC_SHA256=fcf30850371ad10c9373cc4f0f4501e7dee49e3e9ae9f20c72fb2661a1ca6323 ;;
        win32) VLC_SHA256=8511356afd680817f3aea624c63032d0936f3d77b2175fb36c8fc16adf9744e8 ;;
        *) echo "No VLC hash for $BUILD_ARCH" >&2; exit 1 ;;
    esac
    if ! python - "$BUILD_DIR/vlc.zip" "$VLC_SHA256" << 'PY'
import hashlib
import pathlib
import sys

path, expected = pathlib.Path(sys.argv[1]), sys.argv[2]
digest = hashlib.sha256()
with path.open("rb") as handle:
    for chunk in iter(lambda: handle.read(1024 * 1024), b""):
        digest.update(chunk)
got = digest.hexdigest()
if got != expected:
    sys.exit(f"VLC zip hash {got} != {expected}")
PY
    then
        rm -f "$BUILD_DIR/vlc.zip"
        exit 1
    fi

    unzip -oq "$BUILD_DIR/vlc.zip" -d "$BUILD_DIR"

    mkdir -p "$VLC_EMBED_SRC/plugins"

    mkdir "$VLC_EMBED_SRC/plugins/audio_output"

    cp "$BUILD_DIR"/vlc-*/plugins/audio_output/libdirectsound_plugin.dll "$VLC_EMBED_SRC/plugins/audio_output"

    cp -a "$BUILD_DIR"/vlc-*/plugins/access "$VLC_EMBED_SRC/plugins"
    cp -a "$BUILD_DIR"/vlc-*/plugins/audio_filter "$VLC_EMBED_SRC/plugins"
    cp -a "$BUILD_DIR"/vlc-*/plugins/audio_mixer "$VLC_EMBED_SRC/plugins"
    cp -a "$BUILD_DIR"/vlc-*/plugins/codec "$VLC_EMBED_SRC/plugins"
    cp -a "$BUILD_DIR"/vlc-*/plugins/demux "$VLC_EMBED_SRC/plugins"
    cp -a "$BUILD_DIR"/vlc-*/plugins/misc "$VLC_EMBED_SRC/plugins"
    cp -a "$BUILD_DIR"/vlc-*/plugins/packetizer "$VLC_EMBED_SRC/plugins"
    cp -a "$BUILD_DIR"/vlc-*/plugins/stream_filter "$VLC_EMBED_SRC/plugins"
    cp -a "$BUILD_DIR"/vlc-*/plugins/video_chroma "$VLC_EMBED_SRC/plugins"
    cp -a "$BUILD_DIR"/vlc-*/plugins/video_output "$VLC_EMBED_SRC/plugins"
    cp -a "$BUILD_DIR"/vlc-*/plugins/d3d9 "$VLC_EMBED_SRC/plugins"
    cp -a "$BUILD_DIR"/vlc-*/plugins/d3d11 "$VLC_EMBED_SRC/plugins"

    mkdir -p "$VLC_EMBED_SRC/plugins/video_filter"
    cp "$BUILD_DIR"/vlc-*/plugins/video_filter/libtransform_plugin.dll "$VLC_EMBED_SRC/plugins/video_filter"

    # Subtitles need both of these, and neither says so when it is missing:
    # the track is decoded and selected, and nothing is ever drawn.
    # blend composites the subpicture onto the frame, scale fits bitmap
    # subtitles (DVD, PGS) to it.
    cp "$BUILD_DIR"/vlc-*/plugins/video_filter/libblend_plugin.dll "$VLC_EMBED_SRC/plugins/video_filter"
    cp "$BUILD_DIR"/vlc-*/plugins/video_filter/libscale_plugin.dll "$VLC_EMBED_SRC/plugins/video_filter"

    # freetype draws the text ones
    cp -a "$BUILD_DIR"/vlc-*/plugins/text_renderer "$VLC_EMBED_SRC/plugins"

    "$BUILD_DIR"/vlc-*/vlc-cache-gen.exe "$VLC_EMBED_SRC/plugins"

    cp -a "$BUILD_DIR"/vlc-*/libvlc.dll "$VLC_EMBED_SRC"
    cp -a "$BUILD_DIR"/vlc-*/libvlccore.dll "$VLC_EMBED_SRC"
fi

if [ ! -d "$DIST_DIR/$APP_NAME/libVLC" ]; then
    mv "$VLC_EMBED_SRC" "$DIST_DIR/$APP_NAME/libVLC"
fi
