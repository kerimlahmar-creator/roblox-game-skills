"""Measure UI motion from extracted frames: track one element by its colour.

    python3 track.py <framesdir> --hex E8A040 [--tol 40] [--region x0,y0,x1,y1] [--min 30]
    python3 track.py <framesdir> --lum x0,y0,x1,y1          # mean brightness of a region (backdrop dim/blur)

Per frame it prints the bounding box of pixels within --tol (RGB distance) of --hex
inside --region, then the motion relative to the LAST frame (the settled state):

    t  count  w  h  cx  cy  scale  dx  dy

and a summary: start/end time, duration, start scale, overshoot (max scale), start
offset, coverage ramp (a fade shows as count rising while the box stays the same size),
and the closest Roblox EasingStyle/Direction by least squares.

Pick --hex by sampling the settled frame with colours.py, from a FLAT area of the
element (a header gradient's middle, a card's face). --min drops frames with fewer
matching pixels than that (the element is not on screen yet).
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from PIL import Image


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# Roblox EasingStyle curves (Out direction), t in [0,1] -> progress.
def _back_out(t, s=1.70158):
    t -= 1
    return t * t * ((s + 1) * t + s) + 1


def _elastic_out(t):
    if t in (0, 1):
        return t
    return 2 ** (-10 * t) * math.sin((t * 10 - 0.75) * (2 * math.pi) / 3) + 1


def _bounce_out(t):
    n, d = 7.5625, 2.75
    if t < 1 / d:
        return n * t * t
    if t < 2 / d:
        t -= 1.5 / d
        return n * t * t + 0.75
    if t < 2.5 / d:
        t -= 2.25 / d
        return n * t * t + 0.9375
    t -= 2.625 / d
    return n * t * t + 0.984375


EASE_OUT = {
    "Linear": lambda t: t,
    "Quad": lambda t: 1 - (1 - t) ** 2,
    "Cubic": lambda t: 1 - (1 - t) ** 3,
    "Quart": lambda t: 1 - (1 - t) ** 4,
    "Quint": lambda t: 1 - (1 - t) ** 5,
    "Sine": lambda t: math.sin(t * math.pi / 2),
    "Exponential": lambda t: 1 if t == 1 else 1 - 2 ** (-10 * t),
    "Back": _back_out,
    "Elastic": _elastic_out,
    "Bounce": _bounce_out,
}


def fit_easing(ts, vs):
    """ts normalised 0..1, vs progress 0..1 (may overshoot). Best Out-style by SSE."""
    best = None
    for name, f in EASE_OUT.items():
        err = sum((f(t) - v) ** 2 for t, v in zip(ts, vs))
        if best is None or err < best[1]:
            best = (name, err)
    return best


def bbox(img, target, tol, region):
    x0, y0, x1, y1 = region
    px = img.load()
    tr, tg, tb = target
    t2 = tol * tol
    minx = miny = 10 ** 9
    maxx = maxy = -1
    n = 0
    for y in range(y0, y1, 2):
        for x in range(x0, x1, 2):
            r, g, b = px[x, y][:3]
            if (r - tr) ** 2 + (g - tg) ** 2 + (b - tb) ** 2 <= t2:
                n += 1
                minx, maxx = min(minx, x), max(maxx, x)
                miny, maxy = min(miny, y), max(maxy, y)
    if n == 0:
        return 0, None
    return n, (minx, miny, maxx, maxy)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--hex")
    ap.add_argument("--tol", type=float, default=40)
    ap.add_argument("--region")
    ap.add_argument("--min", type=int, default=30)
    ap.add_argument("--lum")
    ap.add_argument("--json")
    a = ap.parse_args()

    d = Path(a.dir)
    frames = json.loads((d / "frames.json").read_text())

    if a.lum:
        box = [int(v) for v in a.lum.split(",")]
        rows = []
        for f in frames:
            im = Image.open(d / f["file"]).convert("L").crop(box)
            im.thumbnail((80, 80))
            data = list(im.getdata())
            rows.append((f["t"], sum(data) / len(data)))
        end = rows[-1][1]
        for t, v in rows:
            print(f"{t:7.3f}  lum {v:6.1f}  ({v / end:5.2f} of final)")
        return

    target = hex_rgb(a.hex)
    rows = []
    for f in frames:
        im = Image.open(d / f["file"]).convert("RGB")
        region = [int(v) for v in a.region.split(",")] if a.region else [0, 0, im.width, im.height]
        n, bb = bbox(im, target, a.tol, region)
        rows.append((f["t"], n, bb))

    last = next(r for r in reversed(rows) if r[2])
    fx0, fy0, fx1, fy1 = last[2]
    fw, fh = fx1 - fx0, fy1 - fy0
    fcx, fcy = (fx0 + fx1) / 2, (fy0 + fy1) / 2
    out = []
    print("    t   count     w     h     cx     cy  scale     dx     dy")
    for t, n, bb in rows:
        if not bb or n < a.min:
            print(f"{t:7.3f} {n:6d}   (absent)")
            out.append({"t": t, "present": False})
            continue
        x0, y0, x1, y1 = bb
        w, h = x1 - x0, y1 - y0
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        sc = (w / fw + h / fh) / 2 if fw and fh else 0
        out.append({"t": t, "present": True, "count": n, "w": w, "h": h, "cx": cx, "cy": cy,
                    "scale": sc, "dx": cx - fcx, "dy": cy - fcy, "cover": n / last[1]})
        print(f"{t:7.3f} {n:6d} {w:5d} {h:5d} {cx:6.1f} {cy:6.1f} {sc:6.3f} {cx - fcx:6.1f} {cy - fcy:6.1f}")

    seen = [o for o in out if o["present"]]
    if len(seen) < 3:
        print("\nnot enough frames with the element present")
        return
    # Settled = within 1% scale and 1.5px of the final box from then on.
    settle = seen[-1]["t"]
    for o in reversed(seen):
        if abs(o["scale"] - 1) > 0.01 or abs(o["dx"]) > 1.5 or abs(o["dy"]) > 1.5 or o["cover"] < 0.95:
            break
        settle = o["t"]
    t0 = seen[0]["t"]
    dur = settle - t0
    s0 = seen[0]["scale"]
    peak = max(o["scale"] for o in seen)
    dy0, dx0 = seen[0]["dy"], seen[0]["dx"]
    summary = {"start": t0, "settled": settle, "duration": round(dur, 3),
               "startScale": round(s0, 3), "peakScale": round(peak, 3),
               "startOffset": [round(dx0, 1), round(dy0, 1)],
               "startCover": round(seen[0]["cover"], 2)}
    # Easing: fit whichever channel actually moved.
    moving = [o for o in seen if o["t"] <= settle]
    if dur > 0 and len(moving) >= 3:
        ts = [(o["t"] - t0) / dur for o in moving]
        if abs(s0 - 1) > 0.03:
            vs = [(o["scale"] - s0) / (1 - s0) for o in moving]
            summary["channel"] = "scale"
        elif abs(dy0) > 3 or abs(dx0) > 3:
            key, v0 = ("dy", dy0) if abs(dy0) >= abs(dx0) else ("dx", dx0)
            vs = [1 - o[key] / v0 for o in moving]
            summary["channel"] = "position"
        else:
            vs = [o["cover"] for o in moving]
            summary["channel"] = "fade (coverage)"
        name, err = fit_easing(ts, vs)
        summary["easing"] = name
        summary["fitError"] = round(err, 3)
    print("\nSUMMARY", json.dumps(summary))
    if a.json:
        Path(a.json).write_text(json.dumps({"rows": out, "summary": summary}, indent=1))


if __name__ == "__main__":
    main()
