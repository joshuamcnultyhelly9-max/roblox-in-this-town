"""Plan resolver: word anchors -> seconds, rule checks.

    py -3.11 plan.py <video> [plan.json]        -> writes <plan>.resolved.json, prints every anchor with time + sentence
    py -3.11 plan.py <video> --words [word]     -> word -> all times (pick the right occurrence while planning)

Anchors: any string starting with "@" is a word anchor: "@salt#2+0.3" = second time "salt" is spoken, start time, +0.3 s.
"@salt#2.e" uses the word's end time. "@end" = end of the voice. Plain numbers stay seconds.
The per-story hook (hook.luau next to the plan) can use @T(word#n+off) placeholders; load.py fills them in the same way.
"""
import json, os, re, sys

from common import load_words, norm, video_dir

ANCHOR = re.compile(r"^@([^#+\-.]+)(?:#(\d+))?(\.e)?([+-]\d+(?:\.\d+)?)?$")


class Resolver:
    def __init__(self, video):
        self.words = load_words(video)
        self.lines = open(os.path.join(video_dir(video), "script.txt"), encoding="utf-8").read().splitlines()
        self.end = self.words[-1]["e"]
        self.used = []

    def occurrences(self, w):
        return [x for x in self.words if norm(x["w"]) == norm(w)]

    def resolve(self, a):
        if a == "@end":
            return self.end
        m = ANCHOR.match(a)
        if not m:
            raise ValueError(f"bad anchor {a!r}")
        w, n, e, off = m.group(1), int(m.group(2) or 1), m.group(3), float(m.group(4) or 0)
        occ = self.occurrences(w)
        if len(occ) < n:
            raise ValueError(f"anchor {a!r}: '{w}' is spoken {len(occ)} times")
        x = occ[n - 1]
        t = round((x["e"] if e else x["s"]) + off, 3)
        self.used.append((a, t, x.get("line", -1), len(occ)))
        return t

    def walk(self, o):
        if isinstance(o, dict):
            return {k: self.walk(v) for k, v in o.items()}
        if isinstance(o, list):
            return [self.walk(v) for v in o]
        if isinstance(o, str) and o.startswith("@"):
            return self.resolve(o)
        return o

    def fill_hook(self, text):
        return re.sub(r"@T\(([^)]+)\)", lambda m: f"{self.resolve('@' + m.group(1)):.3f}", text)


def check(plan):
    warn = []
    cast = set(plan.get("cast", {}))
    for cid in plan.get("beats", {}):
        if cid not in cast:
            warn.append(f"beats for unknown character '{cid}'")
    shots = plan.get("shots", [])
    lo, hi = plan.get("range", [0, 1e9])
    prev_close = False
    for i, sh in enumerate(shots):
        t1 = shots[i + 1]["t0"] if i + 1 < len(shots) else hi
        if not sh.get("why"):
            warn.append(f"shot {i} at {sh['t0']:.2f}s has no 'why'")
        sts = sh.get("stations", [])
        if len(sts) == 1 and min(t1, hi) - max(sh["t0"], lo) > 3:
            warn.append(f"shot {i}: single static station for {t1 - sh['t0']:.1f}s (> 3 s)")
        for st in sts:
            for k in ("subject", "look"):
                if isinstance(st.get(k), str) and st[k] not in cast:
                    warn.append(f"shot {i}: unknown character '{st[k]}'")
        close = sh.get("size") == "close"
        if close and prev_close:
            warn.append(f"shot {i}: two close-ups in a row")
        prev_close = close
    return warn


def main():
    video = sys.argv[1]
    if len(sys.argv) > 2 and sys.argv[2] == "--words":
        r = Resolver(video)
        want = sys.argv[3] if len(sys.argv) > 3 else None
        table = {}
        for x in r.words:
            table.setdefault(norm(x["w"]), []).append((x["s"], x.get("line", -1)))
        for w, occ in sorted(table.items()):
            if want and w != norm(want):
                continue
            if want or len(occ) > 1:
                print(f"{w:14s} " + "  ".join(f"#{i+1} {s:.2f}s (line {l+1})" for i, (s, l) in enumerate(occ)))
        return
    path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(video_dir(video), "plan.json")
    raw = json.load(open(path, encoding="utf-8"))
    r = Resolver(video)
    plan = r.walk(raw)
    for a, t, line, n in r.used:
        flag = "  <- word spoken %d times" % n if n > 1 else ""
        print(f"{a:24s} {t:7.2f}s  line {line+1}: {r.lines[line][:50] if 0 <= line < len(r.lines) else ''}{flag}")
    for w in check(plan):
        print("WARN", w)
    out = path.replace(".json", ".resolved.json")
    json.dump(plan, open(out, "w", encoding="utf-8"), indent=1)
    hook = os.path.join(os.path.dirname(path), "hook.luau")
    if os.path.exists(hook):
        open(hook.replace(".luau", ".resolved.luau"), "w", encoding="utf-8").write(r.fill_hook(open(hook, encoding="utf-8").read()))
    print("->", out, f"range {plan.get('range')}")


if __name__ == "__main__":
    main()
