# Music Composer for Codex

Compose original music across genres with editable MIDI, MusicXML, WAV stems and MP3 previews. A drafting script turns a chord plan into voiced chords, bass and form, ready for a melody. The local renderer can add room or hall reverb, and one command downloads an optional, better instrument set. It supports swing, tempo changes and piano pedal, shapes note timing and dynamics, checks register and chord movement, and reports potential mix problems. You can also analyze an existing stereo mix.

## Install from GitHub

Copy this repository's URL from your browser. Paste it into Codex with this request, replacing the bracketed text.

> Use $skill-installer to install the music-composer folder from [repository URL]. Review the scripts and requirements, then set up the local Python environment using references/local.md and run all bundled test suites.

Alternatively, choose **Code → Download ZIP**, extract it, and copy the whole music-composer folder into the skills directory under your Codex home (by default ~/.codex/skills). See [local setup](music-composer/references/local.md) for dependency installation and testing.

## Try it

Start requests with $music-composer. Codex CLI 0.176.0 and later lists skills by name only by default, so a request to mix or check audio may not select this skill automatically.

> Use $music-composer to write an original 12-bar jazz waltz for flute, piano and upright bass. Use local rendering, check the mix and export MIDI, WAV and MusicXML.

> Use $music-composer to check my uploaded mix for mono cancellation, excessive bass and repeated sections. Give timestamps and preserve my original.

## Requirements and limits

The local workflow uses Python 3.12 and the [pinned dependencies](music-composer/scripts/requirements.txt). First setup requires package access. Windows and x86-64 Linux are the tested platforms. Sample quality depends on the SoundFont. The optional Sound workflow requires separate access. Generated stereo files do not provide editable notes. [Quality checks](music-composer/references/quality.md) guide listening and cannot certify originality or artistic quality.

Third-party software and sound banks are installed separately under their own licenses. This repository contains the skill and its tests.
