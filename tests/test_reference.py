"""Compare rendered MIDI and MusicXML with the committed references.

Pass --update to regenerate the references after an intentional change.
"""
import argparse
import difflib
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import mido
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent
RENDER = ROOT.parent / 'music-composer/scripts/render.py'
REFERENCE = ROOT / 'reference'


def midi_lines(path):
    mid = mido.MidiFile(path)
    lines = [f'type {mid.type} ppq {mid.ticks_per_beat}']
    for i, track in enumerate(mid.tracks):
        lines += [f'track {i} {message!r}' for message in track]
    return lines


def normalized_xml(path):
    """Replace the export date and music21's random part and instrument ids."""
    text = path.read_text(encoding='utf8')
    text = re.sub(r'<encoding-date>.*?</encoding-date>', '<encoding-date/>', text)
    ids = {}
    return re.sub(r'(?<=id=")[PI][0-9a-f]{32}(?=")',
                  lambda m: ids.setdefault(m[0], f'{m[0][0]}{len(ids) + 1}'), text)


def differences(name, expected, actual):
    return list(difflib.unified_diff(expected, actual, f'{name} reference', f'{name} actual',
                                     lineterm='', n=1))


def check_stems(out):
    mix = sf.read(out / 'mix.wav')[0]
    stems = sum(sf.read(p)[0] for p in sorted(out.glob('[0-9][0-9]-*.wav')))
    assert np.max(np.abs(mix - stems)) < 1e-5, f'{out.name} stems do not sum to the mix'


def main(update):
    failed = False
    sources = sorted(REFERENCE.glob('*.json'))
    assert sources, 'No reference arrangements found'
    with TemporaryDirectory() as tmp:
        for source in sources:
            out = Path(tmp) / source.stem
            subprocess.run([sys.executable, str(RENDER), str(source), str(out), '--no-revision'],
                           check=True, stdout=subprocess.DEVNULL)
            check_stems(out)
            midi, xml = source.with_suffix('.mid'), source.with_suffix('.musicxml')
            actual_xml = normalized_xml(out / 'score.musicxml')
            if update:
                midi.write_bytes((out / 'performance.mid').read_bytes())
                xml.write_text(actual_xml, encoding='utf8', newline='\n')
                print('Updated', source.stem)
                continue
            diff = differences(midi.name, midi_lines(midi), midi_lines(out / 'performance.mid'))
            diff += differences(xml.name, xml.read_text(encoding='utf8').splitlines(),
                                actual_xml.splitlines())
            print(source.stem, 'differs' if diff else 'matches')
            print('\n'.join(diff[:60]))
            failed |= bool(diff)
    return failed


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--update', action='store_true')
    sys.exit(main(parser.parse_args().update))
