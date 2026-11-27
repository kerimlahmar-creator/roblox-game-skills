"""Manage the styles this skill has learned. A style is a folder under styles/.

    python style.py list                 # every learned style, * marks the active one
    python style.py new <name>           # scaffold styles/<name>/ from the template
    python style.py use <name>           # make <name> the active style
    python style.py active               # print the active style's folder (for scripts)
    python style.py show [<name>]        # print STYLE.md + theme path of a style

The active style is what "make me a shop" builds in when no style is named.
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

STYLES = Path(__file__).resolve().parent.parent / "styles"
ACTIVE = STYLES / "ACTIVE"


def learned():
    return sorted(p.name for p in STYLES.iterdir() if p.is_dir() and not p.name.startswith("_"))


def active():
    name = ACTIVE.read_text().strip() if ACTIVE.exists() else ""
    return name if (STYLES / name).is_dir() and name else None


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "list"
    arg = argv[2] if len(argv) > 2 else None
    if cmd == "list":
        cur = active()
        names = learned()
        if not names:
            print("no styles learned yet - run the LEARN workflow in SKILL.md")
        for n in names:
            status = ("verified: " + ", ".join(d for d, f in (("pc", "golden.png"), ("phone", "golden_phone.png"), ("console", "golden_console.png")) if (STYLES / n / f).exists())) if (STYLES / n / "golden.png").exists() else "UNVERIFIED (no golden.png)"
            print(f"{'*' if n == cur else ' '} {n}  [{status}]")
    elif cmd == "new":
        if not arg or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", arg):
            sys.exit("name must be kebab-case, e.g. raise-animals")
        dest = STYLES / arg
        if dest.exists():
            sys.exit(f"{dest} exists - edit it, or pick another name")
        shutil.copytree(STYLES / "_template", dest)
        if not active():
            ACTIVE.write_text(arg)
        print(dest)
    elif cmd == "use":
        if arg not in learned():
            sys.exit(f"unknown style {arg!r}; have: {', '.join(learned()) or 'none'}")
        ACTIVE.write_text(arg)
        print(f"active style: {arg}")
    elif cmd == "active":
        cur = active()
        if not cur:
            sys.exit("no active style")
        print(STYLES / cur)
    elif cmd == "show":
        name = arg or active()
        if not name or not (STYLES / name).is_dir():
            sys.exit("no such style")
        print(f"# folder: {STYLES / name}\n# theme:  {STYLES / name / 'theme.json'}\n")
        print((STYLES / name / "STYLE.md").read_text(encoding="utf-8"))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
