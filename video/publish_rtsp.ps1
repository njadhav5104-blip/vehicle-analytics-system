param(
    [Parameter(Mandatory = $true)]
    [string]$VideoPath,

    [string]$RtspUrl = "rtsp://localhost:8554/traffic",

    [bool]$Loop = $true
)

if (-not (Test-Path $VideoPath)) {
    Write-Error "Video file not found: $VideoPath"
    exit 1
}

$ffmpegCmd = Get-Command ffmpeg -ErrorAction SilentlyContinue
$wingetLink = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links\ffmpeg.exe"
$wingetPkg = Get-ChildItem (Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages\Gyan.FFmpeg*") -Recurse -Filter "ffmpeg.exe" -ErrorAction SilentlyContinue | Select-Object -First 1

if ($ffmpegCmd) {
    $ffmpegExe = $ffmpegCmd.Source
} elseif (Test-Path $wingetLink) {
    $ffmpegExe = $wingetLink
} elseif ($wingetPkg) {
    $ffmpegExe = $wingetPkg.FullName
} else {
    Write-Error "ffmpeg is not installed or not found."
    exit 1
}

$argsList = @("-re")
if ($Loop) {
    $argsList += @("-stream_loop", "-1")
}
$argsList += @(
    "-i", (Resolve-Path $VideoPath).Path,
    "-c:v", "libx264",
    "-preset", "veryfast",
    "-tune", "zerolatency",
    "-pix_fmt", "yuv420p",
    "-g", "30",
    "-an",
    "-f", "rtsp",
    "-rtsp_transport", "tcp",
    $RtspUrl
)

Write-Host "Publishing '$VideoPath' -> $RtspUrl"
& $ffmpegExe @argsList
