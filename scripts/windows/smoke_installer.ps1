# Silent install, version check, and uninstall of the Win64 installer.
# Proves the default install is per-user, Alabaster.exe --version matches
# BUILD.json, file associations stay off unless requested, and canaries
# placed under upstream GridPlayer names are unchanged.
#Requires -Version 5.1
param(
    [Parameter(Mandatory = $true)][string]$Installer
)

$ErrorActionPreference = "Stop"
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$smoke = Join-Path $root "build\smoke"
New-Item -ItemType Directory -Force -Path $smoke | Out-Null
$logPath = Join-Path $smoke "log.txt"
function Log([string]$Message) {
    $line = "{0} {1}" -f (Get-Date -Format "o"), $Message
    Add-Content -LiteralPath $logPath -Value $line -Encoding utf8
    Write-Host $line
}

$Installer = (Resolve-Path -LiteralPath $Installer).Path
$marker = "upstream-canary"
$expectedDir = Join-Path $env:LOCALAPPDATA "Programs\GridPlayer Alabaster"
$appId = "{5E9EFBF1-5CB1-4898-BF59-6CA87176891D}_is1"
$hkcuUninstall = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$appId"
$hklmUninstall = "HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$appId"
$canaryFiles = @(
    (Join-Path $env:ProgramFiles "GridPlayer\CANARY.txt"),
    (Join-Path ${env:ProgramFiles(x86)} "GridPlayer\CANARY.txt"),
    (Join-Path $env:LOCALAPPDATA "Programs\GridPlayer\CANARY.txt"),
    (Join-Path $env:APPDATA "vzhd1701\GridPlayer\CANARY.txt")
)
$canaryKeys = @(
    "HKCU:\Software\GridPlayer",
    "HKCU:\Software\Classes\Applications\GridPlayer.exe",
    "HKCU:\Software\Classes\GridPlayer.mp4",
    "HKLM:\Software\GridPlayer"
)
$banned = @("ffmpeg.exe", "ffprobe.exe", "yt-dlp.exe", "deno.exe", "GridPlayer.exe")

function Assert-Canaries {
    foreach ($path in $canaryFiles) {
        $text = Get-Content -LiteralPath $path -Raw
        if ($text -ne $marker) {
            throw "upstream canary file changed: $path"
        }
    }
    foreach ($key in $canaryKeys) {
        $value = (Get-ItemProperty -LiteralPath $key -Name "AlabasterCanary").AlabasterCanary
        if ($value -ne $marker) {
            throw "upstream canary registry changed: $key"
        }
    }
}

function Remove-OurCanaries {
    foreach ($path in $canaryFiles) {
        if (-not (Test-Path -LiteralPath $path)) { continue }
        $text = Get-Content -LiteralPath $path -Raw
        if ($text -ne $marker) { continue }
        Remove-Item -LiteralPath $path -Force
        $dir = Split-Path -Parent $path
        $left = @(Get-ChildItem -Force -LiteralPath $dir -ErrorAction SilentlyContinue)
        if ($left.Count -eq 0) {
            Remove-Item -LiteralPath $dir -Force -ErrorAction SilentlyContinue
        }
    }
    foreach ($key in $canaryKeys) {
        if (-not (Test-Path -LiteralPath $key)) { continue }
        $value = (Get-ItemProperty -LiteralPath $key -Name "AlabasterCanary" -ErrorAction SilentlyContinue).AlabasterCanary
        if ($value -ne $marker) { continue }
        Remove-ItemProperty -LiteralPath $key -Name "AlabasterCanary" -ErrorAction SilentlyContinue
        $item = Get-Item -LiteralPath $key
        $props = @($item.Property | Where-Object { $_ -and $_ -ne "(default)" })
        $kids = @(Get-ChildItem -LiteralPath $key -ErrorAction SilentlyContinue)
        if ($props.Count -eq 0 -and $kids.Count -eq 0) {
            Remove-Item -LiteralPath $key -Force -ErrorAction SilentlyContinue
        }
    }
}

function Wait-ProcessExit($process, [int]$seconds, [string]$what) {
    if (-not $process.WaitForExit($seconds * 1000)) {
        try { $process.Kill() } catch { }
        throw "$what did not exit within $seconds seconds"
    }
    return $process.ExitCode
}

function Install-Silent([string]$extraTask) {
    $installLog = Join-Path $smoke ("install-{0}.log" -f (Get-Date -Format "HHmmss"))
    $arguments = @(
        "/VERYSILENT",
        "/SUPPRESSMSGBOXES",
        "/NORESTART",
        "/SP-",
        "/LOG=`"$installLog`""
    )
    if ($extraTask) {
        $arguments += "/MERGETASKS=$extraTask"
    }
    Log ("install " + ($arguments -join " "))
    $process = Start-Process -FilePath $Installer -ArgumentList $arguments -PassThru
    $code = Wait-ProcessExit $process 300 "installer"
    if ($code -ne 0) {
        throw "installer exit $code (see $installLog)"
    }
}

function Uninstall-Silent {
    if (-not (Test-Path -LiteralPath $hkcuUninstall)) {
        throw "per-user uninstall key is missing"
    }
    $command = (Get-ItemProperty -LiteralPath $hkcuUninstall).UninstallString
    if ($command -match '^"([^"]+)"') {
        $uninstaller = $Matches[1]
    } else {
        $uninstaller = $command.Split(" ")[0]
    }
    Log "uninstall $uninstaller"
    $process = Start-Process -FilePath $uninstaller -ArgumentList @(
        "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"
    ) -PassThru
    $code = Wait-ProcessExit $process 300 "uninstaller"
    if ($code -ne 0) {
        throw "uninstaller exit $code"
    }
    $deadline = (Get-Date).AddMinutes(2)
    while ((Test-Path -LiteralPath $expectedDir) -and (Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 1
    }
    if (Test-Path -LiteralPath $expectedDir) {
        throw "install directory remains after uninstall: $expectedDir"
    }
}

function Assert-InstalledPackage {
    $location = (Get-ItemProperty -LiteralPath $hkcuUninstall).InstallLocation
    if (-not $location) { throw "InstallLocation is empty" }
    $location = $location.TrimEnd("\")
    if ($location -ine $expectedDir) {
        throw "install location is $location"
    }
    if ($location -like "*\Program Files*") {
        throw "installed under Program Files"
    }
    if (Test-Path -LiteralPath $hklmUninstall) {
        throw "machine-wide uninstall key is present"
    }
    $exe = Join-Path $expectedDir "Alabaster.exe"
    if (-not (Test-Path -LiteralPath $exe)) { throw "missing $exe" }
    if (-not (Test-Path -LiteralPath (Join-Path $expectedDir "libVLC\libvlc.dll"))) {
        throw "libVLC is missing"
    }
    if (Test-Path -LiteralPath (Join-Path $expectedDir "portable_data")) {
        throw "portable_data was installed"
    }
    $hits = @(Get-ChildItem -LiteralPath $expectedDir -Recurse -File | Where-Object {
            $banned -contains $_.Name
        })
    if ($hits.Count -gt 0) {
        throw ("forbidden file in the install: " + (($hits | ForEach-Object Name) -join ", "))
    }
    $shortcut = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\GridPlayer Alabaster\GridPlayer Alabaster.lnk"
    if (-not (Test-Path -LiteralPath $shortcut)) {
        throw "Start menu shortcut is missing"
    }
    $shell = New-Object -ComObject WScript.Shell
    $target = $shell.CreateShortcut($shortcut).TargetPath
    if ($target -ine $exe) {
        throw "shortcut target is $target"
    }
    $buildPath = Join-Path $expectedDir "BUILD.json"
    $build = Get-Content -LiteralPath $buildPath -Raw -Encoding utf8 | ConvertFrom-Json
    if (-not $build.version) { throw "BUILD.json has no version" }
    if ($build.source_commit -notmatch "^[0-9a-f]{40}$") {
        throw "BUILD.json source_commit is invalid"
    }
    Remove-Item Env:\GP_USER_DATA_DIR -ErrorAction SilentlyContinue
    $versionOut = Join-Path $smoke "version.txt"
    $versionErr = Join-Path $smoke "version.err"
    if (Test-Path -LiteralPath $versionOut) { Remove-Item -LiteralPath $versionOut -Force }
    if (Test-Path -LiteralPath $versionErr) { Remove-Item -LiteralPath $versionErr -Force }
    $process = Start-Process -FilePath $exe -ArgumentList "--version" -PassThru `
        -RedirectStandardOutput $versionOut -RedirectStandardError $versionErr `
        -WindowStyle Hidden -WorkingDirectory $expectedDir
    $code = Wait-ProcessExit $process 90 "Alabaster.exe --version"
    $printed = ""
    if (Test-Path -LiteralPath $versionOut) {
        $printed = Get-Content -LiteralPath $versionOut -Raw -Encoding utf8
    }
    $errText = ""
    if (Test-Path -LiteralPath $versionErr) {
        $errText = Get-Content -LiteralPath $versionErr -Raw -Encoding utf8
    }
    $shown = "$printed $errText"
    Log "version exit $code output=$printed error=$errText"
    if ($code -ne 0) { throw "Alabaster.exe --version exit $code" }
    if ($shown -notmatch [regex]::Escape([string]$build.version)) {
        throw "Alabaster.exe --version does not match BUILD.json version $($build.version)"
    }
    $info = (Get-Item -LiteralPath $Installer).VersionInfo
    $metadata = "{0} {1} {2}" -f $info.ProductVersion, $info.FileVersion, $info.FileDescription
    Log "installer metadata $metadata"
    if ($metadata -notlike "*$($build.version)*") {
        throw "installer metadata is missing the BUILD.json version"
    }
    if ($metadata -notlike "*$($build.source_commit)*") {
        throw "installer metadata is missing source_commit"
    }
    return $shortcut
}

try {
    foreach ($path in $canaryFiles) {
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $path) | Out-Null
        Set-Content -LiteralPath $path -Value $marker -Encoding ascii -NoNewline
    }
    foreach ($key in $canaryKeys) {
        New-Item -Path $key -Force | Out-Null
        New-ItemProperty -LiteralPath $key -Name "AlabasterCanary" -Value $marker -PropertyType String -Force | Out-Null
    }
    Assert-Canaries

    Install-Silent ""
    $shortcut = Assert-InstalledPackage
    foreach ($assoc in @(
            "HKCU:\Software\Classes\GridPlayerAlabaster.mp4",
            "HKCU:\Software\Classes\GridPlayerAlabaster.gpls"
        )) {
        if (Test-Path -LiteralPath $assoc) {
            throw "file association $assoc was written without the checkbox"
        }
    }
    Assert-Canaries
    Uninstall-Silent
    if (Test-Path -LiteralPath $shortcut) { throw "Start menu shortcut remains" }
    if (Test-Path -LiteralPath $hkcuUninstall) { throw "uninstall key remains" }
    Assert-Canaries

    Install-Silent "fileassoc"
    foreach ($ext in @("mp4", "gpls")) {
        $commandKey = "HKCU:\Software\Classes\GridPlayerAlabaster.$ext\shell\open\command"
        $command = (Get-Item -LiteralPath $commandKey).GetValue("")
        Log "assoc $ext $command"
        if ($command -notlike "*\Alabaster.exe*") {
            throw "association for $ext does not run Alabaster.exe: $command"
        }
        if ($command -like "*GridPlayer.exe*") {
            throw "association for $ext points at GridPlayer.exe: $command"
        }
    }
    Assert-Canaries
    Uninstall-Silent
    foreach ($ext in @("mp4", "gpls")) {
        $commandKey = "HKCU:\Software\Classes\GridPlayerAlabaster.$ext"
        if (Test-Path -LiteralPath $commandKey) {
            throw "association key remains after uninstall: $commandKey"
        }
        $verb = "HKCU:\Software\Classes\SystemFileAssociations\.$ext\shell\GridPlayerAlabaster"
        if (Test-Path -LiteralPath $verb) {
            throw "Play with verb remains after uninstall: $verb"
        }
    }
    Assert-Canaries
    Log "smoke ok"
} finally {
    try { Remove-OurCanaries } catch { Log "canary cleanup: $_" }
}
