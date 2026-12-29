# Mandatory rules for symbolic music

Apply these rules to every newly composed symbolic part, including code, MIDI and DAW exports. Use [the local contract](local.md) and check each arrangement with scripts/validate.py before render.py. With another sequencer implement equivalent validation and inspect exported events. Preserve explicitly fixed user material. Correct failed checks in the arrangement before delivery.

## Humanization and groove

Write clean rhythms for notation. Apply seeded signed timing shifts of 5–15 ms per attack group to performance MIDI and audio. Keep chord attacks together, preserve deliberate strums, avoid negative time and protect note order. Vary velocity with a phrase arc and meter-aware accents. In 4/4 emphasize beats 1 and 3, soften subdivisions and reduce marked ghost notes to about 55%. Shape sustained pads with continuous CC11 expression swells. Verify offsets, accents and dynamics in the actual performance. Reserve locked tracks for user-fixed performances.

## Voice leading and register separation

Assign every pitched track a role and enforce its concert-pitch lane before rendering. With C4 = MIDI 60, bass spans C1–C3 (24–48), chords and pads C3–G4 (48–67), and lead G4–C6 (67–84). Give other instruments explicit playable lanes. For a different tessitura, specify and justify a strict part-specific lane. Check actual instrument range too. Resolve conflicting shared boundary pitches, separate dense inner voices and thin or redistribute competing chord and pad tones. Check the resulting mix for masking because harmonics extend beyond fundamental pitch lanes.

## Functional harmony

Plan the key, Roman numerals and harmonic rhythm before writing pitched accompaniment. Give every change a tonal purpose. Establish tonic, prepare dominant tension and resolve it to tonic or an intentional deceptive destination. For blues, rock or modal writing that moves otherwise, set harmony_style to flexible and state the choice. Resolve applied dominants to their targets. For suspended or passing dissonances document and check the resolution. Avoid independent random chord choices. Check bass against planned inversions and melody against guide tones.

Keep shared chord tones at the same pitch, favor stepwise motion in other voices and avoid voice crossing. Reject unsupported chord tones, large jumps and a third consecutive distinct root-position triad. Use inversions, seventh chords, suspensions or open voicings that serve the line. Review the entire progression by ear, including broken chords and handoffs across instruments.
