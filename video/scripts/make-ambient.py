"""Make a soft ambient background track for the demo video: synthesized here, no recorded or downloaded music.

Python standard library only. Two layers that slowly blend between two chords:
- a low bed of sine chords (110-330 Hz), and
- a warm pad in the 200-2000 Hz range (chord tones with soft 2nd and 3rd harmonics) with a gentle pulse, so the sound
  also comes through a phone or laptop speaker, which plays little below about 200 Hz.
Normalized to peak -6 dBFS (mean about -20 dB), fade in 2 s, fade out 3 s. Writes public/ambient.wav (44.1 kHz, 16-bit
stereo). Check the rendered video with scripts/check_audio.py.

    python scripts/make-ambient.py [seconds]
"""
import array
import math
import os
import sys
import wave

RATE = 44100
PEAK = 10 ** (-6 / 20)             # -6 dBFS: clearly audible, with headroom (no clipping)
FADE_IN, FADE_OUT = 2.0, 3.0
CHORD_SECONDS = 12.5
# Low bed: A minor add9 and F major 7.
LOW = [(110.00, 164.81, 220.00, 246.94, 329.63), (87.31, 130.81, 174.61, 220.00, 329.63)]
# Pad: the same two chords, an octave or two higher (all between 200 and 2000 Hz).
PADS = [(261.63, 329.63, 440.00, 493.88, 659.25), (261.63, 349.23, 440.00, 523.25, 659.25)]
PAD = sorted({f for chord in PADS for f in chord})
HARMONICS = ((1, 1.0), (2, 0.35), (3, 0.15))    # soft overtones, still below 2000 Hz
PULSE_HZ = 0.5                                   # one gentle swell every 2 seconds
PULSE_DEPTH = 0.3
LOW_GAIN, PAD_GAIN = 0.6, 1.0
TAU = 2 * math.pi


def raw_sample(t):
    w = 0.5 - 0.5 * math.cos(math.pi * (t / CHORD_SECONDS))     # smooth blend between the two chords
    pulse = 1 - PULSE_DEPTH * (0.5 - 0.5 * math.cos(TAU * PULSE_HZ * t))
    left = right = 0.0
    n = len(LOW[0])
    for k in range(n):
        swell = 0.6 + 0.4 * math.sin(TAU * (0.05 + 0.013 * k) * t + k)   # each voice breathes on its own
        pan = (k + 0.5) / n
        v = 0.0
        for f, gain in ((LOW[0][k], 1 - w), (LOW[1][k], w)):
            if gain > 1e-4:
                v += LOW_GAIN * gain * swell * (math.sin(TAU * f * t) + 0.3 * math.sin(TAU * f * 1.003 * t))
        for f, gain in ((PADS[0][k], 1 - w), (PADS[1][k], w)):
            if gain > 1e-4:
                tone = sum(a * math.sin(TAU * h * f * t + h * k) for h, a in HARMONICS)
                v += PAD_GAIN * gain * swell * pulse * tone / len(HARMONICS)
        left += v * (1 - pan)
        right += v * pan
    return left, right


def render(seconds, rate=RATE):
    """Interleaved stereo floats (full scale 1.0), with fades, normalized to PEAK."""
    n = int(rate * seconds)
    out = [0.0] * (2 * n)
    for i in range(n):
        t = i / rate
        env = max(0.0, min(1.0, t / FADE_IN, (seconds - t) / FADE_OUT))
        l, r = raw_sample(t)
        out[2 * i], out[2 * i + 1] = l * env, r * env
    top = max(abs(x) for x in out)
    return [x * PEAK / top for x in out]


def main(seconds=100.0):
    samples = render(seconds)
    pcm = array.array("h", (int(round(x * 32767)) for x in samples))
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public", "ambient.wav")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with wave.open(out, "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(pcm.tobytes())
    peak = 20 * math.log10(max(abs(x) for x in samples))
    mean = 10 * math.log10(sum(x * x for x in samples) / len(samples))
    print(f"wrote {out}: {seconds:.0f} s, peak {peak:.1f} dBFS, mean {mean:.1f} dB")


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 100.0)
