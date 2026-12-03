param(
    [string]$ConfigPath = "$PSScriptRoot\mediamtx\mediamtx.yml"
)

$localExe = Join-Path $PSScriptRoot "mediamtx\mediamtx.exe"
$cmd = Get-Command mediamtx -ErrorAction SilentlyContinue
$wingetLink = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links\mediamtx.exe"
$wingetPkg = Get-ChildItem (Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages\bluenviron.mediamtx*") -Recurse -Filter "mediamtx.exe" -ErrorAction SilentlyContinue | Select-Object -First 1

if (Test-Path $localExe) {
    $exePath = $localExe
} elseif ($cmd) {
    $exePath = $cmd.Source
} elseif (Test-Path $wingetLink) {
    $exePath = $wingetLink
} elseif ($wingetPkg) {
    $exePath = $wingetPkg.FullName
} else {
    Write-Error "MediaMTX executable not found. Place mediamtx.exe in video\mediamtx\ or install via winget."
    exit 1
}

if (-not (Test-Path $ConfigPath)) {
    Write-Error "MediaMTX config not found: $ConfigPath"
    exit 1
}

Write-Host "Starting MediaMTX ($exePath) with config: $ConfigPath"
& $exePath $ConfigPath
