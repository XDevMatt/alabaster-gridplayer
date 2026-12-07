import argparse
from pathlib import Path

from gridplayer.params.extensions import (
    SUPPORTED_AUDIO_EXT,
    SUPPORTED_LIST_EXT,
    SUPPORTED_VIDEO_EXT,
)
from gridplayer.version import __display_name__, __exe_name__

# Registry names for GridPlayer Alabaster's ProgIDs, verbs and media-client
# entry. They must differ from upstream GridPlayer's ("GridPlayer"), or
# installing Alabaster would repoint upstream's file types at Alabaster and
# uninstalling it would delete upstream's keys.
REG_NAME = "GridPlayerAlabaster"
# The executable is Alabaster.exe, not upstream's GridPlayer.exe, so the
# per-executable key Software\Classes\Applications\<exe> is Alabaster's own
# (Alabaster.exe), never upstream's.
EXE_NAME = f"{__exe_name__}.exe"

MULTISELECT_KEY = (
    (
        "Root: HKCU;"
        r' Subkey: "Software\Classes\{APP_NAME}.{APP_EXT}\shell\open";'
        ' ValueType: string; ValueName: "MultiSelectModel";'
        r' ValueData: "Player"'
    ),
)

# https://jrsoftware.org/isfaq.php#assoc
# HKCU only. An empty default on Software\Classes\.<ext> would shadow a
# machine-wide association for this user, including upstream GridPlayer's,
# so these entries add a verb and an Open With ProgID and do not set one.
EXT_TEMPLATE = (
    (
        "Root: HKCU;"
        r' Subkey: "Software\Classes\SystemFileAssociations\.{APP_EXT}\shell\{APP_NAME}";'
        ' ValueType: string; ValueName: "";'
        ' ValueData: "Play with {APP_DISP_NAME}"; Flags: uninsdeletekey'
    ),
    (
        "Root: HKCU;"
        r' Subkey: "Software\Classes\SystemFileAssociations\.{APP_EXT}\shell\{APP_NAME}";'
        ' ValueType: string; ValueName: "Icon";'
        r' ValueData: "{{app}}\{EXE_NAME},0";'
    ),
    (
        "Root: HKCU;"
        r' Subkey: "Software\Classes\SystemFileAssociations\.{APP_EXT}\shell\{APP_NAME}\command";'
        ' ValueType: string; ValueName: "";'
        r' ValueData: """{{app}}\{EXE_NAME}"" ""%1"""'
    ),
    (
        "Root: HKCU;"
        r' Subkey: "Software\Classes\.{APP_EXT}\OpenWithProgids";'
        ' ValueType: string; ValueName: "{APP_NAME}.{APP_EXT}";'
        ' ValueData: ""; Flags: uninsdeletevalue uninsdeletekeyifempty'
    ),
    (
        "Root: HKCU;"
        r' Subkey: "Software\Classes\{APP_NAME}.{APP_EXT}";'
        ' ValueType: string; ValueName: "";'
        ' ValueData: "{APP_EXT_DESC}"; Flags: uninsdeletekey'
    ),
    (
        "Root: HKCU;"
        r' Subkey: "Software\Classes\{APP_NAME}.{APP_EXT}\DefaultIcon";'
        ' ValueType: string; ValueName: "";'
        r' ValueData: "{{app}}\lib\mime.ico"'  # change this in the future
    ),
    (
        "Root: HKCU;"
        r' Subkey: "Software\Classes\{APP_NAME}.{APP_EXT}\shell\open\command";'
        ' ValueType: string; ValueName: "";'
        r' ValueData: """{{app}}\{EXE_NAME}"" ""%1"""'
    ),
    (
        "Root: HKCU;"
        r' Subkey: "Software\Clients\Media\{APP_NAME}\Capabilities\FileAssociations";'
        ' ValueType: string; ValueName: ".{APP_EXT}";'
        ' ValueData: "{APP_NAME}.{APP_EXT}";'
    ),
)

MEDIA_CLIENT = (
    (
        "Root: HKCU;"
        r' Subkey: "Software\RegisteredApplications";'
        ' ValueType: string; ValueName: "{APP_NAME}";'
        r' ValueData: "Software\Clients\Media\{APP_NAME}"; Flags: uninsdeletevalue'
    ),
    (
        "Root: HKCU;"
        r' Subkey: "Software\Clients\Media\{APP_NAME}";'
        ' ValueType: string; ValueName: "";'
        ' ValueData: "{APP_DISP_NAME}"; Flags: uninsdeletekey'
    ),
    (
        "Root: HKCU;"
        r' Subkey: "Software\Clients\Media\{APP_NAME}\Capabilities";'
        ' ValueType: string; ValueName: "ApplicationDescription";'
        ' ValueData: "{APP_DISP_NAME} - Play videos side-by-side";'
    ),
    (
        "Root: HKCU;"
        r' Subkey: "Software\Clients\Media\{APP_NAME}\Capabilities";'
        ' ValueType: string; ValueName: "ApplicationName";'
        ' ValueData: "{APP_DISP_NAME}";'
    ),
)


def _opt_in(text: str) -> str:
    """Every association line is off unless the installer task is checked.

    Some lines already end with a semicolon. A second one makes Inno read
    the parameter name as "; Tasks".
    """

    lines = []
    for line in text.split("\n"):
        if line.startswith("Root:") and "Tasks:" not in line:
            if line.rstrip().endswith(";"):
                line = f"{line.rstrip()} Tasks: fileassoc"
            else:
                line = f"{line}; Tasks: fileassoc"
        lines.append(line)
    return "\n".join(lines)


def generate_client_block():
    return _opt_in(
        "\n".join(MEDIA_CLIENT).format(
            APP_NAME=REG_NAME, APP_DISP_NAME=__display_name__, EXE_NAME=EXE_NAME
        )
    )


def generate_ext_block(
    app_ext: str, type_name: str, is_multiselect: bool, is_new_ext: bool
):
    # is_new_ext stays in the signature for callers. It used to create the
    # extension key with an empty default ProgID. That empty HKCU default
    # shadows a machine-wide handler, so it is not emitted for .gpls either.
    del is_new_ext
    template = []

    template.extend(EXT_TEMPLATE)

    if is_multiselect:
        template.extend(MULTISELECT_KEY)

    return _opt_in(
        "\n".join(template).format(
            APP_NAME=REG_NAME,
            APP_DISP_NAME=__display_name__,
            EXE_NAME=EXE_NAME,
            APP_EXT=app_ext,
            APP_EXT_DESC=f"{app_ext.upper()} {type_name} File ({__display_name__})",
        )
    )


def iter_ext_blocks(extensions, type_name: str, is_multiselect: bool, is_new_ext: bool):
    yield from (
        generate_ext_block(ext, type_name, is_multiselect, is_new_ext)
        for ext in extensions
    )


def associations_text() -> str:
    blocks = [
        generate_client_block(),
        *iter_ext_blocks(
            SUPPORTED_AUDIO_EXT, "Audio", is_multiselect=True, is_new_ext=False
        ),
        *iter_ext_blocks(
            SUPPORTED_VIDEO_EXT, "Video", is_multiselect=True, is_new_ext=False
        ),
        # played as lists, a cell each, or one cell going through them
        *iter_ext_blocks(
            SUPPORTED_LIST_EXT, "Media List", is_multiselect=True, is_new_ext=False
        ),
        generate_ext_block("gpls", "Playlist", is_multiselect=False, is_new_ext=True),
    ]
    return "\n".join(blocks)


def replace_in_file(file: Path, token: str, replacement: str):
    with file.open("r", encoding="utf-8") as f:
        content = f.read()

    if token not in content:
        raise ValueError(f"Token {token} not found in file {file}")

    content = content.replace(token, replacement)

    with file.open("w", encoding="utf-8") as f:
        f.write(content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate file association for Inno Setup",
    )
    parser.add_argument(
        "token",
        help="token in *.iss file that will be replaced with associations block",
    )
    parser.add_argument("iss_file", type=Path, help="*.iss file")

    args = parser.parse_args()

    replace_in_file(args.iss_file, args.token, associations_text())
