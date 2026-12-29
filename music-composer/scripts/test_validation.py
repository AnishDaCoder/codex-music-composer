"""Check that invalid arrangements are rejected before anything is written."""
import json
import re
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from music21.exceptions21 import Music21Exception

from render import BANK, render
from schema import check
from validate import report

HERE = Path(__file__).resolve().parent
BASE = dict(bpm=120, tracks=[dict(name='Flute', role='lead', program=73,
                                  notes=[[0, 1, 72, 80], [1, 1, 'D5', 80, 5]])])


def song(**changes):
    return {**deepcopy(BASE), **changes}


def track(**changes):
    data = deepcopy(BASE)
    data['tracks'][0].update(changes)
    return data


def note(*values):
    return track(notes=[list(values)])


def without(field):
    data = deepcopy(BASE)
    del data[field]
    return data


INVALID = [
    (note(0, 1, 72, 200), 'tracks[0].notes[0]', 'velocity'),
    (note(-1, 1, 72, 80), 'tracks[0].notes[0]', 'onset'),
    (note(0, 0, 72, 80), 'tracks[0].notes[0]', 'duration'),
    (song(bpm=0), 'bpm', 'from 4 to 1000'),
    (track(program=200), 'tracks[0].program', '0 to 127'),
    (song(meter='4/5'), 'meter', 'power of two'),
    (track(jiter=9), 'tracks[0].jiter', 'did you mean jitter?'),
    (without('bpm'), 'bpm', 'is required'),
    (track(notes=[]), 'tracks[0].notes', 'at least one note'),
    (note(0, 1, 'H4', 80), 'tracks[0].notes[0]', 'pitch'),
    (note(0, 1, 60.5, 80), 'tracks[0].notes[0]', 'pitch'),
    (note(0, 1, 72), 'tracks[0].notes[0]', 'must be a list of'),
    (note(0, 1, 72, float('nan')), 'tracks[0].notes[0]', 'velocity'),
    (note(True, 1, 72, 80), 'tracks[0].notes[0]', 'onset'),
    (track(notes=[[0, 1, 72, 80], [0, 1, 'C5', 70]]), 'tracks[0].notes[1]', 'repeats notes[0]'),
    (track(jitter=0), 'tracks[0].jitter', 'from 5 to 15'),
    (track(solo='false'), 'tracks[0].solo', 'true or false'),
    (track(lane=['C3']), 'tracks[0].lane', 'low, high'),
    (track(ghost_notes=[[0, 'C5']]), 'tracks[0].ghost_notes[0]', 'MIDI key'),
    (song(key='C major'), 'key', 'tonic'),
    (song(key='G#'), 'key', 'enharmonic'),
    (song(key='C', harmony=[[0, 'VIII']]), 'harmony[0]', 'Roman numeral'),
    (song(key='C', harmony=[[0, '']]), 'harmony[0]', 'Roman numeral'),
    (song(key='C', harmony=[[0, 'I7xyz']]), 'harmony[0]', 'Roman numeral'),
    (song(key='C', harmony=[[0, 'V7/VIII']]), 'harmony[0]', 'Roman numeral'),
    (song(harmony_style='loose'), 'harmony_style', 'flexible'),
    (song(tracks=[]), 'tracks', 'non-empty'),
    (song(tracks=[7]), 'tracks[0]', 'object'),
    (song(tracks=[dict(name='Kit', program='drums', notes=[[0, 1, 36, 80]])] * 2), 'tracks', 'one "drums"'),
    (song(tracks=BASE['tracks'] * 16), 'tracks', 'at most 15'),
    ([], '$', 'object'),
]


def test_structure(folder):
    assert not check(BASE)
    for i, (data, path, fragment) in enumerate(INVALID):
        errors = check(data)
        assert [e['path'] for e in errors] == [path], (path, errors)
        assert fragment in errors[0]['message'], errors
        out = folder / str(i)
        try:
            render(data, out, BANK, False)
        except ValueError as error:
            assert path in str(error), error
        else:
            raise AssertionError(f'Rendered invalid input {path}')
        assert not out.exists(), f'{path} left an output folder'
    both = track(pan=300, notes=[[0, 1, 72, 0]])
    assert len(check(both)) == 2


def test_harmony():
    def progression(key, chords, **options):
        harmony = [[4 * i, chord] for i, chord in enumerate(chords)]
        return report(json.dumps(song(key=key, harmony=harmony, **options)))

    for key, chords in [('C', ['I', 'V7', 'IV', 'I']), ('C', ['I', 'bVII', 'IV', 'I']),
                        ('a', ['i', 'VII', 'iv', 'i']), ('C', ['Ib7', 'V7', 'IVb7', 'Ib7'])]:
        for strict in ({}, dict(harmony_style='functional')):
            result = progression(key, chords, **strict)
            assert result['stage'] == 'music' and 'Resolve dominant' in result['errors'][0]['message']
        assert progression(key, chords, harmony_style='flexible')['valid'], chords
    applied = progression('C', ['I', 'V7/V', 'IV'], harmony_style='flexible')
    assert 'Unresolved applied chord' in applied['errors'][0]['message']


def test_numerals():
    for chord in ['ii7', 'viio7', 'vii/o7', '#ivo7', 'bIII6', 'V6/5', 'V42/IV', 'V7/bVII', 'N6',
                  'Ger65', 'Cad64', 'I+', 'V7sus4', 'IVb7', 'I[add9]']:
        assert not check(song(key='C', harmony=[[0, chord]])), chord


def test_export(folder):
    rounded = track(notes=[[0, .333, 72, 80], [.333, .333, 74, 80], [.667, .333, 76, 80]])
    result = report(json.dumps(rounded))
    assert result['stage'] == 'export' and result['errors'], result
    out = folder / 'rounded'
    try:
        render(rounded, out, BANK, False)
    except Music21Exception:
        assert not out.exists()
    else:
        raise AssertionError('Rendered a rhythm that cannot be notated')
    exact = track(notes=[[0, 1 / 3, 72, 80], [1 / 3, 1 / 3, 74, 80], [2 / 3, 1 / 3, 76, 80]])
    assert report(json.dumps(exact))['valid']


def test_command(folder):
    def run(text):
        source = folder / 'piece.json'
        source.write_text(text, encoding='utf8')
        done = subprocess.run([sys.executable, str(HERE / 'validate.py'), str(source)],
                              capture_output=True, text=True)
        return done.returncode, json.loads(done.stdout)

    code, result = run(json.dumps(BASE))
    assert code == 0 and result == dict(valid=True, errors=[], lanes=dict(Flute=[67, 84]))
    for text, stage in [('{"bpm":', 'json'), (json.dumps(song(bpm=0)), 'schema'),
                        (json.dumps(note(0, 1, 40, 80)), 'music')]:
        code, result = run(text)
        assert code == 1 and result['stage'] == stage and result['errors']


def test_documented_examples():
    examples = re.findall(r'```json\n(.*?)```',
                          (HERE.parent / 'references/local.md').read_text(encoding='utf8'), re.S)
    assert examples
    for example in examples:
        assert report(example)['valid'], report(example)


if __name__ == '__main__':
    with TemporaryDirectory(dir='.') as tmp:
        test_structure(Path(tmp))
        test_harmony()
        test_numerals()
        test_export(Path(tmp))
        test_command(Path(tmp))
        test_documented_examples()
    print('Validation tests passed')
