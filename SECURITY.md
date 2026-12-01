# Security Policy

## Supported versions

Only the latest release on the `main` branch receives fixes while the project is in alpha.

## Reporting a vulnerability

Please **do not open a public issue** for security problems. Use GitHub's private vulnerability reporting:
**Security → Report a vulnerability** on this repository. You can expect a first answer within 7 days.

## Scope and design

- The tools run locally and make no network connections. They start only FFmpeg, ffprobe and (if you configure it)
  whisper.cpp, with arguments passed as lists (no shell).
- Input media is only read. Outputs that already exist are not replaced unless you ask (`export --overwrite`).
- File paths given to FFmpeg filters (subtitles) are passed relative to a working folder to avoid filter-string injection;
  subtitle file names containing filter control characters are refused.
- Treat untrusted media files with care: decoding is done by FFmpeg, so keep your FFmpeg build up to date.
