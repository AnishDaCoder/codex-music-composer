# Drafting accompaniment

Use scripts/compose.py to turn a chord plan into a draft arrangement with voiced chords, a bass line and a section layout. It writes no melody. Skip it when the accompaniment itself is the idea, such as a riff, counterpoint or a texture its patterns cannot express, and write those notes directly.

## Workflow

1. Write a sketch in the project directory.
2. Run compose.py with the environment from [local production](local.md): `python scripts/compose.py work/sketch.json work/draft.json`. The output path must be new. It prints JSON with valid and either sections or errors, and exits 1 when the sketch cannot be used.
3. Compose an original melody. Use the printed start and beats of each section, in quarter notes, to place phrases. Add it to tracks in the draft with role lead.
4. Revise the draft as a starting point. Change repeated bars, add fills and breaks, shape velocities by phrase and thin the accompaniment under the melody. Repeated sections start out nearly identical.
5. Run validate.py, then render.py.

## Sketch

```json
{"title":"Harbor waltz","bpm":132,"meter":"3/4","key":"F","seed":8,"reverb":"room",
 "form":["A","A","B","A"],
 "sections":{
  "A":{"harmony":[["I7",1],["vi7",1],["ii7",1],["V7",1]],"chords":"offbeat","bass":"walk"},
  "B":{"harmony":[["vi7",1],["iii7",1],["ii7",0.5],["V7",0.5],["I",1]],"chords":"sustain","bass":"sustain","dynamic":60}},
 "chords":{"name":"Piano","program":0,"voices":4},
 "bass":{"name":"Upright bass","program":32}}
```

- bpm, key, form, sections and at least one of chords or bass are required. title, composer, meter, seed, tail, harmony_style, reverb, tempo, swing and swing_grid work as in the arrangement contract. Choose reverb for each piece with [the reverb guide](performance.md#choose-the-reverb).
- harmony pairs are [Roman numeral, length in bars]. Each section must fill whole bars, and chords change on the eighth-note grid or the written beat unit if finer. In 7/8, split a bar as 4/7 and 3/7, written to six decimals. Write iiø7 for the usual minor-key ii chord, since iio7 is fully diminished.
- dynamic is the written velocity from 20 to 110, default 72.
- chords and bass take name, program and optional lane, db, pan, reverb and swing. chords also takes pedal, role (chords or pad) and voices (3 or 4). Use 4 voices for seventh chords.

| Part | Patterns (default sustain) |
|---|---|
| chords | sustain, pulse (each beat), offbeat (beats 2 and 4, or 2 and 3 in 3/4), arpeggio, rest |
| bass | sustain, pulse, root_fifth, walk, rest |

Beats follow the meter. 6/8 has two and 7/8 is grouped 2+2+3. Use arpeggio in every section where the chords play or in none, because the validator reads a mixed part as separate chords.

## When a draft fails

Voicings keep common tones, move each voice by at most a fifth and avoid a third consecutive root-position triad. If no voicing works, use an inversion such as I6 or V65, change the voice count or widen the lane. A dominant moving to a predominant or to iii, including across a section boundary, needs harmony_style flexible. Changing seed alters only walking bass choices and performance timing.
