"""One-time setup: fill the icon library and the style's icons from YOUR copy of the icon pack.

    python3 setup_icons.py "~/Downloads/Free Icon Pack v3.1 (Basic).zip"
    python3 setup_icons.py "~/Downloads/Free Icon Pack v3.1 (Basic)"        # or the unzipped folder

The icons are gvesster's Free Icon Pack (https://gvesster.itch.io/free-icon-pack, free).
Its licence lets you use the icons in your games, commercial ones included, but not share
the files themselves, so this repository ships without them: download the pack yourself
and run this once. It
  1. copies every OUTLINED 256px icon into icon-library/gvesster/ and writes
     icon-library/catalog.json (what icon_match.py searches), and
  2. restores the raise-animals style's icons that come from the pack (styles/raise-animals/
     pack_icons.json lists which file each one is) into styles/raise-animals/icons/.
Then upload the icons your plan uses (icon_match.py upload-list / record, see SKILL.md).
Nothing is edited: the files are copied as they are.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "icon-library"
STYLE = Path.home() / ".claude/skills/roblox-ui-style/styles/raise-animals"


def pack_root(arg: str, tmp: Path) -> Path:
    p = Path(arg).expanduser()
    if p.suffix == ".zip":
        with zipfile.ZipFile(p) as z:
            z.extractall(tmp)
        p = tmp
    # the folder that holds Animal/, Currency/, Main/ ...
    for cand in [p, *p.rglob("*")]:
        if cand.is_dir() and (cand / "Main").is_dir() and (cand / "Item").is_dir():
            return cand
    sys.exit(f"{arg}: no icon pack here (expected folders Main/, Item/, Currency/ ...)")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with tempfile.TemporaryDirectory() as t:
        src = pack_root(sys.argv[1], Path(t))
        dst = LIB / "gvesster"
        dst.mkdir(parents=True, exist_ok=True)
        cat = {}
        for f in sorted(src.rglob("*256px.png")):
            if "Outline" not in f.name:  # outlined variants only: the style adds its black outline round them
                continue
            rel = f.relative_to(src)
            variant = re.sub(r"\s*256px\.png$", "", f.name)
            key = re.sub(r"[^a-z0-9]+", "_", variant.lower()).strip("_")
            shutil.copy(f, dst / f"{key}.png")
            cat[key] = {"item": rel.parts[1], "folder": rel.parts[0], "variant": variant, "file": f"gvesster/{key}.png"}
        lic = next(src.rglob("License.txt"), None)
        if lic:
            shutil.copy(lic, dst / "LICENSE.txt")
        (LIB / "catalog.json").write_text(json.dumps(cat, indent=1))
        print(f"icon library: {len(cat)} icons from {len({v['item'] for v in cat.values()})} items")

        restored, missing = 0, []
        listing = STYLE / "pack_icons.json"
        if listing.exists():
            (STYLE / "icons").mkdir(exist_ok=True)
            for key, rel in json.loads(listing.read_text()).items():
                f = src / rel
                if f.exists():
                    shutil.copy(f, STYLE / "icons" / f"{key}.png")
                    restored += 1
                else:
                    missing.append(f"{key} ({rel})")
            print(f"raise-animals style: {restored} pack icons restored")
            if missing:
                print("not found in your pack copy (another version?):", ", ".join(missing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
