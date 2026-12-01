# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com) and the project
uses [Semantic Versioning](https://semver.org).

## [0.1.0] - unreleased

First public edition, extracted and rewritten from the private SHAKER AI STUDIO.

### Added
- `sync`: audio cross-correlation offset between two recordings, measured at three points with a confidence score.
- `silence`: pause detection and shortening with click-free cuts and static loudness gain; writes a `.cuts.json` report.
- `captions`: SRT reading, word corrections, bilingual chunking, key-word detection across Arabic/Latin spellings,
  retiming after cuts, styled ASS output and libass burn-in.
- `vertical`: 9:16 output in `crop` or `blur` mode with optional rotation.
- `export`: NVENC with proven fallback to libx264 and frame-count verification.
- `qc`: format, decode, loudness, true peak, border and silence checks plus a contact sheet.
- `transcribe`: optional wrapper for a local whisper.cpp build.
- `demo`: synthetic media and an end-to-end pipeline run.
- Tests (unittest), CI for Ubuntu and Windows, install scripts and documentation.

### Fixed
- Audio is always encoded as stereo AAC: the AAC encoder of the FFmpeg 9.1 Windows "essentials" build never finished a
  mono stream at 192 kb/s in our tests.
