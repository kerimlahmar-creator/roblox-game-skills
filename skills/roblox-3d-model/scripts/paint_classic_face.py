#!/usr/bin/env python3
"""Paint per-character classic Roblox face decals from a JSON spec.

Why this exists (2026-11-04, Football Dynasty): the free catalog has only a
handful of classic faces, so 40 parody players built from it all shared the
same face and none looked like the real person. A glow overlay drawn on a flat
SurfaceGui in front of the head also sat BELOW the painted eyes (parallax on a
curved head). Fix: paint each face ourselves, and paint the eyes as a SEPARATE
white layer. Both go on the same head as Decals, so they share the head's UV
and line up exactly; the eye Decal's Color3 tints it (dark for no aura, aura
colour for a glow).

Output per face id: <out>/<id>_face.png (everything but the eyes) and one
shared set of eye layers <out>/eyes_<shape>.png (white on transparent).

Spec (JSON list), every field optional except id:
  {"id": "pat_mahomie", "skin": [176,122,86],
   "brows": "arched|straight|thick|raised|angry", "brow_color": [40,25,20],
   "mouth": "grin|smirk|smile|flat|open", "teeth": true,
   "facial_hair": "none|mustache|goatee|mustache_goatee|stubble|full_beard|chin_strap",
   "hair_color": [45,28,20], "eye_black": true, "freckles": false,
   "eyes": "round|narrow|wide"}

Layout: 512x512, the classic face area. Eye centres at x 0.39/0.61, y 0.41,
matched to Roblox's own "Smile" face so catalog hair fringes clear them.
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

S = 512
EYE_L, EYE_R, EYE_Y = 0.39 * S, 0.61 * S, 0.41 * S


def c(t, a=255):
    return tuple(t[:3]) + (a,)


def eyes_layer(shape):
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w, h = {"round": (22, 30), "narrow": (24, 20), "wide": (28, 34)}[shape]
    for x in (EYE_L, EYE_R):
        d.ellipse([x - w / 2, EYE_Y - h / 2, x + w / 2, EYE_Y + h / 2], fill=(255, 255, 255, 255))
    return im


def eyes_glow_layer(shape):
    """Soft white halo around the eyes; a separate Decal, shown only with an aura."""
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w, h = {"round": (22, 30), "narrow": (24, 20), "wide": (28, 34)}[shape]
    for x in (EYE_L, EYE_R):
        d.ellipse([x - w * 1.3, EYE_Y - h * 1.1, x + w * 1.3, EYE_Y + h * 1.1], fill=(255, 255, 255, 200))
    return im.filter(ImageFilter.GaussianBlur(9))


def brows(d, style, col):
    y = EYE_Y - 34
    for side, x in ((-1, EYE_L), (1, EYE_R)):
        inner, outer = x - side * 20, x + side * 22
        if style == "straight":
            pts = [(inner, y), (outer, y)]; wd = 7
        elif style == "thick":
            pts = [(inner, y + 2), (outer, y - 2)]; wd = 12
        elif style == "raised":
            pts = [(inner, y - 6), (x, y - 12), (outer, y - 6)]; wd = 7
        elif style == "angry":
            pts = [(inner, y + 6), (outer, y - 6)]; wd = 9
        else:  # arched
            pts = [(inner, y + 2), (x, y - 6), (outer, y)]; wd = 11
        d.line(pts, fill=c(col), width=wd, joint="curve")


def mouth(d, style, teeth, col=(30, 20, 20)):
    cx, y = S / 2, 0.60 * S
    if style in ("grin", "open"):
        box = [cx - 52, y - 30, cx + 52, y + 34]
        d.chord(box, 0, 180, fill=c(col))
        if teeth:
            d.chord([cx - 44, y - 22, cx + 44, y + 8], 0, 180, fill=(255, 255, 255, 255))
    elif style == "smirk":
        d.arc([cx - 46, y - 40, cx + 40, y + 22], 15, 120, fill=c(col), width=8)
    elif style == "flat":
        d.line([(cx - 30, y), (cx + 30, y)], fill=c(col), width=8)
    else:  # smile
        d.arc([cx - 46, y - 40, cx + 46, y + 22], 20, 160, fill=c(col), width=8)


def facial_hair(im, style, col):
    if style == "none":
        return
    lay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    cx, y = S / 2, 0.60 * S
    a = 120 if style == "stubble" else 235
    if style in ("mustache", "mustache_goatee", "full_beard"):
        d.polygon([(cx - 58, y - 30), (cx - 20, y - 50), (cx, y - 44), (cx + 20, y - 50), (cx + 58, y - 30), (cx + 50, y - 22), (cx, y - 34), (cx - 50, y - 22)], fill=c(col, a))
    if style in ("goatee", "mustache_goatee"):
        d.polygon([(cx - 40, y + 44), (cx + 40, y + 44), (cx + 26, y + 82), (cx, y + 92), (cx - 26, y + 82)], fill=c(col, a))
        d.polygon([(cx - 10, y + 36), (cx + 10, y + 36), (cx, y + 48)], fill=c(col, a))
    if style == "chin_strap":
        d.arc([cx - 120, y - 120, cx + 120, y + 80], 20, 160, fill=c(col, a), width=14)
    if style in ("full_beard", "stubble"):
        d.chord([cx - 120, y - 110, cx + 120, y + 90], 10, 170, fill=c(col, a))
    if style == "full_beard":
        d.chord([cx - 50, y - 28, cx + 50, y + 36], 0, 180, fill=(0, 0, 0, 0))  # keep mouth readable
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.2)))


def face(spec):
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    hair = spec.get("hair_color", [40, 25, 20])
    facial_hair(im, spec.get("facial_hair", "none"), hair)
    d = ImageDraw.Draw(im)
    if spec.get("eye_black"):
        for x in (EYE_L, EYE_R):
            d.rounded_rectangle([x - 22, EYE_Y + 24, x + 22, EYE_Y + 34], radius=4, fill=(15, 15, 15, 255))
    if spec.get("freckles"):
        for x, y in [(-70, 40), (-58, 50), (-80, 54), (70, 40), (58, 50), (80, 54)]:
            d.ellipse([S / 2 + x - 3, EYE_Y + y - 3, S / 2 + x + 3, EYE_Y + y + 3], fill=(120, 70, 50, 200))
    brows(d, spec.get("brows", "arched"), spec.get("brow_color", hair))
    mouth(d, spec.get("mouth", "smile"), spec.get("teeth", False))
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("spec", help="JSON list of face specs")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    specs = json.loads(Path(a.spec).read_text())
    for shape in ("round", "narrow", "wide"):
        eyes_layer(shape).save(out / f"eyes_{shape}.png")
        eyes_glow_layer(shape).save(out / f"eyesglow_{shape}.png")
    for s in specs:
        face(s).save(out / f"{s['id']}_face.png")
        print("wrote", out / f"{s['id']}_face.png")


if __name__ == "__main__":
    main()
