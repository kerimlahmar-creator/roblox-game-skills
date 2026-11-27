#!/usr/bin/env python3
"""Read the skin colour baked into a fade/taper hair texture.

Why (2026-11-04, Football Dynasty): drop-fade and taper hairs paint the faded
sides as SKIN inside the hair texture. If the avatar's skin differs, a hard
line shows where the hair ends; the user asked for the skin to match "the
bottom colour of the fade". This finds the dominant warm, skin-like colour in
the texture (which is the painted scalp/fade) and prints it, so the avatar's
body colours can be set to it.

Get the texture: the hair Handle's TextureID (MeshPart) or SpecialMesh.TextureId,
then curl -sL "https://assetdelivery.roblox.com/v1/asset/?id=<id>" | gunzip > hair.png
(some textures are not gzipped; then save the bytes as-is).

Prints `PASS skin=R,G,B share=..` or `LOOK - no fade skin in this texture`
(a plain hair with no painted skin; keep the player's own skin tone).
"""
import argparse
import colorsys
from collections import Counter

from PIL import Image


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("texture")
    ap.add_argument("--min-share", type=float, default=0.05, help="fraction of opaque pixels the skin colour must cover")
    a = ap.parse_args()
    im = Image.open(a.texture).convert("RGBA")
    opaque, skin = 0, Counter()
    for r, g, b, al in im.getdata():
        if al < 200:
            continue
        opaque += 1
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        if h <= 0.12 and 0.2 < s < 0.85 and v > 0.22:
            skin[(r, g, b)] += 1
    if not skin:
        raise SystemExit("LOOK - no fade skin in this texture")
    (r, g, b), n = skin.most_common(1)[0]
    share = n / max(1, opaque)
    if share < a.min_share:
        raise SystemExit(f"LOOK - no fade skin in this texture (top skin-like colour covers {share:.1%})")
    print(f"PASS skin={r},{g},{b} share={share:.1%}")


if __name__ == "__main__":
    main()
