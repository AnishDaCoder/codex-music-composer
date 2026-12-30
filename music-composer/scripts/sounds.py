"""Install the optional GeneralUser GS instruments, a 32 MB download, into this Python environment."""
import hashlib
import os
import sys
from pathlib import Path

import pretty_midi
import requests

BUNDLED = Path(pretty_midi.__file__).with_name('TimGM6mb.sf2')
INSTALLED = Path(sys.prefix) / 'share' / 'music-composer' / 'GeneralUser-GS.sf2'
URL = ('https://raw.githubusercontent.com/mrbumpy409/GeneralUser-GS/'
       '684543d5e5efaef08d02be50dcda8d552478fa60/GeneralUser-GS.sf2')
SHA256 = '9575028c7a1f589f5770fccc8cff2734566af40cd26ed836944e9a5152688cfe'
# TinySoundFont ignores the modulators GeneralUser GS uses to balance its presets. These dB
# corrections, one per GM program, were measured against FluidSynth on nine notes per preset.
TRIMS = (
    1, 2, 4, 4, 6, 0, 10, 6, -4, -1, -13, -6, 3, -2, 1, 2,
    8, 4, 2, 4, 2, 9, -1, 9, -1, 5, -2, -4, -6, 0, 3, 1,
    -4, -3, 1, -2, -5, 6, 0, 2, 0, 1, -1, 0, 8, -3, 2, -5,
    4, 4, -2, 8, 5, 2, 6, 0, 0, 0, -2, 3, 13, -2, 2, 6,
    0, -1, 7, 0, -2, 0, 1, 3, -1, -2, 5, 3, 6, -1, -2, -2,
    8, 7, 4, -1, -3, 5, 2, -2, -9, -6, -1, -2, -3, -10, 0, 3,
    -5, -8, 1, -6, -7, -3, 3, -10, 0, -6, -8, -7, -5, 5, 0, -7,
    -4, -6, 0, 0, -2, 2, -1, 0, 8, 0, -7, 6, 6, -1, 5, 0,
)


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def default_bank():
    return INSTALLED if INSTALLED.exists() else BUNDLED


def trims(bank):
    """Return dB corrections for the 128 programs, all zero for any other bank."""
    return TRIMS if digest(bank) == SHA256 else (0,) * 128


def install(url=URL, sha256=SHA256, path=INSTALLED):
    """Download the bank, and keep it only if it is the exact file that was tested."""
    if path.exists() and digest(path) == sha256:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix('.part')
    try:
        with requests.get(url, stream=True, timeout=60) as reply, open(part, 'wb') as f:
            reply.raise_for_status()
            for block in reply.iter_content(1 << 20):
                f.write(block)
        if digest(part) != sha256:
            raise ValueError('The download does not match the expected file')
        os.replace(part, path)
    finally:
        part.unlink(missing_ok=True)
    return path


if __name__ == '__main__':
    print('Installed', install())
