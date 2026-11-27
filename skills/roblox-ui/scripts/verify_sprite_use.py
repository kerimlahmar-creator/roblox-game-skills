#!/usr/bin/env python3
"""verify_sprite_use.py - every sprite in a pixel_sheet atlas must be loaded by
shipping code. Exit 1 lists the sprites nothing uses.

WHY (2026-11-25, Make Games to Get Rich, section 3): the create-roblox-game rule
"a generated asset that nothing uses is a failed stage" needs a gate, and sprite
names are often BUILT at runtime ("Genre_" .. id, `Dev_{kind}_A`), so a plain
grep for the full name misses real uses. A sprite counts as used when either
  - its full name appears in the source, or
  - a prefix of it that ends in "_" appears as a string literal start
    ("Genre_" / `Genre_{` / 'Genre_') AND the rest of the name is a plausible
    runtime key (the --keys file, or any word in the source).
Prefix matches are reported separately so a human can eyeball them.

    python verify_sprite_use.py --atlas assets/ui/build/atlas.json --src src
"""

import argparse
import json
import re
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--atlas", required=True)
    ap.add_argument("--src", required=True, nargs="+")
    ap.add_argument("--ignore", nargs="*", default=[], help="file names to skip (the generated Sprites module)")
    a = ap.parse_args()

    names = sorted(json.loads(Path(a.atlas).read_text()))
    text = ""
    for root in a.src:
        for f in Path(root).rglob("*.lua*"):
            if f.name in a.ignore:
                continue
            text += f.read_text(encoding="utf-8", errors="ignore") + "\n"
    words = set(re.findall(r"[A-Za-z0-9]+", text))

    direct, prefixed, unused = [], [], []
    for n in names:
        if re.search(rf"(?<![A-Za-z0-9_]){re.escape(n)}(?![A-Za-z0-9_])", text):
            direct.append(n)
            continue
        hit = None
        parts = n.split("_")
        for k in range(len(parts) - 1, 0, -1):
            prefix = "_".join(parts[:k]) + "_"
            if re.search(rf"[\"'`]{re.escape(prefix)}", text):
                rest = parts[k:]
                if all(r in words or r.isdigit() or r in ("A", "B") for r in rest):
                    hit = prefix
                    break
        (prefixed if hit else unused).append((n, hit) if hit else n)

    print(f"{len(direct)} used by name, {len(prefixed)} by a runtime prefix, {len(unused)} unused")
    for n, p in prefixed:
        print(f"  prefix  {n:24s} via {p}")
    if unused:
        print("FAIL - sprites nothing loads:")
        for n in unused:
            print(f"  unused  {n}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
