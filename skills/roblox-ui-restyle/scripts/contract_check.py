"""The name contract: the restyled UI must still have everything the game's scripts look up.

    python3 contract_check.py inventory.json ui/build [--device pc]

For every name the game's scripts reference (inventory "names") that existed in the OLD
UI tree, checks the NEW build (build/*_<device>.model.json) has an instance of that
name, and that its class is compatible: a script that sets .Text needs a text class, one
that sets .Image an image class, .CurrentCamera a ViewportFrame, .CanvasSize a
ScrollingFrame. ScreenGuis count under their plain page name (Shop_pc -> Shop; the
shipped UIController renames the player's variant).

Exit 1 on any missing or incompatible name. Fix the PLAN (names / slot.image /
grid.names.art_class / row.container / close / hud.name), never the game's scripts,
unless the user asked for script changes.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TEXT = {"TextLabel", "TextButton", "TextBox"}
IMAGE = {"ImageLabel", "ImageButton"}
BUTTON = {"TextButton", "ImageButton"}
FAMILY = {
    "TextLabel": TEXT, "TextButton": TEXT | BUTTON, "TextBox": {"TextBox"}, "ImageLabel": IMAGE,
    "ImageButton": IMAGE | BUTTON, "ViewportFrame": {"ViewportFrame"}, "ScrollingFrame": {"ScrollingFrame"},
    "ScreenGui": {"ScreenGui"},
}
# a Frame is used for position/visibility: any GuiObject container will do
CONTAINERS = {"Frame", "CanvasGroup", "ScrollingFrame", "TextButton", "ImageButton", "ImageLabel", "TextLabel"}


def old_classes(inv):
    out = {}

    def walk(n):
        out.setdefault(n["name"], set()).add(n["class"])
        for c in n.get("children", []):
            walk(c)
    for g in inv["guis"]:
        walk(g)
    return out


def new_classes(build, device):
    out = {}

    def walk(n):
        name = n.get("name")
        if name:
            out.setdefault(name, set()).add(n["className"])
        for c in n.get("children", []):
            walk(c)
    for f in build.glob(f"*_{device}.model.json"):
        d = json.loads(f.read_text())
        out.setdefault(re.sub(rf"_{device}$", "", d.get("name") or f.name.replace(".model.json", "")), set()).add("ScreenGui")
        walk(d)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inventory")
    ap.add_argument("build")
    ap.add_argument("--device", default="pc")
    a = ap.parse_args()
    inv = json.loads(Path(a.inventory).read_text())
    old, new = old_classes(inv), new_classes(Path(a.build), a.device)
    bad = 0
    used = [n for n in inv.get("names", {}) if n in old]
    for name in sorted(used):
        was = old[name]
        if name not in new:
            print(f"MISSING  {name:20s} (was {'/'.join(sorted(was))})")
            bad += 1
            continue
        now = new[name]
        ok = any((now & FAMILY[c]) if c in FAMILY else (now & CONTAINERS) for c in was)
        if not ok:
            print(f"CLASS    {name:20s} was {'/'.join(sorted(was))}, now {'/'.join(sorted(now))}")
            bad += 1
    print(f"name contract: {len(used)} script-referenced UI names, {bad} broken -> {'PASS' if not bad else 'FAIL'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
