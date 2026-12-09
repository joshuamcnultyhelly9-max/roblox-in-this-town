"""Shared paths and helpers."""
import io, json, os, re

TOOLS = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(TOOLS)
VIDEOS = os.path.join(PROJECT, "skill", "videos")
RENDERS = os.environ.get("ITT_RENDERS", os.path.join(os.path.expanduser("~"), "InThisTownRenders"))  # outside OneDrive: thousands of PNGs must not sync
FPS = 30
OUT_W, OUT_H = 1080, 1920


def video_dir(name):
    return os.path.join(VIDEOS, name)


def render_dir(name, *sub):
    d = os.path.join(RENDERS, name, *sub)
    os.makedirs(d, exist_ok=True)
    return d


def norm(w):
    return re.sub(r"[^\w']", "", w.lower().replace("\u2019", "'"))


def load_words(name):
    with open(os.path.join(video_dir(name), "words.json"), encoding="utf-8") as f:
        return json.load(f)


def crop916(img):
    """Center 9:16 crop from the MEASURED capture height (it changes with window size / restarts)."""
    w, h = img.size
    cw = round(h * 9 / 16)
    x0 = max(0, (w - cw) // 2)
    return img.crop((x0, 0, x0 + min(cw, w), h))


def jpg_to_img(b):
    from PIL import Image
    return Image.open(io.BytesIO(b)).convert("RGB")
