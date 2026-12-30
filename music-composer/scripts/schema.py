"""Check the fields, types and ranges of an arrangement before any musical rule."""
import math
import re
from difflib import get_close_matches

import music21 as m

from musicianship import HARMONY_STYLES, LANES, midi

REQUIRED = object()
# music21 reads unknown text such as VIII or I7xyz as a different chord without failing.
CHORD = (r'[#b-]*(?:VII|VI|IV|V|III|II|I|vii|vi|iv|v|iii|ii|i|N|Cad|It|Ger|Fr|Sw)'
         r'(?:[\d#b+oø°-]|/(?=[\doø])|sus|\[[^\]]*\])*')
NUMERAL = re.compile(f'{CHORD}(?:/{CHORD})*')


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def is_integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def number(lo=-math.inf, hi=math.inf, above=None):
    def check(value):
        if not is_number(value):
            return 'must be a finite number'
        if above is not None and value <= above:
            return f'must be greater than {above}'
        if not lo <= value <= hi:
            return f'must be at least {lo}' if hi == math.inf else f'must be from {lo} to {hi}'
    return check


def integer(lo, hi):
    def check(value):
        if not is_integer(value) or not lo <= value <= hi:
            return f'must be an integer from {lo} to {hi}'
    return check


def text(value):
    if not isinstance(value, str):
        return 'must be text'


def name(value):
    if not isinstance(value, str) or not value.strip():
        return 'must be non-empty text'


def flag(value):
    if not isinstance(value, bool):
        return 'must be true or false'


def seed(value):
    if not is_integer(value) and not isinstance(value, str):
        return 'must be an integer or text'


def choice(*options):
    def check(value):
        if value not in options:
            return 'must be one of ' + ', '.join(options)
    return check


def meter(value):
    match = re.fullmatch(r'(\d{1,3})/(\d{1,3})', value) if isinstance(value, str) else None
    if not match or not 1 <= int(match[1]) <= 255 or int(match[2]) not in (1, 2, 4, 8, 16, 32, 64, 128):
        return 'must look like "4/4" with a power of two below the line'


def key(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Ga-g][#b-]?', value):
        return 'must be a tonic such as "C" or "Bb" for major, "a" or "f#" for minor'
    if abs(m.key.Key(value).sharps) > 7:
        return 'needs more than seven sharps or flats, use the enharmonic key'


def program(value):
    if value != 'drums' and integer(0, 127)(value):
        return 'must be an integer from 0 to 127 or "drums"'


def pitch(value):
    message = 'must be a MIDI note from 0 to 127 or a name such as "F#4"'
    if isinstance(value, str):
        if not re.fullmatch(r'[A-Ga-g][#b]*-?\d+', value):
            return message
        value = midi(value)
    if integer(0, 127)(value):
        return message


def row(*fields, optional=0):
    """Check a list by position. Each field is a (label, check) pair."""
    def check(value):
        if not isinstance(value, list) or not len(fields) - optional <= len(value) <= len(fields):
            return 'must be a list of [' + ', '.join(label for label, _ in fields) + ']'
        problems = [f'{label} {problem}' for item, (label, test) in zip(value, fields)
                    if (problem := test(item))]
        return '; '.join(problems) or None
    return check


def numeral(value):
    if not isinstance(value, str) or not NUMERAL.fullmatch(value):
        return 'must be a Roman numeral such as "ii7", "bVII" or "V7/V"'


def swing_grid(value):
    if is_number(value) and value in (8, 16):
        return None
    return 'must be 8 for swung eighths or 16 for swung sixteenths'


def pedal(value):
    if value == 'harmony':
        return None
    span = row(('down', number(0)), ('up', number(0)))
    if not isinstance(value, list) or any(span(item) for item in value):
        return 'must be "harmony" or a list of [down beat, up beat] pairs'
    beats = [beat for item in value for beat in item]
    if beats != sorted(beats) or any(down == up for down, up in value):
        return 'must have each press before its release, in order, without overlaps'


TOP = {
    'title': (text, None), 'composer': (text, None), 'bpm': (number(4, 1000), REQUIRED),
    'meter': (meter, None), 'key': (key, None), 'fifths': (integer(-7, 7), None),
    'seed': (seed, None), 'tail': (number(0), None), 'lufs': (number(-70, 0), None),
    'tempo': ([row(('beat', number(above=0)), ('bpm', number(4, 1000)), ('ramp', choice('ramp')), optional=1)], None),
    'swing': (number(.5, .75), None), 'swing_grid': (swing_grid, None),
    'harmony': ([row(('beat', number(0)), ('chord', numeral))], None),
    'harmony_style': (choice(*HARMONY_STYLES), None), 'reverb': (choice('none', 'room', 'hall'), None),
    'tracks': (None, REQUIRED),
}
TRACK = {
    'name': (name, REQUIRED), 'program': (program, REQUIRED), 'role': (choice(*LANES, 'other'), None),
    'lane': (row(('low', pitch), ('high', pitch)), None), 'db': (number(), None),
    'pan': (integer(0, 127), None), 'gate': (number(above=0), None),
    'jitter': (number(5, 15), None), 'vary': (number(1, 5), None),
    'reverb': (number(0, 2), None), 'solo': (flag, None), 'locked': (flag, None), 'ostinato': (flag, None),
    'swing': (number(.5, .75), None), 'pedal': (pedal, None),
    'ghost_beats': ([number(0)], None),
    'ghost_notes': ([row(('beat', number(0)), ('MIDI key', integer(0, 127)))], None),
    'notes': ([row(('onset', number(0)), ('duration', number(above=0)), ('pitch', pitch),
                   ('velocity', integer(1, 127)), ('delay', number()), optional=1)], REQUIRED),
}


def check_fields(data, fields, where):
    if not isinstance(data, dict):
        return [dict(path=where or '$', message='must be an object')]
    prefix = where + '.' if where else ''
    errors = []
    for unknown in sorted(set(data) - set(fields)):
        near = get_close_matches(unknown, fields, 1)
        hint = f', did you mean {near[0]}?' if near else ''
        errors.append(dict(path=prefix + unknown, message='unknown field' + hint))
    for label, (check, required) in fields.items():
        if label not in data:
            if required is REQUIRED:
                errors.append(dict(path=prefix + label, message='is required'))
            continue
        value = data[label]
        if isinstance(check, list):
            if not isinstance(value, list):
                errors.append(dict(path=prefix + label, message='must be a list'))
                continue
            errors += [dict(path=f'{prefix}{label}[{i}]', message=problem)
                       for i, item in enumerate(value) if (problem := check[0](item))]
        elif check and (problem := check(value)):
            errors.append(dict(path=prefix + label, message=problem))
    return errors


def check_attacks(notes, where):
    """Reject notes the renderer cannot separate: same onset, pitch and delay."""
    seen, errors = {}, []
    for i, (onset, _, note, _, *delay) in enumerate(notes):
        attack = onset, midi(note), (delay or [0])[0]
        if attack in seen:
            errors.append(dict(path=f'{where}.notes[{i}]', message=f'repeats notes[{seen[attack]}]'))
        seen.setdefault(attack, i)
    return errors


def check_timing(data):
    """Check tempo order, and that swung eighths fit the meter. Expects valid fields."""
    errors = []
    beats = [change[0] for change in data.get('tempo', [])]
    if any(b <= a for a, b in zip(beats, beats[1:])):
        errors.append(dict(path='tempo', message='must use increasing beats'))
    swung = max([data.get('swing', .5)] + [t.get('swing', .5) for t in data.get('tracks', [])]) > .5
    if swung and data.get('swing_grid', 8) == 8 and int(data.get('meter', '4/4').split('/')[1]) > 4:
        errors.append(dict(path='swing', message='needs a meter counted in quarters or halves, or swing_grid 16'))
    return errors


def check_pedal(track, data, where):
    if track['program'] == 'drums' and track.get('pedal'):
        return [dict(path=where + '.pedal', message='is not available on drums')]
    if track.get('pedal') == 'harmony' and not data.get('harmony'):
        return [dict(path=where + '.pedal', message='needs a harmony plan to follow')]
    return []


def check(data):
    """Return every problem as a dict with a path and a message."""
    errors = check_fields(data, TOP, '')
    tracks = data.get('tracks') if isinstance(data, dict) else None
    if tracks is None:
        return errors
    if not isinstance(tracks, list) or not tracks:
        return errors + [dict(path='tracks', message='must be a non-empty list')]
    for i, track in enumerate(tracks):
        where = f'tracks[{i}]'
        found = check_fields(track, TRACK, where)
        if not found and not track['notes']:
            found.append(dict(path=where + '.notes', message='must contain at least one note'))
        errors += found or check_attacks(track['notes'], where) + check_pedal(track, data, where)
    programs = [t.get('program') for t in tracks if isinstance(t, dict)]
    drums = programs.count('drums')
    if drums > 1:
        errors.append(dict(path='tracks', message='must combine kit hits on one "drums" track'))
    if len(programs) - drums > 15:
        errors.append(dict(path='tracks', message='must have at most 15 pitched tracks'))
    return errors or check_timing(data)


def require(data):
    errors = check(data)
    if errors:
        raise ValueError('Invalid arrangement\n' + '\n'.join(f"{e['path']}: {e['message']}" for e in errors))
