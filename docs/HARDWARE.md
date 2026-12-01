# Hardware, Windows and GPU notes

## Minimum

- Any 64-bit PC that runs Python 3.10+ and FFmpeg 6+. Everything works on the CPU.
- Disk: a few hundred MB of free space per minute of 1080p output for intermediates.

## Tested configuration (the author's machine, 2026-12-01)

| Part | Value |
|---|---|
| OS | Windows 11 Home (build 26200) |
| GPU | NVIDIA GeForce RTX 5060 Laptop GPU, 8 GB, driver 591.91 |
| Python | 3.12.14 |
| FFmpeg | 9.1 "essentials" build (gyan.dev) for everything; 8.1.3 build (BtbN) for NVENC via `SHAKER_FFMPEG_NVENC` |
| whisper.cpp | CUDA build with the `ggml-large-v3` model (optional test) |

Also tested on GitHub Actions (Ubuntu with FFmpeg 8.0.1, Windows with FFmpeg 9.1), CPU only; see
[TEST_RESULTS.md](TEST_RESULTS.md). Not yet tested: Linux on real hardware, macOS, AMD/Intel hardware encoders.

## NVIDIA NVENC

- `export`, `silence`, `vertical` and `captions --burn` try NVENC first (`--encoder auto`). A 0.2 s test encode decides;
  if it fails, libx264 is used and the reason is written in the report (`fallbackReason`).
- Newer FFmpeg builds can require a newer driver than the one installed. On the test machine FFmpeg 9.1's NVENC needed
  driver 610+, so an FFmpeg 8.1 build was used only for NVENC. Set `SHAKER_FFMPEG_NVENC` to such a build instead of
  updating drivers.
- Settings: `h264_nvenc` preset p5, VBR with CQ 23, spatial AQ, B-frames 3, GOP 60. On the author's footage this scored
  VMAF 97.3 against 96.9 for libx264 CRF 18, at about twice the speed (measured in the private studio).

## Known FFmpeg issue: AAC mono hang

The FFmpeg 9.1 essentials build for Windows never finishes encoding a **mono** audio stream with the native AAC encoder
at 192 kb/s (stereo works, mono at 128-160 kb/s works, FFmpeg 8.1 works). This project always encodes stereo AAC
(`-ac 2`), which avoids the problem. Found on 2026-12-01 while writing these tests.

## Windows tips

- Use a path without quotes, colons or brackets in subtitle file names (libass filter limitation; the tool refuses them).
- Windows PowerShell 5.1 writes UTF-16 with `>`: let the tool write its own report files (`.cuts.json`) instead of
  redirecting output, or use `Out-File -Encoding utf8`.
- Arabic captions need a font with Arabic glyphs (Arial, Segoe UI, Noto Naskh Arabic, Cairo...). Use `--font`.
