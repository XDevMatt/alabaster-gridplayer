#!/bin/bash

set -e

# choco install zip innosetup

SCRIPT_DIR="$( cd "$( dirname $0 )" && pwd )"

source "scripts/init_app_vars.sh"

# Get machine architecture
if [ -z "$BUILD_ARCH" ]; then
    BUILD_ARCH=$(python -c "import platform; print('win32' if platform.architecture()[0] == '32bit' else 'win64')")
fi

if [ "$BUILD_ARCH" = "win32" ]; then
    PORTABLE_SUFFIX="win32-portable"
else
    PORTABLE_SUFFIX="win64-portable"
fi

echo "Building installer"

# BUILD_ARCH selects win32 or win64 inside the Python builder. The installer
# reads version and source_commit from gridplayer/BUILD.json.
export BUILD_ARCH
PYTHONPATH="$ROOT_DIR" python "$SCRIPT_DIR/build_installer.py" --from-pyinstaller-dist

echo "Building portable zip"

pushd "$DIST_DIR"

mkdir "$APP_NAME/portable_data"

zip -r "$APP_NAME-$APP_FILE_VERSION-$PORTABLE_SUFFIX.zip" "$APP_NAME"

rmdir "$APP_NAME/portable_data"

popd
