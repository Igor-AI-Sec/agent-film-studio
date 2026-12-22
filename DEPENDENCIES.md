# Dependencies and their licences

None of these are included in the repository. Install them yourself from their official sources, pin
the versions, and read each licence before you publish anything made with them. The versions below are
the ones the studio was built and tested with; the licence column is what the project itself declares
(check the current text at the source before relying on it).

## Required to run the tests and the demo

| Dependency | Version tested | Licence | Role here |
|---|---|---|---|
| Python | 3.12 | PSF License 2.0 | gates, voice gate, demo (standard library only) |
| Node.js | 22.x | MIT | variety gate (no npm packages) |
| FFmpeg / ffprobe | 2026 build with libx264 | LGPL-2.1+; builds with libx264 are **GPL-2.0+** | encode, mux, frame counts, packet hashes |

## Production engines (not needed for this skeleton)

| Dependency | Version tested | Licence | Role in the studio |
|---|---|---|---|
| HyperFrames (npm `hyperframes`) | 0.8.162 | Apache-2.0 | HTML + GSAP compositions rendered deterministically in headless Chrome |
| GSAP (npm `gsap`) | 3.14.2 | GSAP "Standard no-charge licence" (not an OSI licence) — see gsap.com/standard-license | animation timelines inside HyperFrames compositions |
| Chrome Headless Shell | 152.x | Chromium licence (BSD-3-Clause) plus bundled third-party licences | rendering engine used by HyperFrames |
| Three.js | recent release (vendored module, version not pinned here) | MIT | 3D scenes rendered frame by frame |
| Inter (npm `@fontsource-variable/inter`) | 5.3.0 | SIL Open Font License 1.1 | typeface, loaded locally (never from a font CDN) |
| faster-whisper + Whisper `small` model | — | MIT | local speech recognition for subtitle timing |

## External service (only behind the voice consent gate)

| Service | Licence / terms | Note |
|---|---|---|
| ElevenLabs text-to-speech API | commercial terms of service | Not called by anything in this repository. Rights to generated audio depend on the subscription plan and the voice used; free-tier audio is for non-commercial tests only. Check the current terms before publishing. |

## Media

This repository ships **no** photos, footage, music or sound effects. Stock libraries and archives
used in real productions generally allow use inside a finished film but not redistribution of the
files themselves, so they must never be committed here. The demo generates all of its pictures and
sounds from code.
