"""Quality report on a finished mp4 (text first; contact strip of the first 3 s as a picture).

    py -3.11 report.py <video.mp4> [--compose <video>]
Measures: resolution/fps/duration, first strong motion, cut count + median shot length (scene-change detection),
share of time moving, median saturation, mean brightness, single-frame flashes/black frames, loudness + true peak,
longest silence. --compose <video> also asks Studio for composition every 0.5 s (people in frame, head size, FOV, cam height).
"""
import json, os, re, statistics, subprocess, sys

import numpy as np
from PIL import Image

from common import render_dir


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate:format=duration", "-of", "json", path],
                         capture_output=True, text=True).stdout
    j = json.loads(out)
    st = j["streams"][0]
    n, d = st["r_frame_rate"].split("/")
    return st["width"], st["height"], float(n) / float(d), float(j["format"]["duration"])


def small_frames(path, fps):
    w, h = 72, 128
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3).astype(np.float32)


def main():
    path = sys.argv[1]
    W, H, fps, dur = probe(path)
    print(f"resolution {W}x{H}  fps {fps:.2f}  duration {dur:.2f}s")
    f = small_frames(path, fps)
    diff = np.abs(np.diff(f, axis=0)).mean(axis=(1, 2, 3))
    bright = f.mean(axis=(1, 2, 3))
    mx, mn = f.max(axis=3), f.min(axis=3)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0).mean(axis=(1, 2))
    cut_thr = max(30.0, float(np.median(diff)) * 6)
    cuts = [i + 1 for i, d in enumerate(diff) if d > cut_thr]
    bounds = [0] + cuts + [len(f)]
    shots = [(b - a) / fps for a, b in zip(bounds, bounds[1:]) if b > a]
    moving = float((diff > 1.5).mean()) if len(diff) else 0
    first = next((i / fps for i, d in enumerate(diff) if d > 4 or i + 1 in cuts), None)
    flashes = [i for i in range(1, len(diff)) if diff[i - 1] > cut_thr and diff[i] > cut_thr]
    black = int((bright < 8).sum())
    print(f"cuts {len(cuts)}  median shot {statistics.median(shots):.2f}s  shots >= 3 s: "
          f"{sum(s for s in shots if s >= 3) / max(dur, 0.01):.0%} of time")
    print(f"first cut/strong motion at {first if first is None else round(first, 2)}s (target <= 1.5 s)")
    print(f"camera/scene moving {moving:.0%} of time  median saturation {float(np.median(sat)):.2f}  "
          f"mean brightness {float(bright.mean()):.0f}/255")
    print(f"single-frame jumps (flicker) {len(flashes)} at frames {flashes[:10]}  black frames {black}")
    ln = subprocess.run(["ffmpeg", "-i", path, "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                        capture_output=True, text=True).stderr
    m = re.search(r"\{[^{}]*input_i[^{}]*\}", ln, re.S)
    if m:
        j = json.loads(m.group(0))
        print(f"loudness {j['input_i']} LUFS  true peak {j['input_tp']} dBTP (targets -15 / <= -1.5)")
    sil = subprocess.run(["ffmpeg", "-i", path, "-af", "silencedetect=n=-40dB:d=0.6", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    ds = [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", sil)]
    print(f"silences >= 0.6 s: {len(ds)}  longest {max(ds) if ds else 0:.2f}s")
    # strip of the first 3 s every 0.25 s
    idx = [round(k * 0.25 * fps) for k in range(12) if round(k * 0.25 * fps) < len(f)]
    full = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-t", "3", "-vf", "fps=4,scale=180:320",
                           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    fr = np.frombuffer(full, np.uint8).reshape(-1, 320, 180, 3)
    if len(fr):
        strip = Image.fromarray(np.concatenate(list(fr[:12]), axis=1))
        sp = os.path.splitext(path)[0] + "_first3s.jpg"
        strip.save(sp, quality=85)
        print("first 3 s strip:", sp)
    if "--compose" in sys.argv:
        from studio import connect
        video = sys.argv[sys.argv.index("--compose") + 1]
        plan = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skill",
                                           "videos", video, "plan.resolved.json"), encoding="utf-8"))
        compose(connect(), *plan["range"])


def compose(s, t0, t1, step=0.5):
    rows = s.luau(f"local r = _G.ITT.composeRange({t0}, {t1}, {step}) _G.ITT.renderMode(false) return r")
    data = [list(map(float, r.split(","))) for r in rows.splitlines() if r]
    n = len(data)
    people = [d[1] for d in data]
    heads = [d[2] for d in data]
    size = lambda h: "close" if h >= .30 else "med-close" if h >= .18 else "medium" if h >= .10 else "full" if h >= .05 else "wide"
    print(f"composition ({n} samples): 0 people {people.count(0) / n:.0%}, 1 person {people.count(1) / n:.0%}, "
          f"2+ {sum(p >= 2 for p in people) / n:.0%}")
    sizes = [size(h) for h in heads if h > 0]
    for k in ("close", "med-close", "medium", "full", "wide"):
        print(f"  {k:9s} {sizes.count(k) / n:.0%}")
    print(f"  FOV median {statistics.median(d[3] for d in data):.0f}  camera height median {statistics.median(d[4] for d in data):.1f} studs")


if __name__ == "__main__":
    main()
