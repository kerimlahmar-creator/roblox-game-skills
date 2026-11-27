"""Put reference images and built mockups side by side on one sheet.

    python compare.py --refs ref1.png ref2.png --built Shop.png Hud.png --out compare.png

Refs go on the top row, builds on the bottom, each scaled to the same height.
This is the LEARN loop's one look: judge the match on one image, not by
re-opening each file (every image re-sends on later turns).
"""

from __future__ import annotations

import argparse

from PIL import Image, ImageDraw

H = 360
GAP = 16


def row(paths):
    imgs = []
    for p in paths:
        im = Image.open(p).convert("RGB")
        imgs.append(im.resize((max(1, round(im.width * H / im.height)), H)))
    return imgs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refs", nargs="+", required=True)
    ap.add_argument("--built", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    rows = [row(a.refs), row(a.built)]
    width = max(sum(i.width for i in r) + GAP * (len(r) + 1) for r in rows)
    sheet = Image.new("RGB", (width, H * 2 + GAP * 3 + 40), "#1E1E24")
    d = ImageDraw.Draw(sheet)
    for ri, (title, r) in enumerate(zip(("REFERENCE", "BUILT IN LEARNED STYLE"), rows)):
        y = GAP + ri * (H + GAP + 20)
        d.text((GAP, y), title, fill="#FFFFFF")
        x = GAP
        for im in r:
            sheet.paste(im, (x, y + 16))
            x += im.width + GAP
    sheet.save(a.out)
    print(a.out)


if __name__ == "__main__":
    main()
