"""The golden pages: this style's proof, built from kit.py for EVERY device.

    python3 golden.py [--icons DIR]   # golden/<Page>_<device>.json/.png, golden.png, golden_<device>.png

Rebuild one page per kind the references showed, in PC proportions; kit.py sizes it
for each device and every variant must pass its own verify_ui profile. See
styles/raise-animals/golden.py for a full example (HUD, windows, cards).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_DIR))
from kit import *  # noqa: E402,F401,F403

UI = Path.home() / ".claude/skills/roblox-ui/scripts"
OUT = _DIR / "golden"


def shop():
    return page("Shop", [window("SHOP", 600, 420, "blue")])


PAGES = [shop]


def sheet(pngs, out, cols=3):
    from PIL import Image
    imgs = [Image.open(p).convert("RGB") for p in pngs]
    w, h = imgs[0].size
    s = Image.new("RGB", (w * cols, h * ((len(imgs) + cols - 1) // cols)), "#000000")
    for i, im in enumerate(imgs):
        s.paste(im, ((i % cols) * w, (i // cols) * h))
    s.save(out)


def main():
    icons = sys.argv[sys.argv.index("--icons") + 1] if "--icons" in sys.argv else None
    OUT.mkdir(exist_ok=True)
    fails = 0
    for device in DEVICE_NAMES:
        use_device(device)
        pngs = []
        for make in PAGES:
            spec = make()
            path = OUT / f"{spec['name']}.json"
            path.write_text(json.dumps(spec, indent=1), encoding="utf-8")
            cmd = [sys.executable, UI / "ui_build.py", path, "--out", OUT, "--png"]
            if icons:
                cmd += ["--icons", icons]
            subprocess.run(cmd, check=True, capture_output=True)
            r = subprocess.run([sys.executable, UI / "verify_ui.py", path], capture_output=True, text=True)
            fails += r.returncode != 0
            print("\n".join(l for l in r.stdout.splitlines() if "[fail" in l or "[warn" in l))
            pngs.append(OUT / f"{spec['name']}.png")
        sheet(pngs, _DIR / ("golden.png" if device == "pc" else f"golden_{device}.png"))
    print(f"{_DIR / 'golden.png'}  ({fails} page(s) failing verify)")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
