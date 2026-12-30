"""Tempo changes, swing and sustain pedal, shared by the MIDI and the audio."""
from bisect import bisect_right

import mido

PPQ = 960
RAMP_STEP = PPQ // 8
# Event kinds that sort before note-offs (0) and note-ons (velocity) on the same tick.
PEDAL, EXPRESSION = -2, -1
# A player lifts the pedal just after the new chord sounds, then presses it again.
LIFT, PRESS = .03, .08


class Clock:
    """Convert ticks to time through every tempo change."""

    def __init__(self, d):
        beat, bpm = 0, d['bpm']
        steps = {0: bpm}
        for at, target, *ramp in d.get('tempo', []):
            first, last = round(beat * PPQ), round(at * PPQ)
            if ramp:
                for tick in range(first, last, RAMP_STEP):
                    middle = (tick + min(tick + RAMP_STEP, last)) / 2
                    steps[tick] = bpm + (target - bpm) * (middle - first) / (last - first)
            steps[last] = target
            beat, bpm = at, target
        self.ticks = sorted(steps)
        self.bpms = [steps[tick] for tick in self.ticks]
        self.tempos = [mido.bpm2tempo(bpm) for bpm in self.bpms]
        self.starts = [0]
        for i, tick in enumerate(self.ticks[1:]):
            self.starts.append(self.starts[-1] + (tick - self.ticks[i]) * self.tempos[i])

    def elapsed(self, tick):
        """Return microseconds times PPQ, which stays exact for whole ticks."""
        i = bisect_right(self.ticks, tick) - 1
        return self.starts[i] + (tick - self.ticks[i]) * self.tempos[i]

    def seconds(self, beat):
        return self.elapsed(beat * PPQ) / 1e6 / PPQ

    def bpm_at(self, beat):
        return self.bpms[bisect_right(self.ticks, beat * PPQ) - 1]

    def ticks_for(self, seconds, beat):
        return round(seconds * self.bpm_at(beat) / 60 * PPQ)


class Swing:
    """Delay offbeats. Positions off the straight grid, such as triplets, stay as written."""

    def __init__(self, ratio=.5, grid=8):
        self.ratio, self.unit = ratio, 8 / grid

    def on_grid(self, beat):
        place = beat % self.unit / self.unit * 4
        return abs(place - round(place)) < 1e-3

    def at(self, beat):
        if self.ratio == .5 or not self.on_grid(beat):
            return beat
        place = beat % self.unit / self.unit
        warped = place * 2 * self.ratio if place <= .5 else self.ratio + (place - .5) * 2 * (1 - self.ratio)
        return beat - beat % self.unit + self.unit * warped

    def note(self, beat, duration):
        """Return the played start and length of a written note."""
        end = beat + duration
        if self.ratio == .5 or not self.on_grid(end):
            return self.at(beat), duration
        return self.at(beat), self.at(end) - self.at(beat)


def pedal_events(t, d, clock, swing):
    spans = t.get('pedal', [])
    if spans == 'harmony':
        end = max(b + duration for b, duration, *_ in t['notes'])
        changes = [b for b, _ in d['harmony'] if b < end]
        spans = list(zip(changes, changes[1:] + [end]))
    events = []
    for i, (down, up) in enumerate(spans):
        joined = i + 1 < len(spans) and spans[i + 1][0] == up
        press = round(swing.at(down) * PPQ) + (clock.ticks_for(PRESS, down) if down else 0)
        lift = round(swing.at(up) * PPQ) + (clock.ticks_for(LIFT, up) if joined else 0)
        if press < lift:
            events += [[press, PEDAL, 127, press], [lift, PEDAL, 0, lift]]
    return events
