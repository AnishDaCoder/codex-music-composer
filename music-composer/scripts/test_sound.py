"""Check the reverb, the instrument installer and the preset volume corrections."""
import hashlib
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

from render import render
from reverb import SPACES, impulse, reverberate
from schema import check
from sounds import BUNDLED, SHA256, TRIMS, digest, install, trims
from synth import RATE, play


def piece(**options):
    return dict(bpm=120, tail=3, tracks=[
        dict(name='Flute', role='lead', program=73, notes=[[i, 1, 72 + i, 80] for i in range(4)]),
        dict(name='Bass', role='bass', program=32, notes=[[i, 1, 36 + i, 80] for i in range(4)])], **options)


def decay_time(space):
    energy = np.cumsum((impulse(space, RATE) ** 2).sum(1)[::-1])[::-1]
    level = 10 * np.log10(energy / energy[0] + 1e-12)
    return (np.argmax(level < -25) - np.argmax(level < -5)) / RATE * 3


def test_impulse():
    for space, (_, _, level) in SPACES.items():
        response = impulse(space, RATE)
        assert np.allclose(10 * np.log10((response ** 2).sum(0)), level, atol=.01), space
    assert decay_time('room') < 1 < decay_time('hall') < 2.6

    click = np.zeros((RATE, 2), np.float32)
    click[1000, 0] = 1
    wet = reverberate(click, 'room', RATE)
    assert wet.shape == click.shape and not np.abs(wet[:1000]).max() > 1e-6
    assert (wet[:, 1] ** 2).sum() > 0


def test_render(folder):
    render(piece(), folder / 'dry', BUNDLED, False, False)
    assert not (folder / 'dry/reverb.wav').exists()
    for space in SPACES:
        out = folder / space
        render(piece(reverb=space), out, BUNDLED, False, False)
        stems = sum(sf.read(p)[0] for p in out.glob('*.wav') if p.name != 'mix.wav')
        assert np.abs(stems - sf.read(out / 'mix.wav')[0]).max() < 1e-6, space
        assert (out / 'performance.mid').read_bytes() == (folder / 'dry/performance.mid').read_bytes()

    silent = piece(reverb='hall')
    for track in silent['tracks']:
        track['reverb'] = 0
    render(silent, folder / 'unsent', BUNDLED, False, False)
    assert (folder / 'unsent/mix.wav').read_bytes() == (folder / 'dry/mix.wav').read_bytes()


def test_schema():
    assert not check(piece(reverb='room'))
    assert check(piece(reverb='cave'))[0]['path'] == 'reverb'
    loud = piece(reverb='room')
    loud['tracks'][0]['reverb'] = 3
    assert check(loud)[0]['path'] == 'tracks[0].reverb'


def test_trims():
    assert len(TRIMS) == 128 and trims(BUNDLED) == (0,) * 128
    events = [[0, 90, 60, 0], [960, 0, 60, 0]]
    sound = [play((dict(name='Horn'), 60, 0, 64, events), BUNDLED, lambda tick: tick * 20, RATE, trim)
             for trim in (0, 6)]
    assert np.allclose(sound[1], sound[0] * 10 ** .3, atol=1e-6)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def test_install(folder):
    source = folder / 'served'
    source.mkdir()
    (source / 'bank.sf2').write_bytes(b'sound' * 1000)
    good = hashlib.sha256(b'sound' * 1000).hexdigest()
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=source))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url, path = f'http://127.0.0.1:{server.server_port}/bank.sf2', folder / 'installed/bank.sf2'
    try:
        try:
            install(url, SHA256, path)
        except ValueError as error:
            assert 'does not match' in str(error)
        else:
            raise AssertionError('Kept a file with the wrong checksum')
        assert not list(path.parent.iterdir())
        assert install(url, good, path) == path and digest(path) == good
    finally:
        server.shutdown()
        server.server_close()
    assert install(url, good, path) == path


if __name__ == '__main__':
    with TemporaryDirectory(dir='.') as tmp:
        test_impulse()
        test_render(Path(tmp))
        test_schema()
        test_trims()
        test_install(Path(tmp))
    print('Sound tests passed')
