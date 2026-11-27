"""Strip baked-in drop shadows, ground discs and pedestals from cut-out icons.

    python3 deshadow.py <icons_dir> [--only a,b] [--sat 0.16] [--min 45] [--max 232]

Image models paint a soft grey shadow or a grey disc under a "3D" icon even when
the prompt says "no drop shadow". icon_cutout.py keeps it (the flood fill stops
where the shadow starts, because a shadow is not the backdrop colour), and on a
dark panel it reads as a muddy halo. roblox-ui adds its own consistent shadow, so
the generated one has to go.

HOW: grey = low saturation and mid value. A grey region is removed only if it
TOUCHES the transparent outside. The icon style has a thick dark outline, which is
too dark to count as grey, so the removal stops at the outline - grey parts INSIDE
an icon (a metal band, a lens) survive. Pure-black art (silhouettes) and white
highlights are outside the value window and are never touched.

Prints, per icon, the share of its visible pixels removed. Over ~35% means the
"shadow" was probably part of the object: LOOK at it, and reroll rather than keep.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage


def deshadow(path: Path, sat_max: float, vmin: int, vmax: int) -> float:
    im = np.array(Image.open(path).convert("RGBA")).astype(np.float32)
    rgb, a = im[..., :3], im[..., 3]
    mx, mn = rgb.max(axis=2), rgb.min(axis=2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
    grey = (a > 0) & (sat < sat_max) & (mx > vmin) & (mx < vmax)
    outside = a < 8
    labels, n = ndimage.label(grey)
    if n == 0:
        return 0.0
    touching = np.unique(labels[ndimage.binary_dilation(outside, iterations=2) & grey])
    kill = np.isin(labels, touching[touching > 0])
    # feather one pixel so the cut edge is not a hard stair
    soft = ndimage.binary_dilation(kill, iterations=1) & ~kill & (a > 0)
    before = (a > 0).sum()
    im[kill, 3] = 0
    im[soft, 3] *= 0.5
    Image.fromarray(im.astype(np.uint8), "RGBA").save(path)
    return float(kill.sum()) / max(1, before)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--only")
    ap.add_argument("--sat", type=float, default=0.16)
    ap.add_argument("--min", type=int, default=45)
    ap.add_argument("--max", type=int, default=232)
    a = ap.parse_args()
    wanted = set(a.only.split(",")) if a.only else None
    for p in sorted(Path(a.dir).glob("*.png")):
        if wanted and p.stem not in wanted:
            continue
        share = deshadow(p, a.sat, a.min, a.max)
        flag = "  <- LOOK: large share removed" if share > 0.35 else ""
        print(f"  {p.stem:<12} removed {share:6.1%}{flag}")


if __name__ == "__main__":
    main()
