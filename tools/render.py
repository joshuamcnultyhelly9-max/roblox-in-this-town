"""Render loop (run in the BACKGROUND; Studio must stay visible and uncovered).

    py -3.11 render.py <video> [t0 t1] [--fps 30] [--force]
Frames: %USERPROFILE%\\InThisTownRenders\\<video>\\frames\\f_000123.png, named by global index = round(t*fps):
existing frames are skipped (resume / partial re-render: delete the frames you want again or pass --force).
Writes progress to render.log in the same folder. Camera is set back to Fixed at the end, also on errors.
"""
import json, os, sys, time

from common import FPS, crop916, jpg_to_img, render_dir, video_dir
from studio import connect


def main():
    a = sys.argv[1:]
    video = a.pop(0)
    fps = FPS
    if "--fps" in a:
        k = a.index("--fps"); fps = int(a[k + 1]); del a[k:k + 2]
    force = "--force" in a
    a = [x for x in a if x != "--force"]
    plan = json.load(open(os.path.join(video_dir(video), "plan.resolved.json"), encoding="utf-8"))
    t0, t1 = (float(a[0]), float(a[1])) if len(a) >= 2 else plan["range"]
    i0, i1 = round(t0 * fps), round(t1 * fps)
    out = render_dir(video, "frames" if fps == FPS else f"frames{fps}")
    log = open(os.path.join(render_dir(video), "render.log"), "a", encoding="utf-8")
    s = connect()
    s.luau("_G.ITT.renderMode(true)")
    start = time.time(); done = 0
    try:
        s.luau(f"return _G.frame({t0:.4f})"); s.capture()          # warm-up
        for i in range(i0, i1):
            p = os.path.join(out, f"f_{i:06d}.png")
            if os.path.exists(p) and not force:
                continue
            s.luau(f"return _G.frame({i / fps:.4f})")
            for k in range(5):
                try:
                    img = jpg_to_img(s.capture()); break
                except Exception as e:
                    if k == 4:
                        raise
                    time.sleep(1)
            crop916(img).save(p)
            done += 1
            if done % 10 == 0:
                el = time.time() - start
                msg = f"{i}/{i1} {done} frames {el:.0f}s {el / done:.2f}s/frame"
                print(msg, flush=True); log.write(msg + "\n"); log.flush()
    finally:
        s.luau("_G.ITT.renderMode(false)")
    el = time.time() - start
    msg = f"DONE {done} frames [{i0},{i1}) in {el:.0f}s ({el / max(done, 1):.2f}s/frame)"
    print(msg); log.write(msg + "\n")


if __name__ == "__main__":
    main()
