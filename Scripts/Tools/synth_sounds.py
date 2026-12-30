"""Synthesize the duel, forge and scene sounds into Sounds/.

Run from the project root:  python -m Scripts.Tools.synth_sounds [name ...]
Every sound uses a fixed seed, so running it again writes identical files.
"""
from pathlib import Path
import sys
import wave
import zlib

import numpy as np

RATE = 44100
SOUNDS = Path(__file__).resolve().parents[2] / "Sounds"
# Everything tuned stays in D, so overlapping cues never clash.
D2, A2, D3, A3, D4, E4, FS4, A4, B4, D5, E5, FS5, A5, B5, D6, FS6, A6 = (
    73.42, 110.0, 146.83, 220.0, 293.66, 329.63, 369.99, 440.0, 493.88, 587.33, 659.26, 739.99, 880.0, 987.77, 1174.66, 1479.98, 1760.0)


def clock(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def curve(seconds, *points):
    """Smooth line through (second, value) points."""
    t = clock(seconds)
    times, values = zip(*points)
    line = np.interp(t, times, values)
    width = min(len(t) // 4, 220)
    return np.convolve(np.pad(line, width, "edge"), np.hanning(2 * width + 1) / width, "same")[width:-width] if width > 1 else line


def swell(seconds, attack, decay, hold=0.0):
    """Raised-cosine attack followed by an exponential fall."""
    t = clock(seconds)
    rise = .5 - .5 * np.cos(np.pi * np.clip(t / max(attack, 1e-4), 0, 1))
    return rise * np.exp(-np.clip(t - attack - hold, 0, None) / decay)


def air(rng, seconds, center, width, tilt=0.0):
    """Noise whose color follows center(t) in Hz. width is in octaves."""
    size, hop = 1024, 256
    count = int(seconds * RATE)
    padded = count + 2 * size
    noise = rng.standard_normal(padded)
    window = np.hanning(size + 1)[:-1]
    frames = 1 + (padded - size) // hop
    index = np.arange(size) + hop * np.arange(frames)[:, None]
    spectrum = np.fft.rfft(noise[index] * window, axis=1)
    bins = np.maximum(np.fft.rfftfreq(size, 1 / RATE), 20)
    middle = np.clip((np.arange(frames) * hop - size / 2).astype(int), 0, count - 1)
    line = np.broadcast_to(np.asarray(center, dtype=float), (count,))[middle]
    span = np.broadcast_to(np.asarray(width, dtype=float), (count,))[middle]
    offset = np.log2(bins / line[:, None])
    gain = np.exp(-.5 * (offset / span[:, None]) ** 2) * (bins / 1000) ** tilt / np.sqrt(line[:, None] * span[:, None] / 1000)
    pieces = np.fft.irfft(spectrum * gain, size, axis=1) * window
    out = np.zeros(padded)
    np.add.at(out, index, pieces)
    return out[size:size + count] * .6


def ring(seconds, partials, attack=.002, rng=None):
    """Sum of (frequency, level, decay) partials, as struck metal or glass."""
    t = clock(seconds)
    out = np.zeros(len(t))
    for frequency, level, decay in partials:
        phase = rng.uniform(0, 2 * np.pi) if rng is not None else 0
        out += level * np.sin(2 * np.pi * frequency * t + phase) * np.exp(-t / decay)
    return out * (.5 - .5 * np.cos(np.pi * np.clip(t / attack, 0, 1)))


def thump(seconds, high, low, fall, decay):
    """A soft drum: a sine that drops in pitch as it fades.

    Gentle saturation adds the overtones that small speakers need to play it.
    """
    t = clock(seconds)
    pitch = low + (high - low) * np.exp(-t / fall)
    body = np.sin(2 * np.pi * np.cumsum(pitch) / RATE) * swell(seconds, .003, decay)
    return .55 * body + .45 * (np.tanh(3.2 * body + .35) - np.tanh(.35))


def harp(seconds, frequency, decay=.7):
    """A plucked string with a felt-soft attack."""
    return ring(seconds, [(frequency * n * (1 + .0002 * n * n), .9 ** n / n ** 1.6, decay / n ** .8) for n in range(1, 8) if frequency * n < 14000], .004)


def mallet(seconds, frequency, decay=.6):
    """A wooden mallet on a tuned bar. Rounder than a bell."""
    return ring(seconds, [(frequency, 1, decay), (frequency * 2.001, .22, decay * .6), (frequency * 3.93, .16, decay * .22), (frequency * 9.2, .04, decay * .06)], .003)


def choir(seconds, frequencies, rng, attack, decay, hold=0.0):
    """A warm, slightly detuned pad. Returns stereo."""
    t = clock(seconds)
    out = np.zeros((len(t), 2))
    for frequency in frequencies:
        for side in (0, 1):
            for detune in (-.0035, .001, .004):
                drift = 1 + detune + .0012 * np.sin(2 * np.pi * rng.uniform(.2, .6) * t + rng.uniform(0, 6))
                phase = 2 * np.pi * np.cumsum(frequency * drift) / RATE + rng.uniform(0, 6)
                out[:, side] += (np.sin(phase) + .3 * np.sin(2 * phase) + .1 * np.sin(3 * phase)) / (len(frequencies) * 3)
    return out * swell(seconds, attack, decay, hold)[:, None]


def anvil(seconds, frequency, rng, bright=1.0, decay=1.0):
    """Hammer on hot steel. The inharmonic partials keep it from sounding like a beep."""
    ratios = ((1, 1, 1.0), (1.503, .5, .8), (2.004, .62, .7), (2.74, .42, .5), (3.76, .3, .34), (5.12, .24, .24), (6.83, .16, .16), (8.9, .1, .1))
    return ring(seconds, [(frequency * ratio * f, level * bright ** (n / 3) * .5, length * decay) for n, (ratio, level, length) in enumerate(ratios)
                          for f in (1, 1 + rng.uniform(.0008, .003))], .0015, rng)


class Mix:
    """A stereo scratch pad. Layers are placed by second, level and pan."""

    def __init__(self, seconds):
        self.data = np.zeros((int(seconds * RATE), 2))

    def add(self, layer, at=0.0, level=1.0, pan=0.0):
        layer = np.array(layer, dtype=float)
        # A short release on every layer avoids clicks where its tail is cut.
        release = min(len(layer) // 3, int(.06 * RATE))
        fade = .5 + .5 * np.cos(np.pi * np.arange(release) / release)
        layer[-release:] *= fade if layer.ndim == 1 else fade[:, None]
        if layer.ndim == 1:
            angle = (pan + 1) * np.pi / 4
            layer = layer[:, None] * (np.cos(angle) * 2 ** .5, np.sin(angle) * 2 ** .5)
        start = int(at * RATE)
        size = min(len(layer), len(self.data) - start)
        if size > 0:
            self.data[start:start + size] += layer[:size] * level
        return self

    def room(self, rng, seconds=.8, wet=.2, dark=3500, ring=None):
        """Add a soft, dark reverb tail. ring keeps it going past the last layer, long enough to fade by itself unless told otherwise."""
        ring = .8 * seconds if ring is None else ring
        count = int(seconds * RATE)
        if ring:
            self.data = np.concatenate((self.data, np.zeros((int(ring * RATE), 2))))
        size = len(self.data)
        out = self.data.copy()
        for side in (0, 1):
            tail = air(rng, seconds, dark * np.exp(-clock(seconds) / seconds) + 250, 1.6) * np.exp(-clock(seconds) * 5 / seconds)
            tail[:int(.008 * RATE)] = 0
            tail /= np.sqrt((tail ** 2).sum())
            length = 1 << (size + count - 1).bit_length()
            wetted = np.fft.irfft(np.fft.rfft(self.data[:, side], length) * np.fft.rfft(tail, length), length)[:size]
            out[:, side] += wetted * wet
        self.data = out
        return self


def swish(rng, seconds, low, high, peak=.4):
    """Air parting around a blade: pitch and level rise together, then fall."""
    top = seconds * peak
    level = curve(seconds, (0, 0), (top * .5, .25), (top, 1), (top + (seconds - top) * .4, .3), (seconds, 0))
    return air(rng, seconds, curve(seconds, (0, low), (top, high), (seconds, low * 1.2)), .55) * level


def grains(rng, mix, count, start, end, maker, level, wide=.8, order=None):
    """Scatter small sounds between start and end."""
    for index in range(count):
        part = (index + rng.uniform(.1, .9)) / count
        mix.add(maker(part), start + (end - start) * (order(part) if order else part), level * rng.uniform(.5, 1), rng.uniform(-wide, wide))


# ------------------------------------------------------------------- duel

def duel_intro(rng):
    m = Mix(3.2)
    for at, power in ((0, .8), (.42, .55), (.84, 1)):
        m.add(thump(1.4, 120, 48, .05, .34), at, power).add(air(rng, .3, 260, .9) * swell(.3, .004, .05), at, .4 * power)
    m.add(swish(rng, 1.1, 300, 1500, .75), .1, .3, -.3)
    m.add(choir(2.3, (D3 / 2, D3, A3), rng, .5, .7), .84, .5)
    return m.room(rng, 1.4, .3, 1800), .21


def duel_swing(rng):
    m = Mix(.55).add(swish(rng, .4, 380, 1900, .55), 0, 1, -.15).add(swish(rng, .34, 900, 3600, .6), .03, .25, .3)
    return m.room(rng, .3, .12), .085


def _hit(rng, weight, bite):
    m = Mix(1.1)
    m.add(thump(.6, 190, 58, .028, .1 * weight), 0, .8 * weight)
    m.add(air(rng, .3, curve(.3, (0, 2400), (.06, 900), (.3, 400)), 1.0) * swell(.3, .001, .035), 0, 1.7)
    m.add(air(rng, .2, 5200, .6) * swell(.2, .001, .018), 0, .6 * bite, .2)
    m.add(ring(.9, [(f * rng.uniform(.99, 1.01), .3 / (n + 1), .2 / (n + 1) ** .5) for n, f in enumerate((1730, 2610, 3870, 5230))], .001, rng), .004, .34 * bite, .25)
    return m


def duel_hit(rng):
    return _hit(rng, 1, 1).room(rng, .5, .16), .17


def duel_critical(rng):
    m = Mix(1.9).add(_hit(rng, 1.7, 2).data)
    m.add(thump(1.2, 120, 38, .07, .3), .01, 1)
    m.add(ring(1.7, [(A5 * r, .4 / (n + 1), .55 / (n + 1) ** .6) for n, r in enumerate((1, 1.503, 2.01, 2.76, 4.1))], .002, rng), .015, .3, .3)
    m.add(air(rng, .9, curve(.9, (0, 5000), (.9, 1200)), .9) * swell(.9, .01, .2), .03, .25, -.3)
    return m.room(rng, 1.1, .24), .23


def duel_shatter(rng):
    m = Mix(1.7).add(_hit(rng, 1.2, .8).data)
    glass = lambda part: ring(.5, [(f * rng.uniform(1700, 3100) * (1 - .25 * part), .4 / n, .11 / n) for n, f in enumerate((1, 1.41, 2.23, 2.9), 1)], .001, rng)
    grains(rng, m, 26, .01, .85, glass, .3, .9, lambda part: part ** 1.8)
    m.add(air(rng, .8, curve(.8, (0, 6200), (.8, 2600)), .8) * swell(.8, .003, .16), .005, .45)
    return m.room(rng, .9, .22, 5000), .18


def duel_charge(rng):
    m = Mix(1.5)
    rise = curve(1.2, (0, 0), (.9, .8), (1.08, 1), (1.2, 0))
    m.add(air(rng, 1.2, curve(1.2, (0, 180), (1.1, 1700)), .6) * rise, 0, .7)
    m.add(choir(1.2, (D3, A3, D4), rng, .9, .1), 0, .7)
    t = clock(1.2)
    m.add(np.sin(2 * np.pi * np.cumsum(55 + 45 * (t / 1.2) ** 2) / RATE) * rise, 0, .4)
    grains(rng, m, 14, .15, 1.0, lambda part: mallet(.4, (D5, E5, FS5, A5, B5, D6)[int(part * 6)], .13), .11)
    return m.room(rng, .8, .25), .13


def duel_hammer(rng):
    # The hammer lands about .2 seconds into this beat.
    m = Mix(3.1).add(swish(rng, .24, 260, 1100, .85), 0, .8)
    hit = .2
    m.add(thump(2.2, 150, 34, .09, .5), hit, 1.5).add(thump(.8, 260, 70, .03, .12), hit, .9)
    m.add(air(rng, .5, curve(.5, (0, 3000), (.12, 700), (.5, 260)), 1.2) * swell(.5, .001, .07), hit, 1.6)
    m.add(anvil(2.4, D3, rng, .8, 1.1), hit + .003, .32, .1)
    m.add(air(rng, 2, curve(2, (0, 420), (2, 110)), .9) * swell(2, .03, .42), hit, 1.0)
    grains(rng, m, 22, hit + .12, 1.7, lambda part: air(rng, .09, rng.uniform(500, 2200), .4) * swell(.09, .002, .016), .4, .9, lambda part: part ** 1.7)
    return m.room(rng, 1.6, .3, 2200), .27


def duel_drink(rng):
    m = Mix(1.0)
    m.add(air(rng, .1, 1500, .5) * swell(.1, .001, .013), 0, .8).add(thump(.12, 620, 330, .02, .03), 0, .5)
    for index in range(3):
        t = clock(.12)
        tone = np.sin(2 * np.pi * np.cumsum(240 + 40 * index + 330 * (t / .12) ** 2) / RATE)
        m.add(tone * swell(.12, .02, .035), .16 + index * .13, .55, .1 * (index - 1))
        m.add(air(rng, .1, 700, .5) * swell(.1, .02, .025), .16 + index * .13, .25)
    return m.room(rng, .3, .15), .11


def duel_heal(rng):
    m = Mix(2.4).add(choir(2.1, (D4, FS4, A4, E5), rng, .22, .5), 0, .8)
    for index, note in enumerate((D5, FS5, A5, D6)):
        m.add(harp(1.6, note, .55), .04 + index * .085, .34, -.45 + index * .3)
    m.add(air(rng, 1.2, curve(1.2, (0, 2200), (1.2, 6200)), .5) * curve(1.2, (0, 0), (.4, 1), (1.2, 0)), 0, .1)
    return m.room(rng, 1.4, .35, 4200), .14


def duel_inhale(rng):
    line = curve(.75, (0, 0), (.55, 1), (.68, .7), (.75, 0))
    m = Mix(1.0).add(air(rng, .75, curve(.75, (0, 260), (.65, 1150)), .55) * line)
    m.add(air(rng, .75, 110, .5) * line * (1 + .5 * np.sin(2 * np.pi * 23 * clock(.75))), 0, .8)
    return m.room(rng, .4, .15, 1500), .1


def duel_fire(rng):
    m = Mix(2.1)
    flutter = 1 + .45 * np.interp(clock(1.8), np.arange(0, 1.9, .03), rng.uniform(-1, 1, 64)[:len(np.arange(0, 1.9, .03))])
    level = swell(1.8, .06, .34, .3) * flutter
    m.add(air(rng, 1.8, curve(1.8, (0, 380), (.2, 900), (1.8, 240)), 1.1) * level, 0, 1.3, -.1)
    m.add(air(rng, 1.8, curve(1.8, (0, 100), (1.8, 65)), .6) * level, 0, 1.5)
    m.add(thump(.7, 130, 46, .05, .16), .14, .9)
    grains(rng, m, 34, .1, 1.6, lambda part: air(rng, .03, rng.uniform(1800, 5200), .4) * swell(.03, .001, .005), .7, .8)
    return m.room(rng, .9, .2, 1800), .2


def duel_magic(rng):
    m = Mix(2.0).add(thump(.9, 210, 52, .06, .2), .14, 1)
    t = clock(1.6)
    for index, frequency in enumerate((146.8, 174.6, 207.7, 311.1)):
        wobble = 1 + .012 * np.sin(2 * np.pi * (4.3 + index) * t)
        m.add(np.sin(2 * np.pi * np.cumsum(frequency * wobble * (1 - .06 * t)) / RATE) * swell(1.6, .1, .32), .03, .24, -.6 + index * .4)
    m.add(air(rng, 1.4, curve(1.4, (0, 3200), (.2, 1100), (1.4, 380)), .5) * swell(1.4, .1, .3), 0, .9, .2)
    return m.room(rng, 1.3, .38, 2600), .18


def duel_hurt(rng):
    m = Mix(1.2).add(swish(rng, .16, 500, 1500, .8), 0, .4, .3)
    m.add(thump(.7, 150, 50, .035, .12), .12, 1.3).add(air(rng, .3, curve(.3, (0, 1300), (.3, 320)), .9) * swell(.3, .002, .045), .12, 1.1)
    return m.room(rng, .5, .16, 1600), .17


def duel_block(rng):
    m = Mix(1.7).add(swish(rng, .16, 500, 1500, .8), 0, .3, .3).add(thump(.5, 210, 88, .03, .09), .12, 1)
    m.add(ring(1.5, [(f, .5 / (n + 1) ** .8, .42 / (n + 1) ** .7) for n, f in enumerate((392, 623, 918, 1340, 2105, 3150))], .0015, rng), .12, .42, -.15)
    m.add(air(rng, .2, 2600, .8) * swell(.2, .001, .022), .12, .7)
    return m.room(rng, .8, .2), .16


def duel_empower(rng):
    m = Mix(1.4).add(choir(1.2, (A3, D4, FS4), rng, .13, .26), 0, .7)
    m.add(air(rng, .7, curve(.7, (0, 500), (.5, 2600)), .5) * curve(.7, (0, 0), (.35, 1), (.7, 0)), 0, .35)
    return m.add(harp(1.1, A4, .4), .05, .3, -.2).add(harp(1.1, D5, .4), .13, .3, .2).room(rng, .8, .28), .1


def duel_ready(rng):
    m = Mix(.9).add(mallet(.7, D4, .16), 0, .7, -.15).add(mallet(.7, A4, .2), .075, .6, .15)
    return m.room(rng, .5, .22, 2400), .045


def duel_vanish(rng):
    m = Mix(3.2).add(air(rng, 1.7, curve(1.7, (0, 500), (1.7, 5200)), .7) * swell(1.7, .08, .42), 0, .7).add(thump(.9, 140, 45, .06, .2), 0, .8)
    grains(rng, m, 30, .05, 1.5, lambda part: mallet(.5, (D5, E5, FS5, A5, B5, D6, FS6)[min(6, int(part * 7))], .12), .1)
    m.add(choir(2.6, (D3, A3, D4, FS4, A4), rng, .3, .62), .22, .9)
    return m.room(rng, 1.6, .34, 4000), .16


def duel_fall(rng):
    m = Mix(3.2)
    for at, power in ((0, .8), (.3, 1.1)):
        m.add(thump(1, 120, 42, .05, .2), at, power).add(air(rng, .4, 420, .9) * swell(.4, .003, .07), at, .7 * power)
    grains(rng, m, 5, .38, .8, lambda part: ring(.6, [(f * rng.uniform(.97, 1.03), .3, .1) for f in (1210, 1890, 2740)], .001, rng), .16)
    m.add(choir(2.7, (D3 / 2, A2, D3, 174.6), rng, .45, .72), .35, 1)
    return m.room(rng, 1.6, .32, 1300), .16


def duel_cards(rng):
    m = Mix(1.1)
    for index in range(3):
        m.add(swish(rng, .2, 900, 2900, .5), index * .14, .7, -.6 + index * .6)
        m.add(air(rng, .08, 1300, .7) * swell(.08, .001, .012), index * .14 + .15, .8, -.6 + index * .6)
        m.add(thump(.15, 230, 130, .02, .035), index * .14 + .15, .5, -.6 + index * .6)
    return m.room(rng, .4, .14), .08


def duel_reward(rng):
    m = Mix(1.9)
    for index, note in enumerate((A4, D5, FS5, A5)):
        m.add(harp(1.5, note, .5), index * .06, .5, -.4 + index * .27)
    m.add(choir(1.6, (D4, A4), rng, .12, .4), 0, .4)
    return m.room(rng, 1.1, .3, 3800), .13


def duel_camp(rng):
    """Twelve seconds of campfire. render() folds the last one over the first."""
    m = Mix(13)
    for pan in (-.5, .5):
        breath = np.interp(clock(13), np.linspace(0, 13, 130), rng.uniform(.6, 1, 130))
        m.add(air(rng, 13, 260, 1.0) * breath, 0, .3, pan)
    grains(rng, m, 117, .1, 12.8, lambda part: air(rng, .05, rng.uniform(1100, 4200), .35) * swell(.05, .001, rng.uniform(.003, .012)), 1.0, .7)
    return m.room(rng, .4, .12, 1500, ring=0), .045


# ---------------------------------------------------------------- victory

def horn(seconds, frequency, attack=.07, hold=.5, decay=.45):
    """A soft brass note. Its upper partials bloom after the attack."""
    t = clock(seconds)
    vibrato = 1 + .0035 * np.sin(2 * np.pi * 5.1 * t) * np.clip(t / .5 - .4, 0, 1)
    phase = 2 * np.pi * np.cumsum(frequency * vibrato) / RATE
    level = swell(seconds, attack, decay, hold)
    out = sum(np.sin(n * phase) * level ** (1 + .32 * n) / n ** 1.15 for n in range(1, 9) if frequency * n < 6500)
    return out * .5


def _win(rng, chords, seconds, sparkle):
    """A short fanfare: chords holds (second, notes, length)."""
    m = Mix(seconds)
    for index, (at, notes, length) in enumerate(chords):
        last = index == len(chords) - 1
        m.add(thump(1.4, 128, 55, .06, .34 if last else .16), at, 1.0 if last else .55)
        for order, note in enumerate(notes):
            m.add(horn(length + 1.4, note, .05 if not last else .08, length, .5), at + order * .008, .34, -.5 + order / max(1, len(notes) - 1))
    at, notes, _ = chords[-1]
    m.add(choir(seconds - at - .1, notes, rng, .5, .95, .5), at, .8)
    for index, note in enumerate((D4, FS4, A4, D5, FS5, A5, D6)[:3 + 2 * sparkle]):
        m.add(harp(2.6, note, .9), at + .05 + index * .055, .3, -.6 + index * .2)
    m.add(air(rng, 1.8, curve(1.8, (0, 3800), (1.8, 7200)), .5) * swell(1.8, .02, .42), at, .1 * sparkle)
    grains(rng, m, 7 * sparkle, at + .5, seconds - 1.2, lambda part: mallet(.8, (A5, B5, D6, FS6, A6)[int(rng.integers(5))], .2), .05)
    return m.room(rng, 1.9, .36, 4200)


def duel_win_1(rng):
    return _win(rng, ((0, (A3, D4), .1), (.2, (D3, A3, D4, FS4), .9)), 3.6, 1), .15


def duel_win_2(rng):
    return _win(rng, ((0, (A3, D4), .08), (.17, (B4 / 2, D4, FS4), .08), (.34, (D3, A3, D4, FS4, A4), 1.1)), 4.2, 2), .17


def duel_win_3(rng):
    return _win(rng, ((0, (A3, D4, FS4), .08), (.17, (A3, D4, FS4), .06), (.34, (D3 * 4 / 3, B4 / 2, D4, D4 * 4 / 3), .24),
                      (.72, (D3, A3, D4, FS4, A4, D5), 1.5)), 5.4, 3), .19


F3, BF2, BF3, F4 = 174.61, 116.54, 233.08, 349.23


def duel_lose(rng):
    """The victory fanfare turned to minor: four falling steps that sink into the dark."""
    m = Mix(6.4)
    steps = ((0, (A3, D4, F4), .3), (.5, (A3, E4), .3), (1.0, (BF2, F3, D4), .4), (1.7, (D3, F3, A3, D4), 1.5))
    for index, (at, notes, length) in enumerate(steps):
        last = index == 3
        m.add(thump(1.6, 112, 40, .07, .42 if last else .2), at, 1.1 if last else .5)
        for order, note in enumerate(notes):
            m.add(horn(length + 1.6, note, .09, length, .6), at + order * .012, .3, -.4 + .8 * order / (len(notes) - 1))
    m.add(choir(4.5, (D3 / 2, A2, D3, F3), rng, .7, 1.2, .5), 1.7, .9)
    for index, note in enumerate((A4, F4, D4, A3, F3, D3)):
        m.add(harp(2.8, note, 1), 2.15 + index * .2, .26, .5 - index * .2)
    m.add(air(rng, 4.4, curve(4.4, (0, 1600), (4.4, 260)), .7) * curve(4.4, (0, 0), (1.2, 1), (4.4, 0)), 1.6, .16)
    return m.room(rng, 2.3, .4, 1900), .18


def duel_star_break(rng):
    """A star cracks like glass and its shards fall."""
    m = Mix(2.1).add(thump(.7, 150, 52, .03, .12), 0, .8).add(air(rng, .12, 2400, .9) * swell(.12, .001, .014), 0, .8)
    for index, note in enumerate((A5, F4 * 2, D5, BF3 * 2, A4)):
        m.add(mallet(1.1, note, .2), .03 + index * .085, .32, .4 - index * .2)
    grains(rng, m, 14, .04, 1, lambda part: ring(.35, [(rng.uniform(1700, 3300) * (1 - .3 * part), .3, .045)], .001, rng), .18)
    return m.room(rng, 1.3, .3, 3000), .11


def duel_loss(rng):
    """Coins spill away and roll off into the dark."""
    m = Mix(1.8)
    grains(rng, m, 18, .02, .95, lambda part: ring(.3, [(rng.uniform(1900, 2900) * (1 - .4 * part) * ratio, .3 / n, .04) for n, ratio in enumerate((1, 1.48, 2.13), 1)], .0015, rng), .34, .7)
    m.add(air(rng, 1.2, curve(1.2, (0, 1100), (1.2, 240)), .7) * swell(1.2, .02, .35), 0, .5)
    m.add(mallet(1.3, F4, .3), .3, .4).add(mallet(1.4, D4, .4), .62, .5).add(thump(.8, 105, 46, .05, .16), .62, .6)
    return m.room(rng, 1, .28, 2200), .1


def _win_star(rng, notes, power):
    m = Mix(1.7).add(thump(.6, 170, 70, .03, .1), 0, .9 * power).add(air(rng, .2, 2600, .8) * swell(.2, .001, .02), 0, .5)
    for index, note in enumerate(notes):
        m.add(mallet(1.5, note, .42), index * .035, .5, -.2 + index * .2).add(harp(1.5, note * 2, .5), index * .035, .16)
    m.add(air(rng, .8, curve(.8, (0, 5200), (.8, 8000)), .5) * swell(.8, .01, .16), .01, .14)
    return m.room(rng, 1.1, .28, 4600)


def duel_star_1(rng):
    return _win_star(rng, (D5,), 1), .12


def duel_star_2(rng):
    return _win_star(rng, (FS5, A4), 1.15), .13


def duel_star_3(rng):
    return _win_star(rng, (A5, D5, FS5), 1.35), .145


def duel_count(rng):
    m = Mix(.22).add(mallet(.18, D5, .035), 0, .6).add(air(rng, .04, 1700, .6) * swell(.04, .001, .005), 0, .5)
    return m.room(rng, .15, .1, 2600), .03


def duel_bonus(rng):
    m = Mix(1.9)
    for index, note in enumerate((A4, D5, E5, FS5, A5, D6)):
        m.add(harp(1.5, note, .5), index * .04, .4, -.5 + index * .2)
    m.add(air(rng, .9, curve(.9, (0, 1800), (.35, 6400), (.9, 5200)), .5) * curve(.9, (0, 0), (.25, 1), (.9, 0)), 0, .22)
    return m.room(rng, 1.2, .32, 4600), .11


def duel_level(rng):
    m = Mix(3).add(thump(1.1, 120, 48, .07, .26), 0, .9)
    m.add(air(rng, 1.2, curve(1.2, (0, 500), (.6, 3600), (1.2, 5200)), .55) * curve(1.2, (0, 0), (.4, 1), (1.2, 0)), 0, .4)
    for index, note in enumerate((D4, FS4, A4, D5, FS5, A5, D6, FS6)):
        m.add(harp(2, note, .7), index * .045, .34, -.6 + index * .17)
    m.add(choir(2.6, (D4, A4, D5, FS5), rng, .22, .65, .2), .2, .8)
    return m.room(rng, 1.6, .36, 4400), .16


def duel_coins(rng):
    """Coins pouring into a leather purse."""
    m = Mix(1.7)

    def coin(part):
        pitch = rng.uniform(2300, 3900)
        return ring(.4, [(pitch * ratio, .34 / n, .05 / n ** .4) for n, ratio in enumerate((1, 1.48, 2.13, 2.71), 1)], .0015, rng) + .5 * np.pad(
            air(rng, .03, 1500, .7) * swell(.03, .001, .004), (0, int(.4 * RATE) - int(.03 * RATE)))
    grains(rng, m, 30, .02, .86, coin, .34, .6)
    grains(rng, m, 9, .02, .84, lambda part: air(rng, .12, 420, .8) * swell(.12, .004, .025), .6, .4)
    m.add(mallet(1.2, A4, .3), .84, .5).add(mallet(1.2, D5, .34), .92, .5)
    return m.room(rng, .7, .2, 3600), .1


def duel_firework(rng):
    m = Mix(2.2).add(swish(rng, .4, 700, 2100, .8), 0, .22).add(thump(1.1, 96, 44, .06, .2), .38, 1.1)
    m.add(air(rng, .8, curve(.8, (0, 1500), (.8, 300)), 1.1) * swell(.8, .002, .11), .38, 1)
    grains(rng, m, 40, .5, 1.6, lambda part: air(rng, .03, rng.uniform(2600, 6400), .35) * swell(.03, .001, .004), .4, .9)
    return m.room(rng, 1.3, .32, 2600), .1


# ----------------------------------------------------------------- classes

def duel_draw(rng):
    # Wood creaks and the string tightens.
    m = Mix(.8)
    grains(rng, m, 16, .02, .42, lambda part: ring(.06, [(rng.uniform(320, 620) * (1 + .5 * part), .5, .012), (rng.uniform(900, 1500), .2, .006)], .001, rng), .42, .2)
    m.add(air(rng, .5, curve(.5, (0, 700), (.45, 1900)), .4) * curve(.5, (0, 0), (.4, 1), (.5, 0)), 0, .4)
    return m.room(rng, .3, .12), .06


def _twang(rng, note):
    return ring(.7, [(note * n * (1 + .0008 * n * n), .7 / n ** 1.2, .16 / n ** .5) for n in range(1, 9)], .001, rng)


def _arrow_lands(rng, m, at, weight):
    m.add(thump(.35, 200, 82, .02, .05), at, .9 * weight).add(air(rng, .12, curve(.12, (0, 2600), (.12, 700)), .8) * swell(.12, .001, .018), at, 1.1 * weight, .3)
    return m.add(ring(.3, [(410, .4, .05), (655, .2, .03)], .001, rng), at, .3 * weight, .35)


def duel_arrow(rng):
    m = Mix(1.2).add(_twang(rng, A2), 0, .5, -.4).add(swish(rng, .16, 900, 3400, .6), .01, .8, .1)
    return _arrow_lands(rng, m, .125, 1).room(rng, .5, .17), .14


def duel_venom(rng):
    m = _arrow_lands(rng, Mix(1.9).add(_twang(rng, D3 / 1.5), 0, .45, -.4).add(swish(rng, .16, 800, 2800, .6), .01, .7, .1), .125, .8)
    # The venom hisses and bubbles after the hit.
    m.add(air(rng, 1.3, curve(1.3, (0, 5200), (1.3, 2100)), .5) * swell(1.3, .05, .3), .14, .45, .3)
    grains(rng, m, 16, .2, 1.2, lambda part: _bubble(rng, 300, 620), .3, .5)
    return m.room(rng, .7, .2, 4200), .13


def _bubble(rng, low, high):
    seconds = rng.uniform(.05, .1)
    t = clock(seconds)
    start = rng.uniform(low, high)
    return np.sin(2 * np.pi * np.cumsum(start * (1 + 1.1 * t / seconds)) / RATE) * np.sin(np.pi * t / seconds) ** 2


def duel_volley(rng):
    m = Mix(2.4)
    for index in range(5):
        at = .075 + .125 * index
        m.add(swish(rng, .14, 1100, 3600, .85), max(0, at - .12), .55, -.3 + .15 * index)
        _arrow_lands(rng, m, at, .7 + .1 * index)
    m.add(harp(1.6, D4, .4), .08, .22).add(harp(1.6, A4, .4), .33, .2).add(harp(1.6, D5, .5), .58, .24)
    return m.room(rng, .9, .24), .17


def duel_cast(rng):
    m = Mix(1.2)
    rise = curve(.7, (0, 0), (.5, 1), (.7, 0))
    m.add(air(rng, .7, curve(.7, (0, 600), (.6, 2600)), .5) * rise, 0, .5).add(choir(.9, (D4, A4), rng, .4, .16), 0, .5)
    grains(rng, m, 9, .06, .5, lambda part: mallet(.5, (D5, E5, FS5, A5, B5)[int(part * 5)], .14), .16)
    return m.room(rng, .8, .28), .08


def duel_firebolt(rng):
    m = Mix(1.7).add(air(rng, .3, curve(.3, (0, 420), (.13, 1500), (.3, 600)), .8) * swell(.3, .08, .06), 0, 1)
    m.add(thump(.7, 170, 50, .04, .13), .12, 1.1).add(air(rng, 1.1, curve(1.1, (0, 1300), (1.1, 260)), 1.0) * swell(1.1, .004, .16), .12, 1.4, .2)
    grains(rng, m, 22, .2, 1.3, lambda part: air(rng, .03, rng.uniform(1800, 5000), .4) * swell(.03, .001, .005), .6, .7)
    return m.room(rng, .7, .2, 2400), .17


def duel_frost(rng):
    m = Mix(2.3).add(swish(rng, .2, 1600, 5200, .6), 0, .5).add(thump(.5, 210, 80, .03, .07), .12, .8)
    ice = lambda part: ring(.7, [(f * rng.uniform(1300, 2300), .4 / n, .16 / n) for n, f in enumerate((1, 1.52, 2.31, 3.1), 1)], .001, rng)
    grains(rng, m, 9, .12, .3, ice, .32, .7)
    for index, note in enumerate((A5, FS5, D5)):
        m.add(mallet(1.2, note, .4), .15 + index * .06, .16, .3 - index * .2)
    grains(rng, m, 20, .5, .95, ice, .22, .9, lambda part: part ** 1.5)
    return m.room(rng, 1.3, .32, 5200), .15


def duel_meteor(rng):
    m = Mix(3.2).add(air(rng, .2, curve(.2, (0, 2400), (.2, 500)), .8) * curve(.2, (0, .3), (.12, 1), (.2, 0)), 0, 1.2)
    m.add(thump(2.4, 110, 33, .09, .55), .11, 1.7).add(air(rng, 2.2, curve(2.2, (0, 1700), (.3, 500), (2.2, 130)), 1.1) * swell(2.2, .003, .38), .11, 2.0)
    m.add(choir(2.4, (D3 / 2, D3, A3), rng, .05, .6), .14, .5)
    grains(rng, m, 50, .2, 2.2, lambda part: air(rng, .04, rng.uniform(1400, 5200), .4) * swell(.04, .001, .006), .7, .9, lambda part: part ** 1.6)
    return m.room(rng, 1.6, .28, 2600), .22


def duel_mirror(rng):
    m = Mix(1.9).add(swish(rng, .18, 2400, 5600, .4), 0, .4)
    for index, note in enumerate((D6, A5, FS5, D5)):
        m.add(ring(1.4, [(note, .5, .3), (note * 2.76, .2, .12), (note * 5.4, .08, .05)], .001, rng), .11 + index * .035, .3, .4 - index * .25)
    return m.add(thump(.4, 200, 90, .03, .06), .12, .7).room(rng, 1.1, .3, 5000), .13


def duel_smite(rng):
    m = Mix(1.9).add(_hit(rng, 1.1, .5).data, 0, .9)
    for index, note in enumerate((D4, A4, D5)):
        m.add(ring(1.6, [(note, .5, .42), (note * 2.02, .22, .25), (note * 3.01, .12, .15)], .003, rng), .01 + index * .02, .24, -.2 + index * .2)
    return m.room(rng, 1, .26, 3800), .16


def duel_judge(rng):
    m = Mix(2.6).add(thump(1.0, 140, 50, .05, .2), .03, 1.1).add(air(rng, .9, curve(.9, (0, 5200), (.9, 1200)), .8) * swell(.9, .004, .15), .02, .7)
    m.add(choir(2.2, (D4, A4, D5), rng, .03, .5), .02, .9)
    m.add(ring(2.2, [(D4 * r, .4 / n, .7 / n ** .7) for n, r in enumerate((1, 2, 2.4, 3, 4.2), 1)], .002, rng), .03, .4)
    return m.room(rng, 1.5, .34, 3600), .17


def duel_dawn(rng):
    # The hit lands at .11 seconds and the chord keeps opening like a sunrise.
    m = Mix(3.8).add(thump(1.8, 110, 38, .08, .4), .11, 1.4).add(air(rng, 1.8, curve(1.8, (0, 900), (.4, 3200), (1.8, 900)), .8) * swell(1.8, .05, .35), .08, .8)
    m.add(choir(3.3, (D3, A3, D4, FS4, A4), rng, .12, .75, .2), .08, 1.2)
    m.add(horn(1.7, D4, .05, .5, .45), .1, .3, -.3).add(horn(1.7, A4, .05, .5, .45), .22, .24, .3)
    for index, note in enumerate((D5, FS5, A5, D6)):
        m.add(harp(1.8, note, .6), .3 + index * .09, .24, -.4 + index * .27)
    return m.room(rng, 1.8, .34, 3800), .21


def duel_dodge(rng):
    m = Mix(.9).add(swish(rng, .3, 500, 2300, .4), .06, 1, -.3).add(swish(rng, .22, 1300, 4200, .5), .1, .3, .3)
    return m.add(thump(.2, 160, 90, .02, .035), .38, .5, -.4).room(rng, .4, .14), .1


def duel_ward(rng):
    m = Mix(1.9).add(thump(.5, 190, 80, .03, .09), .12, .8).add(air(rng, .4, curve(.4, (0, 3600), (.4, 1400)), .7) * swell(.4, .002, .06), .12, .5)
    for index, note in enumerate((D4, A4, E5)):
        m.add(ring(1.6, [(note, .6, .5), (note * 2.7, .16, .18)], .004, rng), .12 + index * .012, .34, -.3 + index * .3)
    return m.room(rng, 1.1, .3, 3600), .14


def duel_poison(rng):
    m = Mix(1.0).add(air(rng, .6, curve(.6, (0, 2900), (.6, 1500)), .5) * swell(.6, .04, .13), 0, .5)
    grains(rng, m, 12, .01, .5, lambda part: _bubble(rng, 240, 520), .5, .5)
    return m.add(thump(.3, 140, 70, .02, .05), .03, .6).room(rng, .4, .16, 3000), .09


def duel_burn(rng):
    m = Mix(1.1).add(air(rng, .8, curve(.8, (0, 700), (.15, 1300), (.8, 400)), 1.0) * swell(.8, .05, .16), 0, 1)
    grains(rng, m, 18, .02, .7, lambda part: air(rng, .03, rng.uniform(1900, 5000), .4) * swell(.03, .001, .005), .7, .6)
    return m.add(thump(.3, 120, 60, .03, .06), .03, .6).room(rng, .4, .14, 2600), .1


def duel_rescue(rng):
    m = Mix(3).add(choir(2.7, (D4, FS4, A4, D5), rng, .12, .7, .15), 0, 1.1).add(thump(.8, 120, 55, .05, .16), .02, .6)
    for index, note in enumerate((D4, A4, D5, FS5, A5, D6)):
        m.add(harp(1.8, note, .6), .1 + index * .07, .3, -.5 + index * .2)
    return m.room(rng, 1.7, .36, 4000), .16


# ------------------------------------------------------------------ forge

def forge_open(rng):
    m = Mix(1.6).add(air(rng, 1.3, curve(1.3, (0, 160), (.4, 520), (1.3, 220)), .9) * swell(1.3, .28, .26), 0, 1).add(thump(.6, 110, 55, .05, .12), .02, .5)
    grains(rng, m, 9, .2, 1.1, lambda part: air(rng, .04, rng.uniform(1500, 4200), .4) * swell(.04, .001, .006), .5)
    return m.room(rng, .7, .18, 1800), .075


def forge_gather(rng):
    m = Mix(2.5)
    line = curve(1.9, (0, 0), (.5, .4), (1.6, 1), (1.9, 0))
    m.add(air(rng, 1.9, curve(1.9, (0, 320), (1.7, 2300)), .5) * line, 0, .45, -.2)
    m.add(air(rng, 1.9, curve(1.9, (0, 90), (1.8, 210)), .6) * line, 0, .8)
    m.add(choir(2.2, (D3, A3, D4, E4), rng, 1.5, .2), 0, .9)
    # Each piece of gear leaves a plucked note on its way in, climbing toward the anvil.
    scale = (D4, E4, FS4, A4, B4, D5, E5, FS5, A5, B5, D6)
    for index in range(16):
        part = index / 15
        m.add(harp(1, scale[min(10, int(part * 7) + index % 3 * 2)], .34), .16 + 1.4 * part ** .85, .16 + .12 * part, np.sin(index * 1.9) * .75)
    return m.room(rng, 1.2, .34, 4200), .12


def _forge_strike(rng, note, power):
    m = Mix(4.2)
    m.add(thump(.7, 190, 62, .03, .12), 0, .9 * power).add(air(rng, .2, 1900, .9) * swell(.2, .001, .02), 0, .9)
    m.add(anvil(4, note, rng, .82, .55 + .15 * power), 0, .5)
    m.add(mallet(3, note, .5), 0, .4)
    grains(rng, m, int(12 * power), .03, .5, lambda part: air(rng, .04, rng.uniform(3200, 7000), .35) * swell(.04, .001, .006), .3, .9, lambda part: part ** 1.5)
    return m.room(rng, 1.1, .24, 3600)


def forge_strike_1(rng):
    return _forge_strike(rng, D4, 1), .15


def forge_strike_2(rng):
    return _forge_strike(rng, FS4, 1.2), .17


def forge_strike_3(rng):
    m = Mix(3.6).add(_forge_strike(rng, A4, 1.6).data).add(thump(1.4, 110, 37, .08, .32), 0, .9)
    return m.room(rng, 1, .1), .21


def forge_bloom(rng):
    m = Mix(5.2)
    m.add(air(rng, 1.8, curve(1.8, (0, 700), (.5, 4200), (1.8, 6000)), .6) * swell(1.8, .16, .45), 0, .3)
    m.add(choir(4.8, (D3, A3, D4, FS4, A4, E5), rng, .32, 1.05, .5), .02, 1.3)
    m.add(thump(1.4, 120, D2 / 2 + 5, .08, .35), 0, .6)
    # A slow harp roll opens the chord, then high glints settle over it.
    for index, note in enumerate((D3, A3, D4, FS4, A4, D5, E5, FS5, A5, D6)):
        m.add(harp(3.4, note, 1.15), .03 + index * .07, .36, -.6 + index * .133)
    grains(rng, m, 16, .7, 2.7, lambda part: mallet(.9, (A5, B5, D6, FS6, A6)[int(rng.integers(5))], .22), .05, .9)
    return m.room(rng, 2.2, .42, 4600), .19


def forge_chime(rng):
    m = Mix(1.2).add(mallet(1, D5, .26), 0, .7).add(harp(1, D5, .3), 0, .3).add(air(rng, .04, 1800, .6) * swell(.04, .001, .006), 0, .3)
    return m.room(rng, .8, .26, 4000), .06


def forge_tap(rng):
    # One upgrade in the item window. Heard often, so it stays short and warm.
    m = Mix(1.1).add(thump(.4, 180, 66, .026, .08), 0, .8).add(air(rng, .12, 1900, .9) * swell(.12, .001, .014), 0, .7)
    m.add(anvil(.9, D4, rng, .74, .34), 0, .32).add(mallet(.9, D4, .3), 0, .42).add(harp(.9, A4, .26), .05, .22, .3)
    grains(rng, m, 6, .03, .3, lambda part: air(rng, .035, rng.uniform(3200, 6000), .35) * swell(.035, .001, .005), .22, .8)
    return m.room(rng, .7, .2, 3400), .12


def _refine(rng, stage):
    """Dust spirals in, a crystal forms at 1.05 seconds and locks at 1.45."""
    m = Mix(6.2)
    line = curve(1.4, (0, 0), (.35, .5), (1.0, 1), (1.4, 0))
    m.add(air(rng, 1.4, curve(1.4, (0, 500), (1.05, 3400), (1.4, 1800)), .45) * line, 0, .5, -.25)
    m.add(choir(1.6, (D3, A3, D4), rng, 1.0, .16), 0, .55)
    scale = (D4, E4, FS4, A4, B4, D5, E5, FS5, A5, B5, D6)
    grains(rng, m, 13 + stage, .08, 1.05, lambda part: mallet(.5, scale[min(10, int(part * 6) + stage - 1 + int(rng.integers(2)))], .13), .13, .85)
    # Freezing dust: tiny glass clicks as the crystal takes shape.
    grains(rng, m, 12, .75, 1.08, lambda part: ring(.12, [(rng.uniform(2300, 4600), .5, .02), (rng.uniform(4800, 7000), .2, .012)], .001, rng), .14, .5)
    lock, note = 1.45, (D4, E4, FS4, A4, D5)[stage - 1]
    m.add(thump(.8, 150, 52, .04, .16), lock, .75).add(air(rng, .2, 2600, .8) * swell(.2, .001, .02), lock, .5)
    m.add(ring(4.4, [(note * 2 * r, .5 / (n + 1), .6 / (n + 1) ** .7) for n, r in enumerate((1, 2.01, 2.76, 4.07))], .002, rng), lock, .28, .1)
    m.add(choir(4.6, (D3, A3, note, note * 1.5), rng, .06, .6, .15), lock, .6 + .06 * stage)
    for index in range(2 + stage):
        m.add(harp(4, scale[min(10, stage + index * 2)], .55), lock + .05 + index * .065, .22, -.5 + index * .22)
    return m.room(rng, 1.9, .34, 4600, ring=1.2), .13 + .008 * stage


def forge_refine_1(rng):
    return _refine(rng, 1)


def forge_refine_2(rng):
    return _refine(rng, 2)


def forge_refine_3(rng):
    return _refine(rng, 3)


def forge_refine_4(rng):
    return _refine(rng, 4)


def forge_refine_5(rng):
    return _refine(rng, 5)


def _substat(rng, stage):
    """A smaller refinement: dust gathers for half a second and the crystal locks at 0.75."""
    m = Mix(3.4)
    line = curve(.75, (0, 0), (.2, .5), (.55, 1), (.75, 0))
    m.add(air(rng, .75, curve(.75, (0, 700), (.55, 3600), (.75, 2000)), .45) * line, 0, .42, -.2)
    scale = (D4, FS4, A4, B4, D5, FS5, A5, B5, D6)
    grains(rng, m, 9, .04, .55, lambda part: mallet(.4, scale[min(8, int(part * 5) + stage)], .12), .12, .8)
    lock, note = .75, (D4, FS4, A4)[stage - 1]
    m.add(thump(.6, 165, 58, .03, .11), lock, .7).add(air(rng, .15, 2600, .8) * swell(.15, .001, .015), lock, .45)
    m.add(ring(2.4, [(note * 2 * r, .5 / (n + 1), .4 / (n + 1) ** .7) for n, r in enumerate((1, 2.01, 2.76, 4.07))], .002, rng), lock, .26, .1)
    for index in range(3):
        m.add(harp(2.3, scale[stage + index * 2], .45), lock + .04 + index * .06, .22, -.3 + index * .3)
    return m.room(rng, 1.2, .3, 4400), .12 + .006 * stage


def forge_substat_1(rng):
    return _substat(rng, 1)


def forge_substat_2(rng):
    return _substat(rng, 2)


def forge_substat_3(rng):
    return _substat(rng, 3)


def forge_awaken(rng):
    """The weapon rises, red light gathers in it, one blow lands at 2.75 seconds, and it wakes up."""
    m = Mix(8.6)
    line = curve(2.75, (0, 0), (.6, .25), (2.3, 1), (2.75, 0))
    m.add(air(rng, 2.75, curve(2.75, (0, 160), (2.6, 1900)), .6) * line, 0, .6, -.2).add(air(rng, 2.75, curve(2.75, (0, 70), (2.6, 190)), .7) * line, 0, .9)
    m.add(choir(2.9, (D3 / 2, D3, A3, D3 * 1.189), rng, 1.6, .25, .3), 0, .9)
    # A slow heart: two soft beats, three times, a little closer together each time.
    for at in (.55, 1.25, 1.85):
        m.add(thump(.5, 78, 40, .03, .11), at, .8).add(thump(.5, 70, 38, .03, .1), at + .2, .55)
    grains(rng, m, 22, 1.1, 2.6, lambda part: ring(.3, [(rng.uniform(700, 1500) * (1 + part), .3, .05)], .002, rng), .1, .8)
    m.add(thump(1.9, 120, 32, .03, .45), 2.75, 1.5).add(anvil(2.4, D3, rng, .9, .9), 2.75, .5).add(air(rng, 1.8, curve(1.8, (0, 3600), (1.8, 300)), .7) * swell(1.8, .01, .5), 2.75, .6)
    m.add(choir(5.2, (D3 / 2, D3, A3, D4, FS4, A4), rng, .16, 2.2, .5), 2.78, 1.5)
    for index, note in enumerate((D3, A3, D4, FS4, A4, D5, FS5, A5, D6)):
        m.add(harp(3.2, note, 1.0), 2.95 + index * .1, .36, -.6 + index * .15)
    grains(rng, m, 18, 3.6, 5.6, lambda part: mallet(.9, (A4, D5, FS5, A5)[int(rng.integers(4))], .24), .06, .9)
    return m.room(rng, 2.6, .44, 4000), .19


def forge_lock(rng):
    # Chain links run over the gear, then the padlock snaps shut.
    m = Mix(2.2)
    link = lambda part: ring(.16, [(rng.uniform(900, 1500), .5, .03), (rng.uniform(2100, 3300), .3, .018)], .001, rng)
    grains(rng, m, 13, .0, .3, link, .2, .8)
    m.add(thump(.35, 210, 90, .02, .05), .36, .9).add(ring(.5, [(620, .5, .06), (1480, .4, .04), (2630, .2, .025)], .001, rng), .36, .55)
    m.add(thump(.2, 320, 170, .01, .02), .44, .5).add(mallet(1.6, D4, .3), .44, .34).add(harp(1.6, A4, .34), .5, .2, .2)
    return m.room(rng, .8, .22, 3000), .095


def forge_unlock(rng):
    # The latch gives, the shackle lifts and the chain falls away.
    m = Mix(2.2).add(thump(.2, 330, 180, .01, .02), 0, .6).add(ring(.4, [(760, .5, .05), (1720, .35, .035)], .001, rng), .01, .5)
    m.add(harp(1.5, A4, .3), .06, .2, -.2).add(harp(1.5, D5, .34), .15, .22, .2)
    link = lambda part: ring(.16, [(rng.uniform(800, 1400), .5, .03), (rng.uniform(1900, 3000), .3, .018)], .001, rng)
    grains(rng, m, 11, .2, .62, link, .15, .9, lambda part: part ** 1.5)
    m.add(thump(.3, 150, 74, .02, .05), .58, .5)
    return m.room(rng, .8, .22, 3000), .08


def forge_unmake(rng):
    # Tongs close and the fire draws a breath.
    m = Mix(1.4).add(anvil(.6, D3, rng, .6, .22), .02, .2, -.2).add(thump(.5, 120, 58, .04, .1), .02, .5)
    m.add(air(rng, 1.1, curve(1.1, (0, 180), (.4, 640), (1.1, 200)), .8) * swell(1.1, .25, .24), .04, .8)
    return m.room(rng, .7, .2, 1800), .075


def forge_crack(rng):
    m = Mix(.5).add(air(rng, .06, 1500, .8) * swell(.06, .001, .009), 0, 1).add(air(rng, .05, 3600, .5) * swell(.05, .001, .006), .035, .5, .3)
    m.add(thump(.25, 170, 80, .02, .04), 0, .5).add(ring(.3, [(1310, .2, .05), (2170, .12, .03)], .001, rng), .004, .4)
    return m.room(rng, .4, .16, 2600), .07


def forge_spare(rng):
    m = Mix(1.2).add(air(rng, .6, curve(.6, (0, 900), (.6, 240)), .7) * swell(.6, .05, .14), 0, .5)
    m.add(mallet(.8, A3, .28), .02, .5).add(mallet(.9, D3 * 2, .32), .13, .45, .2)
    return m.room(rng, .7, .22, 2400), .06


def forge_storm(rng):
    """The mass-upgrade hearth, drawn in to a single blow at 1.2 seconds."""
    m = Mix(2.1)
    breath = curve(1.24, (0, 0), (.36, .44), (1.1, 1), (1.24, 0))
    m.add(air(rng, 1.24, curve(1.24, (0, 280), (1.12, 2100)), .5) * breath, 0, .38)
    m.add(air(rng, 1.24, curve(1.24, (0, 95), (1.12, 205)), .6) * breath, 0, .74)
    m.add(choir(1.7, (D3, A3, D4, E4), rng, 1.02, .16), 0, .85)
    # Plucks spiral inward with the gear. Leave the hammer room to land.
    for i, note in enumerate((D4, A4, E4, B4, FS4, D5, A4, E5, B4, FS5, A5)):
        part = i / 10
        pan = np.sin(i * 1.9) * .78 * (1 - part)
        m.add(harp(.96, note, .29), .06 + .96 * part ** .85, .17 + .09 * part, pan)
    return m.room(rng, 1, .29, 3900), .112


def forge_dust(rng):
    """Magic dust from the refinement shrine, gathering into the reward counter."""
    m = Mix(3.1)
    breath = curve(1.18, (0, 0), (.4, .45), (.92, 1), (1.18, 0))
    m.add(air(rng, 1.18, curve(1.18, (0, 490), (.94, 2900), (1.18, 1350)), .45) * breath, 0, .19)
    m.add(choir(1.45, (D3, A3, D4), rng, .92, .17), 0, .5)
    scale = (D4, E4, FS4, A4, B4, D5, E5, FS5, A5, B5, D6)
    for i in range(17):
        part = (i + rng.uniform(.1, .9)) / 17
        note = scale[int(8 * part) + int(rng.integers(3))]
        pan = (-1 if i % 2 else 1) * (1 - part) * .8
        m.add(mallet(.56, note, .14), .03 + .94 * part ** .8, .13 + .065 * part, pan)
    # A soft glass centre, with the same warm plucks as the single salvage.
    m.add(ring(1.8, [(D5, .56, .42), (D5 * 2.01, .2, .23), (D5 * 2.76, .08, .1)], .004, rng), .98, .36)
    m.add(choir(2, (D4, FS4, A4), rng, .08, .42), .96, .48)
    for i, note in enumerate((D4, FS4, A4, D5)):
        m.add(harp(1.8, note, .5), .97 + .065 * i, .29, -.36 + .24 * i)
    return m.room(rng, 1.35, .32, 4100), .104


def forge_salvage_coins(rng):
    # A small pour on the gold side, leaving the dust chime in the centre.
    m = Mix(1.35)

    def coin():
        note = rng.choice((A5, B5, D6)) * 2
        return ring(.32, [(note, .32, .052), (note * 1.48, .13, .036)], .002, rng)
    for i in range(9):
        m.add(coin(), i * .065 + rng.uniform(0, .035), rng.uniform(.22, .43), rng.uniform(-.6, -.15))
    m.add(mallet(.8, A4, .18), .56, .28, -.32)
    return m.room(rng, .64, .19, 3200), .044


def forge_mark(rng):
    """A piece joins the others above the fire."""
    m = Mix(.85).add(mallet(.74, D4, .18), 0, .52).add(harp(.75, A4, .21), .025, .32, .16)
    m.add(air(rng, .055, 1250, .7) * swell(.055, .002, .012), 0, .4)
    return m.room(rng, .56, .18, 2800), .057


def forge_shatter(rng):
    m = Mix(2.7).add(_hit(rng, 1.3, .9).data, 0, .9).add(anvil(1.4, A3, rng, .8, .5), .004, .3)
    shard = lambda part: ring(.4, [(f * rng.uniform(1500, 2900), .4 / n, .09 / n) for n, f in enumerate((1, 1.47, 2.31), 1)], .001, rng)
    grains(rng, m, 18, .02, .6, shard, .22, .9, lambda part: part ** 1.7)
    # Gold and dust fly home: a rising breath, then coins and soft glints land.
    m.add(air(rng, 1.0, curve(1.0, (0, 500), (.8, 2600), (1, 1500)), .5) * curve(1.0, (0, 0), (.7, 1), (1, 0)), .3, .3)
    coin = lambda part: ring(.4, [(rng.choice((2093, 2349, 2637)) * r, .4 / (n + 1), .09 / (n + 1)) for n, r in enumerate((1, 1.52, 2.43))], .001, rng)
    grains(rng, m, 12, .75, 1.5, coin, .2, .6)
    for index, note in enumerate((D4, FS4, A4, D5)):
        m.add(harp(1.2, note, .42), 1.0 + index * .09, .3, -.4 + index * .27)
    return m.room(rng, 1, .24, 4000), .15


# ----------------------------------------------------------------- scenes

def _rise(rng, chord, notes, seconds):
    """Light gathers for .95 seconds, then opens into a chord."""
    m, burst = Mix(seconds), .95
    m.add(air(rng, 1.05, curve(1.05, (0, 300), (.95, 2800), (1.05, 2000)), .5) * curve(1.05, (0, 0), (.9, 1), (1.05, 0)), 0, .5)
    m.add(choir(1.2, (D3, A3), rng, .85, .12), 0, .6)
    for index, note in enumerate((D4, E4, FS4, A4, B4, D5)):
        m.add(harp(.8, note, .24), .12 + index * .13, .18 + .03 * index, -.5 + index * .2)
    m.add(thump(1.1, 140, 46, .06, .26), burst, .9).add(air(rng, 1.2, curve(1.2, (0, 2600), (1.2, 5200)), .7) * swell(1.2, .01, .28), burst, .3)
    m.add(choir(seconds - burst, chord, rng, .06, .6, .35), burst, 1.0)
    for index, note in enumerate(notes):
        m.add(harp(2, note, .8), burst + .02 + index * .075, .34, -.5 + index * .16)
    return m


def scene_level(rng):
    return _rise(rng, (D3, A3, D4, FS4), (D4, FS4, A4, D5), 3.4).room(rng, 1.4, .32, 4000), .15


def scene_color(rng):
    # A new color: the same rise, but the chord opens wider and keeps glittering.
    m = _rise(rng, (D3, A3, D4, FS4, A4, E5), (D4, FS4, A4, D5, E5, FS5, A5, D6), 4.8)
    m.add(horn(1.6, D4, .06, .5, .4), .95, .2, -.3).add(horn(1.6, A4, .06, .5, .4), 1.1, .16, .3)
    grains(rng, m, 18, 1.4, 3.4, lambda part: mallet(.9, (A5, B5, D6, FS6, A6)[int(rng.integers(5))], .2), .06, .9)
    return m.room(rng, 2, .4, 4600), .18


def scene_lookout(rng):
    # A brass spyglass slides open in three pieces above the wind.
    m = Mix(2.6)
    m.add(air(rng, 2.4, curve(2.4, (0, 260), (.9, 620), (1.6, 380), (2.4, 300)), .7) * swell(2.4, .5, .5, .3), 0, .9)
    for index, at in enumerate((.08, .3, .54)):
        m.add(air(rng, .2, curve(.2, (0, 900 + index * 300), (.2, 2000 + index * 400)), .5) * curve(.2, (0, 0), (.15, 1), (.2, 0)), at, .5, -.4 + index * .3)
        m.add(anvil(.4, (D4, FS4, A4)[index], rng, .6, .16), at + .18, .22, -.3 + index * .3).add(thump(.2, 210, 110, .02, .03), at + .18, .4)
    for index, note in enumerate((A3, D4, E4, A4)):
        m.add(harp(1.6, note, .55), .82 + index * .1, .28, -.4 + index * .26)
    return m.room(rng, 1.2, .3, 3200), .095


def scene_hop(rng):
    m = Mix(.8).add(thump(.2, 230, 120, .02, .035), 0, .5).add(air(rng, .05, 1300, .8) * swell(.05, .001, .009), 0, .5)
    m.add(mallet(.7, D4, .2), .005, .5).add(harp(.7, A4, .22), .045, .2, .25)
    return m.room(rng, .5, .2, 2800), .055


def scene_hover(rng):
    # Barely there: the pointer brushes over felt.
    m = Mix(.22).add(thump(.09, 250, 170, .008, .014), 0, .5).add(air(rng, .05, 900, .7) * swell(.05, .006, .01), 0, .3)
    return m.room(rng, .2, .1, 1500), .0105


def scene_edge(rng):
    m = Mix(.5).add(thump(.3, 150, 82, .025, .05), 0, .9).add(air(rng, .06, 700, .8) * swell(.06, .001, .012), 0, .8).add(thump(.25, 130, 72, .025, .04), .085, .5, .1)
    return m.room(rng, .4, .16, 1500), .055


def scene_climb(rng):
    # Boots on a wooden ladder.
    m = Mix(1.1)
    for index, at in enumerate((0, .15, .29, .42)):
        m.add(thump(.25, 190 - index * 14, 92 - index * 7, .02, .045), at, .8 - index * .13, (-.25, .25)[index % 2])
        m.add(air(rng, .07, 850 - index * 70, .7) * swell(.07, .001, .013), at, .7 - index * .12, (-.25, .25)[index % 2])
    return m.room(rng, .6, .2, 1900), .07


def scene_ticket(rng):
    m = Mix(1.4).add(air(rng, .3, curve(.3, (0, 1700), (.22, 4200), (.3, 2600)), .6) * curve(.3, (0, 0), (.08, .8), (.2, .6), (.3, 0)), 0, .7, -.2)
    m.add(air(rng, .05, 2100, .9) * swell(.05, .001, .008), .27, .6).add(mallet(1.0, A4, .3), .28, .3).add(mallet(1.0, D5, .36), .4, .3, .2)
    return m.room(rng, .8, .24, 3800), .065


def scene_stamp(rng):
    m = Mix(1.7).add(swish(rng, .12, 350, 1100, .8), 0, .3)
    m.add(thump(.5, 170, 60, .03, .1), .1, 1.2).add(air(rng, .12, 1100, .9) * swell(.12, .001, .02), .1, 1.1).add(anvil(.5, D4, rng, .5, .14), .1, .16)
    for index, note in enumerate((D4, A4, D5)):
        m.add(harp(1.2, note, .4), .24 + index * .075, .3, -.3 + index * .3)
    return m.room(rng, .8, .22, 3000), .13


def scene_depart(rng):
    # A two-part steam whistle, then the engine finds its rhythm and sinks under the rails.
    m = Mix(9.4)
    for at, length in ((0, .34), (.46, .85)):
        line = curve(length, (0, 0), (.05, 1), (length * .75, .9), (length, 0))
        for note, level in ((D4, .3), (FS4, .26), (A4, .24), (D5, .1)):
            t = clock(length)
            bend = note * (1 - .035 * np.exp(-t / .04)) * (1 + .003 * np.sin(2 * np.pi * 5.5 * t))
            m.add(np.sin(2 * np.pi * np.cumsum(bend) / RATE + rng.uniform(0, 6)) * line, at, level * .5, rng.uniform(-.3, .3))
        m.add(air(rng, length, 1500, .7) * line, at, .35)
    at, index = 1.15, 0
    while at < 8.6:
        # From the third second on, the strokes get softer and darker, as heard from inside.
        away = min(1, max(0, (at - 2.8) / 5.8))
        level = (1 - away) ** 1.6
        m.add(air(rng, .26, curve(.26, (0, 900 - 480 * away), (.26, 330 - 130 * away)), .8) * swell(.26, .012, .055), at, (.9 if index % 4 == 0 else .6) * level, -.15 + .3 * (index % 2))
        m.add(thump(.25, 100, 52, .03, .06), at, .45 * level)
        at, index = at + max(.19, .36 - .021 * index), index + 1
    return m.room(rng, 1.2, .26, 2400, ring=1.0), .13


def scene_platform(rng):
    # The express rolls in: engine strokes slow down, brakes sigh, steam rolls away.
    m = Mix(6.4)
    m.add(air(rng, 2.9, curve(2.9, (0, 260), (2.9, 120)), .8) * curve(2.9, (0, 0), (.7, 1), (2.2, .8), (2.9, 0)), 0, .8, -.2)
    at, gap = .05, .17
    while at < 2.5:
        near = min(1, .25 + at / 1.6)
        m.add(air(rng, .24, curve(.24, (0, 820), (.24, 320)), .8) * swell(.24, .012, .05), at, .75 * near, -.6 + at * .4)
        m.add(thump(.22, 105, 54, .03, .055), at, .5 * near, -.6 + at * .4)
        at, gap = at + gap, gap * 1.13
    m.add(air(rng, 1.3, curve(1.3, (0, 2100), (1.1, 1300), (1.3, 1000)), .22) * curve(1.3, (0, 0), (.5, .7), (1.1, .5), (1.3, 0)), 1.35, .16, .2)
    m.add(thump(.5, 120, 56, .04, .1), 2.68, .7).add(anvil(.6, D3, rng, .4, .16), 2.68, .1)
    m.add(air(rng, 2.6, curve(2.6, (0, 4600), (2.6, 1500)), .9) * swell(2.6, .05, .6), 2.6, .55, .15)
    return m.room(rng, 1.5, .28, 2800, ring=1.0), .11


def scene_slide(rng):
    # Wooden carriage doors run on their rail and meet a felt stop.
    m = Mix(1.2).add(air(rng, .34, curve(.34, (0, 420), (.24, 950), (.34, 600)), .6) * curve(.34, (0, 0), (.07, .8), (.25, .6), (.34, 0)), 0, .7)
    m.add(thump(.26, 180, 88, .016, .045), .29, .9).add(air(rng, .06, 900, .8) * swell(.06, .001, .01), .29, .6)
    return m.room(rng, .7, .22, 2000), .07


def scene_vend(rng):
    # Coins go down, wheels turn, and something is on its way.
    m = Mix(1.9)
    for index, at in enumerate((0, .09, .16)):
        m.add(ring(.5, [(1240 + index * 170, .3, .09), (2210 + index * 210, .16, .06), (3420, .06, .03)], .001, rng), at, .24, -.3 + index * .2)
        m.add(thump(.12, 240, 130, .012, .025), at, .4, -.3 + index * .2)
    for index in range(7):
        m.add(thump(.12, 210 - index % 2 * 40, 110, .012, .024), .36 + index * .085, .5, -.2 + index * .07)
        m.add(air(rng, .05, 1100 + index % 2 * 300, .7) * swell(.05, .001, .009), .36 + index * .085, .45, -.2 + index * .07)
    m.add(thump(.35, 150, 66, .025, .07), .98, 1.0).add(mallet(.8, D4, .3), 1.0, .2)
    return m.room(rng, .8, .22, 2600, ring=.4), .075


def scene_talk(rng):
    # A short, low murmur, more breath than voice.
    m = Mix(.5).add(air(rng, .13, curve(.13, (0, 420), (.05, 620), (.13, 380)), .5) * swell(.13, .02, .035), 0, .6)
    m.add(ring(.16, [(147, .5, .04), (294, .25, .03), (441, .12, .02)], .014, rng), 0, .35)
    return m.room(rng, .3, .12, 1500), .02


def scene_capsule(rng):
    # A hollow ball lands and bounces twice.
    m = Mix(.9)
    for at, level in ((0, 1), (.15, .45), (.25, .2)):
        m.add(thump(.16, 330, 190, .012, .028), at, .7 * level).add(ring(.2, [(610, .5, .035), (1330, .2, .02), (2280, .08, .012)], .001, rng), at, .3 * level)
        m.add(air(rng, .04, 1700, .8) * swell(.04, .001, .007), at, .4 * level)
    return m.room(rng, .6, .2, 2600, ring=.3), .055


def scene_shard(rng):
    # The seal snaps, air escapes, and the crystal inside starts to ring.
    m = Mix(2.6).add(thump(.2, 260, 110, .014, .035), 0, 1.0).add(air(rng, .05, 2300, .9) * swell(.05, .001, .008), 0, .8)
    m.add(air(rng, .4, curve(.4, (0, 1300), (.12, 3600), (.4, 2200)), .7) * swell(.4, .02, .09), .01, .35)
    for index, note in enumerate((D5, FS5, A5, D6)):
        m.add(ring(2.2, [(note, .8, .55), (note * 2.76, .2, .2), (note * 5.4, .06, .07)], .003, rng), .05 + index * .045, .2, -.4 + index * .27)
    m.add(harp(1.6, D4, .5), .04, .3)
    return m.room(rng, 1.3, .32, 4200, ring=.9), .07


def scene_flask(rng):
    # Glass set down on wood, with the liquid still moving.
    m = Mix(1.3).add(thump(.2, 230, 110, .014, .035), 0, .8).add(ring(.6, [(1180, .5, .1), (2650, .2, .06), (4100, .07, .03)], .001, rng), .005, .22)
    for index in range(3):
        m.add(_bubble(rng, 320 + index * 90, 520 + index * 120), .07 + index * .07, .3, -.2 + index * .2)
    return m.room(rng, .8, .22, 2800, ring=.3), .055


def scene_rails(rng):
    m = Mix(2.3)
    m.add(air(rng, 2.2, 130, .7) * curve(2.2, (0, 0), (.4, 1), (1.8, 1), (2.2, 0)), 0, .7)
    m.add(air(rng, 2.2, 620, .6) * curve(2.2, (0, 0), (.4, 1), (1.8, 1), (2.2, 0)), 0, .2, .2)
    for beat in range(4):
        for index, (late, level) in enumerate(((0, 1), (.105, .75))):
            at = .06 + beat * .5 + late
            m.add(thump(.2, 170 + index * 14, 86, .018, .035), at, .6 * level, -.35 + index * .7)
            m.add(air(rng, .06, 1500 + index * 300, .7) * swell(.06, .001, .01), at, .5 * level, -.35 + index * .7)
            m.add(ring(.3, [(1180, .14, .05), (1930, .08, .03)], .001, rng), at, .2 * level, -.35 + index * .7)
    return m.room(rng, .5, .14, 1800), .07


def scene_tunnel(rng):
    # Pressure on the ears as the walls close in.
    m = Mix(2.3).add(air(rng, 2, curve(2, (0, 700), (.22, 240), (1.5, 190), (2, 600)), .8) * curve(2, (0, 0), (.14, 1), (.6, .6), (1.5, .55), (2, 0)), 0, 1.4)
    m.add(thump(.9, 95, 44, .06, .2), .05, .9)
    for index in range(4):
        m.add(swish(rng, .26, 260, 850, .5), .3 + index * .36, .22, -.7 + index * .45)
    return m.room(rng, 1.3, .42, 900), .11


def scene_arrive(rng):
    m = Mix(4.2)
    m.add(air(rng, 1.7, curve(1.7, (0, 2300), (1.5, 1300), (1.7, 1100)), .25) * curve(1.7, (0, 0), (.5, .7), (1.3, .5), (1.7, 0)), 0, .22, .3)
    m.add(air(rng, 1.8, curve(1.8, (0, 420), (1.8, 120)), .7) * curve(1.8, (0, 0), (.3, 1), (1.8, 0)), 0, .7)
    at = .05
    for index in range(7):
        m.add(thump(.2, 160, 80, .018, .035), at, .45, -.3 + .6 * (index % 2))
        at += .15 + .028 * index
    m.add(air(rng, 1.1, curve(1.1, (0, 5200), (1.1, 2400)), .8) * swell(1.1, .03, .26), 1.75, .5, -.4).add(thump(.5, 110, 55, .04, .1), 1.72, .6)
    # The platform chime.
    for index, note in enumerate((A4, FS4, D5)):
        m.add(mallet(1.7, note, .55), 2.05 + index * .24, .42, .1 * index)
    return m.room(rng, 1.5, .32, 3400), .115


def scene_city(rng):
    m = Mix(4.6).add(choir(4.2, (D3, A3, E4, FS4, B4), rng, .7, .9, .5), 0, 1.0)
    for index, note in enumerate((D4, A4, E5, FS5, A5, E5, B5)):
        m.add(mallet(1.6, note, .45), .25 + index * .17, .17, -.6 + index * .2)
    m.add(air(rng, 3.6, curve(3.6, (0, 280), (1.6, 700), (3.6, 320)), .8) * swell(3.6, .9, .7, .4), 0, .3)
    return m.room(rng, 2, .42, 4200), .11


def scene_door(rng):
    m = Mix(1.4)
    for at, level in ((0, .8), (.16, 1), (.32, .85)):
        m.add(thump(.2, 260, 128, .014, .035), at, level).add(air(rng, .05, 950, .7) * swell(.05, .001, .009), at, .8 * level)
    m.add(mallet(.8, A3, .24), .62, .3, .2).add(mallet(.8, E4 / 2 * 1.5, .2), .62, .08, .2)
    return m.room(rng, .8, .28, 1900), .08


def scene_ready(rng):
    m = Mix(1.8).add(thump(.3, 170, 90, .02, .05), 0, .5)
    for index, note in enumerate((D4, A4, D5, FS5)):
        m.add(mallet(1.4, note, .4), index * .085, .36, -.3 + index * .2)
    return m.add(choir(1.6, (D3, A3, D4), rng, .1, .35), .1, .4).room(rng, 1.1, .28, 3800), .1


def scene_sunrise(rng):
    # The light arrives, the title lands letter by letter, and the village wakes.
    m = Mix(7.4).add(choir(6.8, (D3, A3, D4, FS4), rng, 2.6, 1.5, .5), 0, 1.0)
    m.add(air(rng, 6, curve(6, (0, 240), (3, 800), (6, 420)), .7) * swell(6, 2.4, 1.1, .4), 0, .4)
    tune = (D4, A4, FS4, D5, A4, E5, D5, A4, D5, FS5, E5, D5, A5, FS5, D6)
    for index, note in enumerate(tune[:14]):
        m.add(harp(1.8, note, .6), 1.18 + index * .075, .17 + .006 * index, -.6 + index * .09)
    m.add(horn(2.0, D4, .25, .6, .5), 2.35, .22, -.2).add(horn(2.0, A4, .25, .6, .5), 2.5, .15, .25)
    for at, base, pan in ((3.4, 2500, .6), (3.62, 2750, .6), (4.5, 2300, -.5), (4.66, 2520, -.5), (4.84, 2380, -.5)):
        # Birds, far away and mostly breath.
        t = clock(.11)
        sweep = base * (1 + .16 * np.sin(np.pi * t / .11))
        m.add(np.sin(2 * np.pi * np.cumsum(sweep) / RATE) * np.sin(np.pi * t / .11) ** 2, at, .025, pan).add(air(rng, .11, base, .3) * np.sin(np.pi * t / .11) ** 2, at, .05, pan)
    return m.room(rng, 2.2, .42, 3800), .13


def scene_letter(rng):
    m = Mix(1.3).add(air(rng, .34, curve(.34, (0, 1300), (.2, 3200), (.34, 1900)), .8) * curve(.34, (0, 0), (.06, .8), (.14, .35), (.24, 1), (.34, 0)), 0, .7, -.2)
    m.add(thump(.3, 140, 75, .03, .05), .33, .5).add(harp(.9, D4, .4), .36, .25).add(harp(.9, A4, .4), .46, .2, .2)
    return m.room(rng, .7, .2, 3000), .065


def scene_quill(rng):
    m = Mix(.3)
    for at, length, high in ((0, .07, 3300), (.075, .09, 2700)):
        grit = .6 + .4 * np.abs(np.sin(2 * np.pi * 95 * clock(length)))
        m.add(air(rng, length, curve(length, (0, high * .75), (length, high)), .45) * curve(length, (0, 0), (length * .3, 1), (length, 0)) * grit, at, .8, .1)
    m.add(air(rng, .03, 900, .8) * swell(.03, .001, .005), 0, .4)
    return m.room(rng, .25, .1, 2600), .04


def scene_erase(rng):
    m = Mix(.35).add(air(rng, .16, curve(.16, (0, 1700), (.16, 900)), .6) * curve(.16, (0, 0), (.05, 1), (.16, 0)), 0, .8, -.1)
    return m.room(rng, .25, .1, 1800), .035


def scene_refuse(rng):
    m = Mix(.9).add(thump(.3, 135, 74, .03, .06), 0, .9).add(thump(.35, 118, 64, .03, .07), .14, .9)
    m.add(mallet(.6, A3, .14), 0, .25).add(mallet(.6, FS4 / 2, .18), .14, .25)
    return m.room(rng, .5, .18, 1500), .075


def scene_seal(rng):
    # The quill flies home, the seal lands at .65 seconds and the letter glows.
    m = Mix(3.0).add(swish(rng, .42, 500, 1800, .5), .05, .4, -.5).add(air(rng, .05, 1600, .7) * swell(.05, .001, .008), .49, .4, -.6)
    hit = .65
    m.add(thump(.6, 150, 56, .035, .12), hit, 1.1).add(air(rng, .16, 600, .9) * swell(.16, .002, .03), hit, 1.0)
    m.add(choir(2.2, (D3, A3, D4, FS4), rng, .08, .5, .2), hit, .7)
    for index, note in enumerate((D4, FS4, A4, D5, FS5)):
        m.add(harp(1.8, note, .6), hit + .06 + index * .07, .32, -.4 + index * .2)
    return m.room(rng, 1.4, .32, 4000), .13


def scene_wake(rng):
    # A lamp is lit in the save room and the shelves slide in.
    m = Mix(2.6).add(air(rng, .1, 2600, .8) * swell(.1, .002, .02), 0, .5).add(air(rng, 1.4, curve(1.4, (0, 300), (.5, 900), (1.4, 350)), .7) * swell(1.4, .3, .3), .02, .6)
    m.add(choir(2.2, (D3, A3, D4), rng, .35, .5, .2), .05, .6)
    for index in range(5):
        m.add(thump(.18, 220 - index * 10, 118, .015, .03), .42 + index * .09, .4, .5)
        m.add(harp(1.2, (D5, A4, FS4, E4, D4)[index], .4), .43 + index * .09, .2, .5 - index * .1)
    return m.room(rng, 1.2, .28, 3400), .1


def scene_shelf(rng):
    m = Mix(.7).add(air(rng, .12, curve(.12, (0, 1000), (.12, 1900)), .5) * curve(.12, (0, 0), (.07, 1), (.12, 0)), 0, .4).add(thump(.2, 210, 112, .016, .035), .07, .8)
    m.add(mallet(.6, A4, .18), .07, .32)
    return m.room(rng, .5, .18, 2600), .06


def scene_shelve(rng):
    m = Mix(2.0).add(swish(rng, .3, 400, 1700, .6), 0, .4, .4).add(thump(.4, 180, 78, .025, .07), .24, .9)
    for index, note in enumerate((D4, FS4, A4, D5)):
        m.add(harp(1.5, note, .5), .28 + index * .07, .34, -.3 + index * .2)
    return m.room(rng, 1, .26, 3800), .11


def scene_gone(rng):
    # A letter burns away: a breath, a crackle and a low farewell.
    m = Mix(2.2).add(air(rng, 1.3, curve(1.3, (0, 1800), (1.3, 300)), .8) * swell(1.3, .08, .3), 0, .7)
    grains(rng, m, 22, .05, 1.1, lambda part: air(rng, .035, rng.uniform(1400, 4200), .4) * swell(.035, .001, .005), .5, .7, lambda part: part ** 1.4)
    m.add(harp(1.8, A3, .6), .1, .4, -.2).add(harp(1.8, D3 * 2, .6), .3, .35, .2)
    return m.room(rng, 1.2, .3, 2400), .09


def scene_enter(rng):
    # The village opens like an iris, and the hour's light pours in.
    m = Mix(3.2).add(air(rng, 1.1, curve(1.1, (0, 420), (.7, 2600), (1.1, 1500)), .6) * curve(1.1, (0, 0), (.6, 1), (1.1, 0)), 0, .6)
    m.add(thump(.9, 110, 48, .05, .2), .02, .6).add(choir(2.8, (D3, A3, D4, FS4), rng, .5, .6, .3), .1, .9)
    for index, note in enumerate((A3, D4, FS4, A4, D5, FS5)):
        m.add(harp(1.8, note, .6), .22 + index * .085, .28, -.6 + index * .24)
    return m.room(rng, 1.6, .34, 3800), .13


def scene_smith(rng):
    m = Mix(1.8)
    for at, note, level in ((0, D4, 1), (.24, D4, .5), (.42, A4, .8)):
        m.add(anvil(1.1, note, rng, .8, .36), at, .3 * level, -.4).add(thump(.25, 200, 90, .02, .04), at, .5 * level, -.4)
    return m.room(rng, .9, .26, 3200), .1


def scene_hall(rng):
    # A heavy door, then torches in a tall stone room.
    m = Mix(2.4).add(thump(1.2, 95, 42, .06, .25), .02, .9).add(air(rng, 1.8, curve(1.8, (0, 240), (.5, 620), (1.8, 260)), .9) * swell(1.8, .2, .4), 0, .7)
    for index, at in enumerate((.3, .42, .55, .68)):
        m.add(air(rng, .35, curve(.35, (0, 500), (.1, 1500), (.35, 600)), .8) * swell(.35, .04, .07), at, .5, -.7 + index * .46)
    for index, note in enumerate((D3, A3, D4, FS4)):
        m.add(mallet(1.5, note, .45), .32 + index * .125, .28, -.5 + index * .33)
    return m.room(rng, 1.8, .36, 2800), .1


def scene_chosen(rng):
    m = Mix(2.8).add(thump(.8, 130, 52, .05, .16), 0, 1).add(anvil(1.6, D4, rng, .8, .6), .01, .3)
    m.add(horn(1.4, D4, .05, .4, .4), .05, .4, -.25).add(horn(1.4, A4, .05, .4, .4), .17, .32, .25)
    for index, note in enumerate((D4, FS4, A4, D5)):
        m.add(harp(1.7, note, .5), .08 + index * .07, .3, -.4 + index * .27)
    return m.room(rng, 1.4, .32, 3600), .15


def scene_sky(rng):
    # The camera leaves the hall and the stars come out one by one.
    m = Mix(2.9).add(air(rng, 1.4, curve(1.4, (0, 300), (.8, 1500), (1.4, 900)), .7) * swell(1.4, .5, .22), 0, .7)
    m.add(choir(2.6, (D4, A4, E5), rng, .7, .6), .1, .7)
    for index, note in enumerate((D5, A4, E5, FS5, B5, A5, D6)):
        m.add(mallet(1.4, note, .4), .42 + index * .09, .17, -.6 + index * .2)
    return m.room(rng, 2, .4, 4400), .09


def scene_star(rng):
    m = Mix(.9).add(mallet(.8, A4, .22), 0, .5).add(harp(.8, D5, .25), .012, .16)
    return m.room(rng, .8, .25, 3800), .035


def scene_learn(rng):
    m = Mix(1.7).add(thump(.25, 200, 110, .02, .035), 0, .4).add(air(rng, .4, curve(.4, (0, 1800), (.4, 4600)), .5) * swell(.4, .03, .08), 0, .3)
    for index, note in enumerate((D4, A4, D5)):
        m.add(mallet(1.4, note, .42), index * .055, .42, -.2 + index * .2).add(harp(1.4, note * 2, .4), index * .055 + .01, .12)
    return m.room(rng, 1.2, .3, 4000), .11


def scene_crown(rng):
    # The last star of a branch lights the whole constellation.
    m = Mix(3.6).add(thump(1.1, 120, 46, .06, .22), 0, 1).add(choir(3.1, (D3, A3, D4, FS4, A4), rng, .08, .8, .1), 0, 1)
    for index, note in enumerate((D4, FS4, A4, D5, FS5, A5, D6)):
        m.add(harp(1.9, note, .6), .03 + index * .065, .28, -.6 + index * .2)
    grains(rng, m, 14, .6, 2.2, lambda part: mallet(.9, (A5, B5, D6, FS6)[int(rng.integers(4))], .2), .07, .9)
    return m.room(rng, 1.9, .38, 4400), .16


def scene_unlearn(rng):
    m = Mix(1.2)
    for index, note in enumerate((D5, A4, D4)):
        m.add(mallet(.9, note, .22), index * .06, .34, .2 - index * .2)
    return m.add(air(rng, .4, curve(.4, (0, 2400), (.4, 700)), .5) * swell(.4, .02, .08), 0, .3).room(rng, .8, .24, 2800), .07


def scene_reset(rng):
    # Every star goes out and falls back into the sky.
    m = Mix(2.4).add(air(rng, 1.5, curve(1.5, (0, 3600), (1.5, 420)), .7) * swell(1.5, .12, .35), 0, .6)
    for index, note in enumerate((D6, B5, A5, FS5, E5, D5, A4, D4)):
        m.add(mallet(1.1, note, .3), index * .075, .24, .6 - index * .17)
    return m.room(rng, 1.6, .36, 3400), .1


def scene_hearth(rng):
    """Twelve seconds of a fire behind stone, calmer than the camp's."""
    m = Mix(13)
    for pan in (-.4, .4):
        breath = np.interp(clock(13), np.linspace(0, 13, 90), rng.uniform(.55, 1, 90))
        m.add(air(rng, 13, 190, .9) * breath, 0, .34, pan)
    grains(rng, m, 52, .1, 12.8, lambda part: air(rng, .06, rng.uniform(700, 2300), .4) * swell(.06, .001, rng.uniform(.004, .014)), .8, .5)
    grains(rng, m, 9, .3, 12.5, lambda part: thump(.12, rng.uniform(170, 260), 96, .012, .022), .5, .4)
    return m.room(rng, .7, .22, 2200, ring=0), .034


def scene_night(rng):
    # Sixteen seconds outside the window: soft air, crickets, and once an owl.
    m = Mix(17)
    for pan, tone in ((-.6, 320), (.6, 450)):
        breath = np.interp(clock(17), np.linspace(0, 17, 12), rng.uniform(.3, 1, 12))
        m.add(air(rng, 17, tone, .9) * breath, 0, .4, pan)
    for index in range(22):
        chirp = air(rng, .34, 3300 + 260 * (index % 3), .1) * swell(.34, .05, .12)
        m.add(chirp * (.5 + .5 * np.sin(2 * np.pi * 21 * clock(.34))) ** 2, .5 + index * .72 + rng.uniform(-.15, .15), rng.uniform(.12, .3), rng.uniform(-.8, .8))
    for at, seconds in ((8.1, .3), (8.65, .75)):
        m.add(horn(seconds + .5, 311, .08, seconds, .12), at, .1, .5)
    return m.room(rng, 1.8, .4, 2600, ring=0), .009


def scene_water(rng):
    # Sixteen seconds inside a quiet tank: a slow pump and round bubbles.
    m = Mix(17)
    for pan, tone in ((-.4, 170), (.4, 240)):
        breath = np.interp(clock(17), np.linspace(0, 17, 20), rng.uniform(.5, 1, 20))
        m.add(air(rng, 17, tone, .8) * breath, 0, .5, pan)
    for _ in range(16):
        at, pan, pitch = rng.uniform(.4, 15.6), rng.uniform(-.7, .7), rng.uniform(240, 420)
        for step in range(rng.integers(2, 6)):
            m.add(thump(.11, pitch * (1 + .09 * step), pitch * (1.5 + .12 * step), .02, .022), at + step * .085, rng.uniform(.12, .32), pan)
    return m.room(rng, 1.3, .4, 1500, ring=0), .0105


def scene_step(rng):
    # A soft boot on old planks.
    m = Mix(.4).add(thump(.14, 170, 88, .014, .028), 0, .8).add(air(rng, .05, 640, .8) * swell(.05, .002, .01), 0, .5)
    return m.room(rng, .35, .16, 1500), .03


def scene_mirror(rng):
    # Cloth brushes past, and the glass answers.
    m = Mix(1.7).add(air(rng, .4, curve(.4, (0, 700), (.18, 1700), (.4, 800)), .7) * swell(.4, .1, .09), 0, .5, -.2)
    for index, note in enumerate((A4, D5, FS5)):
        m.add(harp(1.4, note, .5), .12 + index * .06, .3, -.3 + index * .3).add(mallet(1.1, note * 2, .3), .125 + index * .06, .06)
    return m.room(rng, 1.2, .32, 3800), .09


def scene_chest(rng):
    # The latch clicks, the lid creaks up and settles.
    m = Mix(1.5).add(thump(.12, 420, 210, .01, .016), 0, .5).add(anvil(.4, 1450, rng, .6, .06), 0, .09)
    creak = curve(.42, (0, 210), (.2, 300), (.42, 250))
    ticks = np.maximum(0, np.sin(2 * np.pi * np.cumsum(curve(.42, (0, 26), (.42, 44))) / RATE)) ** 7
    m.add(air(rng, .42, creak * 3, .3) * ticks * swell(.42, .05, .2), .1, .75, .1)
    m.add(thump(.35, 150, 72, .025, .06), .46, .9).add(mallet(.9, D4, .28), .47, .22).add(mallet(.9, A4, .28), .53, .16)
    return m.room(rng, .7, .22, 2400), .085


def scene_gears(rng):
    # Three teeth of a well-oiled cog, then a drawer slides.
    m = Mix(1.2)
    for index in range(4):
        m.add(thump(.08, 520 - index * 40, 260, .006, .01), index * .062, .42, -.3 + index * .2).add(anvil(.3, 980 + index * 90, rng, .5, .04), index * .062, .06, -.3 + index * .2)
    m.add(air(rng, .24, curve(.24, (0, 600), (.24, 1150)), .6) * swell(.24, .08, .05), .25, .4).add(thump(.25, 190, 96, .018, .04), .45, .8).add(mallet(.7, A3, .2), .455, .25)
    return m.room(rng, .5, .18, 2500), .08


def scene_book(rng):
    # A heavy book leaves its shelf and falls open.
    m = Mix(1.3).add(air(rng, .2, 900, .7) * swell(.2, .06, .05), 0, .45, .3).add(thump(.3, 170, 80, .02, .05), .2, .9)
    for index in range(4):
        m.add(air(rng, .11, 2300 + index * 260, .6) * swell(.11, .03, .022), .3 + index * .07, .34 - index * .05, .3 - index * .2)
    m.add(harp(1, D4, .4), .24, .2).add(harp(1, A4, .4), .32, .14)
    return m.room(rng, .7, .22, 3200), .08


def scene_press(rng):
    # The press comes down and coins spill into the tray.
    m = Mix(2.2).add(air(rng, .16, curve(.16, (0, 400), (.16, 1300)), .7) * swell(.16, .1, .02), 0, .4)
    m.add(thump(.6, 150, 52, .035, .11), .13, 1.2).add(anvil(.7, D4, rng, .6, .22), .13, .16)
    grains(rng, m, 17, .2, 1.0, lambda part: anvil(.45, rng.choice((D6, FS6, A6)) * rng.uniform(.99, 1.01), rng, .55, .11), .1, .6)
    for index, note in enumerate((D4, A4, D5, FS5)):
        m.add(harp(1.4, note, .5), .3 + index * .07, .26, -.3 + index * .2)
    return m.room(rng, .9, .26, 4200), .12


def scene_steel(rng):
    m = Mix(1.3).add(swish(rng, .3, 900, 3400, .5), 0, .45, -.2).add(anvil(1.1, A4, rng, .7, .26), .16, .2, .1).add(thump(.2, 200, 100, .016, .035), .16, .6)
    return m.room(rng, .8, .24, 4200), .085


def scene_leather(rng):
    m = Mix(1.0).add(air(rng, .28, curve(.28, (0, 480), (.14, 1050), (.28, 560)), .7) * swell(.28, .08, .06), 0, .8)
    m.add(thump(.26, 165, 82, .02, .05), .2, .8).add(anvil(.3, 1250, rng, .5, .05), .22, .07).add(mallet(.7, D4, .2), .21, .22)
    return m.room(rng, .5, .18, 2200), .08


def scene_helmet(rng):
    m = Mix(1.2).add(thump(.3, 240, 120, .02, .05), 0, .8).add(anvil(.9, D4 * .84, rng, .5, .24), 0, .24).add(anvil(.6, A4, rng, .45, .12), .1, .1, .2)
    return m.room(rng, .7, .26, 2800), .08


def scene_crystal(rng):
    m = Mix(2.1).add(choir(1.8, (D4, A4), rng, .2, .4, .1), 0, .4)
    for index, note in enumerate((D5, A5, FS5, D6)):
        m.add(mallet(1.5, note, .5), index * .07, .24, -.45 + index * .3).add(harp(1.5, note, .6), index * .07, .1)
    return m.room(rng, 1.4, .36, 4600), .08


def scene_glass(rng):
    m = Mix(1.2)
    for at, note, pan in ((0, 1040, -.3), (.075, 1310, .1), (.17, 1180, .35)):
        m.add(ring(.5, [(note, .6, .07), (note * 2.32, .3, .045), (note * 4.1, .12, .025)], .002, rng), at, .3, pan)
    for index in range(3):
        m.add(thump(.09, 330 + index * 70, 560 + index * 90, .03, .02), .24 + index * .06, .28, .1)
    return m.room(rng, .7, .24, 3600), .07


def scene_tick(rng):
    # The lightest touch: a fingertip on felt.
    m = Mix(.35).add(thump(.1, 330, 190, .01, .016), 0, .5).add(mallet(.3, A4, .07), 0, .28).add(air(rng, .03, 1500, .7) * swell(.03, .001, .006), 0, .22)
    return m.room(rng, .3, .14, 2400), .032


def scene_tap(rng):
    m = Mix(.7).add(thump(.18, 230, 120, .016, .03), 0, .7).add(mallet(.6, D4, .16), .004, .42).add(mallet(.6, A4, .16), .05, .28)
    return m.room(rng, .45, .18, 2700), .058


def scene_leave(rng):
    m = Mix(.7).add(mallet(.6, A4, .15), 0, .28).add(mallet(.6, D4, .18), .055, .4).add(thump(.2, 200, 98, .02, .035), .055, .7)
    return m.room(rng, .45, .18, 2200), .055


def scene_page(rng):
    m = Mix(.7).add(air(rng, .2, curve(.2, (0, 1000), (.1, 2400), (.2, 1300)), .6) * swell(.2, .06, .04), 0, .55).add(thump(.15, 210, 120, .014, .025), .12, .5)
    return m.room(rng, .4, .16, 3200), .048


def scene_on(rng):
    m = Mix(.8).add(thump(.12, 300, 170, .01, .02), 0, .6).add(mallet(.7, D4, .16), .01, .3).add(mallet(.7, FS4, .2), .07, .36)
    return m.room(rng, .45, .2, 2900), .055


def scene_off(rng):
    m = Mix(.8).add(thump(.12, 260, 140, .01, .02), 0, .6).add(mallet(.7, FS4, .14), .01, .3).add(mallet(.7, D4 * .75, .2), .07, .36)
    return m.room(rng, .45, .2, 2300), .05


def scene_wear(rng):
    # A buckle closes and the piece sits right.
    m = Mix(1.4).add(air(rng, .2, 900, .7) * swell(.2, .07, .05), 0, .5).add(anvil(.4, 1350, rng, .55, .06), .15, .12).add(thump(.3, 185, 86, .02, .05), .15, 1)
    for index, note in enumerate((D4, A4, D5)):
        m.add(harp(1.2, note, .45), .17 + index * .05, .3, -.2 + index * .2)
    return m.room(rng, .8, .25, 3400), .095


def scene_unwear(rng):
    m = Mix(1.0).add(anvil(.35, 1180, rng, .5, .05), 0, .1).add(air(rng, .24, curve(.24, (0, 1300), (.24, 600)), .7) * swell(.24, .05, .06), .03, .55)
    m.add(thump(.25, 150, 78, .02, .045), .19, .8).add(mallet(.7, A3, .2), .19, .24)
    return m.room(rng, .5, .2, 2000), .07


def scene_brush(rng):
    # A loaded brush pulled across canvas.
    m = Mix(.9).add(air(rng, .34, curve(.34, (0, 900), (.2, 1900), (.34, 1200)), .5) * swell(.34, .1, .08), 0, .6, -.15).add(harp(.8, A4, .3), .1, .18).add(harp(.8, D5, .3), .16, .14)
    return m.room(rng, .6, .22, 3200), .055


def scene_trophy(rng):
    m = Mix(2.4).add(thump(.4, 160, 74, .025, .07), 0, .7).add(choir(2, (D3, A3, FS4), rng, .2, .5, .2), 0, .5)
    for index, note in enumerate((D4, A4, D5, FS5)):
        m.add(mallet(1.4, note, .45), .05 + index * .08, .26, -.4 + index * .25)
    return m.room(rng, 1.5, .34, 3800), .09


# --------------------------------------------------------- plans and helpers

def duel_target(rng):
    m = Mix(.5).add(mallet(.4, A4, .07), 0, .5).add(air(rng, .06, 2600, .5) * swell(.06, .001, .01), 0, .3)
    return m.room(rng, .3, .14, 3000), .035


def duel_guard(rng):
    """Feet planted, a wide shield raised."""
    m = Mix(1.4).add(thump(.5, 130, 62, .03, .1), 0, 1).add(swish(rng, .3, 500, 1700, .6), .02, .5)
    m.add(ring(1.2, [(f, .4 / (n + 1), .3 / (n + 1) ** .6) for n, f in enumerate((294, 441, 742, 1180))], .02, rng), .08, .34)
    m.add(choir(1, (D4, A4), rng, .1, .24), .05, .4)
    return m.room(rng, .8, .24, 2600), .12


def duel_heavy(rng):
    """A foe draws back for a blow that will hurt."""
    line = curve(.95, (0, 0), (.6, .8), (.86, 1), (.95, 0))
    m = Mix(1.4).add(air(rng, .95, curve(.95, (0, 130), (.86, 420)), .7) * line, 0, 1.2)
    m.add(np.sin(2 * np.pi * np.cumsum(curve(.95, (0, 48), (.9, 82))) / RATE) * line, 0, .8)
    m.add(thump(.4, 110, 46, .04, .1), 0, .9).add(thump(.4, 120, 50, .04, .1), .34, 1).add(thump(.4, 135, 54, .04, .1), .62, 1.1)
    return m.room(rng, .7, .2, 1300), .14


def duel_counter(rng):
    m = Mix(1.1).add(swish(rng, .3, 2400, 900, .5), 0, .5, .3)
    m.add(ring(.9, [(f, .3 / (n + 1), .22 / (n + 1) ** .6) for n, f in enumerate((B4, B4 * 1.5, B4 * 2.51))], .015, rng), .04, .5)
    return m.add(swish(rng, .26, 600, 2400, .55), .34, .8, -.2).room(rng, .5, .2, 3000), .085


def duel_mend(rng):
    m = Mix(2).add(choir(1.7, (D3, A3, D4), rng, .28, .45), 0, .8)
    for index, note in enumerate((A3, D4, FS4)):
        m.add(harp(1.4, note, .5), .06 + index * .11, .34, -.3 + index * .3)
    m.add(air(rng, 1, curve(1, (0, 500), (1, 1600)), .5) * curve(1, (0, 0), (.4, 1), (1, 0)), 0, .3)
    return m.room(rng, 1.1, .3, 2200), .11


def duel_foe_guard(rng):
    m = Mix(1.4).add(thump(.5, 120, 56, .03, .1), .04, 1).add(air(rng, .16, 1500, .8) * swell(.16, .001, .02), .04, .7)
    m.add(ring(1.2, [(f * rng.uniform(.99, 1.01), .4 / (n + 1) ** .8, .3 / (n + 1) ** .7) for n, f in enumerate((220, 353, 531, 820, 1310))], .002, rng), .04, .4)
    return m.room(rng, .8, .2, 2000), .11


def duel_stagger(rng):
    """Dizzy steps, and little stars going round."""
    m = Mix(1.7)
    for index in range(3):
        m.add(thump(.25, 150 - index * 12, 70, .03, .05), index * .22, .6, .3 * (-1) ** index)
    for index, note in enumerate((D5, B4, D5, A4, B4)):
        m.add(mallet(.6, note, .13), .06 + index * .16, .24, .5 * np.sin(index * 1.7))
    return m.room(rng, .9, .3, 3200), .075


def duel_interrupt(rng):
    """A plan falls apart: a crack, then something that never gets finished."""
    m = Mix(1.2).add(air(rng, .12, 2800, .9) * swell(.12, .001, .014), 0, .9).add(thump(.4, 220, 70, .025, .07), 0, .8)
    t = clock(.5)
    m.add(np.sin(2 * np.pi * np.cumsum(330 * np.exp(-t * 1.8)) / RATE) * swell(.5, .01, .11), .02, .35)
    m.add(harp(.9, D5, .3), .05, .3, -.2).add(harp(.9, A5, .3), .11, .26, .2)
    return m.room(rng, .7, .22, 3600), .1


def duel_bleed(rng):
    m = Mix(.8).add(swish(rng, .14, 1400, 3400, .5), 0, .5).add(thump(.25, 170, 80, .02, .05), .03, .8)
    grains(rng, m, 5, .08, .4, lambda part: mallet(.12, rng.uniform(280, 520), .02), .3, .4)
    return m.room(rng, .4, .16, 2200), .075


def duel_drain(rng):
    line = curve(1.2, (0, 0), (.35, 1), (1.2, 0))
    m = Mix(1.7).add(air(rng, 1.2, curve(1.2, (0, 1500), (1.2, 340)), .45) * line, .1, .8, -.2)
    m.add(choir(1.3, (D3, 174.61, A3), rng, .3, .3), .12, .6, .2)
    return m.room(rng, 1.1, .34, 1900), .085


def duel_shark(rng):
    """A splash, a leap, a bite and a second splash. The bite lands about .34 into the move."""
    def splash(power):
        s = air(rng, .8, curve(.8, (0, 1100), (.1, 2600), (.8, 700)), 1) * swell(.8, .008, .13)
        return s * power
    m = Mix(1.9).add(splash(.8), 0, 1, -.5).add(thump(.4, 130, 58, .04, .08), 0, .6, -.5)
    m.add(swish(rng, .36, 400, 1300, .6), .05, .5, -.1)
    m.add(thump(.35, 210, 74, .025, .07), .33, 1.1, .3).add(air(rng, .1, 3100, .6) * swell(.1, .001, .012), .33, 1, .3)
    m.add(air(rng, .1, 1800, .6) * swell(.1, .001, .012), .37, .7, .3)
    m.add(splash(1), .56, 1, .4)
    for index in range(4):
        t = clock(.1)
        m.add(np.sin(2 * np.pi * np.cumsum(260 + 60 * index + 300 * (t / .1) ** 2) / RATE) * swell(.1, .015, .03), .78 + index * .09, .22, .4)
    return m.room(rng, .7, .2, 3400), .12


def duel_pigeons(rng):
    """Three pairs of wings, some cooing, and quick pecks."""
    m = Mix(1.8)
    for bird in range(3):
        pan = -.5 + bird * .5
        for beat in range(6):
            m.add(air(rng, .07, rng.uniform(700, 1100), .7) * swell(.07, .012, .016), bird * .05 + beat * .068, .5, pan)
        for peck in range(2):
            m.add(mallet(.1, rng.uniform(760, 1150), .015), .4 + bird * .07 + peck * .11, .34, pan * .5 + .3)
        t = clock(.42)
        pitch = (285 + 32 * bird) * (1 + .1 * np.sin(np.pi * t / .42) + .025 * np.sin(2 * np.pi * 24 * t))
        m.add(np.sin(2 * np.pi * np.cumsum(pitch) / RATE) * swell(.42, .07, .1, .1), .78 + bird * .13, .3, pan)
    return m.room(rng, .5, .18, 2800), .075


def duel_phase(rng):
    """A strong foe gathers itself, then breaks loose at about .85 seconds."""
    m, out = Mix(4.2), .85
    line = curve(.95, (0, 0), (.8, 1), (.95, 0))
    m.add(air(rng, .95, curve(.95, (0, 150), (.85, 1500)), .7) * line, 0, 1.1)
    m.add(choir(1, (D3 / 2, A2, D3), rng, .75, .1), 0, .9)
    m.add(thump(2, 140, 36, .08, .5), out, 1.6).add(air(rng, 1.8, curve(1.8, (0, 1800), (.3, 520), (1.8, 140)), 1.1) * swell(1.8, .004, .3), out, 1.3)
    for index, notes in enumerate(((D3, A3, D4), (D3, BF3, D4), (D3, A3, D4, F4))):
        for note in notes:
            m.add(horn(1.4, note, .05, .2, .4), out + .02 + index * .34, .34, rng.uniform(-.4, .4))
        m.add(thump(.8, 120, 46, .05, .2), out + index * .34, .9)
    return m.room(rng, 1.8, .32, 2100), .22


def duel_crumble(rng):
    """One of several foes falls. Smaller than the end of a fight."""
    m = Mix(1.9).add(air(rng, 1, curve(1, (0, 600), (1, 3600)), .7) * swell(1, .05, .24), 0, .6).add(thump(.6, 140, 52, .05, .14), 0, .9)
    grains(rng, m, 14, .05, .9, lambda part: mallet(.4, (D5, E5, FS5, A5)[min(3, int(part * 4))], .1), .1)
    return m.room(rng, 1, .28, 3400), .11


def scene_build(rng):
    # Three gangs of hammers on wood and rail, and gravel in between.
    m = Mix(3.6)
    for index in range(9):
        start = .1 + index * .32 + rng.uniform(-.02, .02)
        m.add(thump(.24, 210 - index % 3 * 22, 92, .012, .05), start, .75, -.4 + index * .1)
        m.add(anvil(.5, D4 if index % 3 else A4, rng, .4, .1), start + .01, .09, -.4 + index * .1)
        m.add(air(rng, .2, 900, .8) * swell(.2, .03, .05), start + .15, .3, .3 - index * .07)
    return m.room(rng, 1, .26, 2600), .06


def scene_opened(rng):
    m = Mix(2.6).add(air(rng, .5, curve(.5, (0, 500), (.2, 1500), (.5, 700)), .7) * swell(.5, .1, .12), 0, .35)
    for index, note in enumerate((D4, FS4, A4, D5)):
        m.add(mallet(1.5, note, .42), .06 + index * .13, .32, -.3 + index * .2)
    m.add(harp(1.6, A4, .3), .6, .2)
    return m.room(rng, 1.4, .32, 3400), .07


def scene_woods(rng):
    # Night air between the pines, a few soft crickets and one owl.
    m = Mix(5.2).add(air(rng, 4.6, curve(4.6, (0, 260), (2, 520), (4.6, 280)), .8) * swell(4.6, 1.1, 1.0, .5), 0, .5)
    for index in range(7):
        start = .5 + index * .52 + rng.uniform(0, .15)
        for beat in range(3):
            m.add(air(rng, .05, 3400, .3) * swell(.05, .008, .012), start + beat * .07, .1, -.7 + index * .23)
    for start, size in ((1.5, .42), (2.05, .7)):
        m.add(ring(size, [(294, .3, .2), (588, .05, .1)], .06, rng), start, .22, .5)
    return m.room(rng, 2, .4, 3000), .05


def scene_barrow(rng):
    # A small bell far away, and wind that minds its manners.
    m = Mix(5.4).add(air(rng, 4.8, curve(4.8, (0, 220), (2.2, 460), (4.8, 240)), .8) * swell(4.8, 1.2, 1.1, .5), 0, .5)
    for index, note in enumerate((D4, A3, D4)):
        m.add(mallet(2.4, note, .9), .5 + index * 1.15, .3, .3 - index * .2)
    m.add(choir(3.6, (D3, A3, FS4), rng, 1.0, 1.1, .35), .8, .3)
    return m.room(rng, 2.4, .46, 2600), .05


def scene_coins(rng):
    m = Mix(1.4).add(air(rng, .25, 1500, .8) * swell(.25, .02, .06), 0, .3)
    for index in range(9):
        m.add(ring(.22, [(1174 + index % 4 * 130, .3, .05), (1890 + index % 3 * 170, .14, .03)], .003, rng), .08 + index * .07 + rng.uniform(0, .02), .16, -.4 + index * .1)
    return m.room(rng, .7, .2, 3600), .045


def scene_stall(rng):
    # Wrapped, handed over, and a pat on the counter.
    m = Mix(1.3).add(air(rng, .3, curve(.3, (0, 1500), (.15, 2900), (.3, 1300)), .7) * swell(.3, .05, .07), 0, .5)
    m.add(thump(.26, 180, 84, .014, .05), .26, .8).add(mallet(.9, D4, .3), .3, .22).add(mallet(.9, A4, .32), .4, .22)
    return m.room(rng, .7, .22, 3000), .06


def scene_cloth(rng):
    m = Mix(1.2).add(air(rng, .5, curve(.5, (0, 600), (.2, 2300), (.5, 800)), .7) * swell(.5, .12, .1), 0, .8, -.2)
    m.add(air(rng, .2, 900, .8) * swell(.2, .04, .05), .36, .4, .3)
    return m.room(rng, .6, .22, 2800), .045


def scene_bell(rng):
    # The market bell: one friendly note for a done deal.
    m = Mix(2.6).add(thump(.12, 300, 180, .006, .02), 0, .25)
    m.add(mallet(2.2, D5, .8), .005, .4).add(mallet(2.0, A4, .6), .01, .2).add(harp(1.6, FS5, .3), .12, .14, .2)
    return m.room(rng, 1.4, .34, 3600), .06


def _drop(rng, note, width=.4):
    """One drop of water that lands in a puddle."""
    return thump(width, note * 1.25, note, .02, .06) + thump(width, note * 2.4, note * 2.9, .008, .02) * .3


def scene_cave(rng):
    # Sixteen seconds of a deep hall: slow air, and drops that answer each other.
    m = Mix(17)
    for pan in (-.5, .5):
        breath = np.interp(clock(17), np.linspace(0, 17, 24), rng.uniform(.4, 1, 24))
        m.add(air(rng, 17, 150, .7) * breath, 0, .5, pan)
    for index in range(11):
        at = .6 + index * 1.42 + rng.uniform(-.3, .3)
        m.add(_drop(rng, float(rng.choice((430, 520, 610, 690)))), at, rng.uniform(.1, .3), rng.uniform(-.7, .7))
    return m.room(rng, 3.0, .6, 2600, ring=0), .026


def scene_cavern(rng):
    # The mountain breathes out. Somewhere inside, a crystal hums.
    m = Mix(5).add(air(rng, 4.4, curve(4.4, (0, 160), (1.8, 420), (4.4, 150)), .8) * swell(4.4, 1.3, .9, .4), 0, .7)
    m.add(choir(3.6, (D3, A3), rng, 1.0, 1.1, .3), .5, .28)
    for index, note in enumerate((A4, D5)):
        m.add(mallet(2.2, note, .8), 1.0 + index * .8, .14, -.3 + index * .6)
    m.add(_drop(rng, 560), 2.6, .3, .5)
    return m.room(rng, 2.8, .5, 2600), .05


def cave_steps(rng):
    # Three soft steps on wet stone, further and further in.
    m = Mix(1.2)
    for index in range(3):
        m.add(thump(.14, 150, 82, .012, .03), index * .2, .8 - index * .2, -.2 + index * .2)
        m.add(air(rng, .07, 900, .8) * swell(.07, .003, .015), index * .2 + .01, .3 - index * .07)
    return m.room(rng, 1.6, .42, 2200), .045


def cave_bars(rng):
    # Old iron slides down and settles in the stone.
    m = Mix(1.8).add(air(rng, .4, curve(.4, (0, 900), (.4, 420)), .8) * swell(.4, .06, .12), 0, .5)
    m.add(thump(.5, 118, 52, .01, .12), .32, 1.0)
    for pitch, level in ((311, .2), (466, .12), (702, .06)):
        m.add(ring(.9, [(pitch, .5, .2)], .004, rng), .33, level)
    return m.room(rng, 1.8, .4, 1900), .07


def cave_ladder(rng):
    m = Mix(1.9)
    for index in range(5):
        m.add(thump(.16, 250 - index * 18, 130 - index * 8, .008, .03), index * .17, .8 - index * .12, (-.2, .2)[index % 2])
    return m.room(rng, 2.0, .44, 2000), .055


def cave_whisper(rng):
    # Breath without words, and a low note under it.
    m = Mix(3.4)
    for index in range(6):
        long = rng.uniform(.3, .55)
        m.add(air(rng, long, rng.uniform(1300, 2300), .5) * swell(long, .12, .1), index * .3, .22, (-.7, .6)[index % 2])
    m.add(choir(2.8, (D3 / 2, D3, D3 * 1.189), rng, .7, 1.0, .3), .1, .5)
    return m.room(rng, 2.4, .5, 2200), .05


def cave_deal(rng):
    m = Mix(3).add(thump(.7, 92, 44, .02, .2), 0, .9)
    m.add(choir(2.4, (D3, D3 * 1.189, A3), rng, .2, .9, .3), .05, .4)
    for index, note in enumerate((D5, A4, D4 * 1.189)):
        m.add(mallet(1.6, note, .6), .15 + index * .16, .2, .3 - index * .3)
    return m.room(rng, 2.2, .44, 2400), .06


def cave_cards(rng):
    # Three cards slide onto stone.
    m = Mix(1.2)
    for index in range(3):
        m.add(air(rng, .16, curve(.16, (0, 1100), (.06, 2500), (.16, 1000)), .7) * swell(.16, .03, .04), index * .12, .4, -.5 + index * .5)
        m.add(thump(.1, 230, 150, .006, .02), index * .12 + .11, .3, -.5 + index * .5)
    return m.room(rng, .9, .28, 2800), .045


def cave_shuffle(rng):
    m = Mix(1)
    for index in range(7):
        m.add(air(rng, .07, 1500 + index * 120, .7) * swell(.07, .008, .018), index * .055, .5, -.4 + index * .13)
    return m.add(thump(.14, 210, 120, .008, .03), .42, .5).room(rng, .8, .24, 2800), .045


def cave_take(rng):
    # The card is yours: a soft lift in thirds.
    m = Mix(2).add(air(rng, .5, curve(.5, (0, 600), (.3, 2400), (.5, 1500)), .7) * swell(.5, .2, .12), 0, .35)
    for index, note in enumerate((D4, FS4, A4, D5)):
        m.add(harp(1.4, note, .5), .06 + index * .065, .32, -.3 + index * .2)
    return m.room(rng, 1.6, .36, 3400), .07


def cave_result(rng):
    m = Mix(1.8).add(mallet(1.5, A4, .6), 0, .4, -.15).add(mallet(1.5, D5, .7), .13, .4, .15)
    return m.room(rng, 1.5, .36, 3200), .055


def cave_oops(rng):
    # Something slips, politely.
    m = Mix(1.8).add(mallet(1.2, A4, .4), 0, .4).add(mallet(1.4, D4 * 1.189, .5), .17, .4).add(thump(.4, 130, 62, .012, .09), .18, .6)
    return m.room(rng, 1.4, .34, 2400), .055


def cave_bite(rng):
    # Wood snaps shut twice, then a small cough.
    m = Mix(1.6)
    for at in (0, .16):
        m.add(thump(.16, 330, 120, .004, .03), at, .9).add(air(rng, .05, 1500, .8) * swell(.05, .001, .012), at, .4)
    for at in (.62, .78):
        m.add(air(rng, .1, 620, .6) * swell(.1, .015, .025), at, .5)
    return m.room(rng, .9, .26, 2400), .06


def cave_crystal(rng):
    # One crystal. The screen plays it higher or lower.
    m = Mix(2.6).add(mallet(2.2, D5, .9), 0, .5).add(harp(1.8, D5, .5), 0, .26).add(mallet(1.8, D5 * 2, .5), .004, .08)
    return m.room(rng, 2.2, .42, 3800), .06


def cave_forge(rng):
    # Three patient hits, and the fire answers.
    m = Mix(2.4)
    for index in range(3):
        m.add(thump(.3, 190, 84, .006, .05), index * .3, .9)
        m.add(ring(.8, [(587, .4, .12), (883, .2, .08)], .004, rng), index * .3, .16 + index * .03)
    m.add(air(rng, 1.0, curve(1.0, (0, 500), (.3, 1300), (1.0, 400)), .8) * swell(1.0, .15, .3), .64, .4)
    return m.room(rng, 1.2, .32, 2800), .07


def cave_splash(rng):
    m = Mix(2.8).add(_drop(rng, 300, .5), 0, .9).add(air(rng, .5, curve(.5, (0, 1700), (.5, 600)), .7) * swell(.5, .01, .1), .01, .5)
    for index in range(4):
        m.add(_drop(rng, 520 + 90 * index), .3 + index * .17, .3 - index * .05, -.4 + index * .27)
    return m.room(rng, 2.6, .5, 2600), .055


def cave_home(rng):
    # Up the rope and into the light.
    m = Mix(4).add(air(rng, 1.6, curve(1.6, (0, 300), (1.2, 1900), (1.6, 1200)), .7) * swell(1.6, .8, .3), 0, .35)
    for index, note in enumerate((D4, A4, D5, FS5)):
        m.add(harp(2.0, note, .8), .3 + index * .16, .32, -.4 + index * .26)
    m.add(choir(2.6, (D4, FS4, A4), rng, .5, 1.0, .5), .8, .34)
    return m.room(rng, 2.0, .38, 3400), .075


def cave_spores(rng):
    # A soft cap lets go of its dust, and an eyelid gets heavy.
    m = Mix(2.6).add(thump(.4, 130, 66, .03, .09), 0, .6).add(air(rng, 1.3, curve(1.3, (0, 1500), (1.3, 380)), .7) * swell(1.3, .1, .4), 0, .5)
    for index, note in enumerate((A4, FS4, D4)):
        m.add(mallet(1.6, note, .4), .25 + index * .22, .24, -.3 + index * .3)
    return m.room(rng, 1.8, .4, 2200), .05


def cave_shard(rng):
    # Something rings, turns, and comes back out of the crystal.
    m = Mix(2.4).add(air(rng, .3, curve(.3, (0, 1200), (.3, 3800)), .5) * swell(.3, .16, .06), 0, .4).add(thump(.3, 190, 80, .01, .05), .27, .6)
    m.add(ring(1.4, [(A4 * r, .5 / (n + 1), .4 / (n + 1)) for n, r in enumerate((1, 2.01, 2.99, 4.2))], .003, rng), .27, .3, .3)
    m.add(harp(1.4, D5, .5), .34, .22, -.3)
    return m.room(rng, 1.7, .38, 3600), .06


def cave_mushrooms(rng):
    # Big soft caps breathe, and small ones hum along.
    m = Mix(4.6).add(choir(4, (D3, A3, D4, E4), rng, 1.0, 1.6, .4), 0, .6).add(air(rng, 3.4, curve(3.4, (0, 280), (1.6, 700), (3.4, 260)), .7) * swell(3.4, 1.2, 1.0), 0, .4)
    for index, note in enumerate((D4, A4, E4 * 2, B4, FS5)):
        m.add(mallet(2, note, .5), .7 + index * .42, .22, -.5 + index * .25)
    return m.room(rng, 2.6, .5, 2600), .06


def cave_halls(rng):
    # Water far below, and drops that take their time.
    m = Mix(4.8).add(air(rng, 4, curve(4, (0, 240), (1.8, 620), (4, 220)), .8) * swell(4, 1.3, 1.2), 0, .6).add(choir(4, (D3 / 2, D3, A3), rng, 1.3, 1.6, .3), 0, .5)
    for index in range(6):
        m.add(_drop(rng, 330 + 110 * (index * 5 % 4)), .5 + index * .5, .42 - index * .03, (-.6, .5, -.2)[index % 3])
    return m.room(rng, 3.0, .55, 2300), .06


def cave_vaults(rng):
    # Light on cut stone: a slow run of glassy notes over a held chord.
    m = Mix(4.8).add(choir(4.2, (D3, A3, FS4, A4), rng, 1.0, 1.7, .5), 0, .5)
    for index, note in enumerate((D5, FS5, A4, E5, B4, A5, D5)):
        m.add(mallet(2.4, note, .6), .35 + index * .34, .2, (-.6, .6, -.2, .3)[index % 4]).add(harp(2.0, note / 2, .4), .36 + index * .34, .13)
    return m.room(rng, 2.8, .5, 3900), .06


def cave_fuse(rng):
    # Two cards lean on each other for a second and a half, then they are one.
    m = Mix(5).add(air(rng, 1.6, curve(1.6, (0, 220), (1.5, 2300)), .6) * curve(1.6, (0, 0), (.4, .4), (1.45, 1), (1.6, 0)), 0, .5)
    m.add(choir(1.8, (D3, A3), rng, 1.1, .3), 0, .5, -.4).add(choir(1.8, (E4, A3), rng, 1.1, .3), 0, .4, .4)
    m.add(thump(1.1, 130, 44, .04, .26), 1.5, 1.0).add(choir(3, (D3, A3, D4, FS4, A4), rng, .1, 1.3, .5), 1.5, .8)
    for index, note in enumerate((D4, FS4, A4, D5, FS5, A5)):
        m.add(harp(2.4, note, .8), 1.52 + index * .07, .3, -.5 + index * .2)
    return m.room(rng, 1.9, .4, 3800), .11


def cave_third(rng):
    # The third star: three notes that climb and stay up there.
    m = Mix(2.8).add(thump(.4, 150, 70, .02, .08), 0, .5)
    for index, note in enumerate((D4, A4, D5)):
        m.add(harp(2, note, .8), index * .12, .36, -.3 + index * .3).add(mallet(2, note, .5), index * .12, .24)
    m.add(choir(2.2, (D4, FS4, A4), rng, .3, 1.0, .5), .3, .4)
    return m.room(rng, 1.7, .36, 3600), .07


def _skin(rng, size=1.0):
    """A big soft drum: felt on hide, and the ground answers."""
    m = Mix(1.4).add(thump(.8, 108 * size, 46 * size, .018, .2), 0, 1.0).add(thump(.2, 260 * size, 120 * size, .006, .03), 0, .35)
    return m.add(air(rng, .09, 700, .8) * swell(.09, .002, .02), 0, .35)


def steppe_beat(rng):
    return _skin(rng).room(rng, 1.5, .34, 1500), .1


def steppe_tap(rng):
    # Fingertips on the rim: the next one counts.
    m = Mix(.7).add(thump(.12, 300, 190, .006, .025), 0, .6).add(thump(.12, 320, 200, .006, .025), .13, .45)
    return m.room(rng, .8, .26, 1900), .034


def scene_steppe(rng):
    # Sixteen seconds of dry wind, and a drum behind three hills.
    m = Mix(17)
    for pan, tone in ((-.6, 260), (.5, 380)):
        breath = np.interp(clock(17), np.linspace(0, 17, 14), rng.uniform(.25, 1, 14))
        m.add(air(rng, 17, tone, .8) * breath, 0, .5, pan)
    for index in range(6):
        m.add(thump(.7, 82, 44, .03, .16), 1 + index * 2.6, .42, .3)
        m.add(thump(.6, 82, 44, .03, .14), 1.42 + index * 2.6, .24, .3)
    return m.room(rng, 2.6, .55, 1300, ring=0), .026


def steppe_fence(rng):
    # Three stakes go into dry ground.
    m = Mix(1.7)
    for index in range(3):
        m.add(thump(.22, 230 - index * 20, 92, .006, .05), index * .22, .9, -.3 + index * .3).add(air(rng, .1, 900, .8) * swell(.1, .003, .03), index * .22 + .01, .4)
    return m.room(rng, .8, .22, 2200), .07


def steppe_oil(rng):
    # A jug empties: round gulps, then it spreads.
    m = Mix(2)
    for index in range(6):
        m.add(thump(.14, 210 + index * 26, 330 + index * 30, .015, .035), index * .14, .55)
    m.add(air(rng, 1.1, curve(1.1, (0, 900), (1.1, 380)), .7) * swell(1.1, .3, .4), .3, .3)
    return m.room(rng, .9, .24, 2000), .055


def steppe_stew(rng):
    m = Mix(2.2)
    for index in range(7):
        m.add(thump(.12, 170 + 40 * (index * 3 % 4), 260 + 40 * (index * 3 % 4), .02, .03), index * .11, .4, (-.3, .3)[index % 2])
    for index, note in enumerate((D4, FS4, A4)):
        m.add(mallet(1.3, note, .5), .7 + index * .1, .32, -.2 + index * .2)
    return m.room(rng, 1.1, .3, 2600), .06


def steppe_stone(rng):
    # Steel leans on a wet stone, twice.
    m = Mix(1.9)
    for at in (0, .55):
        m.add(air(rng, .5, curve(.5, (0, 1500), (.35, 2700), (.5, 2300)), .45) * swell(.5, .12, .16), at, .5)
    m.add(mallet(1.0, A4, .5), 1.05, .22)
    return m.room(rng, 1.0, .28, 3000), .045


def steppe_loose(rng):
    # The big drum lets out its breath.
    m = Mix(1.8).add(thump(.9, 96, 34, .02, .2), 0, .9).add(air(rng, .9, curve(.9, (0, 900), (.9, 200)), .8) * swell(.9, .08, .35), .05, .5)
    return m.room(rng, 1.1, .3, 1500), .07


def steppe_gate(rng):
    # Ropes, wood, and a bolt that has seen better days.
    m = Mix(2)
    for index in range(5):
        m.add(thump(.16, 170 - index * 8, 90, .01, .035), index * .12, .55, -.2 + index * .1)
    m.add(air(rng, .7, curve(.7, (0, 300), (.7, 620)), .8) * swell(.7, .2, .2), 0, .45).add(thump(.6, 96, 44, .012, .14), .64, 1.0)
    return m.room(rng, 1.4, .34, 1700), .08


def steppe_flag(rng):
    # A pole goes in, the cloth catches the wind, and somebody hums.
    m = Mix(3).add(thump(.4, 150, 60, .01, .09), 0, 1.0)
    for index in range(4):
        m.add(air(rng, .2, 800 + index * 120, .8) * swell(.2, .04, .06), .25 + index * .17, .4, (-.3, .3)[index % 2])
    for index, note in enumerate((D4, A4, D5)):
        m.add(harp(1.8, note, .5), .35 + index * .14, .36, -.3 + index * .3)
    return m.room(rng, 1.8, .38, 3000), .08


def steppe_swap(rng):
    m = Mix(1.4)
    for index in range(3):
        m.add(thump(.1, 300 + index * 40, 210, .005, .02), index * .08, .55, -.3 + index * .3)
    return m.add(mallet(1.1, A4, .5), .3, .32).add(mallet(1.1, D5, .5), .41, .3).room(rng, 1.0, .28, 3000), .055


def steppe_won(rng):
    # Three drums, then a warm chord that is glad to sit down.
    m = Mix(4)
    for index, size in enumerate((1.1, 1.1, .9)):
        m.add(thump(.8, 108 * size, 46 * size, .018, .2), index * .3, .9)
    m.add(choir(2.8, (D3, A3, D4), rng, .3, 1.2, .3), .75, .45)
    for index, note in enumerate((D4, FS4, A4, D5)):
        m.add(harp(2.2, note, .5), .8 + index * .1, .34, -.3 + index * .2)
    return m.room(rng, 2.2, .42, 3000), .1


def scene_keep(rng):
    # A tall room with nobody in it: slow air, a far window, one patient chain.
    m = Mix(17)
    for pan in (-.5, .5):
        breath = np.interp(clock(17), np.linspace(0, 17, 12), rng.uniform(.35, 1, 12))
        m.add(air(rng, 17, 190, .8) * breath, 0, .5, pan)
    for at, note in ((2.2, D3), (7.4, A3), (12.6, D3)):
        m.add(choir(3.6, (note,), rng, 1.3, 1.4, .3), at, .16)
    for at in (4.6, 5.1, 11.2):
        m.add(ring(.8, [(466, .5, .16)], .006, rng), at, .05, .5)
    return m.room(rng, 3.4, .62, 1900, ring=0), .024


def keep_candle(rng):
    # A match, and then a small light.
    m = Mix(1.8).add(air(rng, .35, curve(.35, (0, 2400), (.35, 900)), .7) * swell(.35, .02, .13), 0, .4)
    return m.add(mallet(1.4, D5, .6), .16, .34).add(mallet(1.4, A4, .6), .17, .22).room(rng, 1.7, .4, 3000), .05


def keep_snuff(rng):
    m = Mix(1).add(air(rng, .3, curve(.3, (0, 1300), (.3, 400)), .8) * swell(.3, .03, .1), 0, .5).add(mallet(.8, D4, .3), .03, .2)
    return m.room(rng, 1.3, .36, 1900), .036


def keep_quill(rng):
    m = Mix(1.2)
    for index in range(6):
        m.add(air(rng, .09, 2100 + 300 * (index % 2), .6) * swell(.09, .02, .025), index * .1, .4, -.2 + index * .08)
    return m.room(rng, 1.0, .28, 3200), .034


def keep_letter(rng):
    m = Mix(1.2).add(air(rng, .3, curve(.3, (0, 1000), (.12, 2700), (.3, 1300)), .7) * swell(.3, .06, .08), 0, .5).add(thump(.12, 240, 150, .008, .02), .27, .4)
    return m.room(rng, 1.1, .3, 3000), .042


def keep_bow(rng):
    # Old armour bends, politely.
    m = Mix(2)
    for at, pitch in ((0, 350), (.16, 466), (.55, 392)):
        m.add(ring(.6, [(pitch, .5, .09)], .006, rng), at, .13).add(thump(.12, 210, 120, .008, .03), at, .5)
    return m.add(choir(1.6, (D3, A3), rng, .3, .7, .3), .2, .3).room(rng, 2.0, .42, 2000), .055


def scene_peak(rng):
    # Sixteen seconds of thin wind, and two very long snores behind the summit.
    m = Mix(17)
    for pan, tone in ((-.5, 420), (.6, 610)):
        m.add(air(rng, 17, tone, .6) * np.interp(clock(17), np.linspace(0, 17, 12), rng.uniform(.2, .9, 12)), 0, .34, pan)
    for at in (1.2, 9.2):
        m.add(air(rng, 2.6, curve(2.6, (0, 130), (2.6, 210)), .5) * swell(2.6, 1.5, .5), at, .8, .25)
        m.add(air(rng, 3, curve(3, (0, 190), (3, 90)), .5) * swell(3, .7, .9), at + 3, .6, .25)
    return m.room(rng, 2.8, .5, 1100, ring=0), .026


def peak_climb(rng):
    # Boots, rope and a little gravel on the way up.
    m = Mix(1.5)
    for index in range(4):
        m.add(thump(.14, 150 + index * 14, 90, .012, .03), index * .15, .5, -.2 + index * .12)
        m.add(air(rng, .2, 1500 + index * 160, .8) * swell(.2, .02, .05), index * .15 + .03, .16)
    return m.room(rng, 1.2, .3, 2200), .05


def peak_stones(rng):
    m = Mix(2.4)
    for index in range(13):
        at = .05 + index * .085 + rng.uniform(0, .05)
        m.add(thump(.18, rng.uniform(150, 330), rng.uniform(80, 130), .012, .035), at, rng.uniform(.25, .7), rng.uniform(-.5, .5))
    m.add(air(rng, 1.6, curve(1.6, (0, 900), (1.6, 320)), 1.0) * swell(1.6, .2, .5), .1, .3)
    return m.room(rng, 1.6, .36, 1900), .075


def peak_crack(rng):
    m = Mix(1.9)
    m.add(air(rng, .5, 700, .8) * swell(.5, .12, .14), 0, .34)
    for index, note in enumerate((A4, D5, FS5, A5)):
        m.add(harp(1.2, note, .4), .28 + index * .07, .3, -.3 + index * .2)
    return m.room(rng, 1.3, .32, 3200), .06


def peak_tiptoe(rng):
    m = Mix(1.4)
    for index in range(5):
        m.add(thump(.09, 210 + 24 * (index % 2), 150, .01, .018), index * .15, .45, (-.2, .2)[index % 2])
    return m.room(rng, .9, .24, 2400), .03


def peak_rest(rng):
    m = Mix(2.4)
    m.add(air(rng, 1.4, curve(1.4, (0, 380), (1.4, 760)), .8) * swell(1.4, .3, .4), 0, .3)
    for index, note in enumerate((D3, A3, FS4)):
        m.add(mallet(1.8, note, .8), .15 + index * .16, .36, -.2 + index * .2)
    return m.room(rng, 1.8, .4, 2200), .055


def peak_hum(rng):
    # Three slow notes with the mouth closed.
    m = Mix(3.4)
    for index, (note, long) in enumerate(((A3, .7), (FS4 / 2, .7), (D3, 1.3))):
        m.add(choir(long + .5, (note, note * 2.0), rng, .16, .35, long * .5), index * .72, .6)
    return m.room(rng, 2.2, .45, 1500), .055


def peak_wake(rng):
    # A yawn the size of a mountain.
    m = Mix(3.6)
    m.add(air(rng, 2.8, curve(2.8, (0, 120), (1.0, 330), (2.8, 90)), .5) * swell(2.8, .9, .7), 0, .9)
    m.add(choir(2.8, (D2, A2), rng, .8, .7), 0, .5)
    m.add(thump(1.2, 74, 36, .05, .35), .9, .8)
    return m.room(rng, 2.6, .46, 1100), .085


def peak_wings(rng):
    m = Mix(1.3)
    m.add(air(rng, .9, curve(.9, (0, 160), (.9, 480)), .7) * swell(.9, .45, .16), 0, .8)
    return m.room(rng, 1.0, .28, 1700), .06


def peak_gust(rng):
    m = Mix(1.7)
    m.add(air(rng, 1.2, curve(1.2, (0, 1100), (1.2, 260)), .9) * swell(1.2, .05, .32), 0, .9).add(thump(.5, 96, 48, .02, .12), 0, .7)
    return m.room(rng, 1.3, .32, 2300), .085


def peak_tail(rng):
    m = Mix(1.8)
    m.add(air(rng, .5, curve(.5, (0, 420), (.5, 900)), .8) * swell(.5, .1, .1), 0, .4).add(thump(.8, 104, 40, .02, .18), .1, 1.1)
    for index in range(6):
        m.add(thump(.1, 260 - index * 20, 140, .01, .02), .2 + index * .06, .24, rng.uniform(-.5, .5))
    return m.room(rng, 1.4, .32, 1700), .095


def peak_won(rng):
    # Warm chords, and a last sleepy breath.
    m = Mix(4.4)
    for index, note in enumerate((D3, A3, D4, FS4, A4, D5)):
        m.add(harp(2.8, note, 1.2), index * .13, .42, -.4 + index * .16)
    m.add(choir(3.2, (D3, FS4, A4), rng, .5, .9, .4), .7, .36)
    m.add(air(rng, 1.8, curve(1.8, (0, 220), (1.8, 100)), .5) * swell(1.8, .6, .5), 2.2, .3)
    return m.room(rng, 2.6, .46, 2800), .075


def scene_ruins(rng):
    # Sixteen seconds of a large warm room: air, leaves, and one drop of water.
    m = Mix(17)
    m.add(choir(17, (D3, A3), rng, 5, 5, 6), 0, .12)
    for pan, tone in ((-.6, 900), (.6, 1500)):
        m.add(air(rng, 17, tone, .7) * np.interp(clock(17), np.linspace(0, 17, 15), rng.uniform(.1, .8, 15)), 0, .2, pan)
    for at in (3.1, 8.4, 13.2):
        m.add(thump(.2, 620, 900, .02, .03), at, .22, rng.uniform(-.6, .6))
    return m.room(rng, 3, .55, 1900, ring=0), .022


def ruins_door(rng):
    m = Mix(2.2)
    m.add(air(rng, 1.2, curve(1.2, (0, 210), (1.2, 340)), .6) * swell(1.2, .3, .4), 0, .7).add(thump(.6, 92, 46, .02, .14), .9, .8)
    return m.room(rng, 1.8, .4, 1400), .07


def ruins_turn(rng):
    # Stone turns on stone and settles in its notch.
    m = Mix(1.1)
    m.add(air(rng, .32, curve(.32, (0, 420), (.32, 300)), .6) * swell(.32, .06, .12), 0, .7).add(thump(.25, 170, 92, .012, .05), .24, .8)
    return m.room(rng, .9, .26, 1700), .055


def ruins_mirror(rng):
    m = Mix(1.3)
    m.add(thump(.12, 300, 190, .01, .025), 0, .4).add(harp(1.0, D5, .3), .05, .3, -.2).add(harp(1.0, A5, .25), .1, .18, .25)
    return m.room(rng, 1.1, .3, 3600), .045


def ruins_weight(rng):
    m = Mix(1.4)
    m.add(air(rng, .22, 520, .7) * swell(.22, .06, .07), 0, .22).add(thump(.45, 150, 62, .014, .09), .2, 1.0)
    for index in range(3):
        m.add(mallet(.4, D3 * (1 + index * .01), .08), .34 + index * .09, .2 / (index + 1))
    return m.room(rng, 1.0, .28, 1700), .06


def ruins_star(rng):
    m = Mix(1.7)
    for index, note in enumerate((A4, D5)):
        m.add(mallet(1.3, note, .5), index * .06, .36, -.2 + index * .4)
    return m.room(rng, 1.6, .38, 3400), .045


def ruins_hint(rng):
    # Somebody very old clears his throat, helpfully.
    m = Mix(1.9)
    m.add(air(rng, .5, curve(.5, (0, 240), (.5, 170)), .5) * swell(.5, .1, .14), 0, .5)
    m.add(choir(1.1, (D4, A4), rng, .2, .4), .3, .5)
    return m.room(rng, 1.6, .4, 2400), .05


def ruins_solved(rng):
    m = Mix(4)
    m.add(thump(.7, 100, 50, .02, .16), 0, .7)
    for index, note in enumerate((D4, FS4, A4, D5, FS5)):
        m.add(harp(2.6, note, 1.0), .12 + index * .1, .42, -.4 + index * .2)
    m.add(choir(2.8, (D3, A3, FS4), rng, .4, .9, .3), .4, .4)
    return m.room(rng, 2.6, .46, 3000), .075


def scene_bench(rng):
    # Old oak takes somebody's weight, and somebody breathes out.
    m = Mix(1.6)
    m.add(thump(.3, 180, 96, .014, .05), 0, .6)
    for index in range(5):
        m.add(mallet(.12, 190 + index * 14, .03), .1 + index * .045, .16)
    m.add(air(rng, .8, curve(.8, (0, 900), (.8, 420)), .5) * swell(.8, .3, .4), .4, .22)
    return m.room(rng, .9, .2, 2000), .05


def scene_dusk(rng):
    # Sixteen seconds of a village that has nothing left to do today.
    m = Mix(17)
    m.add(choir(17, (D3, A3, D4), rng, 5, 5, 6), 0, .16)
    m.add(air(rng, 17, 700, .6) * np.interp(clock(17), np.linspace(0, 17, 13), rng.uniform(.2, .8, 13)), 0, .16)
    for at, note in ((1.5, A4), (4.2, FS4), (6.6, D4), (9.8, A4), (12.1, D5), (14.0, FS4)):
        m.add(harp(3.0, note, 1.2), at, .2, rng.uniform(-.4, .4))
    return m.room(rng, 3, .5, 2400, ring=0), .03


def scene_pond(rng):
    # Sixteen seconds of water against wood, reeds, and one frog with little to say.
    m = Mix(17)
    m.add(air(rng, 17, 520, .7) * np.interp(clock(17), np.linspace(0, 17, 19), rng.uniform(.15, .8, 19)), 0, .3, -.4)
    m.add(air(rng, 17, 2400, .8) * np.interp(clock(17), np.linspace(0, 17, 11), rng.uniform(.05, .35, 11)), 0, .16, .5)
    for at in (1.2, 3.9, 6.1, 9.4, 12.2, 14.6):
        m.add(thump(.24, 300, 190, .05, .06), at, .2, rng.uniform(-.7, .3))
    for at in (5.0, 5.3, 11.4):
        m.add(thump(.12, 210, 160, .02, .04), at, .22, .6)
    return m.room(rng, 2, .3, 2400, ring=0), .024


def scene_cast(rng):
    m = Mix(1.7)
    m.add(swish(rng, .4, 700, 2100, .5), 0, .5).add(thump(.2, 520, 210, .03, .05), .72, .6, .3)
    m.add(air(rng, .4, 1300, .8) * swell(.4, .01, .1), .73, .25, .3)
    return m.room(rng, 1, .2, 3000), .045


def scene_nibble(rng):
    m = Mix(.6)
    m.add(thump(.14, 460, 260, .03, .035), 0, .6).add(thump(.12, 540, 330, .03, .025), .11, .3, .2)
    return m.room(rng, .7, .2, 2600), .028


def scene_bite(rng):
    # The float goes under: a deep plop that nobody can miss.
    m = Mix(1.1)
    m.add(thump(.4, 380, 105, .07, .1), 0, 1.0).add(air(rng, .5, 900, .9) * swell(.5, .01, .13), .02, .5)
    m.add(mallet(.7, A4, .25), .02, .35)
    return m.room(rng, .9, .22, 2600), .06


def scene_catch(rng):
    m = Mix(2.6)
    m.add(air(rng, .7, curve(.7, (0, 700), (.7, 2200)), .9) * swell(.7, .04, .2), 0, .6)
    for index, note in enumerate((D4, A4, D5)):
        m.add(harp(1.9, note, .8), .3 + index * .1, .4, -.3 + index * .3)
    for index in range(5):
        m.add(thump(.1, 500 + index * 40, 300, .02, .025), .5 + index * .11, .14, rng.uniform(-.6, .6))
    return m.room(rng, 1.8, .34, 3200), .06


def scene_stamp(rng):
    # Wood on paper on wood, and a few coins.
    m = Mix(1.5)
    m.add(thump(.3, 170, 74, .014, .07), 0, 1.0).add(air(rng, .12, 1500, .8) * swell(.12, .004, .03), 0, .3)
    for index in range(4):
        m.add(mallet(.5, D5 * (1, 1.26, 1.5, 1.68)[index], .16), .3 + index * .07, .2, -.2 + index * .15)
    return m.room(rng, 1, .24, 3000), .06


def duel_uncork(rng):
    # A cork leaves a small bottle, and the drink answers.
    m = Mix(.7).add(air(rng, .12, curve(.12, (0, 700), (.12, 1900)), .4) * curve(.12, (0, 0), (.1, 1), (.12, 0)), 0, .22)
    m.add(thump(.14, 760, 300, .016, .026), .1, 1).add(air(rng, .05, 1700, .7) * swell(.05, .001, .008), .1, .7)
    for index in range(3):
        m.add(_bubble(rng, 380 + 90 * index, 560 + 120 * index), .17 + index * .06, .22, -.2 + .2 * index)
    return m.room(rng, .4, .16, 2600), .085


def duel_bottles(rng):
    # A case is set down, and seven bottles touch each other.
    m = Mix(1.5).add(thump(.26, 190, 88, .02, .05), 0, 1).add(air(rng, .16, 520, .8) * swell(.16, .004, .03), 0, .5)
    for index in range(7):
        pitch = 820 * (1.09 ** index) * rng.uniform(.98, 1.02)
        m.add(ring(.7, [(pitch, .5, .12), (pitch * 2.32, .22, .07), (pitch * 4.1, .06, .03)], .002, rng), .05 + index * .042, .2, -.7 + index * .23)
        m.add(thump(.08, 420, 260, .008, .012), .05 + index * .042, .2, -.7 + index * .23)
    return m.room(rng, .8, .22, 3200), .075


def duel_clink(rng):
    # One bottle is turned to the front.
    m = Mix(.8).add(thump(.1, 380, 220, .009, .018), 0, .7).add(ring(.6, [(980, .5, .11), (2290, .2, .06), (3900, .05, .03)], .002, rng), .004, .26)
    m.add(_bubble(rng, 420, 560), .06, .22)
    return m.room(rng, .5, .18, 3000), .05


def duel_pocket(rng):
    # Into the bag: glass against leather, and the strap.
    m = Mix(1.0).add(air(rng, .22, curve(.22, (0, 900), (.22, 420)), .7) * swell(.22, .03, .05), 0, .8).add(thump(.2, 210, 105, .016, .04), .11, 1)
    m.add(ring(.5, [(1240, .4, .08), (2880, .14, .05)], .002, rng), .11, .2)
    m.add(harp(.9, D4, .24), .13, .24).add(harp(.9, A4, .26), .19, .2)
    return m.room(rng, .5, .18, 2800), .08


def duel_might(rng):
    # Two deep heartbeats, and iron that wakes up.
    m = Mix(2.0)
    for at, level in ((0, .8), (.17, 1)):
        m.add(thump(.45, 130, 54, .03, .12), at, level)
    m.add(air(rng, .8, curve(.8, (0, 200), (.5, 900), (.8, 500)), .6) * swell(.8, .2, .16), .1, .55)
    m.add(anvil(1.2, D3, rng, .6, .5), .34, .5).add(choir(1.4, (D3, A3, D4), rng, .12, .32), .3, .8)
    return m.room(rng, .9, .26, 2400), .13


def duel_stone(rng):
    # Slabs close around the hero, one after the other.
    m = Mix(1.9)
    for index in range(4):
        m.add(thump(.35, 175 - 22 * index, 62, .02, .07), index * .12, .7 + .1 * index, -.5 + index * .33)
        m.add(air(rng, .2, 480 - 50 * index, .7) * swell(.2, .003, .04), index * .12, .7, -.5 + index * .33)
    m.add(mallet(1.4, D3, .5), .4, .7).add(mallet(1.4, A3, .45), .42, .5).add(choir(1.1, (D3, A3), rng, .1, .28), .4, .5)
    return m.room(rng, .9, .26, 2000), .125


def duel_haste(rng):
    # Three gusts, each quicker, and a run up the harp.
    m = Mix(1.7)
    for index, at in enumerate((0, .16, .28)):
        m.add(swish(rng, .3 - .05 * index, 500 + 200 * index, 1700 + 700 * index, .45), at, .8, -.7 + .7 * index)
    for index, note in enumerate((D4, FS4, A4, B4, D5, FS5)):
        m.add(harp(.9, note, .26), .16 + .055 * index - .003 * index * index, .3, -.5 + .2 * index)
    return m.room(rng, .8, .26, 3600), .1


def duel_aim(rng):
    # Everything goes quiet but one drawn string and one clear point.
    m = Mix(2.2).add(air(rng, .7, curve(.7, (0, 1500), (.55, 420), (.7, 380)), .5) * curve(.7, (0, 0), (.15, .8), (.6, .25), (.7, 0)), 0, .4)
    m.add(choir(1.5, (A3, E4), rng, .3, .4), .05, .6)
    m.add(mallet(1.6, D5, .5), .5, .5).add(harp(1.5, A4, .5), .5, .35).add(thump(.12, 340, 200, .01, .02), .5, .5)
    return m.room(rng, 1.1, .32, 3400), .1


def duel_renewal(rng):
    # Leaves unfold: soft rustles under a slow, warm chord.
    m = Mix(2.6).add(choir(2.2, (D4, A4, FS5), rng, .35, .5), 0, .7)
    grains(rng, m, 16, .05, 1.1, lambda part: air(rng, .1, rng.uniform(1300, 2900), .5) * swell(.1, .012, .02), .3, .7)
    for index, note in enumerate((D4, A4, B4, FS5)):
        m.add(harp(1.5, note, .5), .1 + index * .2, .34, -.4 + .27 * index)
    return m.room(rng, 1.2, .32, 3600), .11


def duel_spark(rng):
    # Little discharges that gather into one full tone.
    m = Mix(2.0)
    grains(rng, m, 22, 0, .62, lambda part: air(rng, .03, rng.uniform(1500, 4200), .5) * swell(.03, .0008, rng.uniform(.003, .007)), .6, .8, order=lambda part: part ** .7)
    m.add(air(rng, .75, curve(.75, (0, 260), (.65, 1300), (.75, 900)), .45) * curve(.75, (0, 0), (.6, 1), (.75, 0)), 0, .5)
    m.add(thump(.4, 210, 74, .02, .09), .62, 1).add(choir(1.2, (D4, A4, D5), rng, .03, .32), .62, .8).add(mallet(1.2, A4, .35), .62, .4)
    return m.room(rng, 1.0, .28, 3400), .12


def duel_spoils(rng):
    # The chest rattles, the lock gives in, the lid flies up and light pours out.
    m = Mix(2.6)
    for index in range(4):
        m.add(thump(.1, 260 - 20 * (index % 2), 140, .01, .02), index * .062, .6, -.25 + .5 * (index % 2)).add(anvil(.2, 900, rng, .5, .03), index * .062, .05)
    m.add(anvil(.5, 620, rng, .6, .1), .33, .2).add(thump(.5, 170, 62, .025, .1), .4, 1).add(air(rng, .5, curve(.5, (0, 400), (.2, 1700), (.5, 800)), .7) * swell(.5, .05, .12), .38, .6)
    m.add(choir(1.8, (D4, FS4, A4, D5), rng, .16, .45), .42, .9)
    for index, note in enumerate((D4, A4, D5, FS5)):
        m.add(harp(1.5, note, .5), .44 + .06 * index, .36, -.45 + .3 * index)
    return m.room(rng, 1.2, .3, 3400), .13


def duel_chest_knock(rng):
    # Something inside a better chest knocks, and the metal answers. The game raises the pitch with every knock.
    m = Mix(1.1).add(thump(.3, 210, 84, .018, .06), 0, 1).add(air(rng, .08, 900, .8) * swell(.08, .002, .018), 0, .4)
    m.add(mallet(.9, D4, .3), .01, .4).add(anvil(.4, 587, rng, .4, .1), .01, .07)
    return m.room(rng, .6, .22, 2800), .085


def duel_chest_common(rng):
    # An old lid, a creak and a little dust. Nothing to write home about.
    m = Mix(1.4).add(thump(.12, 240, 130, .01, .025), 0, .6).add(thump(.35, 180, 80, .02, .07), .07, 1)
    m.add(air(rng, .4, curve(.4, (0, 380), (.15, 900), (.4, 500)), .7) * swell(.4, .04, .1), .03, .5)
    m.add(harp(1.0, D4, .35), .1, .3).add(harp(1.0, A4, .35), .17, .24)
    return m.room(rng, .7, .22, 2600), .085


def _chest_opens(rng, seconds, chord, run, power):
    """The lid flies up, a chord fills the room, and the harp runs from one side to the other."""
    m = Mix(seconds).add(thump(.6, 170, 56, .03, .1 + .04 * power), 0, 1)
    m.add(air(rng, .6, curve(.6, (0, 400), (.2, 1700 + 300 * power), (.6, 700)), .7) * swell(.6, .03, .14), 0, .6)
    m.add(choir(seconds - .7, chord, rng, .1, .4 + .16 * power), .02, .9)
    for index, note in enumerate(run):
        m.add(harp(1.8, note, .55), .04 + .065 * index, .34, -.6 + 1.2 * index / max(1, len(run) - 1))
    return m


def duel_chest_special(rng):
    # Clear and cool, with glass on top.
    m = _chest_opens(rng, 2.8, (D4, A4, D5), (D4, A4, B4, D5, FS5), 1)
    m.add(ring(1.4, [(A5, .5, .3), (A5 * 2.01, .12, .16)], .004, rng), .38, .16)
    return m.room(rng, 1.2, .3, 3500), .13


def duel_chest_legendary(rng):
    # Metal rings under a chord that opens twice.
    m = _chest_opens(rng, 3.5, (D3, A3, D4, FS4), (D4, FS4, A4, D5, FS5, A5), 2)
    m.add(anvil(1.8, D4, rng, .6, .6), .01, .3).add(choir(2.2, (A4, D5, FS5), rng, .15, .65), .42, .6)
    m.add(mallet(1.8, D5, .6), .46, .3).add(mallet(1.8, A5, .5), .54, .18)
    return m.room(rng, 1.6, .33, 3700), .138


def duel_chest_divine(rng):
    # Light comes down: a high choir, slow bells, and air that never quite lands.
    m = _chest_opens(rng, 4.4, (D4, A4, E5, FS5), (D4, A4, D5, E5, FS5, A5, D6), 3)
    m.add(choir(3.2, (A4, D5, A5), rng, .5, .9), .3, .55)
    for index, note in enumerate((D5, A5, FS5, D6)):
        m.add(ring(2.2, [(note, .6, .6), (note * 2.01, .14, .3), (note * 2.76, .06, .14)], .006, rng), .5 + .26 * index, .17, (-.5, .5, -.2, .3)[index])
    return m.room(rng, 2.0, .36, 3900), .142


def duel_chest_ultra(rng):
    # The ground gives first. Then everything the other chests had, at once, and one last bell.
    m = _chest_opens(rng, 5.4, (D3, A3, D4, FS4, A4), (D4, FS4, A4, B4, D5, FS5, A5, D6), 4)
    m.add(thump(1.1, 110, 44, .05, .28), 0, 1).add(anvil(2.4, D3, rng, .7, .9), .01, .4)
    for index, (at, chord) in enumerate(((.5, (D4, A4, D5)), (1.0, (A4, D5, FS5)))):
        m.add(thump(.5, 140, 60, .025, .1), at, .55).add(choir(3.4 - index * .4, chord, rng, .12, .9), at, .7)
    grains(rng, m, 22, .2, 1.9, lambda part: air(rng, .06, rng.uniform(1800, 3800), .4) * swell(.06, .003, .014), .2, .8)
    m.add(ring(2.8, [(D5, .7, .8), (D5 * 2.01, .18, .4), (D5 * 2.76, .08, .2)], .006, rng), 1.45, .26)
    return m.room(rng, 2.4, .36, 3800), .15


def duel_spoils_land(rng):
    # Something lands on a cushion of air.
    m = Mix(1.3).add(swish(rng, .2, 500, 1700, .6), 0, .4).add(thump(.18, 260, 130, .014, .04), .1, .7)
    m.add(mallet(1.1, D4, .32), .1, .6).add(harp(1.1, A4, .32), .12, .35)
    return m.room(rng, .7, .24, 3000), .075


def duel_spoils_rare(rng):
    # Reserved for the best finds: a wide chord that keeps climbing.
    m = Mix(3.2).add(choir(2.6, (D4, A4, D5, FS5), rng, .18, .7), 0, .9).add(thump(.6, 120, 52, .03, .14), 0, .7)
    for index, note in enumerate((D4, FS4, A4, D5, FS5, A5, D6)):
        m.add(harp(1.8, note, .6), .03 + index * .075, .36, -.6 + .2 * index)
    m.add(mallet(1.9, D5, .6), .56, .3).add(mallet(1.9, A5, .5), .6, .18)
    return m.room(rng, 1.6, .34, 3800), .13


def duel_spoils_hop(rng):
    # A look at the next find.
    m = Mix(.6).add(thump(.09, 300, 190, .008, .016), 0, .7).add(harp(.6, A4, .14), .004, .3).add(air(rng, .07, 1300, .7) * swell(.07, .003, .014), 0, .3)
    return m.room(rng, .35, .16, 2800), .045


def duel_take_dust(rng):
    # A jar is shaken once, and the grains settle.
    m = Mix(2.0).add(thump(.12, 420, 240, .01, .02), 0, .5)
    grains(rng, m, 30, .02, .7, lambda part: air(rng, .06, rng.uniform(2200, 4600), .4) * swell(.06, .004, .014), .3, .7, order=lambda part: part ** 1.4)
    for index, note in enumerate((A4, D5, E5, A5)):
        m.add(mallet(1.2, note, .3), .06 + index * .09, .3, -.4 + .27 * index)
    m.add(choir(1.2, (D4, A4), rng, .15, .3), .05, .4)
    return m.room(rng, 1.0, .3, 3800), .09


def duel_take_gem(rng):
    # A heavy stone turns in the light.
    m = Mix(2.6).add(thump(.16, 330, 170, .012, .03), 0, .6)
    for index, note in enumerate((D5, FS5, A5, D6)):
        m.add(ring(2.0, [(note, .7, .5), (note * 2.01, .16, .25), (note * 2.76, .08, .12)], .005, rng), .03 + index * .07, .22, -.5 + .33 * index)
    m.add(choir(1.8, (D4, A4, D5), rng, .2, .45), .06, .6).add(harp(1.5, D4, .5), .04, .4)
    return m.room(rng, 1.4, .34, 4000), .095


def duel_take_gear(rng):
    # Steel leaves the chest and is held up.
    m = Mix(1.9).add(air(rng, .34, curve(.34, (0, 900), (.3, 3000), (.34, 2600)), .5) * curve(.34, (0, 0), (.26, 1), (.34, 0)), 0, .45)
    m.add(anvil(1.4, 440, rng, .75, .5), .3, .5).add(thump(.2, 200, 100, .014, .04), .3, .7)
    m.add(harp(1.4, D4, .45), .32, .4).add(harp(1.4, A4, .45), .38, .34).add(choir(1.1, (D4, A4), rng, .08, .28), .32, .4)
    return m.room(rng, .9, .26, 3400), .11


def duel_sack(rng):
    # Something inside wants out.
    m = Mix(1.7)
    for index in range(9):
        at = .1 + 1.1 * (index / 9) ** .8
        m.add(air(rng, .13, rng.uniform(380, 800), .6) * swell(.13, .012, .03), at, .5 + .06 * index, -.4 if index % 2 else .4)
        m.add(thump(.12, rng.uniform(170, 260), 110, .012, .026), at, .35 + .06 * index, .3 if index % 2 else -.3)
    m.add(air(rng, 1.15, curve(1.15, (0, 160), (1.15, 700)), .5) * curve(1.15, (0, 0), (1.05, .8), (1.15, 0)), .08, .4)
    return m.room(rng, .4, .16, 2000), .09


def duel_sack_open(rng):
    # The seam gives, and there it is.
    m = Mix(2.2).add(air(rng, .3, curve(.3, (0, 2400), (.3, 700)), .8) * swell(.3, .004, .06), 0, 1).add(thump(.4, 180, 64, .02, .09), .02, 1)
    for index, note in enumerate((D4, A4, D5, FS5, A5)):
        m.add(harp(1.5, note, .48), .08 + .05 * index, .36, -.5 + .25 * index)
    m.add(choir(1.5, (D4, FS4, A4), rng, .08, .4), .06, .7)
    return m.room(rng, 1.1, .3, 3600), .13


RECIPES = {name: item for name, item in list(globals().items()) if name.startswith(("cave_", "duel_", "forge_", "keep_", "peak_", "ruins_", "scene_", "steppe_"))}


# Ambience that repeats without a gap.
LOOPS = {"duel_camp", "scene_cave", "scene_hearth", "scene_keep", "scene_night", "scene_dusk", "scene_peak", "scene_pond", "scene_ruins", "scene_steppe", "scene_water"}


def _loudest(data):
    """RMS of the loudest tenth of a second."""
    window = RATE // 10
    return np.sqrt(np.convolve((data ** 2).mean(1), np.ones(window) / window, "same").max())


def render(name):
    """Return finished stereo samples between -1 and 1."""
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    mix, loudness = RECIPES[name](rng)
    data = mix.data
    if name in LOOPS:
        # Blend the last second into the first, so the end runs into the start.
        part = np.linspace(0, np.pi / 2, RATE)[:, None]
        data[:RATE] = data[:RATE] * np.sin(part) + data[-RATE:] * np.cos(part)
        data = data[:-RATE]
    data = data - data.mean(0)
    spectrum = np.fft.rfft(data, axis=0)
    bins = np.fft.rfftfreq(len(data), 1 / RATE)[:, None]
    spectrum *= bins ** 4 / (bins ** 4 + 32 ** 4)
    data = np.fft.irfft(spectrum, len(data), axis=0)
    # Match loudness where laptop speakers and ears respond, not in the sub-bass.
    heard = np.fft.irfft(spectrum * bins ** 2 / (bins ** 2 + 190 ** 2), len(data), axis=0)
    data *= min(loudness / _loudest(heard), 1.2 * loudness / _loudest(data))
    # Rounded peaks keep strong transients away from digital clipping.
    data = np.where(np.abs(data) > .6, np.sign(data) * (.6 + .3 * np.tanh((np.abs(data) - .6) / .3)), data)
    if name in LOOPS:
        return data
    # A tail ends once nothing of it can be heard any more.
    heard = np.nonzero(np.abs(data).max(1) > 1e-4)[0]
    data = data[:min(len(data), heard[-1] + int(.12 * RATE))]
    fade = min(len(data) // 3, int(.12 * RATE))
    data[-fade:] *= (.5 + .5 * np.cos(np.pi * np.arange(fade) / (fade - 1)))[:, None]
    data[:32] *= np.linspace(0, 1, 32)[:, None]
    return data


def main(names):
    unknown = [name for name in names if name not in RECIPES]
    if unknown:
        raise SystemExit(f"Unknown sounds: {', '.join(unknown)}")
    for name in names or RECIPES:
        with wave.open(str(SOUNDS / f"{name}.wav"), "wb") as out:
            out.setnchannels(2)
            out.setsampwidth(2)
            out.setframerate(RATE)
            out.writeframes((render(name) * 32767).round().astype("<i2").tobytes())
        print(f"Sounds/{name}.wav")


if __name__ == "__main__":
    main(sys.argv[1:])
