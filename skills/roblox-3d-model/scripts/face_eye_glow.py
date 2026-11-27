#!/usr/bin/env python3
"""Make an aura "glowing eyes" overlay for an existing CATALOG face texture.

Why (2026-11-04, Football Dynasty): the user wants catalog faces only (no
painted faces) but auras that glow in the eyes. A glow drawn by guesswork sat
under the eyes. This finds the eyes IN THE FACE'S OWN TEXTURE (the two largest
dark blobs of similar size in the upper 60%) and paints white discs exactly on
them plus a soft halo. Used as a second Decal on the same classic head, it
shares the face's UV, so it lands on the eyes; Decal.Color3 tints it to the
aura colour (and Transparency=1 hides it when there is no aura).

Get the face texture id from the face asset (InsertService:LoadAsset(faceId)
-> Decal.Texture), download it with
  curl -sL "https://assetdelivery.roblox.com/v1/asset/?id=<textureId>" | gunzip > face.png
then: face_eye_glow.py face.png --out glow.png
"""
import argparse

from PIL import Image, ImageDraw, ImageFilter


def find_eyes(im):
    im = im.convert("RGBA")
    W, H = im.size
    px = im.load()
    pts = [(x, y) for y in range(int(H * 0.6)) for x in range(W) if px[x, y][3] > 128 and sum(px[x, y][:3]) < 250]
    S, seen, blobs = set(pts), set(), []
    for p in pts:
        if p in seen:
            continue
        q, b = [p], []
        seen.add(p)
        while q:
            x, y = q.pop()
            b.append((x, y))
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (x + dx, y + dy)
                if n in S and n not in seen:
                    seen.add(n)
                    q.append(n)
        blobs.append(b)
    def stats(b):
        xs, ys = [p[0] for p in b], [p[1] for p in b]
        return (sum(xs) / len(xs) / W, sum(ys) / len(ys) / H, (max(xs) - min(xs) + 1) / W, (max(ys) - min(ys) + 1) / H, len(b))
    st = sorted((stats(b) for b in blobs), key=lambda s: -s[4])
    # the pair of large blobs with the most similar size and height = the eyes
    best = None
    for i in range(min(6, len(st))):
        for j in range(i + 1, min(6, len(st))):
            a, b = st[i], st[j]
            score = abs(a[4] - b[4]) / max(a[4], b[4]) + abs(a[1] - b[1]) * 4
            if abs(a[0] - b[0]) > 0.1 and (best is None or score < best[0]):
                best = (score, a, b)
    if not best:
        raise SystemExit("LOOK - could not find two eyes in this face")
    return sorted([best[1], best[2]], key=lambda s: s[0])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("face")
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--eyes", help="override 'cx,cy,r;cx,cy,r' in 0-1 face units, for detailed faces whose brows fool the detector (check with a composite first)")
    a = ap.parse_args()
    if a.eyes:
        eyes = []
        for e in a.eyes.split(";"):
            cx, cy, r = (float(v) for v in e.split(","))
            eyes.append((cx, cy, r * 2, r * 2, 0))
    else:
        eyes = find_eyes(Image.open(a.face))
    S = a.size
    halo = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    core = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    cd = ImageDraw.Draw(core)
    for cx, cy, w, h, _ in eyes:
        r = max(w, h) * S / 2
        hd.ellipse([cx * S - r * 2.2, cy * S - r * 2.2, cx * S + r * 2.2, cy * S + r * 2.2], fill=(255, 255, 255, 150))
        cd.ellipse([cx * S - r * 1.15, cy * S - r * 1.15, cx * S + r * 1.15, cy * S + r * 1.15], fill=(255, 255, 255, 255))
    out = halo.filter(ImageFilter.GaussianBlur(S / 40))
    out.alpha_composite(core)
    out.save(a.out)
    print("PASS eyes at", [(round(e[0], 3), round(e[1], 3)) for e in eyes], "->", a.out)


if __name__ == "__main__":
    main()
