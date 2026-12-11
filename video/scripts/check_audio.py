"""Check the loudness of the demo video's sound with ffmpeg volumedetect. Fails (exit 1) if too quiet or clipping.

    python scripts/check_audio.py out/rootgap-demo.mp4

Targets: peak about -6 dB (between -8 and -4), mean about -20 dB (between -23 and -17). The same limits are tested in
tests/test_video_sound.py, and `npm run render` runs this check after rendering.
"""
import math
import re
import subprocess
import sys

PEAK_RANGE = (-8.0, -4.0)
MEAN_RANGE = (-23.0, -17.0)


def levels(samples):
    """Peak and mean (RMS) in dBFS of float samples with full scale 1.0, as volumedetect computes them."""
    peak = max(abs(x) for x in samples)
    mean_sq = sum(x * x for x in samples) / len(samples)
    return 20 * math.log10(peak), 10 * math.log10(mean_sq)


def parse_volumedetect(text):
    peak = float(re.search(r"max_volume: (-?[\d.]+) dB", text).group(1))
    mean = float(re.search(r"mean_volume: (-?[\d.]+) dB", text).group(1))
    return peak, mean


def problems(peak, mean):
    out = []
    if peak >= -0.5:
        out.append(f"clipping: peak {peak} dB")
    elif not PEAK_RANGE[0] <= peak <= PEAK_RANGE[1]:
        out.append(f"peak {peak} dB is outside {PEAK_RANGE}")
    if not MEAN_RANGE[0] <= mean <= MEAN_RANGE[1]:
        out.append(f"mean {mean} dB is outside {MEAN_RANGE}")
    return out


def measure(path):
    run = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"],
                         capture_output=True, text=True, check=True)
    return parse_volumedetect(run.stderr)


if __name__ == "__main__":
    peak, mean = measure(sys.argv[1] if len(sys.argv) > 1 else "out/rootgap-demo.mp4")
    print(f"volumedetect: max_volume {peak} dB, mean_volume {mean} dB")
    bad = problems(peak, mean)
    for p in bad:
        print("FAIL:", p)
    sys.exit(1 if bad else 0)
