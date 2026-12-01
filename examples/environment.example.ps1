# Example environment for one PowerShell session. Copy, edit the paths, then dot-source it:  . .\examples\environment.example.ps1
# Only needed when FFmpeg is not on PATH or when you use separate builds. Nothing here changes system settings.
$env:SHAKER_FFMPEG        = "C:\Tools\ffmpeg\bin\ffmpeg.exe"
$env:SHAKER_FFPROBE       = "C:\Tools\ffmpeg\bin\ffprobe.exe"
# A build whose NVENC works with your installed NVIDIA driver (optional):
# $env:SHAKER_FFMPEG_NVENC  = "C:\Tools\ffmpeg-nvenc\bin\ffmpeg.exe"
# Local whisper.cpp for `shaker-studio transcribe` (optional):
# $env:SHAKER_WHISPER_CLI   = "C:\Tools\whisper.cpp\whisper-cli.exe"
# $env:SHAKER_WHISPER_MODEL = "C:\Tools\whisper.cpp\models\ggml-large-v3.bin"
