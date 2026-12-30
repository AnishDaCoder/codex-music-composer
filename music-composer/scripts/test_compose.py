"""Check that sketches in several styles and meters become valid, renderable drafts."""
import json
import re
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

import music21 as m

from compose import attacks, compose
from render import BANK, render
from validate import report

HERE = Path(__file__).resolve().parent
PIANO = dict(name='Piano', program=0)
BASS = dict(name='Bass', program=32)


def sketch(bpm, meter, key, form, sections, chords=PIANO, bass=BASS, **options):
    return dict(bpm=bpm, meter=meter, key=key, form=form, sections=sections, chords=chords, bass=bass, **options)


STYLES = {
    'jazz_waltz': (12, sketch(138, '3/4', 'F', ['A', 'B', 'A'], dict(
        A=dict(harmony=[['I7', 1], ['vi7', 1], ['ii7', 1], ['V7', 1]], chords='offbeat', bass='walk'),
        B=dict(harmony=[['vi7', 1], ['iii7', 1], ['ii7', 1], ['V7', 1]], chords='sustain', bass='sustain', dynamic=60)),
        chords=dict(PIANO, voices=4))),
    'folk_six_eight': (8, sketch(66, '6/8', 'G', ['A', 'A'], dict(
        A=dict(harmony=[['I', 1], ['IV', 1], ['V7', 1], ['I', 1]], chords='arpeggio', bass='root_fifth')),
        chords=dict(name='Guitar', program=24))),
    'blues': (12, sketch(110, '4/4', 'C', ['chorus'], dict(
        chorus=dict(harmony=[['Ib7', 4], ['IVb7', 2], ['Ib7', 2], ['V7', 1], ['IVb7', 1], ['Ib7', 1], ['V7', 1]],
                    chords='offbeat', bass='walk')),
        chords=dict(PIANO, voices=4), harmony_style='flexible')),
    'odd_meter_minor': (8, sketch(120, '7/8', 'a', ['A', 'A'], dict(
        A=dict(harmony=[['i', 1], ['VI', 1], ['iiø7', 4 / 7], ['V7', 3 / 7], ['i', 1]], chords='pulse', bass='pulse')),
        chords=dict(name='Strings', program=48, role='pad', voices=4))),
    'build': (12, sketch(96, '4/4', 'Eb', ['intro', 'verse', 'verse'], dict(
        intro=dict(harmony=[['I', 2], ['IV', 2]], bass='rest', dynamic=50),
        verse=dict(harmony=[['I', 1], ['V65', 1], ['vi', 1], ['IV', 1]], bass='root_fifth', dynamic=80)))),
}


def test_styles(folder):
    for name, (bars, source) in STYLES.items():
        before = deepcopy(source)
        draft, sections = compose(source)
        assert source == before and compose(source)[0] == draft, name
        assert [s['name'] for s in sections] == source['form'] and sum(s['bars'] for s in sections) == bars, name
        end = sections[-1]['start'] + sections[-1]['beats']
        assert all(n[0] + n[1] <= end + 1e-6 for t in draft['tracks'] for n in t['notes']), name
        assert [t['role'] for t in draft['tracks']] == [source['chords'].get('role', 'chords'), 'bass']

        key = m.key.Key(draft['key'])
        bass = {n[0]: n[2] for n in draft['tracks'][1]['notes']}
        for beat, figure in draft['harmony']:
            if beat in bass:
                assert bass[beat] % 12 == m.roman.RomanNumeral(figure, key).bass().pitchClass, (name, beat)

        low = 84
        lead = dict(name='Flute', role='lead', program=73, notes=[[s['start'], 1, low - i, 80] for i, s in enumerate(sections)])
        assert report(json.dumps({**draft, 'tracks': [lead] + draft['tracks']}))['valid'], name
        render(draft, folder / name, BANK, False)
        assert (folder / name / 'mix.wav').stat().st_size > 1000


def test_reverb_choice():
    source = STYLES['blues'][1]
    assert 'reverb' not in compose(source)[0]
    for choice in ('none', 'room', 'hall'):
        assert compose(dict(source, reverb=choice))[0]['reverb'] == choice


def test_patterns():
    slot = dict(start=0, end=4)
    onsets = lambda pattern, meter, end: [float(at) for at, _ in attacks(dict(slot, end=end), pattern, meter)]
    assert onsets('offbeat', '4/4', 4) == [1, 3]
    assert onsets('offbeat', '3/4', 3) == [1, 2]
    assert onsets('pulse', '6/8', 3) == [0, 1.5]
    assert onsets('pulse', '7/8', 3.5) == [0, 1, 2]
    assert onsets('root_fifth', '4/4', 4) == [0, 2]
    assert onsets('arpeggio', '6/8', 3) == [0, .5, 1, 1.5, 2, 2.5]


def test_reduced_chords():
    for figure, needed in [('V7', {11, 5}), ('V65', {7, 11, 5}), ('Ger65', {6, 8, 3}), ('V9', {11, 5, 9})]:
        data = sketch(90, '4/4', 'C', ['A'], dict(A=dict(harmony=[[figure, 1]])))
        notes = compose(data)[0]['tracks'][0]['notes']
        assert len(notes) == 3 and needed <= {n[2] % 12 for n in notes}, (figure, notes)


def rejected(data):
    try:
        compose(data)
    except ValueError as error:
        return str(error)
    raise AssertionError('Accepted an invalid sketch')


def test_rejections():
    good = STYLES['build'][1]

    def edit(**changes):
        return {**deepcopy(good), **changes}

    section = lambda **changes: dict(intro=dict(harmony=[['I', 1]], **changes))
    for data, fragment in [
            (edit(form=['outro']), 'no section named outro'),
            (edit(form=[]), 'at least one section'),
            (edit(form=['intro'], sections=section(bass='wlak')), 'must be one of'),
            (edit(form=['intro'], sections=section(dynamics=5)), 'did you mean dynamic?'),
            (edit(form=['intro'], sections=dict(intro=dict(harmony=[['I', .75]]))), 'whole number of bars'),
            (edit(form=['intro'], sections=dict(intro=dict(harmony=[['VIII', 1]]))), 'Roman numeral'),
            (edit(form=['intro'], meter='7/8', sections=dict(intro=dict(harmony=[['I', .5], ['V', .5]]))), 'meter grid'),
            (edit(form=['intro'], sections=dict(intro=dict(harmony=[['V7', 1], ['IV', 1]]))), 'Resolve dominant'),
            (edit(chords=dict(PIANO, lane=['C4', 'E4'])), 'at least an octave'),
            ({k: v for k, v in good.items() if k not in ('chords', 'bass')}, 'needs a chords part')]:
        assert fragment in rejected(data), (fragment, rejected(data))


def test_command(folder):
    source, output = folder / 'sketch.json', folder / 'draft.json'

    def run(data):
        source.write_text(json.dumps(data), encoding='utf8')
        return subprocess.run([sys.executable, str(HERE / 'compose.py'), str(source), str(output)],
                              capture_output=True, text=True)

    failed = run(dict(STYLES['blues'][1], bpm=0))
    assert failed.returncode == 1 and 'bpm' in json.loads(failed.stdout)['errors'][0] and not output.exists()
    done = run(STYLES['blues'][1])
    assert done.returncode == 0 and json.loads(done.stdout)['sections'][0]['bars'] == 12
    assert report(output.read_text(encoding='utf8'))['valid']
    assert run(STYLES['blues'][1]).returncode == 2


def test_documented_examples():
    examples = re.findall(r'```json\n(.*?)```',
                          (HERE.parent / 'references/compose.md').read_text(encoding='utf8'), re.S)
    assert examples
    for example in examples:
        compose(json.loads(example))


if __name__ == '__main__':
    with TemporaryDirectory(dir='.') as tmp:
        test_styles(Path(tmp))
        test_reverb_choice()
        test_patterns()
        test_reduced_chords()
        test_rejections()
        test_command(Path(tmp))
        test_documented_examples()
    print('Composition tests passed')
