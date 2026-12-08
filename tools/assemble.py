"""Assembly: frames -> 1080x1920, captions drawn per frame, voice muxed, loudness normalised, phone copy.

    py -3.11 assemble.py <video> [t0 t1] [--src-fps 30] [--name out] [--no-captions]
Frames from %USERPROFILE%\\InThisTownRenders\\<video>\\frames (or frames<fps> for --src-fps != 30).
Missing frames repeat the previous one (counted and reported). Output in <renders>\\<video>\\out\\<name>.mp4 and <name>_phone.mp4.
Captions: every spoken word in the range exactly once (asserted), chunks of <= 3 words broken at punctuation,
the word being spoken in yellow.
"""
import json, os, subprocess, sys, time

from PIL import Image, ImageDraw, ImageFont

from common import FPS, OUT_H, OUT_W, load_words, render_dir, video_dir

FONT = r"C:\Windows\Fonts\arialbd.ttf"


def chunks(words, max_words=3):
    out, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or w["w"].rstrip('"\u201d\u2019').endswith((",", ".", "!", "?", "\u2026", ":")):
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    # a chunk is shown from its first word's start to the next chunk's start (or its last word's end + 0.3)
    for i, c in enumerate(out):
        end = out[i + 1][0]["s"] if i + 1 < len(out) else c[-1]["e"] + 0.3
        for w in c:
            w["_chunk"] = i
        c_info = {"words": c, "s": c[0]["s"], "e": min(end, c[-1]["e"] + 0.6)}
        out[i] = c_info
    return out


_overlays = {}


def caption_overlay(ci, chunk, t, font):
    """RGBA overlay per (chunk, highlighted word), cached: drawing stroked text every frame is the slow part."""
    hi = next((k for k, w in enumerate(chunk["words"]) if w["s"] <= t < w["e"] + 0.05), -1)
    key = (ci, hi)
    if key not in _overlays:
        ov = Image.new("RGBA", (OUT_W, OUT_H), (0, 0, 0, 0))
        draw_caption(ov, chunk, chunk["words"][hi]["s"] if hi >= 0 else -1, font)
        _overlays.clear() if len(_overlays) > 50 else None
        _overlays[key] = ov
    return _overlays[key]


def draw_caption(img, chunk, t, font):
    d = ImageDraw.Draw(img)
    words = [w["w"].upper() for w in chunk["words"]]
    space = d.textlength(" ", font=font)
    widths = [d.textlength(w, font=font) for w in words]
    total = sum(widths) + space * (len(words) - 1)
    lines = [list(range(len(words)))]
    if total > OUT_W * 0.86 and len(words) > 1:          # two lines
        half = len(words) // 2 + len(words) % 2
        lines = [list(range(half)), list(range(half, len(words)))]
    lh = font.size * 1.15
    y = OUT_H * 0.62 - lh * len(lines) / 2
    for ln in lines:
        lw = sum(widths[i] for i in ln) + space * (len(ln) - 1)
        x = (OUT_W - lw) / 2
        for i in ln:
            w = chunk["words"][i]
            col = (255, 230, 40) if w["s"] <= t < w["e"] + 0.05 else (255, 255, 255)
            d.text((x, y), words[i], font=font, fill=col, stroke_width=9, stroke_fill=(0, 0, 0))
            x += widths[i] + space
        y += lh


def main():
    a = sys.argv[1:]
    video = a.pop(0)
    opt = {"--src-fps": str(FPS), "--name": video}
    for k in list(opt):
        if k in a:
            j = a.index(k); opt[k] = a[j + 1]; del a[j:j + 2]
    captions = "--no-captions" not in a
    a = [x for x in a if not x.startswith("--")]
    plan = json.load(open(os.path.join(video_dir(video), "plan.resolved.json"), encoding="utf-8"))
    t0, t1 = (float(a[0]), float(a[1])) if len(a) >= 2 else plan["range"]
    src_fps = int(opt["--src-fps"])
    frames = render_dir(video, "frames" if src_fps == FPS else f"frames{src_fps}")
    out_dir = render_dir(video, "out")
    raw = os.path.join(out_dir, opt["--name"] + "_raw.mp4")
    final = os.path.join(out_dir, opt["--name"] + ".mp4")
    phone = os.path.join(out_dir, opt["--name"] + "_phone.mp4")

    words = [dict(w) for w in load_words(video) if w["s"] >= t0 - 0.01 and w["s"] < t1]
    ch = chunks(words)
    shown = [w["w"] for c in ch for w in c["words"]]
    assert shown == [w["w"] for w in words], "captions must show every spoken word exactly once, in order"
    font = ImageFont.truetype(FONT, 92)

    n_out = round((t1 - t0) * FPS)
    voice = os.path.join(video_dir(video), "voice.mp3")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OUT_W}x{OUT_H}",
           "-r", str(FPS), "-i", "-", "-ss", f"{t0:.3f}", "-t", f"{t1 - t0:.3f}", "-i", voice,
           "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", raw]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    start = time.time(); missing = 0; last = None; cache = {}
    for k in range(n_out):
        t = t0 + k / FPS
        i = round(t * src_fps)
        path = os.path.join(frames, f"f_{i:06d}.png")
        if i not in cache:
            if os.path.exists(path):
                cache = {i: Image.open(path).convert("RGB").resize((OUT_W, OUT_H), Image.LANCZOS)}
            else:
                missing += 1
                cache = {i: last or Image.new("RGB", (OUT_W, OUT_H))}
        base = cache[i]; last = base
        img = base.copy()
        if captions:
            for ci, c in enumerate(ch):
                if c["s"] <= t < c["e"]:
                    ov = caption_overlay(ci, c, t, font)
                    img.paste(ov, (0, 0), ov)
                    break
        p.stdin.write(img.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("ffmpeg failed")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-c:v", "copy", "-af",
                    "loudnorm=I=-15:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", final], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", final, "-c:v", "libx264", "-crf", "25", "-preset", "medium",
                    "-c:a", "copy", phone], check=True)
    os.remove(raw)
    print(f"{n_out} frames ({missing} missing, held) in {time.time() - start:.1f}s -> {final}  (phone: {phone})")


if __name__ == "__main__":
    main()
