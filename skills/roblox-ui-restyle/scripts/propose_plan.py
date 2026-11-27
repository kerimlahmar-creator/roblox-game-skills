"""Draft a restyle plan from a game's UI inventory (inventory.lua output).

    python3 propose_plan.py inventory.json --out plan.json

This is a DRAFT. It guesses, from position and structure alone, which buttons are top
tabs, side tiles or bottom actions, which ScreenGuis/frames are pages, whether a page is a
list or a grid, what its repeated row/card template is called, and which icon fits each
button. Then YOU read the game's UI scripts (inventory "scripts") and fix it: every name
the scripts look up (inventory "names") must appear in the plan under the same name, or
the restyled UI will break the game. See SKILL.md step 3.

Heuristics (all overridable in the plan):
  page      a ScreenGui that starts disabled, or a hidden top-level Frame, holding a
            button named or captioned Close / X
  tabs      HUD buttons in the top 20% of the screen, near the centre
  tiles     HUD buttons in the left or right third, between 15% and 85% down
  actions   HUD buttons in the bottom 25%, near the centre
  currency  HUD labels whose name says Cash/Coins/Gems/Money/Gold/Diamonds/Tokens
  grid      a ScrollingFrame/Frame with a UIGridLayout -> "grid", its first child the card
  list      a UIListLayout or 2+ same-named siblings -> "list", the first one the row
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from icon_match import best, catalog, key_for  # noqa: E402

W, H = 1280, 720
CURRENCY = re.compile(r"cash|coin|gem|money|gold|diamond|token|buck|credit|crystal|robux", re.I)
CLOSE = re.compile(r"^(close|x|exit|back)(button|btn)?$", re.I)
ACCENTS = ["hdrBlue", "hdrPink", "hdrGreen", "hdrPurple", "hdrOrange"]
TILE_COLOURS = ["hdrGreen", "cardCrimson", "red", "hdrBlue", "hdrPurple", "gold", "cardOrange"]
ROW_COLOURS = ["cardBlue", "cardOrange", "cardCrimson", "purple"]


def walk(n):
    yield n
    for c in n.get("children", []):
        yield from walk(c)


def caption(n):
    if n.get("text"):
        return n["text"]
    for c in walk(n):
        if c.get("text"):
            return c["text"]
    return None


def label_of(n):
    t = caption(n)
    if t and len(t) <= 18 and not re.search(r"\d{2,}", t):
        return t
    return re.sub(r"(Button|Btn|Tile|Open|Toggle)$", "", n["name"]) or n["name"]


def is_page(n):
    if n["class"] == "ScreenGui" and n.get("enabled") is False:
        return True
    return n.get("hidden") and any(c.get("button") and (CLOSE.match(c["name"]) or (c.get("text") or "").strip().upper() == "X")
                                   for c in walk(n))


def template_of(n):
    """(kind, container name, template name) of the repeated thing inside a page."""
    for c in walk(n):
        kids = c.get("children", [])
        if c.get("layout") == "grid" and kids:
            return "grid", c["name"], kids[0]["name"]
        if c.get("layout") == "list" and kids:
            return "list", c["name"], kids[0]["name"]
        names = [k["name"] for k in kids]
        for nm in names:
            if names.count(nm) >= 2:
                return ("grid" if c.get("layout") == "grid" else "list"), c["name"], nm
    return "list", "Body", "Row"


def row_names(n, template):
    """Labels and buttons inside the first template instance, by role."""
    t = next((c for c in walk(n) if c["name"] == template), None)
    out = {"labels": [], "buttons": [], "images": []}
    if not t:
        return out
    for c in walk(t):
        if c is t:
            continue
        if c.get("button"):
            out["buttons"].append({"name": c["name"], "text": caption(c) or c["name"]})
        elif c["class"] in ("TextLabel", "TextBox"):
            out["labels"].append({"name": c["name"], "text": c.get("text") or ""})
        elif c["class"] in ("ImageLabel", "ViewportFrame"):
            out["images"].append(c["name"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inventory")
    ap.add_argument("--out", required=True)
    ap.add_argument("--style", default="raise-animals")
    a = ap.parse_args()
    inv = json.loads(Path(a.inventory).read_text())
    cat = catalog()
    plan = {"game": "", "style": a.style, "hud": {"name": "Hud", "tabs": [], "left_tiles": [], "right_tiles": [],
                                                    "actions": [], "wallet": {"stats": [], "currency": []}},
            "pages": [], "_unmapped": []}
    pages, hud_roots = [], []
    for g in inv["guis"]:
        if is_page(g):
            pages.append(g)
            continue
        hud_roots.append(g)
        for c in g.get("children", []):
            if c["class"] in ("Frame", "ScrollingFrame", "CanvasGroup") and is_page(c):
                pages.append(c)
    page_names = [p["name"] for p in pages]
    hud = plan["hud"]
    if len(hud_roots) == 1:
        hud["name"] = hud_roots[0]["name"]  # the game's scripts WaitForChild its HUD by this name
    elif hud_roots:
        plan["_note_hud"] = ("several HUD ScreenGuis: " + ", ".join(g["name"] for g in hud_roots)
                             + " - pick the one to restyle as hud.name, list the rest in replaces or leave them")
    seen = set()
    for g in hud_roots:
        for n in walk(g):
            if n["name"] in seen or any(n is c or n in list(walk(c)) for c in pages):
                continue
            x, y, w, h = n.get("rect", [0, 0, 0, 0])
            cx, cy = (x + w / 2) / W, (y + h / 2) / H
            if n.get("button"):
                seen.add(n["name"])
                text = label_of(n)
                opens = next((p for p in page_names if p.lower() in n["name"].lower() or p.lower() == text.lower()), None)
                entry = {"name": n["name"], "text": text}
                if opens:
                    entry["opens"] = opens
                icon = best(text, cat) or best(n["name"], cat)
                if cy < 0.2 and 0.25 < cx < 0.75:
                    entry["colour"] = ["hdrBlue", "cardOrange", "green", "hdrPurple"][len(hud["tabs"]) % 4]
                    hud["tabs"].append(entry)
                elif cy > 0.75 and 0.25 < cx < 0.75:
                    entry["colour"] = "hdrBlue"
                    hud["actions"].append(entry)
                elif 0.12 < cy < 0.88 and (cx < 0.33 or cx > 0.67):
                    key = key_for(text) or key_for(n["name"])
                    entry.update({"icon": key, "_library": icon,
                                  "colour": TILE_COLOURS[(len(hud["left_tiles"]) + len(hud["right_tiles"])) % len(TILE_COLOURS)]})
                    (hud["left_tiles"] if cx < 0.5 else hud["right_tiles"]).append(entry)
                else:
                    plan["_unmapped"].append({"name": n["name"], "text": text, "where": [round(cx, 2), round(cy, 2)]})
            elif n["class"] == "TextLabel" and n["name"] not in seen:
                if CURRENCY.search(n["name"]) and cy > 0.6 and cx < 0.4:
                    seen.add(n["name"])
                    key = (CURRENCY.search(n["name"]).group(0).lower())
                    hud["wallet"]["currency"].append({"name": n["name"], "icon": key, "samples": [n.get("text") or "999.9K"]})
    for i, p in enumerate(pages):
        kind, container, template = template_of(p)
        names = row_names(p, template)
        title = next((c.get("text") for c in walk(p) if c.get("text") and c["class"] == "TextLabel"
                      and c["name"].lower() in ("title", "header", "heading", "name")), None) or p["name"]
        entry = {"name": p["name"], "title": title, "accent": ACCENTS[i % len(ACCENTS)], "kind": kind,
                 "_container": container}
        close = next((c["name"] for c in walk(p) if c.get("button") and (CLOSE.match(c["name"])
                      or (c.get("text") or "").strip().upper() == "X")), None)
        if close and close != "Close":
            entry["close"] = close
        if kind == "grid":
            arts = [c for c in walk(next((c for c in walk(p) if c["name"] == template), p))
                    if c["class"] in ("ViewportFrame", "ImageLabel")]
            lab = names["labels"]
            entry["grid"] = {"card": template, "container": container, "odds_samples": [lab[1]["text"] if len(lab) > 1 else "1 in 100"],
                             "names": {**({"name": lab[0]["name"]} if lab else {}),
                                       **({"odds": lab[1]["name"]} if len(lab) > 1 else {}),
                                       **({"art": arts[0]["name"], "art_class": arts[0]["class"]} if arts else {})},
                             "name_samples": [names["labels"][0]["text"] if names["labels"] else "Item name"],
                             "examples": [key_for(p["name"]) if best(p["name"], cat) else "gift"],
                             "_labels": names["labels"], "_buttons": names["buttons"]}
        else:
            labels = names["labels"]
            entry["row"] = {"container": container, "names": {"row": template, **({"title": labels[0]["name"]} if labels else {}),
                                      **({"sub": labels[1]["name"]} if len(labels) > 1 else {})},
                            "slot": ({"frame": "Well", "image": names["images"][0]} if names["images"] else {"name": "Well"}),
                            "colour": ROW_COLOURS[i % len(ROW_COLOURS)],
                            "title_samples": [labels[0]["text"] or "Item name"] if labels else ["Item name"],
                            **({"sub_samples": [labels[1]["text"] or "Details"]} if len(labels) > 1 else {}),
                            "buttons": [{"name": b["name"], "samples": [b["text"]], "colour": "green", "w": 120}
                                        for b in names["buttons"]][:2],
                            "examples": [key_for(p["name"]) if best(p["name"], cat) else "gift"]}
        plan["pages"].append(entry)
    plan["_script_names"] = sorted(inv.get("names", {}))
    Path(a.out).write_text(json.dumps(plan, indent=1))
    print(f"draft plan -> {a.out}: {len(hud['tabs'])} tabs, {len(hud['left_tiles'])}+{len(hud['right_tiles'])} tiles, "
          f"{len(hud['actions'])} actions, {len(hud['wallet']['currency'])} currencies, {len(plan['pages'])} pages, "
          f"{len(plan['_unmapped'])} unmapped buttons")
    print("NEXT: read the game's UI scripts and fix names/samples; every name in _script_names that is UI must be in the plan.")


if __name__ == "__main__":
    main()
