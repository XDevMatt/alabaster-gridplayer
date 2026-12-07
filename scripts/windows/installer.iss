; GridPlayer Alabaster has its own AppId, install folder and Start menu
; group, so it installs next to upstream GridPlayer (vzhd1701/gridplayer)
; instead of over it, and its uninstaller never removes upstream's copy.
; Never set AppId back to upstream's. The executable inside is
; Alabaster.exe, not upstream's GridPlayer.exe, so the two never share a
; process name or a per-executable registry key.
;
; Per-user by default: no administrator prompt, files under
; {localappdata}\Programs\GridPlayer Alabaster. File associations are an
; unchecked task and use Alabaster's own ProgIDs (see
; generate_file_associations.py), never upstream's "GridPlayer" keys.
; {ALABASTER_VERSION} and {ALABASTER_COMMIT} come from gridplayer/BUILD.json.
[Setup]
AppId={{5E9EFBF1-5CB1-4898-BF59-6CA87176891D}
AppName={APP_DISP_NAME}
AppVersion={ALABASTER_VERSION}
AppVerName={APP_DISP_NAME} {ALABASTER_VERSION}
AppPublisher=XDevMatt
AppPublisherURL={APP_URL}
WizardStyle=classic
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\GridPlayer Alabaster
DefaultGroupName=GridPlayer Alabaster
UninstallDisplayName={APP_DISP_NAME}
UninstallDisplayIcon={app}\{APP_EXE_NAME}.exe
Compression=lzma2
LZMAUseSeparateProcess=yes
SolidCompression=yes
ShowLanguageDialog=no
VersionInfoVersion={ALABASTER_VERSION_NUMERIC}
VersionInfoCompany=XDevMatt
VersionInfoDescription={APP_DISP_NAME} {ALABASTER_VERSION} source_commit {ALABASTER_COMMIT}
VersionInfoCopyright=Copyright (C) XDevMatt
VersionInfoProductName={APP_DISP_NAME}
VersionInfoProductVersion={ALABASTER_VERSION_NUMERIC}
VersionInfoProductTextVersion={ALABASTER_VERSION}
VersionInfoTextVersion={ALABASTER_VERSION}
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
SourceDir="{APP_SRC}"
ChangesAssociations=yes
MinVersion=10.0

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "fileassoc"; Description: "Add Open with and Play with entries for media files and playlists"; GroupDescription: "File associations:"; Flags: unchecked

[Files]
Source: "*"; DestDir: "{app}"; Flags: recursesubdirs;

[Icons]
Name: "{group}\{APP_DISP_NAME}"; Filename: "{app}\{APP_EXE_NAME}.exe"; AppUserModelID: "{APP_ID}"
Name: "{group}\{cm:UninstallProgram,{APP_DISP_NAME}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{APP_DISP_NAME}"; Filename: "{app}\{APP_EXE_NAME}.exe"; AppUserModelID: "{APP_ID}"; Tasks: desktopicon

[Run]
Filename: "{app}\{APP_EXE_NAME}.exe"; Flags: nowait postinstall skipifsilent 64bit; Description: "{cm:LaunchProgram,{APP_DISP_NAME}}"

[Registry]
{APP_FILE_ASSOCIATIONS}
