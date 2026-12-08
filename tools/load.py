"""Load everything into Studio (also after a Studio restart: _G state is gone then).

    py -3.11 load.py <video> [plan.json] [--rebuild]
Sends luau/*.luau in order, the resolved plan, builds missing cast (--rebuild: all), the per-story hook, light reset.
Run plan.py first (it writes plan.resolved.json and hook.resolved.luau).
"""
import glob, os, sys, time

from common import TOOLS, video_dir
from studio import connect


def long_string(s):
    eq = "=" * 4
    while f"]{eq}]" in s:
        eq += "="
    return f"[{eq}[{s}]{eq}]"


def load(s, video, plan_path=None, rebuild=False):
    t = time.time()
    for f in sorted(glob.glob(os.path.join(TOOLS, "luau", "*.luau"))):
        print(os.path.basename(f), s.luau(open(f, encoding="utf-8").read()))
    plan_path = plan_path or os.path.join(video_dir(video), "plan.json")
    resolved = plan_path.replace(".json", ".resolved.json")
    print(s.luau("return _G.ITT.setPlan(" + long_string(open(resolved, encoding="utf-8").read()) + ")"))
    print(s.luau(f"return _G.ITT.buildCast({'true' if rebuild else 'false'})", timeout=120) or "cast already built")
    hook = os.path.join(os.path.dirname(plan_path), "hook.resolved.luau")
    if os.path.exists(hook):
        print("hook", s.luau(open(hook, encoding="utf-8").read()))
    else:
        s.luau("_G.ITT.hook = nil")
    off = s.luau("return table.concat(_G.ITT.lightReset(), ', ')")
    print("light reset switched off:", off or "nothing")
    print(f"loaded in {time.time() - t:.1f}s")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    load(connect(), args[0], args[1] if len(args) > 1 else None, "--rebuild" in sys.argv)
