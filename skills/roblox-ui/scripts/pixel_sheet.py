#!/usr/bin/env python3
"""pixel_sheet.py - hand-authored pixel art (text grids) -> packed sprite sheets
+ atlas + a Luau Sprites module + a labelled review sheet.

WHY (2026-11-25, Make Games to Get Rich): the user banned AI-generated icons and
asked for pixel art made BY HAND as pixel grids. A grid in a text file is
reviewable, diffable and exact; this tool turns those grids into what Roblox
needs: a few big sheets (one upload each, not one per icon), ImageRect offsets,
and a Luau module so UI code asks for a sprite by NAME and never types an
offset. Every source pixel is drawn as a `--scale` x `--scale` block, so the
sheet survives Roblox's texture filtering even before ResampleMode=Pixelated.

Source format (*.px, any number of files in --src):

    palette
    K #1a1c2c          one char -> colour; '.' is always transparent
    W #f4f4f4

    derive StarEmpty from Star Yk yg      recolour copy: char Y -> k, y -> g
    (palette 'X none' makes a char transparent - hidden accessories)

    sprite Studio sheet=icons
    ....KKKKKKKK....
    ...KWWWWWWWWK...   every row the same width; blank line ends the sprite

Extra PNGs (scenes drawn by a project script) can be packed too with
--png-dir: each file becomes a sprite named after its stem, in sheet "scenes"
unless the stem is "<sheet>__<name>".

Outputs in --out:
    <sheet>.png          packed sheets, max 1024x1024 each (Roblox's limit)
    atlas.json           {name: {sheet, x, y, w, h}} in sheet pixels
    review.png           every sprite, labelled, on a checkerboard (show a human)
    Sprites.luau         if --luau: rects + sheet ids read from --ids (json
                         {sheet: "rbxassetid://..."}); missing ids -> "" so a
                         missing upload is visible, never a wrong image.

Exit 1 on any malformed sprite (ragged rows, unknown palette char) - a typo in
a grid must fail loudly, not render a stray pixel.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

MAX = 1024


def parse_px(path: Path, palette: dict, sprites: dict) -> list[str]:
    errs = []
    lines = path.read_text(encoding="utf-8").splitlines()
    i = 0
    mode = None
    while i < len(lines):
        raw = lines[i].rstrip()
        line = raw.strip()
        i += 1
        if not line or line.startswith("#!") or line.startswith("//"):
            if mode == "palette" and not line:
                mode = None
            continue
        if line == "palette":
            mode = "palette"
            continue
        if mode == "palette":
            parts = line.split()
            if len(parts) < 2 or len(parts[0]) != 1 or not (parts[1].startswith("#") or parts[1] == "none"):
                errs.append(f"{path.name}:{i}: bad palette line {line!r}")
                continue
            if parts[1] == "none":
                palette[parts[0]] = (0, 0, 0, 0)
                continue
            h = parts[1].lstrip("#")
            palette[parts[0]] = (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)
            continue
        if line.startswith("sprite "):
            parts = line.split()
            name = parts[1]
            sheet = "icons"
            for p in parts[2:]:
                if p.startswith("sheet="):
                    sheet = p.split("=", 1)[1]
            rows = []
            while i < len(lines) and lines[i].strip():
                rows.append(lines[i].strip())
                i += 1
            if not rows:
                errs.append(f"{path.name}: sprite {name} has no rows")
                continue
            w = len(rows[0])
            for r, row in enumerate(rows):
                if len(row) != w:
                    errs.append(f"{path.name}: sprite {name} row {r} is {len(row)} wide, expected {w}")
            if name in sprites:
                errs.append(f"{path.name}: sprite {name} defined twice")
            sprites[name] = {"sheet": sheet, "rows": rows, "file": path.name}
            continue
        if line.startswith("derive "):
            # derive NAME from BASE [sheet=x] ab cd ...  (recolour: char a -> b)
            parts = line.split()
            if len(parts) < 4 or parts[2] != "from":
                errs.append(f"{path.name}:{i}: bad derive line {line!r}")
                continue
            sheet = None
            swaps = {}
            for p in parts[4:]:
                if p.startswith("sheet="):
                    sheet = p.split("=", 1)[1]
                elif len(p) == 2:
                    swaps[p[0]] = p[1]
                else:
                    errs.append(f"{path.name}:{i}: bad swap {p!r}")
            sprites.setdefault("__derive__", []).append((parts[1], parts[3], swaps, sheet, path.name))
            continue
        errs.append(f"{path.name}:{i}: unexpected line {line!r}")
    return errs


def render(rows: list[str], palette: dict, name: str, errs: list) -> Image.Image:
    h, w = len(rows), len(rows[0])
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == ".":
                continue
            if ch not in palette:
                errs.append(f"sprite {name}: unknown palette char {ch!r} at {x},{y}")
                continue
            px[x, y] = palette[ch]
    return img


def pack(items: list[tuple[str, Image.Image]], scale: int, gutter: int):
    """Shelf packing, tallest first. Returns [(sheet_img, {name: rect})]."""
    items = sorted(items, key=lambda t: (-t[1].height, -t[1].width, t[0]))
    sheets = []
    cur = None
    x = y = shelf = 0
    rects = {}

    def new_sheet():
        return Image.new("RGBA", (MAX, MAX), (0, 0, 0, 0))

    for name, img in items:
        w, h = img.width * scale, img.height * scale
        if w > MAX or h > MAX:
            raise SystemExit(f"sprite {name} is {w}x{h} at scale {scale}, over {MAX}")
        if cur is None:
            cur, x, y, shelf, rects = new_sheet(), 0, 0, 0, {}
        if x + w > MAX:
            x, y, shelf = 0, y + shelf + gutter, 0
        if y + h > MAX:
            sheets.append((cur, rects))
            cur, x, y, shelf, rects = new_sheet(), 0, 0, 0, {}
        cur.paste(img.resize((w, h), Image.NEAREST), (x, y))
        rects[name] = (x, y, w, h)
        x += w + gutter
        shelf = max(shelf, h)
    if cur is not None:
        sheets.append((cur, rects))
    out = []
    for img, r in sheets:
        bw = max(rx + rw for rx, _, rw, _ in r.values())
        bh = max(ry + rh for _, ry, _, rh in r.values())
        out.append((img.crop((0, 0, bw, bh)), r))
    return out


def review(all_imgs: dict, path: Path, cell: int = 96):
    names = sorted(all_imgs)
    cols = 10
    rows = (len(names) + cols - 1) // cols
    W, H = cols * cell, rows * (cell + 14)
    out = Image.new("RGBA", (W, H), (40, 40, 48, 255))
    d = ImageDraw.Draw(out)
    for k, n in enumerate(names):
        cx, cy = (k % cols) * cell, (k // cols) * (cell + 14)
        for yy in range(0, cell, 8):
            for xx in range(0, cell, 8):
                if (xx // 8 + yy // 8) % 2:
                    d.rectangle([cx + xx, cy + yy, cx + xx + 7, cy + yy + 7], fill=(58, 58, 68, 255))
        img = all_imgs[n]
        s = max(1, min((cell - 8) // img.width, (cell - 8) // img.height))
        big = img.resize((img.width * s, img.height * s), Image.NEAREST)
        if big.width > cell - 4 or big.height > cell - 4:
            big.thumbnail((cell - 4, cell - 4), Image.NEAREST)
        out.alpha_composite(big, (cx + (cell - big.width) // 2, cy + (cell - big.height) // 2))
        d.text((cx + 3, cy + cell + 1), n[:16], fill=(230, 230, 230, 255))
    out.save(path)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", required=True, help="folder of *.px grid files")
    ap.add_argument("--png-dir", help="folder of extra PNG sprites (scenes)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--scale", type=int, default=4)
    ap.add_argument("--gutter", type=int, default=4)
    ap.add_argument("--scene-scale", type=int, default=2, help="scale for PNG scenes (sheet scenes*)")
    ap.add_argument("--luau", help="write a Sprites.luau module here")
    ap.add_argument("--ids", help="json {sheet: rbxassetid} from the upload")
    a = ap.parse_args()

    palette = {}
    sprites = {}
    errs = []
    src = Path(a.src)
    for f in sorted(src.glob("*.px")):
        errs += parse_px(f, palette, sprites)
    for name, base, swaps, sheet, fname in sprites.pop("__derive__", []):
        if base not in sprites:
            errs.append(f"{fname}: derive {name} from unknown {base}")
            continue
        b = sprites[base]
        rows = ["".join(swaps.get(c, c) for c in row) for row in b["rows"]]
        if name in sprites:
            errs.append(f"{fname}: sprite {name} defined twice")
        sprites[name] = {"sheet": sheet or b["sheet"], "rows": rows, "file": fname}
    imgs = {}
    for name, s in sprites.items():
        imgs[name] = (s["sheet"], render(s["rows"], palette, name, errs))
    if a.png_dir:
        for f in sorted(Path(a.png_dir).glob("*.png")):
            stem = f.stem
            sheet, name = stem.split("__", 1) if "__" in stem else ("scenes", stem)
            if name in imgs:
                errs.append(f"png {f.name}: name {name} already used")
            imgs[name] = (sheet, Image.open(f).convert("RGBA"))
    if errs:
        print("FAIL")
        for e in errs:
            print("  " + e)
        return 1

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    by_sheet: dict = {}
    for name, (sheet, img) in imgs.items():
        by_sheet.setdefault(sheet, []).append((name, img))
    atlas = {}
    sheet_files = []
    for sheet, items in sorted(by_sheet.items()):
        # scenes are drawn at their final pixel size by a script: scale 1 + their own
        # "hd*" sheets are drawn at a finer pixel size already (HD wallpapers): scale 1
        sc = 1 if sheet.startswith("hd") else a.scene_scale if sheet.startswith("scenes") else a.scale
        packed = pack(items, sc, a.gutter)
        for k, (img, rects) in enumerate(packed):
            sname = sheet if k == 0 else f"{sheet}{k + 1}"
            img.save(out / f"{sname}.png")
            sheet_files.append(sname)
            for n, (x, y, w, h) in rects.items():
                atlas[n] = {"sheet": sname, "x": x, "y": y, "w": w, "h": h}
    (out / "atlas.json").write_text(json.dumps(atlas, indent=1, sort_keys=True))
    review({n: im for n, (_, im) in imgs.items()}, out / "review.png")

    if a.luau:
        ids = json.loads(Path(a.ids).read_text()) if a.ids and Path(a.ids).exists() else {}
        lines = [
            "-- Sprites - GENERATED by roblox-ui/scripts/pixel_sheet.py. Do not edit.",
            "-- Source: hand-authored pixel grids (assets/pixel/*.px). Re-run the tool.",
            "local S = {}",
            "S.Sheets = {",
        ]
        missing = []
        for sname in sheet_files:
            sid = ids.get(sname, "")
            if not sid:
                missing.append(sname)
            lines.append(f'\t["{sname}"] = "{sid}",')
        lines += ["}", "S.Rects = {"]
        for n in sorted(atlas):
            r = atlas[n]
            lines.append(f'\t["{n}"] = {{ "{r["sheet"]}", {r["x"]}, {r["y"]}, {r["w"]}, {r["h"]} }},')
        lines += ["}", "return S", ""]
        Path(a.luau).write_text("\n".join(lines))
        if missing:
            print(f"  note  no asset id yet for sheets: {', '.join(missing)}")
    print(f"PASS  {len(atlas)} sprites, sheets: {', '.join(sheet_files)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
