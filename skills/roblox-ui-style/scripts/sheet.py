"""Contact sheet of extracted frames, each stamped with its timestamp.

    python3 sheet.py <framesdir> out.png [--cols 10] [--crop x0,y0,x1,y1] [--every 1] [--from t0] [--to t1]

--crop is in the FRAME's pixels. Look at one sheet instead of opening frames one by one.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("out")
    ap.add_argument("--cols", type=int, default=10)
    ap.add_argument("--crop")
    ap.add_argument("--every", type=int, default=1)
    ap.add_argument("--from", dest="t0", type=float, default=0)
    ap.add_argument("--to", dest="t1", type=float, default=1e9)
    ap.add_argument("--max", type=int, default=2000)
    a = ap.parse_args()

    d = Path(a.dir)
    frames = [f for f in json.loads((d / "frames.json").read_text())
              if a.t0 <= f["t"] <= a.t1][:: a.every]
    box = [int(v) for v in a.crop.split(",")] if a.crop else None
    ims = []
    for f in frames:
        im = Image.open(d / f["file"]).convert("RGB")
        ims.append(im.crop(box) if box else im)
    w, h = ims[0].size
    rows = (len(ims) + a.cols - 1) // a.cols
    sheet = Image.new("RGB", (w * a.cols, h * rows), "#000000")
    draw = ImageDraw.Draw(sheet)
    for k, (im, f) in enumerate(zip(ims, frames)):
        x, y = (k % a.cols) * w, (k // a.cols) * h
        sheet.paste(im, (x, y))
        draw.rectangle([x, y, x + 46, y + 12], fill="#000000")
        draw.text((x + 2, y), f"{f['t']:.3f}", fill="#FFFF00")
    sheet.thumbnail((a.max, a.max))
    sheet.save(a.out)
    print(a.out, sheet.size, len(ims), "frames")


if __name__ == "__main__":
    main()
