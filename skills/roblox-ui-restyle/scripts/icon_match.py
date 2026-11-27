"""Pick an icon for every button / item in a restyle plan, from the skill's icon library.

    python3 icon_match.py suggest "Rebirth" "Pets" "Daily Spin"          # best icon per word
    python3 icon_match.py plan plan.json                                 # every icon the plan names: ok / missing
    python3 icon_match.py install plan.json --style raise-animals        # copy missing ones into the style
    python3 icon_match.py upload-list plan.json --style raise-animals    # which still need a Roblox asset id

The library is gvesster's Free Icon Pack v3.1 (icon-library/gvesster, outlined variants
only; LICENSE.txt: free for commercial games, do not resell or claim as your own, the
files themselves are never edited). An icon's key in a plan is any name you like
("rebirth", "pets"); `install` copies the matched PNG into the style's icons/ folder
under that key, which is what ui_build.py and the style's icon_ids.json use.

A variant whose own dark outline measures 0 is skipped: the pack's "Green Upgrade 1st
Outline" has no outline at all, and the style's black outline wrapped around a slanted
3D arrow looked wrong next to every other icon (user, 2026-10-24).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "icon-library"
STYLES = Path.home() / ".claude/skills/roblox-ui-style/styles"

# word in a button/page/item name -> library item(s), best first
SYNONYMS = {
    "shop": ["Shopping Cart", "Shopping Bag"], "store": ["Shopping Bag", "Shopping Cart"],
    "market": ["Shopping Cart"], "buy": ["Shopping Cart"], "sell": ["Cash", "Coin"],
    "cash": ["Cash"], "money": ["Cash"], "coins": ["Coin"], "coin": ["Coin"], "gems": ["Diamond"],
    "gem": ["Diamond"], "diamond": ["Diamond"], "crystal": ["Crystal"], "robux": ["Robux"],
    "gamepass": ["Premium"], "premium": ["Premium"], "vip": ["VIP"], "ticket": ["Ticket"],
    "rebirth": ["Rebirth and Auto Open"], "prestige": ["Rebirth and Auto Open"],
    "auto": ["Rebirth and Auto Open"], "upgrade": ["Upgrade"], "upgrades": ["Upgrade"],
    "settings": ["Settings"], "options": ["Settings"], "codes": ["Codes"], "code": ["Codes"],
    "trade": ["Trade"], "trading": ["Trade"], "pets": ["Paw"], "pet": ["Paw"], "animals": ["Paw"],
    "zoo": ["Paw"], "index": ["Book"], "collection": ["Book"], "dex": ["Book"],
    "inventory": ["Backpack"], "backpack": ["Backpack"], "bag": ["Backpack"], "items": ["Box"],
    "quests": ["Target", "Scroll"], "quest": ["Target"], "missions": ["Target"], "tasks": ["Scroll"],
    "daily": ["Calendar", "Gift"], "rewards": ["Gift"], "reward": ["Gift"], "gift": ["Gift"],
    "free": ["Gift"], "spin": ["Wheel"], "wheel": ["Wheel"], "luck": ["Clover"], "lucky": ["Clover"],
    "eggs": ["Egg"], "egg": ["Egg"], "hatch": ["Cracked Egg"], "crate": ["Chest"], "chest": ["Chest"],
    "case": ["Chest"], "boost": ["Lighting", "Potion"], "boosts": ["Potion"], "potion": ["Potion"],
    "speed": ["Lighting", "Shoe"], "run": ["Shoe"], "power": ["Arm"], "strength": ["Arm"],
    "train": ["Arm"], "weapons": ["Sword"], "sword": ["Sword"], "fight": ["Sword"], "battle": ["Sword"],
    "defense": ["Shield"], "shield": ["Shield"], "map": ["Location Pin"], "teleport": ["Teleporter"],
    "travel": ["Teleporter"], "worlds": ["Planet"], "world": ["Planet"], "zones": ["Planet"],
    "friends": ["Friend"], "invite": ["Add Player"], "players": ["4 Players"], "profile": ["Player"],
    "leaderboard": ["Trophy"], "top": ["Trophy"], "achievements": ["Medal"], "badges": ["Medal"],
    "stats": ["Stats"], "music": ["Music ON"], "sound": ["Sound ON"], "chat": ["Chat"],
    "home": ["House"], "base": ["House"], "plot": ["House"], "build": ["Hammer"], "tools": ["Hammer"],
    "dig": ["Shovel"], "mine": ["Axe"], "chop": ["Axe"], "fish": ["Bait (Fishing)"], "farm": ["Wheat"],
    "food": ["Carrot"], "feed": ["Carrot"], "help": ["Question Mark"], "info": ["Info"],
    "news": ["Newspaper"], "updates": ["Newspaper"], "save": ["Save"], "delete": ["Trash Can"],
    "trash": ["Trash Can"], "lock": ["Lock"], "unlock": ["Lock"], "key": ["Key"], "keys": ["Key"],
    "magnet": ["Magnet"], "fire": ["Fire"], "streak": ["Fire"], "time": ["Clock"], "timer": ["Clock"],
    "event": ["Star"], "events": ["Star"], "skills": ["Star"], "skill": ["Star"], "perks": ["Star"],
    "rank": ["Crown"], "king": ["Crown"], "crown": ["Crown"], "heart": ["Heart"], "like": ["Heart"],
    "love": ["Heart"], "health": ["Heart"], "rocket": ["Rocket"], "launch": ["Rocket"], "dice": ["Dice"],
    "roll": ["Dice"], "random": ["Dice"], "bomb": ["Bomb"], "trail": ["Trail"], "trails": ["Trail"],
    "aura": ["Aura"], "auras": ["Aura"], "hoverboard": ["Hoverboard"], "search": ["Magnifying Glass"],
    "close": ["X"], "ok": ["Checkmark"], "done": ["Checkmark"], "skip": ["Skip"], "warning": ["Warning"],
    "magic": ["Magical Teleport"], "scroll": ["Scroll"], "book": ["Book"], "cookie": ["Cookie"],
    "pizza": ["Pizza"], "burger": ["Burger"], "apple": ["Apple"], "banana": ["Banana"],
    "carrot": ["Carrot"], "wheat": ["Wheat"], "berries": ["Blueberry"], "strawberry": ["Strawberry"],
    "cat": ["Cat"], "dog": ["Dog"], "bunny": ["Bunny"], "clock": ["Clock"], "calendar": ["Calendar"],
    "medal": ["Medal"], "trophy": ["Trophy"], "box": ["Box"], "balloon": ["Balloon"], "torch": ["Torch"],
}
# variants with no outline of their own: never chosen (see module docstring)
BAD = {"green_upgrade_1st_outline", "golden_upgrade_1st_outline"}
TINTS = {"golden": 1, "gold": 1, "green": 2, "blue": 2, "red": 2, "purple": 2, "yellow": 2,
         "bronze": 3, "silver": 3, "diamond": 2, "white": 3, "hell": 3}


def catalog():
    f = LIB / "catalog.json"
    if not f.exists():
        sys.exit("no icon library yet: download gvesster's free icon pack (https://gvesster.itch.io/free-icon-pack) "
                 "and run scripts/setup_icons.py on it once")
    return json.loads(f.read_text())


SUFFIX = re.compile(r"(gui|ui|frame|menu|screen|page|panel|window|btn|button|tile|holder|main)$")


def words(text):
    """'ShopGui' -> ['shop'], 'DailySpinButton' -> ['daily', 'spin']: UI suffixes say nothing."""
    out = []
    for w in re.split(r"[^a-z0-9]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", text).lower()):
        w = SUFFIX.sub("", w) if w not in ("ui",) and len(w) > 3 else w
        if w and not SUFFIX.fullmatch(w):
            out.append(w)
    return out


def key_for(text):
    """A plan icon key from a name: 'ShopGui' -> 'shop', 'Daily Spin' -> 'daily_spin'."""
    return "_".join(words(text)) or re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def best(text, cat=None):
    """The library key for a button/page/item name, or None."""
    cat = cat or catalog()
    by_item = {}
    for k, v in cat.items():
        by_item.setdefault(v["item"].lower(), []).append(k)
    def rank(k, w):
        tint = 0 if not k.split("_")[0] in TINTS else TINTS[k.split("_")[0]]
        # the variant named after the word ("rebirth" in "Rebirth and Auto Open"), plain
        # 1st outline, then golden, then other tints, 2nd outline last
        return (w not in k, "2nd" in k, tint, k)
    # the LAST word is usually the noun ("Daily Spin" is a spin, "Pet Shop" a shop)
    for w in list(reversed(words(text))) + [text.lower()]:
        items = SYNONYMS.get(w, []) + [w.title(), w]
        for item in items:
            keys = [k for k in by_item.get(item.lower(), []) if k not in BAD]
            if keys:
                return sorted(keys, key=lambda k: rank(k, w))[0]
    return None


def plan_icons(plan):
    """Every icon key a plan uses, with the text it was chosen for."""
    out = {}

    def add(key, why):
        if key:
            out.setdefault(key, why)
    hud = plan.get("hud", {})
    for group in ("left_tiles", "right_tiles", "bars"):
        for t in hud.get(group, []):
            add(t.get("icon"), t.get("text") or t.get("name"))
    for c in hud.get("wallet", {}).get("currency", []):
        add(c.get("icon"), c.get("name"))
    for p in plan.get("pages", []):
        row = p.get("row") or {}
        add((row.get("slot") or {}).get("icon"), p["name"])
        for i in row.get("examples", []):
            add(i, i)
        add((p.get("empty") or {}).get("icon"), p["name"])
        for i in (p.get("grid") or {}).get("examples", []):
            add(i, i)
        for i in p.get("icons", []):
            add(i, i)
    return out


def style_dir(name):
    d = STYLES / name
    if not d.exists():
        sys.exit(f"no style '{name}' in {STYLES}")
    return d


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("suggest")
    s.add_argument("words", nargs="+")
    for name in ("plan", "install", "upload-list"):
        p = sub.add_parser(name)
        p.add_argument("plan")
        p.add_argument("--style", default="raise-animals")
        p.add_argument("--stage", default=None, help="upload-list: copy the files here (a folder your local server serves)")
    r = sub.add_parser("record", help="merge an upload_image result {url: rbxassetid://N} into icon_ids.json")
    r.add_argument("result")
    r.add_argument("--style", default="raise-animals")
    a = ap.parse_args()
    cat = catalog()
    if a.cmd == "record":
        sd = style_dir(a.style)
        ids_path = sd / "icon_ids.json"
        ids = json.loads(ids_path.read_text()) if ids_path.exists() else {}
        got = json.loads(Path(a.result).read_text())
        for url, asset in got.items():
            key = Path(url.split("?")[0]).stem
            ids[key] = int(str(asset).rsplit("/", 1)[-1])
            print(f"{key} = {ids[key]}")
        ids_path.write_text(json.dumps(ids, indent=1) + "\n")
        return 0
    if a.cmd == "suggest":
        for w in a.words:
            k = best(w, cat)
            print(f"{w:24s} -> {k or '(none: generate one, see SKILL.md Icons)'}")
        return 0
    plan = json.loads(Path(a.plan).read_text())
    sd = style_dir(a.style)
    ids = json.loads((sd / "icon_ids.json").read_text()) if (sd / "icon_ids.json").exists() else {}
    need = plan_icons(plan)
    missing = 0
    for key, why in sorted(need.items()):
        have = (sd / "icons" / f"{key}.png").exists()
        if a.cmd == "plan":
            print(f"{key:20s} {'ok' if have else 'MISSING':8s} {'id ' + str(ids[key]) if key in ids else 'no asset id':18s}"
                  f" suggested: {best(key, cat) or best(why, cat) or '-'}")
        elif a.cmd == "install" and not have:
            lib = best(key, cat) or best(why, cat)
            if not lib:
                print(f"{key}: nothing in the library - generate it (SKILL.md Icons)")
                missing += 1
                continue
            shutil.copy(LIB / cat[lib]["file"], sd / "icons" / f"{key}.png")
            print(f"{key} <- {cat[lib]['variant']}")
        elif a.cmd == "upload-list" and key not in ids:
            src = sd / "icons" / f"{key}.png"
            if a.stage:
                Path(a.stage).mkdir(parents=True, exist_ok=True)
                shutil.copy(src, Path(a.stage) / src.name)
            print(src)
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
