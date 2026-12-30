"""Check tempo changes, swing and pedal in the MIDI, the score and the audio."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import mido
import music21 as m
import numpy as np
import soundfile as sf

from compose import compose
from export import arrange
from playing import PPQ, Clock, Swing
from render import render
from schema import check
from sounds import BUNDLED
from synth import RATE
from validate import report


def piece(notes, program=73, role='lead', track=None, **options):
    return dict(dict(bpm=120, tail=1), **options, tracks=[
        dict(dict(name='Part', role=role, program=program, lane=[36, 96], notes=notes), **(track or {}))])


def onsets(d, folder):
    """Return the time in seconds of every note-on, read back from the MIDI file."""
    folder.mkdir()
    arrange(d, folder)
    now, found = 0, []
    for message in mido.MidiFile(folder / 'performance.mid'):
        now += message.time
        if message.type == 'note_on' and message.velocity:
            found.append(now)
    return found


def test_clock():
    clock = Clock(dict(bpm=120, tempo=[[4, 60], [8, 120, 'ramp']]))
    assert clock.seconds(4) == 2 and clock.bpm_at(3.9) == 120 and clock.bpm_at(4) < 65
    # The time through a linear ramp is the integral of 60 / bpm.
    assert abs(clock.seconds(8) - 2 - 4 * np.log(2)) < .001
    assert abs(clock.seconds(10) - clock.seconds(8) - 1) < 1e-9


def test_swing():
    swing = Swing(2 / 3)
    assert [round(swing.at(b), 4) for b in (0, .5, 1, 1.25, 1.5)] == [0, .6667, 1, 1.3333, 1.6667]
    assert swing.at(1 / 3) == 1 / 3 and swing.note(0, .5) == (0, swing.at(.5))
    assert abs(Swing(.6, 16).at(.25) - .3) < 1e-9 and Swing(.6, 16).at(.5) == .5


def test_midi_timing(folder):
    notes = [[i * .5, .5, 72 + i, 80] for i in range(8)]
    track = dict(locked=True, swing=2 / 3)
    found = onsets(piece(notes, track=track), folder / 'swing')
    assert np.allclose(found, [Swing(2 / 3).at(i * .5) / 2 for i in range(8)], atol=.001)
    locked = onsets(piece(notes, track=dict(locked=True), swing=2 / 3), folder / 'locked')
    assert np.allclose(locked, [i * .25 for i in range(8)], atol=.001)

    d = piece(notes, track=dict(locked=True), tempo=[[2, 60, 'ramp']])
    clock = Clock(d)
    assert np.allclose(onsets(d, folder / 'tempo'), [clock.seconds(i * .5) for i in range(8)], atol=.001)
    score = m.converter.parse(folder / 'tempo/score.musicxml').flatten()
    assert [mark.number for mark in score.getElementsByClass(m.tempo.MetronomeMark)] == [120, 60]
    assert 'rit.' in (folder / 'tempo/score.musicxml').read_text(encoding='utf8')


def loudness(path, start, end):
    return np.sqrt(np.mean(sf.read(path)[0][round(start * RATE):round(end * RATE)] ** 2))


def test_pedal(folder):
    notes = [[0, .5, 60, 90], [4, 1, 62, 90]]
    for name, track in (('dry', {}), ('held', dict(pedal=[[0, 3]]))):
        render(piece(notes, 0, 'other', dict(track, locked=True)), folder / name, BUNDLED, False, False)
    window = .8, 1.4
    assert loudness(folder / 'held/mix.wav', *window) > 20 * loudness(folder / 'dry/mix.wav', *window)
    assert loudness(folder / 'held/mix.wav', 1.8, 1.95) < .1 * loudness(folder / 'held/mix.wav', *window)

    d = piece([[0, 4, k, 80] for k in (60, 64, 67)] + [[4, 4, k, 80] for k in (60, 65, 69)], 0, 'chords',
              dict(lane=None), key='C', harmony=[[0, 'I'], [4, 'IV']])
    del d['tracks'][0]['lane']
    d['tracks'][0]['pedal'] = 'harmony'
    (folder / 'plan').mkdir()
    assert not check(d)
    arrange(d, folder / 'plan')
    now, found = 0, []
    for message in mido.MidiFile(folder / 'plan/performance.mid').tracks[1]:
        now += message.time
        if message.type == 'control_change' and message.control == 64:
            found.append((message.value, now / PPQ))
    assert [value for value, _ in found] == [127, 0, 127, 0]
    assert found[0][1] == 0 and 4 < found[1][1] < found[2][1] < 4.3 and found[3][1] == 8


def test_rejections():
    notes = [[0, 1, 72, 80]]
    for d, path in [(piece(notes, tempo=[[4, 90], [2, 80]]), 'tempo'),
                    (piece(notes, tempo=[[4, 90, 'slowly']]), 'tempo[0]'),
                    (piece(notes, swing=.9), 'swing'),
                    (piece(notes, swing=.6, meter='6/8'), 'swing'),
                    (piece(notes, swing_grid=12), 'swing_grid'),
                    (piece(notes, track=dict(pedal='harmony')), 'tracks[0].pedal'),
                    (piece(notes, track=dict(pedal=[[0, 4], [3, 6]])), 'tracks[0].pedal'),
                    (piece([[0, 1, 38, 80]], 'drums', track=dict(pedal=[[0, 1]])), 'tracks[0].pedal')]:
        assert path in [e['path'] for e in check(d)], (path, check(d))
    assert not check(piece(notes, swing=.6, swing_grid=16, meter='6/8'))


def test_sketch():
    d, _ = compose(dict(bpm=120, key='C', form=['A'], swing=.62, tempo=[[12, 120], [16, 80, 'ramp']],
                        sections=dict(A=dict(harmony=[['I', 1], ['IV', 1], ['V7', 1], ['I', 1]])),
                        chords=dict(name='Piano', program=0, pedal='harmony'),
                        bass=dict(name='Bass', program=32, swing=.5)))
    assert d['swing'] == .62 and d['tracks'][0]['pedal'] == 'harmony' and d['tracks'][1]['swing'] == .5
    assert report(json.dumps(d))['valid']


if __name__ == '__main__':
    with TemporaryDirectory(dir='.') as tmp:
        test_clock()
        test_swing()
        test_midi_timing(Path(tmp))
        test_pedal(Path(tmp))
        test_rejections()
        test_sketch()
    print('Playing tests passed')
