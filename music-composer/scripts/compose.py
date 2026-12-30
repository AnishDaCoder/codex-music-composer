"""Draft chord voicings, bass and form from a sketch. The melody is left to the composer."""
import argparse
import json
import random
import sys
from fractions import Fraction
from itertools import combinations
from pathlib import Path

import music21 as m

import schema
from musicianship import HARMONY_STYLES, midi
from validate import report

CHORD_PATTERNS = ('sustain', 'pulse', 'offbeat', 'arpeggio', 'rest')
BASS_PATTERNS = ('sustain', 'pulse', 'root_fifth', 'walk', 'rest')
# One semitone inside the shared lane boundaries, so parts cannot collide there.
CHORD_RANGE, BASS_RANGE = (48, 66), (24, 47)
MAX_LEAP = 7

SKETCH = {
    'title': (schema.text, None), 'composer': (schema.text, None),
    'bpm': (schema.number(4, 1000), schema.REQUIRED), 'meter': (schema.meter, None),
    'key': (schema.key, schema.REQUIRED), 'seed': (schema.seed, None), 'tail': (schema.number(0), None),
    'harmony_style': (schema.choice(*HARMONY_STYLES), None), 'reverb': schema.TOP['reverb'],
    'tempo': schema.TOP['tempo'], 'swing': schema.TOP['swing'], 'swing_grid': schema.TOP['swing_grid'],
    'form': ([schema.name], schema.REQUIRED), 'sections': (None, schema.REQUIRED),
    'chords': (None, None), 'bass': (None, None),
}
SECTION = {
    'harmony': ([schema.row(('chord', schema.numeral), ('bars', schema.number(above=0)))], schema.REQUIRED),
    'chords': (schema.choice(*CHORD_PATTERNS), None), 'bass': (schema.choice(*BASS_PATTERNS), None),
    'dynamic': (schema.integer(20, 110), None),
}
PART = {
    'name': (schema.name, schema.REQUIRED), 'program': (schema.integer(0, 127), schema.REQUIRED),
    'lane': schema.TRACK['lane'], 'db': schema.TRACK['db'], 'pan': schema.TRACK['pan'], 'reverb': schema.TRACK['reverb'],
    'swing': schema.TRACK['swing'],
}
CHORD_PART = {**PART, 'role': (schema.choice('chords', 'pad'), None), 'voices': (schema.integer(3, 4), None),
              'pedal': schema.TRACK['pedal']}


def check(sketch):
    errors = schema.check_fields(sketch, SKETCH, '')
    if errors:
        return errors
    sections = sketch['sections']
    if not isinstance(sections, dict):
        return [dict(path='sections', message='must be an object')]
    for label, section in sections.items():
        errors += schema.check_fields(section, SECTION, f'sections.{label}')
    for i, label in enumerate(sketch['form']):
        if label not in sections:
            errors.append(dict(path=f'form[{i}]', message=f'has no section named {label}'))
    if not sketch['form']:
        errors.append(dict(path='form', message='must name at least one section'))
    for part, fields in (('chords', CHORD_PART), ('bass', PART)):
        if part in sketch:
            errors += schema.check_fields(sketch[part], fields, part)
    if 'chords' not in sketch and 'bass' not in sketch:
        errors.append(dict(path='$', message='needs a chords part, a bass part or both'))
    if errors:
        return errors
    meter = sketch.get('meter', '4/4')
    bar, unit = sum(beat_lengths(meter)), min(Fraction(4, int(meter.split('/')[1])), Fraction(1, 2))
    for label, section in sections.items():
        total = sum(exact(bars) for _, bars in section['harmony'])
        if not total or total.denominator != 1:
            errors.append(dict(path=f'sections.{label}.harmony', message='must fill a whole number of bars'))
        elif any((exact(bars) * bar / unit).denominator != 1 for _, bars in section['harmony']):
            errors.append(dict(path=f'sections.{label}.harmony', message='must change chords on the meter grid'))
    return errors


def exact(value):
    return Fraction(value).limit_denominator(48)


def plain(value):
    return int(value) if value.denominator == 1 else float(value)


def beat_lengths(meter):
    """Felt beats of one bar in quarter notes: 6/8 has two, 7/8 is grouped 2+2+3."""
    count, below = map(int, meter.split('/'))
    unit = Fraction(4, below)
    if below < 8:
        return [unit] * count
    if count % 3 == 0:
        return [3 * unit] * (count // 3)
    if count % 2 == 0:
        return [2 * unit] * (count // 2)
    return [2 * unit] * ((count - 3) // 2) + [3 * unit] if count > 1 else [unit]


def lay_out(sketch):
    """Return one slot per chord in playing order, and the start of each section."""
    key = m.key.Key(sketch['key'])
    bar = sum(beat_lengths(sketch.get('meter', '4/4')))
    slots, sections, now = [], [], Fraction(0)
    for label in sketch['form']:
        section, start = sketch['sections'][label], now
        for figure, bars in section['harmony']:
            end = now + exact(bars) * bar
            slots.append(dict(start=now, end=end, figure=figure, chord=m.roman.RomanNumeral(figure, key),
                              section=section))
            now = end
        sections.append(dict(name=label, start=plain(start), beats=plain(now - start),
                             bars=plain((now - start) / bar)))
    return slots, sections


def attacks(slot, pattern, meter):
    """Return (onset, duration) pairs for a pattern inside one slot."""
    start, end = slot['start'], slot['end']
    if pattern == 'sustain_whole':
        return [(start, end - start)]
    beats = beat_lengths(meter)
    unit = Fraction(4, int(meter.split('/')[1]))
    offsets = [sum(beats[:i], Fraction(0)) for i in range(len(beats))]
    bar = sum(beats)
    grid = list(zip(offsets, beats))
    if pattern == 'sustain':
        grid = [(Fraction(0), bar)]
    elif pattern == 'root_fifth':
        chosen = offsets[::2] if len(beats) % 2 == 0 else offsets[:1]
        grid = [(at, after - at) for at, after in zip(chosen, chosen[1:] + [bar])]
    elif pattern == 'offbeat':
        if len(beats) == 1:
            grid = [(i * unit, unit) for i in range(1, int(bar / unit))] or grid
        else:
            grid = grid[1::2] if len(beats) % 2 == 0 else grid[1:]
    elif pattern == 'arpeggio':
        step = min(unit, Fraction(1, 2))
        grid = [(i * step, step) for i in range(int(bar / step))]
    found, bar_start = [], start // bar * bar
    while bar_start < end:
        found += [(bar_start + at, min(length, end - bar_start - at)) for at, length in grid
                  if start <= bar_start + at < end]
        bar_start += bar
    if not found or (pattern != 'offbeat' and found[0][0] > start):
        until = found[0][0] if found else end
        found.insert(0, (start, until - start))
    return found


def playable(part, default):
    """Intersect the lane with the instrument's sounding range."""
    low, high = map(midi, part['lane']) if 'lane' in part else default
    instrument = m.instrument.instrumentFromMidiProgram(part['program'])

    def sounding(note):
        return note.transpose(instrument.transposition).midi if instrument.transposition else note.midi

    if instrument.lowestNote:
        low = max(low, sounding(instrument.lowestNote))
    if instrument.highestNote:
        high = min(high, sounding(instrument.highestNote))
    if high - low < 11:
        raise ValueError(f"{part['name']} needs at least an octave inside its lane and instrument range")
    return low, high


def candidates(chord, low, high, voices):
    """List (voicing, own cost, is root-position triad) options for one chord."""
    pcs = set(chord.pitchClasses)
    root, third, fifth, seventh = (p and p.pitchClass for p in
                                   (chord.root(), chord.third, chord.fifth, chord.seventh))
    needed = pcs
    if len(pcs) > voices:
        colours = [p.pitchClass for p in chord.pitches if p.pitchClass not in (root, third, fifth, seventh)]
        inverted = [root] if chord.bass().pitchClass != root else []
        needed = {pc for pc in [*inverted, third, seventh, *colours[-1:]][:voices] if pc is not None}
    centre = (low + high) / 2
    options = []
    for notes in combinations([k for k in range(low, high + 1) if k % 12 in pcs], voices):
        used = [k % 12 for k in notes]
        if not needed <= set(used):
            continue
        cost = abs(sum(notes) / voices - centre) * .3
        cost += sum(1.5 for a, b in zip(notes, notes[1:]) if b - a == 1)
        cost += 2 * max(0, used.count(third) - 1)
        options.append((notes, cost, len(pcs) == 3 and set(used) == pcs and used[0] == root))
    return options


def connected(before, after):
    shared = {k % 12 for k in before} & {k % 12 for k in after}
    return (shared <= {k % 12 for k in set(before) & set(after)}
            and all(abs(a - b) <= MAX_LEAP for a, b in zip(before, after)))


def voice(slots, low, high, voices):
    """Find the smoothest voicings that keep common tones and vary root-position triads."""
    paths, previous, history = {(None, 0): (0, None)}, None, []
    for slot in slots:
        reached = {}
        for notes, own, basic in candidates(slot['chord'], low, high, voices):
            for (before, run), (cost, _) in paths.items():
                if before and slot['figure'] == previous and notes != before:
                    continue
                if before and not connected(before, notes):
                    continue
                count = run if notes == before else run + 1 if basic else 0
                if count > 2:
                    continue
                total = cost + own + (sum(abs(a - b) for a, b in zip(before, notes)) if before else 0)
                state = notes, count
                if state not in reached or total < reached[state][0]:
                    reached[state] = total, (before, run)
        if not reached:
            raise ValueError(f"No smooth voicing for {slot['figure']} at beat {plain(slot['start'])}. "
                             'Try another inversion, chord, voice count or a wider lane')
        history.append(reached)
        paths, previous = reached, slot['figure']
    state = min(paths, key=lambda s: paths[s][0])
    result = []
    for reached in reversed(history):
        result.append(state[0])
        state = reached[state][1]
    return result[::-1]


def write_chords(slots, part, meter):
    active = [s for s in slots if s['section'].get('chords', 'sustain') != 'rest']
    patterns = {s['section'].get('chords', 'sustain') for s in active}
    if 'arpeggio' in patterns and len(patterns) > 1:
        raise ValueError('Use arpeggio in every section where the chords play, or in none')
    notes = []
    for slot, voicing in zip(active, voice(active, *playable(part, CHORD_RANGE), part.get('voices', 3))):
        pattern = slot['section'].get('chords', 'sustain')
        velocity = slot['section'].get('dynamic', 72)
        hits = attacks(slot, 'sustain_whole' if pattern == 'sustain' else pattern, meter)
        if pattern == 'arpeggio':
            if len(hits) < len(voicing):
                raise ValueError(f"{slot['figure']} at beat {plain(slot['start'])} is too short to arpeggiate")
            wave = voicing + voicing[-2:0:-1]
            notes += [[plain(at), plain(length), wave[i % len(wave)], velocity]
                      for i, (at, length) in enumerate(hits)]
        else:
            notes += [[plain(at), plain(length), k, velocity] for at, length in hits for k in voicing]
    return notes


def nearest(pcs, low, high, target):
    return min((k for k in range(low, high + 1) if k % 12 in pcs), key=lambda k: (abs(k - target), k))


def walk(slot, start, target, count, low, high, scale, rng):
    """Move by chord tones toward the next bass note and approach it by step."""
    line = [start]
    pcs = set(slot['chord'].pitchClasses)
    for i in range(1, count):
        here = line[-1]
        if i == count - 1 and target != start:
            steps = [k for k in range(max(low, target - 2), min(high, target + 2) + 1) if k not in (target, here)]
            line.append(min(steps, key=lambda k: (abs(k - here) + 2 * (k % 12 not in scale), k)))
            continue
        aim = here + (target - here) / (count - i)
        tones = [k for k in range(max(low, here - 7), min(high, here + 7) + 1) if k % 12 in pcs and k != here]
        fresh = [k for k in tones if k not in line[-3:]] or tones
        line.append(rng.choice(sorted(fresh, key=lambda k: (abs(k - aim), k))[:2]))
    return line


def write_bass(slots, part, meter, key, rng):
    low, high = playable(part, BASS_RANGE)
    middle = (low + high) / 2
    scale = {p.pitchClass for p in m.key.Key(key).pitches}
    roots, last = [], middle
    for slot in slots:
        pc = slot['chord'].bass().pitchClass
        last = nearest({pc}, low, high, last + (middle - last) * .25)
        roots.append(last)
    notes = []
    for i, (slot, start) in enumerate(zip(slots, roots)):
        pattern = slot['section'].get('bass', 'sustain')
        if pattern == 'rest':
            continue
        hits = attacks(slot, 'pulse' if pattern == 'walk' else pattern, meter)
        line = [start] * len(hits)
        if pattern == 'walk':
            target = roots[i + 1] if i + 1 < len(roots) else start
            line = walk(slot, start, target, len(hits), low, high, scale, rng)
        elif pattern == 'root_fifth' and slot['chord'].fifth:
            other = nearest({slot['chord'].fifth.pitchClass}, low, high, start)
            line = [other if j % 2 else start for j in range(len(hits))]
        velocity = slot['section'].get('dynamic', 72) + 4
        notes += [[plain(at), plain(length), k, velocity] for (at, length), k in zip(hits, line)]
    return notes


def compose(sketch):
    """Return a validated arrangement and the section map for placing a melody."""
    errors = check(sketch)
    if errors:
        raise ValueError('\n'.join(f"{e['path']}: {e['message']}" for e in errors))
    meter = sketch.get('meter', '4/4')
    slots, sections = lay_out(sketch)
    arrangement = {k: sketch[k] for k in ('title', 'composer', 'bpm', 'key', 'seed', 'tail', 'harmony_style', 'reverb',
                                          'tempo', 'swing', 'swing_grid')
                   if k in sketch}
    arrangement['meter'] = meter
    arrangement['harmony'] = [[plain(s['start']), s['figure']] for i, s in enumerate(slots)
                              if not i or s['figure'] != slots[i - 1]['figure']]
    arrangement['tracks'] = []
    for label in ('chords', 'bass'):
        if label not in sketch:
            continue
        part = sketch[label]
        track = {k: v for k, v in part.items() if k != 'voices'}
        track.setdefault('role', label)
        track.update(vary=3, notes=write_chords(slots, part, meter) if label == 'chords' else
                     write_bass(slots, part, meter, sketch['key'], random.Random(sketch.get('seed', 31))))
        arrangement['tracks'].append(track)
    result = report(json.dumps(arrangement))
    if not result['valid']:
        raise ValueError('\n'.join(e['message'] if e['path'] == '$' else f"{e['path']}: {e['message']}"
                                   for e in result['errors']))
    return arrangement, sections


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sketch', type=Path, help='Sketch JSON path')
    parser.add_argument('output', type=Path, help='New arrangement JSON path')
    a = parser.parse_args()
    if a.output.exists():
        parser.error('Choose a new output path')
    try:
        arrangement, sections = compose(json.loads(a.sketch.read_text(encoding='utf-8-sig')))
    except ValueError as error:
        print(json.dumps(dict(valid=False, errors=str(error).split('\n')), indent=2))
        sys.exit(1)
    with a.output.open('x', encoding='utf8') as f:
        json.dump(arrangement, f)
    print(json.dumps(dict(valid=True, output=str(a.output), sections=sections), indent=2))
