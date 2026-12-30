---
name: music-composer
description: Compose, arrange, render, mix or revise original music across genres and instrument families, including music quality checks, cinematic cues, game loops, songs, acoustic performances, MIDI, instrument stems and sheet music. Use for musical scoring and production, excluding speech-only, sound-effects-only and playback requests.
---

# Music Composer

Work autonomously within the brief. Preserve explicit constraints, supplied material and the user's existing production workflow. Infer missing choices from mood, destination and duration. State significant choices in the handoff. Use free resources first.

## Choose the production path

- For general new instrumental audio use the Sound plugin and its generate-audio skill by default. Translate the arrangement into a concrete performance description with duration, pulse, instrument roles, harmony, section changes, space and ending. Follow the plugin's continuation and loop guidance. Avoid promising isolated tracks from a stereo generation.
- For offline work, precise notes, MIDI, notation, synced stems or programmatic revisions, read [local production](references/local.md). Write a fresh arrangement, then use the bundled renderer. Keep all synchronized outputs on the same performance. If Sound is unavailable use this path for original audio too.
- For a DAW project, use available authorized plugins and libraries, check their actual presets, and preserve source files. Offer consolidated stems and MIDI when native export is unavailable. Treat sampled choir voices as wordless. Write lyrics and vocal lines separately when requested. Confirm before replacing requested singing with an instrumental.
- To check an existing mix without composing, go directly to [audio review and revision](references/quality.md).

## Develop the music

Read [performance and arrangement](references/performance.md) for ensemble choices, phrasing and production. Choose a musical idea and a form that serve the scene. Decide where the listener's attention goes, how that changes, and what ends the piece. Budget bars against the clock, including pickups and decay. For long pieces, map sections and transitions before rendering.

Let the style determine rhythm and texture. A solo, a sparse ensemble or silence can carry a section. Include electronic drums, synth pads, pumping compression, risers and drops only where musically motivated. Use references for broad qualities. Compose original themes and accompaniment.

## Write symbolic parts

Before writing or revising any symbolic part, including code, MIDI, notation and DAW exports, read [symbolic rules](references/symbolic.md). They are mandatory for every newly composed part and cover humanization, register lanes, voice leading and functional harmony. To draft voiced chords, bass and form from a chord plan, read [drafting accompaniment](references/compose.md), then write the melody and revise the draft. Skip the symbolic rules for generated stereo audio and for reviews of an existing mix.

## Review and deliver

For each rendered or generated mix follow [audio review and revision](references/quality.md). Run the offline analyzer on stereo exports, inspect the local renderer's automatic quality.json when present and compare any revision to the original. Use its time ranges to focus listening. Review repetition, possible resemblance to supplied material, instrument realism, masking, groove, emotional progression and mono compatibility. Check final exports after edits. If only a score is requested, restrict review to the music and playable parts.

Inspect the actual files. Check timing, rests, register, overlapping attacks, exposed joins, repetitive sections, dissonance and resolution against the intended sound. Review peaks, loudness, tails and stem alignment. Listen when tools allow, including quiet passages, the busiest passage and the ending. Repair issues at the source and rerender into a fresh directory. Stop when checks pass or report a concrete limitation. Distinguish listening from numerical testing.

Give the user the requested formats. For an editable package include the arrangement, MIDI, MusicXML, mix and aligned stems. For simple listening requests lead with playable audio. Identify approximations and avoid claims of live recording or finished engraving without verification.


