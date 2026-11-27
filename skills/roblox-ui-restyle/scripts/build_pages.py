"""Build a whole game's UI in a learned style from a RESTYLE PLAN.

    python3 build_pages.py plan.json --out ui/           # specs + PNGs + model.json + Luau, per device
    python3 build_pages.py plan.json --out ui/ --only Hud,Shop

The plan (references/plan-schema.md) says WHAT the game has - its HUD buttons, its
pages, what each list row or grid card shows - using the game's OWN instance names,
so the game's scripts keep finding everything after the restyle. This file says HOW
each kind of thing looks, using the style's kit (default: the active roblox-ui-style
style, e.g. raise-animals). Nothing here knows what any button is FOR: a "Rebirth"
page and a "Pets" page are both a window with rows or cards.

Every page is built once per device (pc, phone, console) as "<Page>_<device>", tagged
UIDevice/UIPage; the shipped UIController keeps the player's variant and renames it to
the plain page name.

Writes, under --out:
    specs/<Page>_<device>.json     the resolved specs
    build/                         ui_build.py output: PNG mockups, .model.json, Luau builders
    install/<Page>_<device>.lua    Luau builders that install in Studio (no 200-locals limit)
    Icons.lua                      icon name -> asset id, for UIStyleKit.setIcon at runtime
and runs verify_ui.py on every spec. Exit code 1 if any check fails.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

SKILLS = Path.home() / ".claude/skills"
UI = SKILLS / "roblox-ui/scripts"
STYLES = SKILLS / "roblox-ui-style/styles"
U = "<unbound>"

K = None  # the style kit module, loaded in main()


def load_kit(style):
    global K
    sd = STYLES / style
    if not (sd / "kit.py").exists():
        sys.exit(f"style '{style}' has no kit.py in {STYLES}")
    sys.path.insert(0, str(sd))
    import kit  # noqa: E402
    for need in ("window", "item_slot", "progress_bar", "hud_tile", "text_button", "index_tile",
                 "badge", "tab", "use_device", "S", "T", "TH", "G", "page", "label", "surface",
                 "body_rect", "window_body", "header_height", "top_bar_y", "icon", "centred"):
        if not hasattr(kit, need):
            sys.exit(f"style '{style}' kit.py lacks {need}() - the restyle needs the full component set "
                     "(see the raise-animals kit)")
    K = kit
    return sd


def active_style():
    marker = STYLES / "ACTIVE"  # roblox-ui-style's style.py use <name>
    return marker.read_text().strip() if marker.exists() else "raise-animals"


# ---------------------------------------------------------------- shared pieces

def dyn(name, size, samples, colour="onDark", align="center", scale=0.8, **kw):
    """A label the game writes: ships as the sentinel, sized against its longest values."""
    return K.label(U, size, colour, align=align, scale=scale, name=name, samples=list(samples), **kw)


def button_of(b, default_w=110, h=46):
    """A plan button {name, text | samples, colour, w}: fixed caption or one the game writes."""
    w = b.get("w", default_w)
    colour = b.get("colour", "green")
    if b.get("samples"):
        return K.text_button(b["name"], U, colour, w, b.get("h", h), scale=b.get("scale", 0.8),
                             samples=b["samples"])
    return K.text_button(b["name"], b.get("text", b["name"]), colour, w, b.get("h", h),
                         scale=b.get("scale", 0.8))


def win_size(p):
    return p.get("w", 660), p.get("h", 480)


def page_window(p, body_children, body_layout=None, header_extra=None, overlay=None, h=None):
    W, H = win_size(p)
    extra = list(header_extra or [])
    note = p.get("note")
    if note:
        extra.append(dyn(note.get("name", "Note"), [0, K.S(note.get("w", 260)), 0, K.TH(26)], note["samples"],
                         align="right", pos=[1, -(K.T(48) + K.S(20)), 0.5, 0], anchor=[1, 0.5]))
    body = K.window_body(body_children, layout=body_layout or K.row_layout(K.G(10), "y"))
    win = K.window(p.get("title", p["name"]), W, h or H, p.get("accent", "hdrBlue"), body,
                   header_extra=extra, title_w=p.get("title_w", 220))
    if overlay:
        win["children"].append(overlay)
    if p.get("close"):
        rename(win, "Close", p["close"])  # the game's own close-button name
    return win


def rename(node, old, new):
    if node.get("name") == old:
        node["name"] = new
        return True
    return any(rename(c, old, new) for c in node.get("children", []))


def list_row(p, r, icon_name):
    """A list row in the BUTTON style: coloured studded surface, item slot left (its icon
    or a 3D model the game drops in), title + subtitle, optional progress bar, buttons right."""
    W, H = win_size(p)
    bw_body = K.body_rect(W, H)[0]
    buttons = [button_of(b) for b in r.get("buttons", [])]
    th, sh, tgap = K.TH(24), K.TH(20), 10
    bw = sum(b["size"][1] for b in buttons) + K.G(8) * max(0, len(buttons) - 1)
    pad = K.S(10)
    tallest = max([b["size"][3] for b in buttons] or [0])
    Hrow = max(K.S(76), th + tgap + sh + 2 * pad, tallest + 2 * pad)
    has_sub = bool(r.get("input") or r.get("sub") or r.get("sub_samples"))
    top = (Hrow - 2 * pad - (th + tgap + sh)) // 2 if has_sub else (Hrow - 2 * pad - th) // 2
    slot = r.get("slot", {"name": "Well"})
    left = (K.S(58) + K.S(12)) if slot else K.S(4)
    prog = r.get("progress")
    pw = K.S(prog.get("w", 150)) + K.G(8) if prog else 0
    text_w = bw_body - 2 * K.S(10) - left - bw - K.S(12) - pw
    names = r.get("names", {})
    kids = []
    if slot:
        sl = K.item_slot(icon_name, name=slot.get("frame", slot.get("name", "Well")))
        if slot.get("image"):
            # the GAME sets this image (it is named in its scripts): a plain ImageLabel under
            # the game's name - no outline group, whose .Image a script could not set
            for c in sl["children"]:
                c["name"] = slot["image"]
                c["outline"] = False
        kids.append(sl)
    title = (K.label(r["title"], [0, text_w, 0, th], align="left", pos=[0, left, 0, top], name=names.get("title", "RowTitle"))
             if r.get("title") else
             dyn(names.get("title", "RowTitle"), [0, text_w, 0, th], r.get("title_samples", ["Item name"]),
                 align="left", pos=[0, left, 0, top]))
    kids += [title]
    inp = r.get("input")
    if inp:
        # a text field (a code, a name, an amount): a dark inset the game turns into a TextBox
        # (UIStyleKit.input) - built as a panel so it previews and verifies like the rest
        kids.append({"type": "panel", "name": inp["name"], "colour": "dark", "shadow": False, "depth": 0,
                     "size": [0, text_w, 0, sh + 6], "pos": [0, left, 0, top + th + tgap],
                     "children": [K.label(inp.get("hint", "Type here..."), [1, -K.S(12), 1, -6], "inkSoft",
                                          align="left", pos=[0, K.S(6), 0.5, 0], anchor=[0, 0.5],
                                          name=inp["name"] + "Hint")]})
    elif has_sub:
        kids.append(K.label(r["sub"], [0, text_w, 0, sh], align="left", textStroke=2, pos=[0, left, 0, top + th + tgap],
                            name=names.get("sub", "RowSub")) if r.get("sub") else
                    dyn(names.get("sub", "RowSub"), [0, text_w, 0, sh], r.get("sub_samples", ["Details"]),
                        align="left", textStroke=2, pos=[0, left, 0, top + th + tgap]))
    x = 0
    for b in reversed(buttons):
        kids.append({**b, "pos": [1, -x, 0.5, 0], "anchor": [1, 0.5]})
        x += b["size"][1] + K.G(8)
    if prog:
        bar = K.progress_bar(prog.get("w", 150), prog.get("h", 28), name=prog.get("name", "Track"))
        for c in bar["children"]:
            if c.get("name") == "Progress" and prog.get("text"):
                c["name"] = prog["text"]
        kids.append({**bar, "pos": [1, -x, 0.5, 0], "anchor": [1, 0.5]})
    node = {"type": "panel", "name": names.get("row", "Row"), "colour": r.get("colour", "cardBlue"),
            "size": [1, 0, 0, Hrow], "padding": pad, "children": kids}
    return K.surface(node)


def empty_state(p, e):
    """An empty page is a real screen: big icon, what happened, what to do, a button."""
    top = K.header_height() - K.S(6) + K.S(14)
    kids = [K.icon(e.get("icon", "gift"), [0, K.S(120), 0, K.S(120)]),
            dyn(e.get("name", "Empty"), [1, -K.S(20), 0, K.TH(30)], [e.get("text", "Nothing here yet!")], scale=0.85)]
    if e.get("sub"):
        kids.append(dyn(e.get("sub_name", "EmptySub"), [1, -K.S(20), 0, K.TH(22)], [e["sub"]], colour="statText"))
    if e.get("button"):
        b = e["button"]
        kids.append(K.text_button(b["name"], b.get("text", b["name"]), b.get("colour", "green"),
                                  b.get("w", 220), 50, scale=0.75))
    return {"type": "frame", "name": e.get("frame", "EmptyState"), "transparent": True, "visible": False,
            "modal": True, "size": [1, -2 * K.S(14), 1, -(top + K.S(14))], "pos": [0.5, 0, 1, -K.S(14)],
            "anchor": [0.5, 1], "z": 3, "layout": {**K.row_layout(K.G(12), "y"), "align": "center"},
            "children": kids}


# ---------------------------------------------------------------- page kinds

def list_page(p):
    r = p["row"]
    examples = r.get("examples") or [(r.get("slot") or {}).get("icon", "gift")]
    examples = (examples * 3)[:max(3, len(examples))]  # a mockup with one row looks unfinished
    kids = []
    if r.get("sections"):
        kids.append(dyn(r.get("section_name", "Section"), [1, 0, 0, K.TH(26)], r["sections"],
                        colour="accentText", align="left"))
    rows = [list_row(p, r, ic) for ic in examples]
    for extra in rows[1:]:
        # the game clones ONE template; the other copies only fill the mockup and are
        # destroyed by UIController when the screen is adopted
        extra["attributes"] = {"PreviewOnly": True}
    if r.get("template_hidden"):
        rows[0]["visible"] = False  # the game shows clones, never the template itself
    kids += rows
    h = None
    if p.get("fit"):  # a short list: a window sized to it, not a tall box with rows at the top
        content = sum(x["size"][3] for x in kids) + K.G(10) * (len(kids) - 1) + 16
        h = (content + K.header_height() - K.S(6) + 2 * K.S(14)) / K.M["u"] + 2
    overlay = empty_state(p, p["empty"]) if p.get("empty") else None
    win = page_window(p, kids, overlay=overlay, h=h)
    body = next(c for c in win["children"] if c.get("name") == "Body")
    body["name"] = r.get("container", "Body")
    body["scroll"] = not p.get("fit")
    return win


def grid_page(p):
    """RA2's Index layout: optional left nav (heading + category tabs + notes), optional
    search in the header, a grid of square rarity tiles (odds top, item big, name below)."""
    g = p["grid"]
    W, H = win_size(p)
    bw, bh = K.body_rect(W, H)
    parts = []
    nav_w = 0
    if g.get("nav"):
        nav_w = K.T(118)
        nav_kids = [K.label(g.get("nav_heading", f"- {p.get('title', p['name'])} -"),
                            [0, nav_w, 0, K.TH(22)], "accentText")]
        for i, t in enumerate(g["nav"]):
            nav_kids.append(K.tab(t["name"], t.get("text", t["name"]), i == 0))
        for n in g.get("nav_notes", []):
            nav_kids.append(dyn(n["name"], [0, nav_w, 0, K.TH(22)], n["samples"], colour="statText", scale=0.8))
        parts.append({"type": "frame", "name": "Nav", "transparent": True, "size": [0, nav_w, 1, 0],
                      "layout": K.row_layout(K.G(8), "y"), "children": nav_kids})
    gap = K.G(8)
    grid_w = bw - (nav_w + K.S(12) if nav_w else 0)
    # phones get a bigger tile: a 13-letter name must stay over 11pt on a 640x360 phone
    side = int(g.get("side", 106) * (1.15 if K.M["name"] == "phone" else 1))
    rar = g.get("rarities", ["common", "rare", "epic", "legendary", "rainbow"])
    ex = g.get("examples", ["gift"])
    cards = [K.index_tile(ex[i % len(ex)], "", "", rar[i % len(rar)], side=side,
                          game={"odds": g.get("odds_samples", ["1 in 200"]),
                                "names": g.get("name_samples", ["Item name"])})
             for i in range(8)]
    tile = cards[0]["size"][1]
    cols = max(1, (grid_w - 16 + gap) // (tile + gap))
    rows = max(1, (bh + gap) // (tile + gap))
    cards = (cards * 8)[:cols * rows]
    nm = g.get("names", {})
    for i, c in enumerate(cards):
        c["name"] = g.get("card", "Card")
        if i:
            c["attributes"] = {"PreviewOnly": True}
        for k in c["children"]:
            role = {"Odds": "odds", "CardName": "name", "Art": "art"}.get(k.get("name"))
            if role and nm.get(role):
                k["name"] = nm[role]
            if role == "art" and nm.get("art_class"):
                # e.g. the game's PetImage is a ViewportFrame its script frames a model in
                k["class"] = nm["art_class"]
                k["children"] = []
    if g.get("template_hidden"):
        cards[0]["visible"] = False
    parts.append({"type": "frame", "name": g.get("container", "Grid"), "transparent": True, "scroll": True,
                  "size": [0, grid_w, 1, 0], "pos": [1, 0, 0, 0], "anchor": [1, 0],
                  "layout": K.grid_layout([tile, tile], cols=cols, gap=gap), "children": cards})
    extra = []
    if g.get("search"):
        # the search box starts right after the TITLE's measured width, never on it
        title = p.get("title", p["name"])
        tw = K.S(int(len(title) * 19 + 12))
        p.setdefault("title_w", int(len(title) * 19 + 12))
        extra.append({"type": "panel", "name": "Search", "colour": "dark", "shadow": False,
                      "size": [0, K.S(240), 0, K.TH(36)], "pos": [0, K.S(18) + tw + K.G(10), 0.5, 0],
                      "anchor": [0, 0.5],
                      "children": [K.centred(K.label("Search...", [1, -K.S(8), 1, -K.S(8)], "inkSoft",
                                                     name="SearchHint"))]})
    overlay = empty_state(p, p["empty"]) if p.get("empty") else None
    return page_window(p, parts, body_layout=K.row_layout(K.S(12)), header_extra=extra, overlay=overlay)


# ---------------------------------------------------------------- the HUD

def hud(plan):
    h = plan.get("hud", {})
    M = K.M
    phone = M["name"] == "phone"
    gap = K.G(8)
    tile_side = h.get("tile", 76 if phone else 74)
    t = K.T(tile_side)
    kids = []

    w = h.get("wallet")
    if w:
        rows = []
        for s in w.get("stats", []):
            rows.append(dyn(s["name"], [0, K.S(300), 0, K.TH(24)], s["samples"], colour=s.get("colour", "statText"),
                            align="left"))
        for c in w.get("currency", []):
            ch = K.TH(38)
            rows.append({"type": "frame", "name": c.get("row", c["name"] + "Row"), "transparent": True,
                         "size": [0, K.S(300), 0, ch], "layout": K.row_layout(K.S(8)), "children": [
                             K.icon(c.get("icon", "cash"), [0, ch, 0, ch]),
                             dyn(c["name"], [0, K.S(300) - ch - K.S(8), 0, ch], c["samples"],
                                 colour=c.get("colour", "cash"), align="left", scale=0.9, textStroke=4)]})
        height = sum(r["size"][3] for r in rows) + K.G(4) * (len(rows) - 1)
        kids.append({"type": "frame", "name": w.get("name", "Wallet"), "transparent": True,
                     "size": [0, K.S(300), 0, height], "pos": [0, M["mx"], 1, -M["mb"]], "anchor": [0, 1],
                     "layout": K.row_layout(K.G(4), "y"), "children": rows})

    tabs = h.get("tabs", [])
    if tabs:
        tw = 144
        widths = []
        for i, tb in enumerate(tabs):
            # RA2: the middle one of three is 24% wider (not on phone: the player list)
            widths.append(round(tw * 1.24) if (len(tabs) == 3 and i == 1 and not phone) else tw)
        total = sum(K.T(x) for x in widths) + gap * (len(tabs) - 1)
        kids.append({"type": "frame", "name": h.get("tabs_name", "Tabs"), "transparent": True,
                     "size": [0, total, 0, K.T(41)], "pos": [0.5, 0, 0, K.top_bar_y()], "anchor": [0.5, 0],
                     "layout": {**K.row_layout(gap), "align": "center"}, "children": [
                         K.text_button(tb["name"], tb.get("text", tb["name"]), tb.get("colour", "hdrBlue"), wd, 41,
                                       shine=True, **({"opens": tb["opens"]} if tb.get("opens") else {}))
                         for tb, wd in zip(tabs, widths)]})

    timers = h.get("timers", [])
    if timers:
        ev_w = K.S(520)
        tk = [dyn(x["name"], [0, ev_w, 0, K.TH(28 if i == 0 else 24)], x["samples"],
                  **({"textGradient": x["gradient"]} if x.get("gradient") else {}))
              for i, x in enumerate(timers)]
        kids.append({"type": "frame", "name": h.get("timers_name", "Events"), "transparent": True,
                     "size": [0, ev_w, 0, sum(k["size"][3] for k in tk) + 8 * (len(tk) - 1)],
                     "pos": [0.5, 0, 0, K.top_bar_y() + (K.T(41) + K.S(10) if tabs else 0)], "anchor": [0.5, 0],
                     "layout": {**K.row_layout(8, "y"), "align": "center"}, "children": tk})

    def tiles(group, side):
        lst = h.get(group, [])
        if not lst:
            return None
        cols = 2 if (side == "left" or phone) and len(lst) > 3 else 1
        if side == "right" and phone:
            cols = 2
        rows_n = (len(lst) + cols - 1) // cols
        out = []
        for x in lst:
            badge = K.badge(U, [x.get("badge_sample", "9")], visible=False) if x.get("badge") else None
            if badge and x["badge"] != True:
                badge["name"] = x["badge"]
            out.append(K.hud_tile(x["name"], x.get("text", U) if not x.get("samples") else U,
                                  x.get("colour", "hdrBlue"), x.get("icon", "gift"), side=tile_side,
                                  opens=x.get("opens"), samples=x.get("samples"), badge_node=badge))
        # left: ~31% down (RA2). right: below Roblox's player list zone at the top right
        top = (M["my"] if phone else max(M["my"], int(0.31 * 720))) if side == "left" else max(M["my"], 232)
        return {"type": "frame", "name": h.get(f"{group}_name", "LeftTiles" if side == "left" else "RightTiles"),
                "transparent": True,
                "size": [0, cols * t + (cols - 1) * gap, 0, rows_n * t + (rows_n - 1) * gap],
                "pos": [0 if side == "left" else 1, M["mx"] if side == "left" else -M["mx"], 0, top],
                "anchor": [0 if side == "left" else 1, 0],
                "layout": K.grid_layout([t, t], cols=cols, gap=gap), "children": out}
    for group, side in (("left_tiles", "left"), ("right_tiles", "right")):
        node = tiles(group, side)
        if node:
            kids.append(node)

    for a in h.get("actions", []):
        b = button_of(a, a.get("w", 220))
        b["pos"] = a.get("pos", [0.5, 0, 1, -(M["mb"] + K.S(70))])
        b["anchor"] = a.get("anchor", [0.5, 1])
        if a.get("hidden"):
            b["visible"] = False
        kids.append(b)
    return K.page(h.get("name", "Hud"), kids, kind="hud")


# ---------------------------------------------------------------- main

def build_spec(plan, name):
    if name == plan.get("hud", {}).get("name", "Hud"):
        return hud(plan)
    p = next(x for x in plan["pages"] if x["name"] == name)
    kind = p.get("kind", "list")
    win = grid_page(p) if kind == "grid" else list_page(p)
    return K.page(p["name"], [win])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("--out", required=True)
    ap.add_argument("--style", default=None)
    ap.add_argument("--only", default=None, help="comma-separated page names")
    a = ap.parse_args()
    plan = json.loads(Path(a.plan).read_text())
    sd = load_kit(a.style or plan.get("style") or active_style())
    out = Path(a.out)
    specs, build, install = out / "specs", out / "build", out / "install"
    for d in (specs, build, install):
        d.mkdir(parents=True, exist_ok=True)
    names = ([plan.get("hud", {}).get("name", "Hud")] if plan.get("hud") else []) + [p["name"] for p in plan.get("pages", [])]
    if a.only:
        names = [n for n in names if n in a.only.split(",")]
    paths = []
    for device in K.DEVICE_NAMES:
        K.use_device(device)
        for n in names:
            spec = build_spec(plan, n)
            p = specs / f"{spec['name']}.json"
            p.write_text(json.dumps(spec, indent=1))
            paths.append(p)
    icons, icon_map = sd / "icons", sd / "icon_ids.json"
    py = sys.executable
    for p in paths:
        r = subprocess.run([py, str(UI / "ui_build.py"), str(p), "--out", str(build), "--icons", str(icons),
                            "--icon-map", str(icon_map)], capture_output=True, text=True)
        if r.returncode:
            print(r.stdout[-2000:], r.stderr[-2000:])
            return 1
        stem = json.loads(p.read_text())["name"]
        src = (build / f"{stem}.lua").read_text()
        # Luau allows 200 locals per function; a full page has more instances than that
        src = re.sub(r"\blocal (o\d+) =", r"\1 =", src)
        src = re.sub(r"\bo(\d+)\b", r"O[\1]", src)
        (install / f"{stem}.lua").write_text("local O = {}\n" + src + "\nreturn O[1]\n")
    ids = json.loads(icon_map.read_text()) if icon_map.exists() else {}
    (out / "Icons.lua").write_text(
        "-- GENERATED by roblox-ui-restyle build_pages.py from the style's icon_ids.json. Do not edit.\n"
        "return {\n" + "".join(f'\t["{k}"] = {v},\n' for k, v in sorted(ids.items()) if not k.startswith("pattern_"))
        + "}\n")
    ok = subprocess.run([py, str(UI / "verify_ui.py"), "--icons", str(icons), *map(str, paths)]).returncode == 0
    print(f"{len(paths)} specs -> {out}  ({'PASS' if ok else 'FAIL'})")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
