# Example: one lesson excerpt -> captioned vertical reel -> QC.
#   .\examples\lesson-to-reel.ps1 -Camera camera.mp4 -Start 125 -Seconds 60 -Srt words.srt -Keys "confusion,storage"
# The camera file is only read. Outputs go to .\work
param(
  [Parameter(Mandatory = $true)][string]$Camera,
  [double]$Start = 0, [double]$Seconds = 60,
  [Parameter(Mandatory = $true)][string]$Srt,
  [string]$Keys = "",
  [ValidateSet("crop", "blur")][string]$Mode = "crop"
)
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force work | Out-Null
shaker-studio silence $Camera work\cut.mp4 --start $Start --seconds $Seconds
if ($LASTEXITCODE) { exit 1 }
shaker-studio vertical work\cut.mp4 work\vertical.mp4 --mode $Mode
if ($LASTEXITCODE) { exit 1 }
# The SRT is timed on the original recording, so the captions follow the pause cuts with --retime.
$keyArgs = @(); if ($Keys) { $keyArgs = @("--keys", $Keys) }   # PowerShell 5.1 drops empty arguments
shaker-studio captions $Srt work\captions.ass @keyArgs --retime work\cut.cuts.json --burn work\vertical.mp4 --burn-out work\reel.mp4
if ($LASTEXITCODE) { exit 1 }
shaker-studio qc work\reel.mp4 --size 1080x1920 --fps 30 --sheet work\contact_sheet.jpg
