# Local production

Work in a writable project directory. Use the installed skill directory as $skill. Adjust it for a custom Codex home or a downloaded folder. Review the scripts and dependencies first. Create an isolated environment once outside the repository. Reuse it for later renders.

Windows PowerShell with Python 3.12

```powershell
$skill="$HOME/.codex/skills/music-composer"
$envDir="$HOME/.venvs/music-composer"
py -3.12 -m venv $envDir
$py="$envDir/Scripts/python.exe"
& $py -m pip install --no-deps -r "$skill/scripts/requirements.txt"
& $py "$skill/scripts/test_quality.py"
& $py "$skill/scripts/test_musicianship.py"
& $py "$skill/scripts/test_validation.py"
& $py "$skill/scripts/test_compose.py"
& $py "$skill/scripts/test_sound.py"
& $py "$skill/scripts/test_playing.py"
# Optional: better instruments, a 32 MB download
# & $py "$skill/scripts/sounds.py"
& $py "$skill/scripts/render.py" list
 # After writing an arrangement, check it, then render to a new directory
# & $py "$skill/scripts/validate.py" work/piece.json
# & $py "$skill/scripts/render.py" work/piece.json work/take1
```

macOS or Linux with Python 3.12

```bash
skill="$HOME/.codex/skills/music-composer"
envDir="$HOME/.venvs/music-composer"
python3.12 -m venv "$envDir"
py="$envDir/bin/python"
"$py" -m pip install --no-deps -r "$skill/scripts/requirements.txt"
"$py" "$skill/scripts/test_quality.py"
"$py" "$skill/scripts/test_musicianship.py"
"$py" "$skill/scripts/test_validation.py"
"$py" "$skill/scripts/test_compose.py"
"$py" "$skill/scripts/test_sound.py"
"$py" "$skill/scripts/test_playing.py"
# Optional: better instruments, a 32 MB download
# "$py" "$skill/scripts/sounds.py"
"$py" "$skill/scripts/render.py" list
# After writing an arrangement, check it, then render to a new directory
# "$py" "$skill/scripts/validate.py" work/piece.json
# "$py" "$skill/scripts/render.py" work/piece.json work/take1
```

Keep --no-deps. The requirements file pins every package needed and omits pyaudio, which is only for live playback and needs PortAudio headers to build on Linux. A pip check warning about the missing pyaudio is expected. First setup needs package access. After installation local rendering is offline. The default bank is TimGM6mb from pretty_midi. Offer to run scripts/sounds.py once for better instruments. It downloads GeneralUser GS from its author's GitHub repository, checks the file, and stores it in the environment, and render.py then uses it by default. Its license allows private and commercial music, but its author cannot confirm the origin of every sample, so tell the user before installing it for commercial work. report.json names the bank used. Supply --bank PATH for a trusted compatible GM SF2, or for the bundled bank when an older piece must sound the same. Check the preset list. For missing timbres use authorized sample libraries or disclose substitutions. Preserve license terms.

## Arrangement contract

To draft chords and bass from a chord plan, see [drafting accompaniment](compose.md).

```json
{"title":"Glass","bpm":86,"meter":"3/4","fifths":1,"seed":5,"tail":2,
 "tracks":[{"name":"Flute","role":"lead","program":73,"db":-2,"pan":72,"gate":0.91,
 "jitter":6,"vary":3,"notes":[[0,1,"B4",72],[1,0.5,74,79,8],[1.5,1.5,69,61]]}]}
```

Generate JSON programmatically for substantial music. Each event is [onset, written duration, concert MIDI note or name, velocity, optional signed delay in ms]. Use quarter notes from zero even in compound meter. A 6/8 bar lasts 3 quarters. BPM counts quarters. Use clean fractions for notation. Align chord tones and apply separate delays for strums. Use separate parts for independent voices with overlapping rhythms. Use zero-based GM programs 0–127, up to 15 pitched tracks plus one program "drums" with GM hit numbers. Use equal written durations for simultaneous kit hits. Pan 0–127 defaults to 64. Jitter defaults to 10 ms (bound 5–15), vary defaults to 2 velocity units (bound 1–5). Deliberate event delays are additive. Gate scales sounding duration. Key fifths run from -7 to 7. One meter per render. For bends, additional CC curves or changing meters adapt a working copy of the scripts folder, keeping timing consistent across stems and MIDI. export.py writes MIDI and MusicXML, synth.py renders stems and the mix, and render.py runs both and the review.

Optional playing controls. Read [the playing guide](performance.md#shape-the-performance) before choosing values. Beats are written quarter notes throughout.

| Field | Where | Value |
|---|---|---|
| tempo | top level | Changes after the opening bpm, such as [[28,104],[32,72,"ramp"]]. A ramp moves steadily from the previous change to this one, so place a plain change where a ritardando should begin |
| swing | top level or track | Share of each pair taken by the first note, from 0.5 (straight) to 0.75. 0.67 is a triplet feel. A track value overrides the piece, and locked tracks stay straight unless they set their own |
| swing_grid | top level | 8 for swung eighths (default) or 16 for swung sixteenths. Meters counted in eighths need 16 |
| pedal | pitched track | [[down,up],...] or "harmony" to change the pedal at each chord of the harmony plan |

Write swung rhythms as straight eighths or sixteenths. The score stays readable with a swing marking while the audio and MIDI swing. Triplets and other rhythms off the straight grid are left alone. Tempo changes appear in the score, but pedal marks do not.

Output must be a new folder. While iterating, pass --no-mp3 to skip the MP3 encode, the slowest step on longer pieces, and --no-revision when no score alternative is wanted. Skipping the MP3 leaves the mix, stems, MIDI and score unchanged but omits the MP3 peak warning. Render without --no-mp3 for delivery. The 44.1 kHz stereo float stems share gain and timeline. Sum at unity to reproduce the 24-bit mix before rounding. Track db affects audio only. Set the top-level "reverb" to "none", "room" or "hall" to suit the piece, following [the reverb guide](performance.md#choose-the-reverb). The default is "none". Each track takes an optional reverb amount from 0 to 2, by default 1, or 0.3 for the bass role and 0.5 for drums. The reverb is written as reverb.wav, an extra stem that belongs in the sum, so the instrument stems stay dry. Allow a tail of at least 3 seconds for hall. Master gain aims at lufs (default -16) with a 0.83 sample peak ceiling. Inspect report.json and recheck compressed audio. Change tail in seconds for decays. For a precise loop render three connected passes and extract the middle cycle at sample boundaries from every stem and mix. Audition repeated joins. Use WAV for seamless looping.

The MusicXML is a concert-pitch working score. Check spelling, ties, percussion positions, rests and staff splits before printing. For PDF use an available notation editor and inspect pages. For long sessions render in sections with overlap and a common gain reference. Avoid independently normalizing adjoining cues.

## Strict symbolic inputs

Run scripts/validate.py on the arrangement before rendering. It prints JSON with valid, the failing stage and errors, and exits 1 when invalid. The json stage reports the first syntax error, schema lists every bad field with its path, music reports the first broken musical rule, and export reports rhythms that cannot be written as MIDI and MusicXML. Write triplets as exact fractions or to at least six decimals, since 0.333 fails. Fix and rerun until valid. render.py checks fields and musical rules before creating the output folder and removes the folder if a later step fails. Unknown fields are errors.

Add role to older JSON before rendering. Pitched roles are bass, chords, pad, lead, or other. Other requires lane, e.g. "lane":["C3","E5"]. A custom lane replaces the role bounds. Use solo false for polyphonic sections of normally monophonic instruments. Mark ghosts with "ghost_beats":[1.5] or "ghost_notes":[[1.5,38]] for one specific MIDI key. Use locked true only for a fixed part. It preserves written velocity and delay and disables generated CC11. Lane and harmony validation still apply.

For chord and pad tracks supply a top-level music21 key ("C" major or "a" minor) and harmony pairs [quarter-note onset, Roman numeral]. Split sustained chords at changes, and put nonchord ornaments in a separate melodic voice. Use the same plan across instruments. For example:

```json
{"bpm":104,"key":"C","harmony":[[0,"I"],[4,"IV"],[8,"V7"],[12,"I"]],
 "tracks":[{"name":"Strings","program":48,"role":"pad","notes":[
 [0,4,52,70],[0,4,55,70],[0,4,60,70],
 [4,4,53,70],[4,4,57,70],[4,4,60,70],
 [8,4,53,75],[8,4,55,75],[8,4,59,75],[8,4,62,75],
 [12,4,52,66],[12,4,55,66],[12,4,60,66]]}]}
```

By default harmony_style is "functional", which rejects a dominant moving to a predominant or to iii. Set "harmony_style":"flexible" when blues, rock or modal writing calls for V7-IV, bVII-IV or similar motion. It relaxes only that rule. Applied chords must still resolve, and voicing checks still apply. Numerals follow the key, so I7 in C has B natural. Write Ib7 and IVb7 for blues dominant sevenths.

The validator checks chord attacks against the plan, applies common-tone and movement checks within a part, and groups single-note arpeggios per planned change. It screens dominant backtracking and applied chord targets. Manually verify melody resolution, bass function, cross-part voicings, mixed textures and cadences. Inspect quality.json lanes and performance.mid. Uniform-velocity warnings from the source review describe the written input. Check the performed velocity curve before accepting an additional revision.
