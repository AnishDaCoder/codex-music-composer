"""Synthetic room and hall reverb."""
from functools import lru_cache

import numpy as np
from scipy import signal

# Seconds to decay by 60 dB, delay before the reverb in seconds, and wet level in dB.
SPACES = {'room': (.8, .012, -15), 'hall': (2.2, .025, -13)}
# Upper frequencies die away sooner, as they do in air and against soft surfaces.
BANDS = ((200, 600, 1.1), (600, 2000, 1), (2000, 6000, .7), (6000, 12000, .4))
ECHOES = (((.011, .5), (.023, .35), (.037, .25)), ((.014, .5), (.027, .35), (.043, .25)))


@lru_cache
def impulse(space, rate):
    decay, delay, level = SPACES[space]
    start, length = round(delay * rate), round(decay * 1.2 * rate)
    noise = np.random.default_rng(7).standard_normal((length, 2))
    time = np.arange(length)[:, None] / rate
    wash = sum(signal.sosfilt(signal.butter(2, (low, high), 'bandpass', fs=rate, output='sos'), noise, axis=0)
               * 10 ** (-3 * time / (decay * share)) for low, high, share in BANDS)
    wash *= np.minimum(1, time / .01)
    wash /= np.sqrt((wash ** 2).sum(0))
    response = np.zeros((start + length, 2))
    response[start:] = wash
    for side, echoes in enumerate(ECHOES):
        for at, gain in echoes:
            response[round(at * rate), side] += gain * .5
    response = signal.sosfilt(signal.butter(2, 200, 'highpass', fs=rate, output='sos'), response, axis=0)
    return (response / np.sqrt((response ** 2).sum(0)) * 10 ** (level / 20)).astype(np.float32)


def reverberate(send, space, rate):
    """Return only the reverb, cut to the length of the input."""
    # Some of each side feeds the other so a panned player still fills the space.
    blend = .7 * send + .3 * send[:, ::-1]
    return signal.oaconvolve(blend, impulse(space, rate), axes=0)[:len(send)].astype(np.float32)
