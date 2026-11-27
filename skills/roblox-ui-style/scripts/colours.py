"""Measure colours off a reference image, so a learned style is never eyeballed.

    python colours.py dominant ref.png [--k 12]            # the image's main colours
    python colours.py sample ref.png 120,40 300,210 ...    # exact pixels (median of 5x5)
    python colours.py region ref.png 100,30,400,90         # median colour of a box x0,y0,x1,y1
    python colours.py swatch palette.json out.png          # draw a theme palette as a sheet

Coordinates are in the ORIGINAL image's pixels. An image is shown to Claude scaled
down, so `info` prints the real size first - multiply what you saw by real/shown.

    python colours.py info ref.png

Pillow only, no numpy: this machine's python has none.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def hexs(rgb) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb[:3])


def load(path) -> Image.Image:
    return Image.open(path).convert("RGB")


def median(pixels):
    chans = list(zip(*pixels))
    return tuple(sorted(c)[len(c) // 2] for c in chans)


def cmd_info(path):
    img = load(path)
    print(json.dumps({"file": str(path), "width": img.width, "height": img.height}))


def cmd_dominant(path, k=12):
    img = load(path)
    img.thumbnail((400, 400))
    q = img.quantize(colors=k, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()
    counts = sorted(q.getcolors(), reverse=True)
    total = sum(c for c, _ in counts)
    out = []
    for c, idx in counts:
        rgb = pal[idx * 3: idx * 3 + 3]
        out.append({"hex": hexs(rgb), "share": round(c / total, 3)})
    print(json.dumps(out, indent=1))


def cmd_sample(path, points):
    img = load(path)
    out = []
    for p in points:
        x, y = (int(v) for v in p.split(","))
        px = [img.getpixel((min(max(x + dx, 0), img.width - 1), min(max(y + dy, 0), img.height - 1)))
              for dx in range(-2, 3) for dy in range(-2, 3)]
        out.append({"at": [x, y], "hex": hexs(median(px))})
    print(json.dumps(out, indent=1))


def cmd_region(path, box):
    img = load(path)
    x0, y0, x1, y1 = (int(v) for v in box.split(","))
    crop = img.crop((x0, y0, x1, y1))
    crop.thumbnail((120, 120))
    print(json.dumps({"box": [x0, y0, x1, y1], "hex": hexs(median(list(crop.getdata())))}))


def cmd_swatch(theme_path, out):
    theme = json.loads(Path(theme_path).read_text(encoding="utf-8"))
    pal = dict(theme.get("palette", theme))
    if "outline" in theme:
        pal["outline"] = theme["outline"]
    cell, cols = 150, 5
    rows = (len(pal) + cols - 1) // cols
    img = Image.new("RGB", (cell * cols, cell * rows), "#FFFFFF")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype(str(Path.home() / ".claude/skills/roblox-ui/references/fonts/FredokaOne-Regular.ttf"), 16)
    except OSError:
        font = ImageFont.load_default()
    for i, (name, hx) in enumerate(pal.items()):
        x, y = (i % cols) * cell, (i // cols) * cell
        d.rounded_rectangle((x + 8, y + 8, x + cell - 8, y + cell - 44), 14, fill=hx, outline="#222222", width=2)
        d.text((x + 10, y + cell - 40), name, fill="#222222", font=font)
        d.text((x + 10, y + cell - 22), hx, fill="#666666", font=font)
    img.save(out)
    print(out)


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    cmd, path, rest = argv[1], argv[2], argv[3:]
    if cmd == "info":
        cmd_info(path)
    elif cmd == "dominant":
        k = int(rest[rest.index("--k") + 1]) if "--k" in rest else 12
        cmd_dominant(path, k)
    elif cmd == "sample":
        cmd_sample(path, rest)
    elif cmd == "region":
        cmd_region(path, rest[0])
    elif cmd == "swatch":
        cmd_swatch(path, rest[0])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
