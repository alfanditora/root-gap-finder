"""The demo video's background sound must be audible on a phone speaker but soft (item 1, round 3).

Targets (as ffmpeg volumedetect reports them): peak about -6 dB, mean about -20 dB, no clipping.
"""
import importlib.util
import math
import os
import shutil

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "video", "scripts")
MP4 = os.path.join(ROOT, "video", "out", "rootgap-demo.mp4")


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(SCRIPTS, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def ambient():
    return load("ambient", "make-ambient.py")


@pytest.fixture(scope="module")
def check():
    return load("check_audio", "check_audio.py")


def test_generated_track_has_target_levels_and_fades(ambient, check):
    rate = 8000                                   # low rate keeps the test fast; levels do not depend on it
    samples = ambient.render(12.0, rate=rate)     # interleaved stereo floats, full scale = 1.0
    peak, mean = check.levels(samples)
    assert -7.0 <= peak <= -5.0, peak
    assert -23.0 <= mean <= -17.0, mean
    # 2 s fade in, 3 s fade out: the first and last 50 ms are near silence
    edge = int(0.05 * rate) * 2
    assert max(abs(x) for x in samples[:edge]) < 0.02
    assert max(abs(x) for x in samples[-edge:]) < 0.02
    assert ambient.FADE_IN == 2.0 and ambient.FADE_OUT == 3.0


def test_pad_sits_where_small_speakers_play(ambient):
    assert ambient.PAD and all(200 <= f <= 2000 for f in ambient.PAD)
    assert 0 < ambient.PULSE_HZ < 1                # a gentle, slow pulse


def test_volumedetect_parser_and_limits(check):
    out = "[Parsed_volumedetect_0 @ 0] mean_volume: -33.2 dB\n[Parsed_volumedetect_0 @ 0] max_volume: -20.0 dB\n"
    assert check.parse_volumedetect(out) == (-20.0, -33.2)
    assert check.problems(-20.0, -33.2)            # the old, too quiet track fails
    assert check.problems(0.0, -15.0)              # clipping fails
    assert not check.problems(-6.0, -20.0)


@pytest.mark.skipif(not (os.path.exists(MP4) and shutil.which("ffmpeg")), reason="needs the rendered video and ffmpeg")
def test_rendered_video_sound_is_loud_enough(check):
    peak, mean = check.measure(MP4)
    assert not check.problems(peak, mean), (peak, mean)
