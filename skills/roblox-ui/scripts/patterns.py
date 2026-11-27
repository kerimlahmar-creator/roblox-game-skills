"""Pattern tiles: the texture layer printed inside panels and cards.

    python patterns.py --out <dir>      # writes pattern_<name>.png for upload

WHY THIS EXISTS. UI built from shapes, colours and type alone still reads as
flat, because polished Roblox games print a PATTERN inside their surfaces: broad
diagonal sheen bands across a header, a dot grid on a frame, swirling clouds on a
store card, mottled grain on a fantasy card. It is visible in one look. The
gradient alone is not the surface.

Every tile is WHITE on transparent, so one image serves any colour: the PNG
renderer tints it and the emitted ImageLabel sets ImageColor3. All of them are
drawn here from geometry.

  sheen    3 broad diagonal light bands, STRETCHED over the surface (header bands)
  stripes  thin diagonal stripes, tiled (candy/sale bands)
  dots     a regular dot grid, tiled (frame borders)
  clouds   curling spiral clouds, tiled (store cards)
  grain    soft mottled noise, tiled (parchment-like cards)
  studs    small "L" brick marks on a grid, tiled (voxel/brick headers and tiles)
  split    a hard diagonal triangle over the bottom-right, STRETCHED (two-tone cards)
  gloss    RA2's button glare, STRETCHED: a light region under a curved "hill" edge
           rising from the left, cut off on the right by a diagonal
"""
from __future__ import annotations

import argparse
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

TILE = 256
STRETCH = {"sheen", "split", "gloss"}
TWO_TONE = {"studs"}  # tiles that carry their own colours (see _studs)  # drawn once across the whole surface, not tiled
NAMES = ("sheen", "stripes", "dots", "clouds", "grain", "studs", "split", "gloss")


def _sheen(n: int) -> Image.Image:
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    # three bands at 45 degrees, widths and gaps tuned by eye
    for start, width, val in ((0.10, 0.14, 255), (0.30, 0.06, 200), (0.62, 0.20, 160)):
        x0 = start * n * 2 - n * 0.4
        w = width * n
        d.polygon([(x0, n), (x0 + w, n), (x0 + w + n, 0), (x0 + n, 0)], fill=val)
    return im.filter(ImageFilter.GaussianBlur(n * 0.004))


def _stripes(n: int) -> Image.Image:
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    step, w = n // 8, n // 20
    for k in range(-n, 2 * n, step):  # wraps: period divides the tile
        d.polygon([(k, n), (k + w, n), (k + w + n, 0), (k + n, 0)], fill=255)
    return im


def _dots(n: int) -> Image.Image:
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    step, r = n // 8, n // 64 + 1
    for y in range(step // 2, n, step):
        for x in range(step // 2, n, step):
            d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    return im


def _spiral(d, cx, cy, r, turns, width, val, flip=1):
    pts = []
    for i in range(int(turns * 80)):
        t = i / 80 * 2 * math.pi
        rr = r * (1 - i / (turns * 80))
        pts.append((cx + flip * rr * math.cos(t), cy + rr * math.sin(t)))
    d.line(pts, fill=val, width=width, joint="curve")


def _clouds(n: int) -> Image.Image:
    """Auspicious clouds: a puff of overlapping circles drawn as ONE outline, with
    a spiral curl in its biggest lobe. Built on a 3x3 canvas so the tile wraps."""
    N = n * 3
    fill = Image.new("L", (N, N), 0)
    df = ImageDraw.Draw(fill)
    curls = []
    # (centre x, centre y, scale) of each cloud, as fractions of the tile
    motifs = [(0.28, 0.32, 0.16), (0.74, 0.74, 0.13), (0.82, 0.22, 0.08)]
    lobes = [(-1.1, 0.25, 0.75), (0.0, 0.0, 1.0), (1.05, 0.2, 0.8), (1.9, 0.45, 0.5)]
    for ox in (0, n, 2 * n):
        for oy in (0, n, 2 * n):
            for fx, fy, s in motifs:
                cx, cy, R = ox + fx * n, oy + fy * n, s * n
                for lx, ly, lr in lobes:
                    x, y, r = cx + lx * R, cy + ly * R, lr * R
                    df.ellipse([x - r, y - r, x + r, y + r], fill=255)
                curls.append((cx, cy, R * 0.72))
    w = max(3, n // 40)
    edge = fill.filter(ImageFilter.MaxFilter(2 * w + 1))
    out = Image.new("L", (N, N), 0)
    out.paste(255, mask=edge)
    out.paste(0, mask=fill)  # keep only the outline band
    d = ImageDraw.Draw(out)
    for cx, cy, r in curls:
        _spiral(d, cx, cy, r, 1.7, w, 255)
    return out.crop((n, n, 2 * n, 2 * n))


def _grain(n: int) -> Image.Image:
    rnd = random.Random(7)
    im = Image.new("L", (n, n), 0)
    px = im.load()
    for y in range(n):
        for x in range(n):
            px[x, y] = rnd.randint(0, 255)
    # blur to mottle, then stretch contrast; wrap-pad first so the tile is seamless
    pad = Image.new("L", (n * 3, n * 3))
    for i in range(3):
        for j in range(3):
            pad.paste(im, (i * n, j * n))
    pad = pad.filter(ImageFilter.GaussianBlur(n / 40)).crop((n, n, 2 * n, 2 * n))
    lo, hi = pad.getextrema()
    return pad.point(lambda v: int(max(0, (v - lo) / max(1, hi - lo) * 255 - 60) * 1.3))


def _studs(n: int) -> Image.Image:
    """RA2's stud print, a 4x4 grid per tile (TileSize = the element's size puts exactly
    4 across, aligned to its corners). Each cell is a stud seen from above: a faint LIGHT
    rounded square, and a DARK "L" shadow inside its left and bottom edges.
    TWO-TONE: the tile carries its own colours (white square, black L) - set the pattern
    colour to white so ImageColor3 leaves them alone."""
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    step = n // 2  # 2x2 per tile, like Roblox's own studs texture (rbxassetid://3014551673)
    pad, w = step * 0.16, max(3, n // 40)
    for y in range(0, n, step):
        for x in range(0, n, step):
            x0, y0, x1, y1 = x + pad, y + pad, x + step - pad, y + step - pad
            d.rounded_rectangle([x0, y0, x1, y1], radius=step * 0.12, outline=(255, 255, 255, 120), width=w)
            # the L: down the left edge, along the bottom edge
            d.rectangle([x0 + w, y0 + step * 0.12, x0 + 2 * w + 1, y1 - w], fill=(0, 0, 0, 255))
            d.rectangle([x0 + w, y1 - 2 * w - 1, x1 - step * 0.22, y1 - w], fill=(0, 0, 0, 255))
    return im


def _split(n: int) -> Image.Image:
    """Two-tone card: the triangle below the diagonal from the bottom-left corner
    to a point 30% down the right edge. Tint it black at low opacity."""
    im = Image.new("L", (n, n), 0)
    ImageDraw.Draw(im).polygon([(0, n), (n, n), (n, n * 0.30)], fill=255)
    return im


def _gloss(n: int) -> Image.Image:
    """RA2's button glare (user-corrected 2026-10-24): WHITEST in the bottom-left and
    top-right corners, fading toward the middle where the label sits, inside the
    measured shape (light under a curved hill edge, cut by a diagonal on the right)."""
    N = n * 2
    im = Image.new("L", (N, N), 0)
    px = im.load()
    for yy in range(N):
        y = yy / N
        right = 0.55 + (1 - y) * (0.4 / 0.7)
        for xx in range(N):
            x = xx / N
            hill = 0.55 - 0.5 * math.sin(math.pi / 2 * min(x / 0.45, 1.0))
            shape = 1.0 if (y > hill and x < right) else 0.35
            d_bl = math.hypot(x, 1 - y)
            d_tr = math.hypot(1 - x, y)
            corner = max(0.0, 1 - min(d_bl, d_tr) / 0.75) ** 1.4
            px[xx, yy] = int(255 * min(1.0, corner * shape))
    return im.resize((n, n), Image.LANCZOS)


MAKERS = {"gloss": _gloss, "sheen": _sheen, "stripes": _stripes, "dots": _dots, "clouds": _clouds, "grain": _grain,
          "studs": _studs, "split": _split}
_CACHE: dict[str, Image.Image] = {}


def tile(name: str) -> Image.Image:
    """White RGBA tile; alpha carries the pattern."""
    if name not in MAKERS:
        raise ValueError(f"unknown pattern {name!r}; have {', '.join(NAMES)}")
    if name not in _CACHE:
        a = MAKERS[name](TILE)
        if a.mode == "RGBA":  # a TWO_TONE tile: keep its own colours
            im = a
        else:
            im = Image.new("RGBA", (TILE, TILE), (255, 255, 255, 0))
            im.putalpha(a)
        _CACHE[name] = im
    return _CACHE[name]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for n in NAMES:
        tile(n).save(out / f"pattern_{n}.png")
    print("wrote", ", ".join(f"pattern_{n}.png" for n in NAMES))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
