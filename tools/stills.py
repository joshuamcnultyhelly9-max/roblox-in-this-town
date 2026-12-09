"""Stills sheet: pose frame(t) for a list of times, capture, crop 9:16, one sheet with the time under each picture.

    py -3.11 stills.py <video> 0.5 2 4.25 ...        times in seconds
    py -3.11 stills.py <video> --every 1.0 [t0 t1]   evenly spaced over the plan range
    options: --name sheet_name  --cols 6  --width 1400
-> %USERPROFILE%\\InThisTownRenders\\<video>\\stills\\<name>.jpg (+ single frames)
"""
import json, os, sys, time

from PIL import Image, ImageDraw, ImageFont

from common import crop916, jpg_to_img, render_dir, video_dir
from studio import connect


def capture_at(s, t, tries=5):
    cam = s.luau(f"return _G.frame({t:.4f})")
    for k in range(tries):
        try:
            return jpg_to_img(s.capture())
        except Exception as e:
            err = e
            time.sleep(0.5)
    raise err


def sheet(images, labels, cols=6, width=1400):
    cw = width // cols
    ch = round(cw * 16 / 9)
    rows = (len(images) + cols - 1) // cols
    out = Image.new("RGB", (cw * cols, rows * (ch + 26)), (20, 20, 20))
    d = ImageDraw.Draw(out)
    try:
        f = ImageFont.truetype("arialbd.ttf", 18)
    except OSError:
        f = ImageFont.load_default()
    for i, (im, lab) in enumerate(zip(images, labels)):
        x, y = (i % cols) * cw, (i // cols) * (ch + 26)
        out.paste(im.resize((cw, ch), Image.LANCZOS), (x, y))
        d.text((x + 6, y + ch + 3), lab, fill=(255, 255, 255), font=f)
    return out


def main():
    a = sys.argv[1:]
    video = a.pop(0)
    opt = {"--name": "sheet", "--cols": "6", "--width": "1400"}
    times, every = [], None
    i = 0
    while i < len(a):
        if a[i] in opt:
            opt[a[i]] = a[i + 1]; i += 2
        elif a[i] == "--every":
            every = float(a[i + 1]); i += 2
        else:
            times.append(float(a[i])); i += 1
    if every:
        plan = json.load(open(os.path.join(video_dir(video), "plan.resolved.json"), encoding="utf-8"))
        lo, hi = (times + plan["range"])[:2] if len(times) >= 2 else plan["range"]
        times, t = [], lo
        while t <= hi + 1e-6:
            times.append(round(t, 3)); t += every
    s = connect()
    out = render_dir(video, "stills")
    s.luau("_G.ITT.renderMode(true)")
    t0 = time.time()
    try:
        capture_at(s, times[0])                         # warm-up: a swapped texture shows one capture late
        imgs = []
        for t in times:
            im = crop916(capture_at(s, t))
            im.save(os.path.join(out, f"{opt['--name']}_{t:07.3f}.jpg"), quality=90)
            imgs.append(im)
    finally:
        s.luau("_G.ITT.renderMode(false)")
    p = os.path.join(out, opt["--name"] + ".jpg")
    sheet(imgs, [f"{t:.2f}s" for t in times], int(opt["--cols"]), int(opt["--width"])).save(p, quality=88)
    print(f"{len(times)} stills in {time.time() - t0:.1f}s -> {p}")


if __name__ == "__main__":
    main()
