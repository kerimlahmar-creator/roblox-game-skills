"""The golden pages: raise-animals' proof, built from kit.py for EVERY device.

    python3 golden.py [--icons DIR]   # golden/<Page>_<device>.json/.png, golden.png, golden_<device>.png

Six pages laid out like the Raise Animals 2 screens they were learned from - HUD,
Index, Upgrade, Daily Rewards, Quests, Lasso odds - each built three times (pc,
phone, console) and each checked against its own device's verify_ui profile.
golden.png (the PC set, RA2's real proportions) is the style's visual memory;
golden_phone.png / golden_console.png show how the same pages adapt.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_DIR))
from kit import *  # noqa: E402,F401,F403
from kit import M  # noqa: E402

UI = Path.home() / ".claude/skills/roblox-ui/scripts"
OUT = _DIR / "golden"


def hud():
    phone = M["name"] == "phone"
    # A phone has to keep the whole menu above the thumbstick zone (bottom-left
    # 38% of the screen), so Store and Play share one row there instead of two.
    tile = 76 if phone else 74  # same as the game HUD
    gap = G(6)
    t = T(tile)
    menu_w = max(T(143), 2 * t + gap)
    bar_w = (menu_w - gap) / 2 if phone else menu_w
    bars = [hud_bar("Store", "Store", "hdrBlue", "basket", w=bar_w / M["u"], opens="Store"),
            hud_bar("Play", "Play", "cardOrange", "joystick", w=bar_w / M["u"], opens="Play")]
    bar_rows = ([{"type": "frame", "name": "Bars", "transparent": True, "size": [0, menu_w, 0, T(47)],
                  "layout": row_layout(gap), "children": bars}] if phone else bars)
    menu_h = len(bar_rows) * (T(47) + gap) + 2 * t + gap + (S(16) + gap if not phone else 0)
    stats_h = TH(22) * 2 + TH(38) + 2 * G(4)
    # RA2's menu starts ~31% down; on a TV the safe margins squeeze it, so it also
    # has to end 12px above the money stats.
    menu_top = M["my"] if phone else max(M["my"], min(int(0.31 * 720), 720 - M["mb"] - stats_h - 12 - menu_h))
    left = {"type": "frame", "name": "Menu", "transparent": True,
            "size": [0, menu_w, 0, menu_h],
            "pos": [0, M["mx"], 0, menu_top],
            "layout": row_layout(gap, "y"), "children": [
                *([{"type": "frame", "name": "PopRoom", "transparent": True,
                    "size": [0, menu_w, 0, S(16)]}] if not phone else []),
                *bar_rows,
                {"type": "frame", "name": "Tiles", "transparent": True,
                 "size": [0, menu_w, 0, 2 * t + gap], "layout": grid_layout([t, t], cols=2, gap=gap),
                 "children": [hud_tile("Upgrade", "Upgrade", "hdrGreen", "upgrade", side=tile, opens="Upgrade"),
                              hud_tile("Lasso", "Lasso", "cardTan", "lasso", side=tile, opens="Lasso"),
                              hud_tile("Skills", "Skills", "hdrPurple", "star", count="5", side=tile),
                              hud_tile("Index", "Index", "cardCrimson", "book", count="3", side=tile,
                                       opens="Index")]}]}
    right_cols = 2 if phone else 1
    right = {"type": "frame", "name": "Side", "transparent": True,
             "size": [0, right_cols * t + (right_cols - 1) * gap, 0, (4 // right_cols) * t + (4 // right_cols - 1) * gap],
             "pos": [1, -M["mx"], 0, max(232, int(0.31 * 720))], "anchor": [1, 0],
             "layout": grid_layout([t, t], cols=right_cols, gap=gap), "children": [
                 hud_tile("Pass", "Pass", "hdrPurple", "pumpkin", side=tile),
                 hud_tile("Tasks", "Tasks", "hdrBlue", "magnifier", count="1", side=tile),
                 hud_tile("Zoo", "Zoo", "cardOrange", "barn", side=tile),
                 hud_tile("Quests", "Quests", "cardCrimson", "target", side=tile, opens="Quests")]}
    stats = {"type": "frame", "name": "Stats", "transparent": True,
             "size": [0, S(270), 0, stats_h], "pos": [0, M["mx"], 1, -M["mb"]],
             "anchor": [0, 1], "layout": row_layout(G(4), "y"), "children": [
                 stat_line("ZooValue", "<unbound>", samples=["Zoo Value : 999.9K$/s"]),
                 stat_line("FriendBoost", "<unbound>", "onDark", samples=["Friend Boost : +40%"]),
                 cash("cash")]}
    top = {"type": "frame", "name": "TopBar", "transparent": True,
           "size": [0, 3 * T(131) + 2 * G(8), 0, T(37)], "pos": [0.5, 0, 0, max(M["my"], int(0.12 * 720))],
           "anchor": [0.5, 0],
           "layout": {**row_layout(G(8)), "align": "center"}, "children": [
               text_button("Buy", "Buy", "green", 131, 37, shine=True),
               text_button("EditZoo", "Edit Zoo", "hdrBlue", 131, 37, shine=True),
               text_button("Sell", "Sell", "red", 131, 37, shine=True)]}
    return page("Hud", [left, right, stats, top], kind="hud")


def index():
    W, H = 640, 470
    bw, bh = body_rect(W, H)
    nav_w = T(118)
    nav = {"type": "frame", "name": "Nav", "transparent": True, "size": [0, nav_w, 1, 0],
           "layout": row_layout(G(6), "y"), "children": [
               label("- Index -", [0, nav_w, 0, TH(22)], "accentText"),
               tab("Animals", "Animals", True), tab("Items", "Items", False),
               tab("Foods", "Foods", False), tab("Lassos", "Lassos", False)]}
    t, gap = T(91), G(8)
    avail_w = bw - nav_w - S(12)
    cols = max(1, (avail_w + gap) // (t + gap))
    rows = max(1, (bh + gap) // (t + gap))
    names = [("1 in 9", "Buffalo", "common"), ("1 in 11", "Ostrich", "common"),
             ("1 in 13", "Spider", "common"), ("1 in 21", "Toucan", "rare"),
             ("1 in 26", "Seal", "rare"), ("1 in 29", "Owl", "rare"),
             ("1 in 21", "Giraffe", "epic"), ("1 in 53", "Hippo", "epic"),
             ("1 in 99", "Tiger", "legendary"), ("1 in 250", "Dragon", "rainbow"),
             ("1 in 26", "Crab", "epic"), ("1 in 35", "Turtle", "rare")]
    grid = {"type": "frame", "name": "Grid", "transparent": True,
            "size": [0, cols * t + (cols - 1) * gap, 1, 0], "pos": [1, 0, 0, 0], "anchor": [1, 0],
            "layout": grid_layout([t, t], cols=cols, gap=gap),
            "children": [index_tile("silhouette", o, n, r) for o, n, r in names[:cols * rows]]}
    search = {"type": "panel", "name": "Search", "colour": "dark", "shadow": False,
              "size": [0, S(240), 0, TH(36)], "pos": [0, S(18) + S(110) + 12, 0.5, 0], "anchor": [0, 0.5],
              "children": [centred(label("Search...", [1, 0, 1, -S(8)], "inkSoft"))]}
    return page("Index", [window("Index", W, H, "hdrPink", window_body([nav, grid]),
                                 header_extra=[search], title_w=110)])


def upgrade():
    body = window_body([upgrade_card("barn", "Upgrade Plot", "Plot Max 5 > 6", "1M$", "cardBlue"),
                        upgrade_card("bowl", "Zoo Food Chute", "Feeds pets for you", "5M$", "cardOrange")],
                       layout=row_layout(G(12), "y"))
    return page("Upgrade", [window("Upgrade", 620, 400, "hdrGreen", body)])


def daily():
    top = [reward_card(1, "cash", "5K$", "grey", "Claimed"),
           reward_card(2, "spin", "Spin x2", "common", "Claim!", selected=True),
           reward_card(3, "milk", "Milk x5", "epic"),
           reward_card(4, "cash", "15K$", "epic"),
           reward_card(5, "lucky", "Lucky x1", "epic")]
    bottom = [reward_card(6, "cash", "25K$", "epic", w=130, h=140, heading="goldText"),
              reward_card(7, "capybara", "Capybara", "rainbow", "Special", w=130, h=140, selected=True,
                          heading="prismText")]
    phone = M["name"] == "phone"
    if phone:  # a phone screen holds 4 cards a row, not 5
        rows = [top[:4], top[4:] + bottom]
    else:
        rows = [top, bottom]
    heights = [max(c["size"][3] for c in r) for r in rows]
    body_rows = [{"type": "frame", "name": f"Row{i}", "transparent": True,
                  "size": [1, 0, 0, h], "layout": {**row_layout(G(10)), "align": "center"},
                  "children": r} for i, (r, h) in enumerate(zip(rows, heights))]
    # The window hugs its two rows of cards (RA2's has no empty foot).
    need = sum(heights) + (len(rows) - 1) * G(10)
    _, bh = body_rect(680, 520)
    H = 520 + (need - bh) / M["u"]
    body = window_body(body_rows, layout=row_layout(G(10), "y"))
    return page("Daily", [window("Daily Rewards", 680, H, "hdrOrange", body)])


def quests():
    tabs = {"type": "frame", "name": "Tabs", "transparent": True,
            "size": [1, 0, 0, T(40)], "layout": {**row_layout(G(16)), "align": "center"},
            "children": [tab("Daily", "Daily", True, 170, 40),
                         text_button("Weekly", "Weekly", "blue", 170, 40)]}
    rows = [quest_row("Run in special weather", "Finish a run while a weather is active",
                      "Progress 0/1", 0.0, "cash", "20K$"),
            quest_row("Ride 6,000 studs", "Go the distance", "Progress 2400/6000", 0.4, "spin", "x2")]
    body = window_body([tabs] + rows, layout=row_layout(G(10), "y"))
    return page("Quests", [window("Quests", 640, 470, "hdrPink", body)])


def lasso():
    bars = [rarity_bar("Rare", "22%", "rare"), rarity_bar("Epic", "6.5%", "epic"),
            rarity_bar("Legendary", "1.3%", "legendary"), rarity_bar("Rainbow", "0.2%", "rainbow")]
    body = window_body(bars, layout={**row_layout(G(8), "y"), "align": "center"})
    return page("Lasso", [window("Lasso Odds", 360, 330, "hdrPurple", body)])


PAGES = [hud, index, upgrade, daily, quests, lasso]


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
            print("\n".join(l for l in r.stdout.splitlines() if l.strip() and "[info" not in l
                            and "specs," not in l))
            pngs.append(OUT / f"{spec['name']}.png")
        sheet(pngs, _DIR / ("golden.png" if device == "pc" else f"golden_{device}.png"))
    print(f"\n{_DIR / 'golden.png'}  ({fails} page(s) failing verify)")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
