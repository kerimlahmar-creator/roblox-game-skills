#!/usr/bin/env python3
"""Paint classic Roblox Shirt + Pants templates (585x559) for sports kits.

Why this exists (2026-11-04, Football Dynasty): the user rejected kit detail
built from Parts and SurfaceGuis (shoulder-pad blocks, number plates) and asked
for "the jerseys as skins on the avatar", like the classic Roblox football
avatars in their references: a Shirt template carrying the jersey (V collar,
sleeve stripes, big outlined numbers, name on the back, shoulder numbers) and a
Pants template carrying white pants with side stripes, socks and cleats.
Transparent pixels show the body colour, so short sleeves leave the forearm
bare.

Template rects are the standard Roblox clothing layout; the docstring of
RECTS names every face so a later edit does not have to re-derive them.

Spec (JSON): {"kits": {<kit id>: {...colours...}}, "shirts": [{"id", "kit",
"number", "name"}]}. Kit colours are [r,g,b]: jersey, number, outline, trim,
trim2, pants, pants_stripe, pants_stripe2, socks, sock_band, shoe.
Writes <out>/shirt_<id>.png and <out>/pants_<kit>.png.
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 585, 559
# (x, y, w, h). Torso: U F L R B D. Right arm (template left): L B R F U D.
# Left arm (template right): F L B R U D. Pants reuse the same rects for legs.
RECTS = {
    "T_U": (231, 8, 128, 64), "T_F": (231, 74, 128, 128), "T_L": (165, 74, 64, 128),
    "T_R": (361, 74, 64, 128), "T_B": (427, 74, 128, 128), "T_D": (231, 204, 128, 64),
    "RA_L": (19, 355, 64, 128), "RA_B": (85, 355, 64, 128), "RA_R": (151, 355, 64, 128),
    "RA_F": (217, 355, 64, 128), "RA_U": (217, 289, 64, 64), "RA_D": (217, 485, 64, 64),
    "LA_F": (308, 355, 64, 128), "LA_L": (374, 355, 64, 128), "LA_B": (440, 355, 64, 128),
    "LA_R": (506, 355, 64, 128), "LA_U": (308, 289, 64, 64), "LA_D": (308, 485, 64, 64),
}
ARM_SIDES = ["RA_L", "RA_B", "RA_R", "RA_F", "LA_F", "LA_L", "LA_B", "LA_R"]
FONT = "/System/Library/Fonts/Supplemental/Arial Narrow Bold.ttf"
FONT_NAME = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"


def c(t):
    return tuple(t[:3]) + (255,)


def box(r):
    x, y, w, h = r
    return [x, y, x + w - 1, y + h - 1]


def outlined_text(d, xy_center, text, size, fill, outline, width, font=FONT, squash=1.0):
    f = ImageFont.truetype(font, size)
    tmp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    bb = td.textbbox((0, 0), text, font=f, stroke_width=width)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    td.text((-bb[0], -bb[1]), text, font=f, fill=c(fill), stroke_width=width, stroke_fill=c(outline))
    glyph = tmp.crop((0, 0, tw, th))
    if squash != 1.0:
        glyph = glyph.resize((max(1, int(tw * squash)), th))
    return glyph


def paste_center(im, glyph, cx, cy):
    im.alpha_composite(glyph, (int(cx - glyph.width / 2), int(cy - glyph.height / 2)))


def fit(glyph, max_w, max_h):
    s = min(max_w / glyph.width, max_h / glyph.height, 1.0)
    return glyph.resize((max(1, int(glyph.width * s)), max(1, int(glyph.height * s)))) if s < 1 else glyph


def shade(im, rect, folds, light=True, seed=0):
    """Fabric shading inside rect: soft top light, darker bottom, vertical folds,
    and a faint mesh-dot texture. Drawn as a translucent overlay so any colour works."""
    import random
    x, y, w, h = rect
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i in range(h):
        t = i / max(1, h - 1)
        a = int(28 * t) if light else int(18 * t)
        d.line([(x, y + i), (x + w - 1, y + i)], fill=(0, 0, 0, a))
    if light:
        d.rectangle([x, y, x + w - 1, y + max(2, h // 10)], fill=(255, 255, 255, 18))
    rnd = random.Random(seed)
    for _ in range(folds):
        fx = x + rnd.randint(6, max(7, w - 6))
        d.line([(fx, y + rnd.randint(0, h // 3)), (fx + rnd.randint(-6, 6), y + h - rnd.randint(0, h // 4))], fill=(0, 0, 0, 34), width=rnd.choice((2, 3)))
        d.line([(fx + 3, y + rnd.randint(0, h // 3)), (fx + 3 + rnd.randint(-5, 5), y + h - rnd.randint(0, h // 4))], fill=(255, 255, 255, 16), width=1)
    for yy in range(y + 1, y + h, 4):
        for xx in range(x + (yy // 4) % 2 * 2, x + w, 4):
            d.point((xx, yy), fill=(0, 0, 0, 14))
    blurred = lay.filter(ImageFilter.GaussianBlur(0.8))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rectangle([x, y, x + w - 1, y + h - 1], fill=255)
    base_alpha = im.split()[3]
    clip = Image.composite(blurred, Image.new("RGBA", (W, H), (0, 0, 0, 0)), mask)
    r, g, b, a = clip.split()
    from PIL import ImageChops
    a = ImageChops.multiply(a, base_alpha)
    im.alpha_composite(Image.merge("RGBA", (r, g, b, a)))


def emblem_on(im, path, rect, size):
    if not path or not Path(path).exists():
        return
    x, y, w, h = rect
    e = Image.open(path).convert("RGBA")
    e.thumbnail((size, size))
    im.alpha_composite(e, (int(x + (w - e.width) / 2), int(y + 6)))


def shirt(kit, number, name, emblem=None):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    J = c(kit["jersey"])
    T1, T2 = c(kit["trim"]), c(kit["trim2"])
    for k in ("T_U", "T_F", "T_L", "T_R", "T_B", "T_D"):
        d.rectangle(box(RECTS[k]), fill=J)
    dark = tuple(max(0, int(v * 0.8)) for v in kit["jersey"]) + (255,)
    # side panels with piping
    for k in ("T_L", "T_R"):
        x, y, w, h = RECTS[k]
        d.rectangle([x + 16, y, x + w - 17, y + h - 1], fill=dark)
        d.line([(x + 15, y), (x + 15, y + h)], fill=T2, width=2)
        d.line([(x + w - 16, y), (x + w - 16, y + h)], fill=T2, width=2)
    # shoulder yoke stripes across the top of the torso and over the shoulders
    x, y, w, h = RECTS["T_U"]
    for k in ("T_U",):
        d.rectangle([x, y + 18, x + 22, y + h - 18], fill=T1)
        d.rectangle([x + w - 23, y + 18, x + w - 1, y + h - 18], fill=T1)
    # sleeves
    sleeve = 56
    for k in ARM_SIDES:
        x, y, w, h = RECTS[k]
        d.rectangle([x, y, x + w - 1, y + sleeve], fill=J)
        d.rectangle([x, y + sleeve - 20, x + w - 1, y + sleeve - 15], fill=T1)
        d.rectangle([x, y + sleeve - 13, x + w - 1, y + sleeve - 9], fill=T2)
        d.rectangle([x, y + sleeve - 7, x + w - 1, y + sleeve - 3], fill=T1)
        d.rectangle([x, y + sleeve - 2, x + w - 1, y + sleeve], fill=dark)  # hem
    for k in ("RA_U", "LA_U"):
        x, y, w, h = RECTS[k]
        d.rectangle(box(RECTS[k]), fill=J)
        d.rectangle([x + 22, y, x + w - 23, y + h - 1], fill=T1)  # yoke stripe continues over the shoulder
        d.rectangle([x + 27, y, x + w - 28, y + h - 1], fill=T2)
    # shoulder TV numbers on the outer sleeve faces, emblem on the front of each sleeve
    for k in ("RA_R", "LA_L"):
        x, y, w, h = RECTS[k]
        g = fit(outlined_text(d, None, str(number), 40, kit["number"], kit["outline"], 3), w - 16, 26)
        paste_center(im, g, x + w / 2, y + 17)
    for k in ("RA_F", "LA_F"):
        emblem_on(im, emblem, RECTS[k], 26)
    # front: three-layer V collar, league shield, number high on the chest
    x, y, w, h = RECTS["T_F"]
    cx = x + w / 2
    d.polygon([(cx - 30, y), (cx + 30, y), (cx, y + 26)], fill=T1)
    d.polygon([(cx - 24, y), (cx + 24, y), (cx, y + 20)], fill=T2)
    d.polygon([(cx - 19, y), (cx + 19, y), (cx, y + 15)], fill=J)
    d.polygon([(cx - 15, y), (cx + 15, y), (cx, y + 11)], fill=(0, 0, 0, 0))
    d.polygon([(cx - 5, y + 28), (cx + 5, y + 28), (cx + 5, y + 34), (cx, y + 38), (cx - 5, y + 34)], fill=c(kit["number"]))
    d.rectangle([x, y + h - 8, x + w - 1, y + h - 1], fill=dark)  # hem
    g = fit(outlined_text(d, None, str(number), 120, kit["number"], kit["outline"], 5), w - 18, 74)
    paste_center(im, g, cx, y + 40 + g.height / 2)
    # back: collar band, name bar, number
    x, y, w, h = RECTS["T_B"]
    cx = x + w / 2
    d.rectangle([x + 34, y, x + w - 35, y + 3], fill=T1)
    d.rectangle([x + 34, y + 4, x + w - 35, y + 5], fill=T2)
    if name.strip():  # opponents' generic jerseys have no name bar
        n = fit(outlined_text(d, None, name.upper(), 26, kit["number"], kit["outline"], 2, font=FONT_NAME), w - 20, 15)
        paste_center(im, n, cx, y + 15)
    d.rectangle([x, y + h - 8, x + w - 1, y + h - 1], fill=dark)
    g = fit(outlined_text(d, None, str(number), 120, kit["number"], kit["outline"], 5), w - 18, 80)
    paste_center(im, g, cx, y + 26 + g.height / 2)
    # fabric shading last, over everything printed on the cloth
    for i, k in enumerate(("T_F", "T_B", "T_L", "T_R")):
        shade(im, RECTS[k], 4 if k in ("T_F", "T_B") else 2, seed=i)
    for i, k in enumerate(ARM_SIDES):
        x, y, w, h = RECTS[k]
        shade(im, (x, y, w, sleeve + 1), 1, seed=10 + i)
    return im


def pants(kit):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    P = c(kit["pants"])
    for k in ("T_F", "T_L", "T_R", "T_B", "T_D"):
        d.rectangle(box(RECTS[k]), fill=P)
    # belt with loops and a buckle on the front
    for k in ("T_F", "T_L", "T_R", "T_B"):
        x, y, w, h = RECTS[k]
        d.rectangle([x, y + h - 16, x + w - 1, y + h - 1], fill=c(kit["socks"]))
        for lx in range(x + 10, x + w, 28):
            d.rectangle([lx, y + h - 18, lx + 3, y + h - 1], fill=P)
    x, y, w, h = RECTS["T_F"]
    d.rectangle([x + w / 2 - 9, y + h - 15, x + w / 2 + 9, y + h - 2], outline=(200, 200, 200, 255), width=3)
    knee, band1, band2, shoe = 66, 84, 96, 108
    for k in ARM_SIDES + ["RA_U", "LA_U"]:
        x, y, w, h = RECTS[k]
        if k.endswith("_U"):
            d.rectangle(box(RECTS[k]), fill=P)
            continue
        d.rectangle([x, y, x + w - 1, y + knee], fill=P)
        d.rectangle([x, y + knee, x + w - 1, y + shoe], fill=c(kit["socks"]))
        d.rectangle([x, y + band1, x + w - 1, y + band1 + 4], fill=c(kit["sock_band"]))
        d.rectangle([x, y + band2, x + w - 1, y + band2 + 4], fill=c(kit["sock_band"]))
        d.rectangle([x, y + shoe, x + w - 1, y + h - 1], fill=c(kit["shoe"]))
        d.rectangle([x, y + h - 5, x + w - 1, y + h - 1], fill=(30, 30, 30, 255))  # sole
    # laces on the front of each cleat
    for k in ("RA_F", "LA_F"):
        x, y, w, h = RECTS[k]
        for ly in range(y + shoe + 3, y + h - 6, 4):
            d.line([(x + w / 2 - 8, ly), (x + w / 2 + 8, ly)], fill=(60, 60, 60, 255), width=1)
    # side stripes down the OUTER face of each leg
    for k in ("RA_R", "LA_L"):
        x, y, w, h = RECTS[k]
        cx = x + w // 2
        d.rectangle([cx - 10, y, cx + 9, y + knee], fill=c(kit["pants_stripe"]))
        d.rectangle([cx - 5, y, cx + 4, y + knee], fill=c(kit["pants_stripe2"]))
    for k in ("RA_D", "LA_D"):
        d.rectangle(box(RECTS[k]), fill=(30, 30, 30, 255))
    for i, k in enumerate(("T_F", "T_B", "T_L", "T_R")):
        shade(im, RECTS[k], 2, seed=20 + i)
    for i, k in enumerate(ARM_SIDES):
        x, y, w, h = RECTS[k]
        shade(im, (x, y, w, knee), 2, light=False, seed=30 + i)
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("spec")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    spec = json.loads(Path(a.spec).read_text())
    for kid, kit in spec["kits"].items():
        pants(kit).save(out / f"pants_{kid}.png")
        print("wrote", out / f"pants_{kid}.png")
    for s in spec["shirts"]:
        kit = spec["kits"][s["kit"]]
        shirt(kit, s["number"], s["name"], kit.get("emblem")).save(out / f"shirt_{s['id']}.png")
        print("wrote", out / f"shirt_{s['id']}.png")


if __name__ == "__main__":
    main()
