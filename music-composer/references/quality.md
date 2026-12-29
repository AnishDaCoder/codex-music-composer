# Audio review and revision

Review every finished mix, including Sound and DAW exports. Use the Python environment from [local production](local.md). Each local render runs this analysis and writes quality.json. For other mixes, or after editing, run from a writable project directory with a fresh report name.

```powershell
$py="$HOME/.venvs/music-composer/Scripts/python.exe"
& $py "$skill/scripts/quality.py" work/mix.wav --report work/review.json --candidate work/repaired.wav
```

Add --seconds 30 for a 30-second brief. Supply --bpm only for a known fixed pulse. Add --reference PATH only for a relevant authorized local comparison. Omit --candidate for loops, continuous transitions, intentionally hard cuts or analysis alone. The candidate is created only for flagged edge discontinuities or peak overload. It uses short edge fades and/or global attenuation. This can restore headroom but cannot reverse distortion already printed. The input remains untouched. Check the candidate's nested review before choosing it. Respect the generator's saving and editing workflow.

## Interpret before changing anything

Read global flags, then each four-second section, including the partial ending. Use timestamps to audition the issue in context. Compare the beginning, busiest section and ending in stereo and mono. Treat measurements as prompts. Avoid automatic genre penalties.

- Repetition and originality. Inspect repeated measures, repeats and reference_matches. These compare local two-second spectral patterns on a coarse time grid. They can miss offset, pitch or tempo changes and can match common textures. They cannot establish originality or search a music catalog. Listen for an overused hook, distinguish intentional ostinatos, and vary a response, ending or instrumentation where needed.
- Instrument realism. For editable scores check performance and renderer_warnings. Mark a single wind player with solo true or a section with solo false. Listen to exposed attacks, breathing, sample repetition, slides, release and handoffs. A stereo file alone cannot reliably identify individual player errors.
- Balance. Band percentages are relative power from sub through treble with boundaries in band_edges_hz. Review low_mid_buildup and sub_dominant on the actual instruments. Try register, note duration or fader changes first. Compare EQ at equal loudness.
- Groove. The dominant grid can be twice or half the strongest pulse. Check pulse_shift and groove_change against fills, swing, rubato and deliberate tempo changes. Weak periodicity means low confidence. Avoid quantizing feel away.
- Intensity. Read RMS and attacks per second alongside the harmony, texture and intended dramatic arc. A steady chase can pass with steady_intensity. For a missing climax try a sparser preceding section, a register lift or a rhythmic change. Emotion requires listening.
- Stereo. Negative correlation and mono loss greater than 5 dB merit a mono audition. Check polarity, stereo delays, bass focus and whether the lead disappears. Mono input cannot demonstrate width.
- Technical checks. Inspect approximate 4x oversampled peaks, integrated LUFS, silence, duration and joins. Verify final encoded audio and compare true peaks with FFmpeg when available. A null measurement indicates insufficient signal or duration.

## Revision policy

The renderer tries one separate candidate for eligible solo range corrections, flat velocity on selected acoustic parts, and repeated phrases tagged with role "lead". Set locked true to exclude a part from automatic note edits, ostinato true to protect a repeating lead pattern from the phrase change, or pass --no-revision to skip all score alternatives. Candidates preserve the original files. Compare both quality reports, including section flags, timing, performance, and source warnings. Audition before promotion. Reject regressions, respect deliberate repetition and keep one coherent set of audio, notation, MIDI and stems from the chosen take.

For other confirmed weak passages, make a targeted edit in a fresh working copy, render with --no-revision, then compare the same passage and adjacent transitions. Limit to two revision passes total unless the user requests more. Retain the original if improvement is uncertain. Never claim a numerical check proves artistic quality. Keep diagnostics in work unless requested.

To verify the installation run the runtime's Python on scripts/test_quality.py in a writable directory.

