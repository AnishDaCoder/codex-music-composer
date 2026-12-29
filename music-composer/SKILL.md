---
name: music-composer
description: Compose, arrange, render, mix or revise original music across genres and instrument families, including music quality checks, cinematic cues, game loops, songs, acoustic performances, MIDI, instrument stems and sheet music. Use for musical scoring and production, excluding speech-only, sound-effects-only and playback requests.
---

# Music Composer

Work autonomously within the brief. Preserve explicit constraints, supplied material and the user's existing production workflow. Infer missing choices from mood, destination and duration. State significant choices in the handoff. Use free resources first.

## Choose the production path

- For general new instrumental audio use the Sound plugin and its generate-audio skill by default. Translate the arrangement into a concrete performance description with duration, pulse, instrument roles, harmony, section changes, space and ending. Follow the plugin's continuation and loop guidance. Avoid promising isolated tracks from a stereo generation.
- For the user's preferred local composition workflow, offline work, precise notes, MIDI, notation, synced stems or programmatic revisions, read [local production](references/local.md). Write a fresh arrangement, then use the bundled renderer. Keep all synchronized outputs on the same performance. If Sound is unavailable use this path for original audio too.
- For a DAW project, use available authorized plugins and libraries, check their actual presets, and preserve source files. Offer consolidated stems and MIDI when native export is unavailable. Treat sampled choir voices as wordless. Write lyrics and vocal lines separately when requested. Confirm before replacing requested singing with an instrumental.

## Develop the music

Read [performance and arrangement](references/performance.md) for ensemble choices, phrasing and production. Choose a musical idea and a form that serve the scene. Decide where the listener's attention goes, how that changes, and what ends the piece. Budget bars against the clock, including pickups and decay. For long pieces, map sections and transitions before rendering.

Let the style determine rhythm and texture. A solo, a sparse ensemble or silence can carry a section. Include electronic drums, synth pads, pumping compression, risers and drops only where musically motivated. Use references for broad qualities. Compose original themes and accompaniment.

## Mandatory rules for symbolic music

Apply these rules to every newly composed symbolic part, including code, MIDI and DAW exports. Use [the local contract](references/local.md) and scripts/musicianship.py through render.py. With another sequencer implement equivalent validation and inspect exported events. Preserve explicitly fixed user material. Correct failed checks in the arrangement before delivery.

### Humanization and groove

Write clean rhythms for notation. Apply seeded signed timing shifts of 5–15 ms per attack group to performance MIDI and audio. Keep chord attacks together, preserve deliberate strums, avoid negative time and protect note order. Vary velocity with a phrase arc and meter-aware accents. In 4/4 emphasize beats 1 and 3, soften subdivisions and reduce marked ghost notes to about 55%. Shape sustained pads with continuous CC11 expression swells. Verify offsets, accents and dynamics in the actual performance. Reserve locked tracks for user-fixed performances.

### Voice leading and register separation

Assign every pitched track a role and enforce its concert-pitch lane before rendering. With C4 = MIDI 60, bass spans C1–C3 (24–48), chords and pads C3–G4 (48–67), and lead G4–C6 (67–84). Give other instruments explicit playable lanes. For a different tessitura, specify and justify a strict part-specific lane. Check actual instrument range too. Resolve conflicting shared boundary pitches, separate dense inner voices and thin or redistribute competing chord and pad tones. Check the resulting mix for masking because harmonics extend beyond fundamental pitch lanes.

### Functional harmony

Plan the key, Roman numerals and harmonic rhythm before writing pitched accompaniment. Give every change a tonal purpose. Establish tonic, prepare dominant tension and resolve it to tonic or an intentional deceptive destination. Resolve applied dominants to their targets. For suspended or passing dissonances document and check the resolution. Avoid independent random chord choices. Check bass against planned inversions and melody against guide tones.

Keep shared chord tones at the same pitch, favor stepwise motion in other voices and avoid voice crossing. Reject unsupported chord tones, large jumps and a third consecutive distinct root-position triad. Use inversions, seventh chords, suspensions or open voicings that serve the line. Review the entire progression by ear, including broken chords and handoffs across instruments.

## Review and deliver

For each rendered or generated mix follow [audio review and revision](references/quality.md). Run the offline analyzer on stereo exports, inspect the local renderer's automatic quality.json when present and compare any revision to the original. Use its time ranges to focus listening. Review repetition, possible resemblance to supplied material, instrument realism, masking, groove, emotional progression and mono compatibility. Check final exports after edits. If only a score is requested, restrict review to the music and playable parts.

Inspect the actual files. Check timing, rests, register, overlapping attacks, exposed joins, repetitive sections, dissonance and resolution against the intended sound. Review peaks, loudness, tails and stem alignment. Listen when tools allow, including quiet passages, the busiest passage and the ending. Repair issues at the source and rerender into a fresh directory. Stop when checks pass or report a concrete limitation. Distinguish listening from numerical testing.

Give the user the requested formats. For an editable package include the arrangement, MIDI, MusicXML, mix and aligned stems. For simple listening requests lead with playable audio. Identify approximations and avoid claims of live recording or finished engraving without verification.


