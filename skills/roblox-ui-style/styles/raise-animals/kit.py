"""raise-animals kit: roblox-ui's ui_kit with the components Raise Animals 2 draws
differently, sized PER DEVICE. Pages import THIS, never ui_kit directly.

    import sys; sys.path.insert(0, "<this folder>")
    from kit import *
    for device in DEVICE_NAMES:
        use_device(device)          # "pc" | "phone" | "console"
        spec = page("Shop", [...])  # -> ScreenGui "Shop_pc", UIDevice="pc", UIPage="Shop"

EVERY SIZE YOU PASS IS A PC SIZE: the size measured off Raise Animals 2 at the
1280x720 reference. The kit scales it for the device in use (S) and lifts anything
you can click to that device's minimum target (T) and any text to its legibility
floor (TH), so one page function builds three layouts that each pass their own
device's verify_ui profile. Signature references (S1-S6) are in STYLE.md.
"""

from __future__ import annotations

import sys
from pathlib import Path

_STYLE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(Path.home() / ".claude/skills/roblox-ui/scripts"))

import ui_kit  # noqa: E402
from ui_kit import icon, row_layout, grid_layout  # noqa: E402,F401

# ui_kit exports its own HERE, so this file's paths use underscore names * never exports.

# ICONS ARE OFF (user, 2026-10-24: "we will add them in later"). icon() leaves an empty,
# transparent "IconSlot" of the same size, so every layout keeps its spacing; set
# SHOW_ICONS = True to put the real icons back.
OUTLINE_TOTAL = 30  # px of outline per 256px of icon, the icon's own outline included
_OUTLINE_CACHE: dict = {}


def _own_outline(name):
    """Median width (px at 256) of the dark outline already drawn in the icon PNG."""
    if name in _OUTLINE_CACHE:
        return _OUTLINE_CACHE[name]
    from PIL import Image
    path = _STYLE_DIR / "icons" / f"{name}.png"
    if not path.exists():
        return 0
    px = Image.open(path).convert("RGBA").resize((256, 256)).load()
    runs = []
    for c in range(20, 236, 6):
        for line in ([(x, c) for x in range(256)], [(x, c) for x in range(255, -1, -1)],
                     [(c, y) for y in range(256)], [(c, y) for y in range(255, -1, -1)]):
            n = 0
            for (x, y) in line:
                r, g, b, a = px[x, y]
                if a > 200 and 0.3 * r + 0.59 * g + 0.11 * b < 70:
                    n += 1
                elif a > 200 or n:
                    break
            runs.append(n)
    hits = sorted(r for r in runs if r > 0)
    own = hits[len(hits) // 2] if len(hits) > len(runs) * 0.5 else 0
    _OUTLINE_CACHE[name] = own
    return own


def fit_icon(room, cap):
    """Largest icon side whose image PLUS its added black outline fits in `room` px
    (user, 2026-10-24: nothing may overlap - an icon ends above the text under it)."""
    return max(8, min(cap, int((room - 2) / (1 + 2 * OUTLINE_TOTAL / 256))))


SHOW_ICONS = True  # gvesster Free Icon Pack (ICON_CREDITS.md)


def icon(name, size, **kw):
    if SHOW_ICONS:
        # every icon gets a BLACK outline of the SAME total thickness (user, 2026-10-24):
        # OUTLINE_TOTAL px per 256px of icon, counting the icon's own dark outline, so an
        # icon without one (Upgrade) gets the full width in black and the rest get less.
        # Built in-game around the unedited image, see roblox-ui icon "outline".
        side = size[1] if size[0] == 0 else 0
        add = max(0.0, OUTLINE_TOTAL - _own_outline(name)) * side / 256 if side else 2.5
        kw.setdefault("outline", {"colour": "#000000", "width": round(add, 2)})
        return ui_kit.icon(name, size, **kw)
    kw.pop("shadow", None)
    return {"type": "frame", "name": "IconSlot", "transparent": True, "size": size, **kw}
THEME = str(_STYLE_DIR / "theme.json")

# --------------------------------------------------------------------- devices
#
#   u       scale applied to every PC size
#   target  smallest clickable side at the reference (verify_ui's target / the
#           device's worst UIScale: 44pt/0.5 phone, 24px/1.0 pc, 64px/1.5 console)
#   textH   smallest label height, so stroked text at scale 0.8 still clears the
#           legibility floor once TextScaled has made room for the 3px outline
#           (11pt/0.5, 11px/1.0, 24px/1.5)
#   mx, my  HUD edge margins: Roblox's 36px top bar, and on console the 5% TV-safe
#           margin (64 x 36 at the reference)
#   winH    tallest window that still fits the screen with its header
DEVICES = {
    # gap 10 on PC = a VISIBLE 4px: each 3px outline is drawn outside its button
    "pc": {"u": 1.0, "target": 24, "textH": 20, "mx": 8, "my": 44, "mb": 12, "winH": 640, "gap": 10},
    "phone": {"u": 1.6, "target": 88, "textH": 36, "mx": 12, "my": 44, "mb": 12, "winH": 690, "gap": 8},
    "console": {"u": 1.3, "target": 44, "textH": 30, "mx": 80, "my": 44, "mb": 44, "winH": 620, "gap": 6},
}
DEVICE_NAMES = ("pc", "phone", "console")
M: dict = {"name": "pc", **DEVICES["pc"]}


def use_device(name):
    M.clear()
    M.update({"name": name, **DEVICES[name]})


def S(v):
    """A PC size, scaled for the current device."""
    return int(round(v * M["u"]))


def T(v):
    """A clickable size: scaled, and never under the device's minimum target."""
    return max(S(v), M["target"])


def TH(v):
    """A label height: scaled, and never under the device's text floor."""
    return max(S(v), M["textH"])


def G(v):
    """A gap: scaled, and never under the device's minimum (verify_ui's per-device
    "gap": 4px PC, where RA2 packs its HUD 4-6px apart; 8px phone; 6px console)."""
    return max(S(v), M["gap"])


# S2 studs on coloured surfaces, S3 the darker bottom-right triangle on buttons.
# Matched in Figma against RA2 cuts: dark studs ~22px apart (tile 88 = 4 marks) at 16%.
# Re-matched 2026-10-24 (second pass): RA2's marks are ~16px apart and clearly dark.
# Two-tone studs (light square + dark L, see roblox-ui patterns.py), white so the tile
# keeps its colours; a square tile gets TileSize = its own size, i.e. exactly 4x4 studs.
# The REAL Roblox studs-surface texture (rbxassetid://3014551673, 2x2 studs per image);
# a square tile repeats it twice across = RA2's 4x4 studs aligned to the tile's edges.
STUDS = {"name": "studs", "colour": "#FFFFFF", "opacity": 0.22, "tile": 37}
CORNER = 2  # px (roblox-ui: <= 1 is a FRACTION of the size). With the round-joined 3.5px outline
# the outer corner rounds ~5.5px, as RA2's (user: 0 was too sharp, 6+ too curved).
SPLIT = {"name": "split", "colour": "#000000", "opacity": 0.16}  # kept for old specs; RA2 uses the sheen

import json as _json  # noqa: E402
_PALETTE = _json.loads((_STYLE_DIR / "theme.json").read_text())["palette"]


def _stops(colour):
    v = _PALETTE.get(colour, colour) if isinstance(colour, str) else colour
    if isinstance(v, dict):
        v = v["stops"]
    return [v, v] if isinstance(v, str) else v


def _mix(hexa, other, k):
    a = [int(hexa[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * k):02X}" for x, y in zip(a, b))
RARITIES = ("common", "rare", "epic", "legendary", "rainbow")


def page(name, children=None, resolution=(1280, 720), kind="page"):
    """One ScreenGui per device: "<name>_<device>", tagged so UIController picks
    the player's variant and OpensPage="<name>" finds it."""
    spec = ui_kit.page(f"{name}_{M['name']}", children, theme=THEME,
                       resolution=resolution, kind=kind)
    spec["device"] = M["name"]
    spec["page"] = name
    return spec


def label(text, size, colour="onDark", align="center", scale=0.8, **kw):
    """S4: white chunky text with a heavy black stroke is the default everywhere,
    including on bright buttons. Only grey sub-text (inkSoft) goes unstroked."""
    kw.setdefault("textStroke", 0 if colour == "inkSoft" else 3)
    return ui_kit.label(text, size, colour, align=align, scale=scale, **kw)


def centred(node):
    node["pos"], node["anchor"] = [0.5, 0, 0.5, 0], [0.5, 0.5]
    return node


def surface(node, studs=True, shine=False, sheen=None):
    """The RA2 surface, matched in Figma: a darker LIP inside the bottom edge (no
    separate shadow slab), a hard-edged light SHEEN band on buttons, and the dark
    brick studs on bands and tiles. Light-topped colours get the sheen by default;
    dark-topped ones (headers, rarity tiles) are studs only, like RA2.
    shine opts the surface into the idle glare sweep (UIController plays it)."""
    stops = _stops(node.get("colour", "panel"))
    top, bottom = stops[0], stops[-1]
    light_top = sum(int(top[i:i + 2], 16) for i in (1, 3, 5)) > 330
    # Third pass, from RA2's buttons at 7x zoom: a light RIM just inside the outline,
    # a saturated body, a soft GLOSS shape (curved top-left edge, diagonal right edge),
    # FAINT studs, and the darker LIP inside the bottom. Dark-topped surfaces (headers,
    # rarity tiles) get rim, studs and lip but no gloss.
    if sheen is None:
        sheen = light_top
    node["depth"] = 0
    node.setdefault("corner", CORNER)
    node["lip"] = {"height": max(3, S(4)), "colour": _mix(bottom, "#000000", 0.38)}
    sz = node.get("size", [0, 1, 0, 1])
    squareish = sz[1] and sz[3] and 0.75 < sz[1] / sz[3] < 1.35
    # a clearly visible translucent WHITE line just inside the black outline
    # measured: RA2's rim is ~2px of near-white at 720p, clearly visible
    node["rim"] = {"width": 3, "colour": "#FFFFFF", "alpha": 0.6}
    if sheen and squareish:
        # RA2 tiles: a light diagonal triangle over the lower-right corner (pattern "split")
        node["sheen"] = {"image": "split", "colour": "#FFFFFF", "alpha": 0.28}
    elif sheen:
        # bars/buttons: whitest in two corners, fading toward the label (pattern "gloss")
        node["sheen"] = {"image": "gloss", "colour": _mix(_mix(top, bottom, 0.5), "#FFFFFF", 0.8),
                         "alpha": 0.8}
    # square tiles: exactly 4x4 studs; bars/buttons: RA2's smaller (~12px), fainter studs
    node["pattern"] = ({**STUDS, "tile": sz[1] / 2} if squareish and sz[0] == 0
                       else {**STUDS, "tile": 24, "opacity": 0.13})
    if shine:
        node["shine"] = True
    return node


def button(name, colour, w, h, children=None, **kw):
    """A clickable surface at PC size w x h, sized for the device."""
    return ui_kit.button(name, colour, [0, T(w) if w else 0, 0, T(h)], children or [], **kw)


def caption(text, h, scale=0.8, **kw):
    """A centred caption inside a control of PC height h."""
    return centred(label(text, [1, -S(10), 0, TH(h)], scale=scale, **kw))


def badge(count, samples=None, visible=True):
    """S6: the red number circle PROUD of a tile's top-right corner. Its number is
    the label "Count"; pass count="<unbound>" + samples when game code fills it."""
    side = TH(22)
    node = {"type": "panel", "name": "Badge", "colour": "badge", "corner": 0.5,
            "size": [0, side, 0, side], "pos": [1, S(6), 0, -S(6)], "anchor": [1, 0], "z": 4,
            # depth 0: the depth stack's Shadow circle peeked out under the badge and
            # read as a SECOND circle (user, 2026-10-24) - one flat red circle only
            "shadow": False, "depth": 0, "overhang": True,
            "children": [centred(label(count, [1, 0, 1, 0], scale=0.78, textStroke=2, name="Count",
                                       **({"samples": list(samples)} if samples else {})))]}
    if not visible:
        node["visible"] = False
    return node


def close_button():
    """S5: a red SQUARE with a stroked white X glyph, inside the header's right end."""
    side = T(48)
    return ui_kit.button("Close", "red", [0, side, 0, side], [caption("X", 30, scale=0.85)],
                         pos=[1, -S(8), 0.5, 0], anchor=[1, 0.5], corner=CORNER, closes=True)


def top_bar_y():
    """Top edge of the HUD's travel tabs (Market / My Zoo / Biomes), RA2 ~12% down."""
    return max(M["my"], int(0.12 * 720))


def header_height():
    return max(S(64), T(48) + 2 * S(8))


def window(title, w, h, accent="hdrBlue", body=None, close=True, header_extra=None, title_w=300):
    """S1: a colour-coded header band (studded, with its darker lip), a little WIDER
    than the dark see-through body, title LEFT. The header lives in a CanvasGroup
    marked openFade, so UIController fades it in once the window has slid up -
    measured off RA2: body first, header 0.22s later."""
    hh = header_height()
    # the title never reaches the close button, whatever width the device gives
    room = min(S(w), 1240) + S(16) - S(18) - (T(48) + S(8) + 8 if close else S(18))
    head_kids = [label(title, [0, min(S(title_w), room), 0, TH(34)], align="left", name="Title",
                       pos=[0, S(18), 0.5, 0], anchor=[0, 0.5])]
    head_kids += header_extra or []
    if close:
        head_kids.append(close_button())
    header = surface({"type": "panel", "name": "Header", "colour": accent,
                      "size": [1, 0, 0, hh], "corner": CORNER, "children": head_kids})
    group = {"type": "frame", "name": "HeaderGroup", "transparent": True,
             "canvas": True, "openFade": True,
             "size": [1, S(16), 0, hh + S(8)], "pos": [0.5, 0, 0, -S(6)],
             "anchor": [0.5, 0], "z": 2, "overhang": True, "children": [header]}
    kids = [group] + ([body] if body else [])
    return {"type": "panel", "name": "Window", "colour": "panel", "alpha": 0.22,
            "modal": True, "shadow": False, "corner": CORNER,
            "size": [0, min(S(w), 1240), 0, min(S(h), M["winH"])],
            "pos": [0.5, 0, 0, window_top(h)], "anchor": [0.5, 0], "children": kids}


def window_top(h):
    """A window either COVERS the top tabs completely or not at all (user, 2026-10-24:
    half-covered tabs look broken). Centred, a PC window's header landed ON the tab row;
    it now starts S(6) above the tabs so its header (which sits S(6) higher still)
    hides the whole row and the event timers under it, outlines included."""
    wh = min(S(h), M["winH"])
    centred_top = 360 + S(10) - wh // 2
    return max(S(6) + 4, min(centred_top, top_bar_y() - S(6)))


def item_slot(icon_name="gift", side=58, name="Well"):
    """The square an ITEM sits in (food, reward, quest, upgrade): a dark see-through
    inset with the item's ICON in it - never a flat colour swatch (user, 2026-10-24:
    plain squares looked unfinished). The game swaps the icon's image at runtime
    (UIKit.setIcon) or drops a ViewportFrame in for an animal (UIKit.viewModel)."""
    sd = S(side)
    ic = sd - 2 * S(6)  # the pack's art has ~15% empty margin, which holds the black outline
    return {"type": "frame", "name": name, "colour": "dark", "alpha": 0.45, "corner": CORNER + 2,
            "size": [0, sd, 0, sd], "pos": [0, 0, 0.5, 0], "anchor": [0, 0.5],
            "children": [{**icon(icon_name, [0, ic, 0, ic], pos=[0.5, 0, 0.5, 0], anchor=[0.5, 0.5]),
                          "name": "Icon"}]}


def progress_bar(w, h=26, name="Track", frac=0.6):
    """A quest/progress bar in the button style: dark outlined track, a glossy gold
    fill (game code sets Fill.Size = (frac, -2*inset, 1, -2*inset)), the count
    centred ON the bar in stroked white ("Progress")."""
    hh = max(TH(h), S(h))
    inset = 4
    fill = surface({"type": "panel", "name": "Fill", "colour": "gold", "corner": CORNER,
                    "size": [frac, -2 * inset, 1, -2 * inset], "pos": [0, inset, 0.5, 0],
                    "anchor": [0, 0.5], "shadow": False, "depth": 0})
    fill.pop("pattern", None)
    return {"type": "frame", "name": name, "colour": "dark", "alpha": 0.25, "corner": CORNER + 1,
            "size": [0, S(w), 0, hh], "children": [
                fill, label("<unbound>", [1, -S(8), 1, 0], pos=[0.5, 0, 0.5, 0], anchor=[0.5, 0.5],
                            name="Progress", scale=0.78, z=3, samples=["100K/100K", "Done!"],
                            overhang=True)]}  # the count sits ON the fill by design


def body_rect(w, h):
    """(width, height) of a window body, for laying out its content."""
    top = header_height() - S(6) + S(14)
    return min(S(w), 1240) - 2 * S(14), min(S(h), M["winH"]) - top - S(14)


def window_body(children, layout=None):
    top = header_height() - S(6) + S(14)
    return ui_kit.window_body(children, layout=layout, top=top, side=2 * S(14),
                              bottom=top + S(14))


def native_caption(text, h, scale=0.8, samples=None, pos=None, anchor=None):
    """Spec keys for a button's OWN caption: the direct child "Label" that game code
    writes through (UIBind.setText), placed instead of filling the button."""
    th = TH(h)
    out = {"text": text, "textScale": scale, "textStroke": 4, "captionSize": [1, -S(18), 0, th],
           # text-only buttons: caption centred (user, 2026-10-24)
           "captionPos": pos or [0.5, 0, 0.5, 0], "captionAnchor": anchor or [0.5, 0.5]}
    if samples:
        out["samples"] = list(samples)
    return out


def text_button(name, text, colour, w, h, scale=0.8, shine=False, samples=None, **kw):
    """S3: buttons carry the diagonal two-tone. The caption is the button's own
    "Label", so game code can rewrite it ("Buy 450" -> "Sure?")."""
    node = button(name, colour, w, h, [], **kw)
    node.update(native_caption(text, min(h, 30), scale, samples))
    return surface(node, studs=False, shine=shine)


def tab(name, text, active, w=118, h=34, accent="green"):
    """Inactive tabs and side-nav entries are GREY gradient bars, the active one green."""
    return text_button(name, text, accent if active else "grey", w, h)


def price_button(text, w=144, h=46, colour="green"):
    """RA2 prices are TEXT with the unit glued on ("1M$", "25K$") on a lime-to-green
    button. A premium (Robux) price uses colour="gold"."""
    return text_button("Buy", text, colour, w, h)


def hud_bar(name, text, colour, icon_name=None, w=143, h=47, opens=None):
    """The wide Store / Play bars. The icon POPS above the bar's top edge (RA2) on
    PC and console. A phone puts Store and Play side by side to keep the menu above
    the thumbstick, and half a bar has no room for the icon, so it shows the name only."""
    kids = []
    pop = M["name"] != "phone"
    if not pop:
        icon_name = None
    if icon_name:
        side = S(44)
        # the popped icon ends ABOVE the name's glyphs, outline included (nothing overlaps)
        text_top = T(h) - S(6) - TH(26) * 0.9
        top = int(text_top - side - side * OUTLINE_TOTAL / 256 - 2)
        kids.append(icon(icon_name, [0, side, 0, side], overhang=True, z=3,
                         pos=[0.5, 0, 0, top] if pop else [0, S(8), 0.5, 0],
                         anchor=[0.5, 0] if pop else [0, 0.5]))
    if not SHOW_ICONS or not icon_name:
        kids.append(centred(label(text, [1, -S(16), 0, TH(26)])))
    elif pop:
        kids.append(label(text, [1, -S(16), 0, TH(26)], pos=[0.5, 0, 1, -S(6)], anchor=[0.5, 1]))
    else:  # icon inside on the left, the name in the space to its right
        kids.append(label(text, [1, -(S(44) + S(8) + S(12)), 0, TH(26)], pos=[1, -S(6), 0.5, 0],
                          anchor=[1, 0.5]))
    kw = {"opens": opens} if opens else {}
    return surface(button(name, colour, w, h, kids, **kw), shine=True)


def hud_tile(name, text, colour, icon_name, count=None, side=67, opens=None, samples=None,
             badge_node=None, **kw):
    """S6: square studded tile, icon on top, its name in stroked white at the bottom,
    optional red badge."""
    t = T(side)
    lh = max(TH(17), int(t * 0.28))
    phone = M["name"] == "phone"
    inset = int(t * (0.06 if phone else 0.08))
    # NOTHING overlaps (user, 2026-10-24): the icon fills the space ABOVE the name's
    # glyphs (TextScaled text is ~scale of the caption box, centred in it), with room
    # for its black outline, instead of RA2's art running under the name.
    text_top = t - inset - lh * (1 + (0.78 if phone else 0.74)) / 2
    top = int(t * 0.05)
    ic = fit_icon(text_top - top, int(t * 0.62))
    off = int(ic * OUTLINE_TOTAL / 256) + 1
    kids = [icon(icon_name, [0, ic, 0, ic], pos=[0.5, 0, 0, top + off], anchor=[0.5, 0])]
    if count is not None:
        kids.append(badge(count))
    if badge_node:
        kids.append(badge_node)
    if opens:
        kw["opens"] = opens
    node = ui_kit.button(name, colour, [0, t, 0, t], kids, aspect=1.0, **kw)
    # the name is the tile's OWN caption ("Label"), along its bottom edge
    # measured: RA2 tile name is ~14% of the tile tall and ends ~16% above the bottom edge
    # with an icon the name sits under it; with icons off the name is centred in the tile
    pos, anc = (([0.5, 0, 1, -inset], [0.5, 1]) if SHOW_ICONS
                else ([0.5, 0, 0.5, 0], [0.5, 0.5]))
    node.update({"text": text, "textScale": 0.78 if phone else 0.74, "captionSize": [1, -S(10), 0, lh],
                 "captionPos": pos, "captionAnchor": anc})
    if samples:
        node["samples"] = list(samples)
    return surface(node, shine=True)


def stat_line(name, text, colour="statText", w=260, h=22, **kw):
    """Bottom-left HUD stats ("Zoo Value : 1$/s"): bare stroked text, NO panel."""
    return label(text, [0, S(w), 0, TH(h)], colour, align="left", name=name, **kw)


def cash(icon_name, w=230, h=38, samples=("999.9K$",)):
    """The money readout: icon + big lime text with a thick black stroke, no panel."""
    hh = TH(h)
    return {"type": "frame", "name": "Cash", "transparent": True,
            "size": [0, S(w), 0, hh], "layout": row_layout(S(8)),
            "children": [icon(icon_name, [0, hh, 0, hh]),
                         label("<unbound>", [0, S(w) - hh - S(8), 0, hh], "cash", align="left",
                               scale=0.9, textStroke=4, name="CashAmount", samples=list(samples))]}


def index_tile(icon_name, odds, name, rarity="common", side=91, game=None):
    """Index cell: rarity-gradient tile (dark top), odds on top, silhouette, name below.
    game=dict(samples...) builds the GAME version: a tile named "Card" with labels "Odds"
    and "CardName" the game fills, and an "Art" frame in the middle that holds the
    item's 3D model (UIKit.viewModel) or its icon ("Icon" inside it, UIKit.setIcon)."""
    t = T(side)
    lh = max(TH(18), int(t * 0.22))
    # the art fits BETWEEN the odds and the name (nothing overlaps, user 2026-10-24)
    edge = S(2)
    room = t - 2 * (edge + lh)
    ic = fit_icon(room, int(t * 0.62))
    if game is None:
        art = icon(icon_name, [0, ic, 0, ic], pos=[0.5, 0, 0.5, 0], anchor=[0.5, 0.5])
        odds_l = label(odds, [1, -S(6), 0, lh], pos=[0.5, 0, 0, S(3)], anchor=[0.5, 0], z=1)
        name_l = label(name, [1, -S(6), 0, lh], pos=[0.5, 0, 1, -S(3)], anchor=[0.5, 1], z=1)
        tile_name = f"Tile{name}"
    else:
        # the verifier's per-device minimum gap (pc 4, console 6, phone 8) and no more:
        # every spare pixel goes to the animal
        side_px = room - 2 * {"pc": 4, "console": 6, "phone": 8}[M["name"]]
        art = {"type": "frame", "name": "Art", "transparent": True,
               "size": [0, side_px, 0, side_px], "pos": [0.5, 0, 0.5, 0], "anchor": [0.5, 0.5],
               "children": [{**icon(icon_name, [0, side_px, 0, side_px], pos=[0.5, 0, 0.5, 0],
                                    anchor=[0.5, 0.5]), "name": "Icon"}]}
        odds_l = label("<unbound>", [1, -S(6), 0, lh], pos=[0.5, 0, 0, edge], anchor=[0.5, 0], z=1,
                       name="Odds", samples=game.get("odds", [odds]))
        name_l = label("<unbound>", [1, -S(6), 0, lh], pos=[0.5, 0, 1, -edge], anchor=[0.5, 1], z=1,
                       name="CardName", samples=game.get("names", [name]))
        tile_name = "Card"
    return surface({"type": "button", "name": tile_name, "colour": rarity,
                    "size": [0, t, 0, t], "aspect": 1.0, "shine": True,
                    "children": [art, odds_l, name_l]})


def reward_card(day, icon_name, text, rarity="cardBlue", status="Locked", w=99, h=105,
                selected=False, heading=None):
    """Daily-reward cell: "DAY n" above a split-tone card, item art + amount, status
    button at its foot. selected draws RA2's light RIM round the claimable card;
    heading recolours "DAY n" with a gradient (goldText, prismText)."""
    lh, th, bh = TH(22), TH(16), T(30)
    ic = S(32) if M["name"] == "phone" else S(58)  # a phone fits two rows of cards
    W = T(w)
    Hc = max(S(h), S(6) + ic + 8 + th + 8 + bh + S(6))
    head = label(f"DAY {day}", [1, 0, 0, lh], name="Day",
                 **({"textGradient": heading} if heading else {}))
    btn = "green" if status.lower().startswith("claim") else "grey"
    card = surface({"type": "button", "name": "Card", "colour": rarity, "shine": True,
                    "size": [1, 0, 0, Hc], "pos": [0, 0, 0, lh + 8], "children": [
                        icon(icon_name, [0, ic, 0, ic], pos=[0.5, 0, 0, S(6)], anchor=[0.5, 0]),
                        label(text, [1, -S(6), 0, th], pos=[0.5, 0, 0, S(6) + ic + 8], anchor=[0.5, 0]),
                        {**text_button("Status", status, btn, w - 14, 30, scale=0.62),
                         "pos": [0.5, 0, 1, -S(6)], "anchor": [0.5, 1]}]}, studs=False)
    kids = [head, card]
    if selected:
        kids.insert(1, {"type": "panel", "name": "Rim", "colour": "rim", "shadow": False,
                        "size": [1, S(10), 0, Hc + S(10)], "pos": [0.5, 0, 0, lh + 8 - S(5)],
                        "anchor": [0.5, 0], "overhang": True, "corner": CORNER + 1})
        card["z"] = 1
    return {"type": "frame", "name": f"Day{day}", "transparent": True,
            "size": [0, W, 0, lh + 8 + Hc], "children": kids}


def upgrade_card(icon_name, title, desc, price, colour="cardBlue", h=110):
    """Upgrade row: coloured split card, dark icon well left, stroked title + desc,
    green price bottom-right."""
    H = max(S(h), TH(26) + 8 + TH(20) + 8 + T(46) + S(24))
    well = H - S(24)
    return surface({"type": "panel", "name": "Card", "colour": colour, "padding": S(12),
                    "size": [1, 0, 0, H], "children": [
                        {"type": "frame", "name": "Well", "colour": "dark", "size": [0, well, 0, well],
                         "children": [icon(icon_name, [1, -S(28), 1, -S(28)], pos=[0.5, 0, 0.5, 0],
                                           anchor=[0.5, 0.5])]},
                        label(title, [1, -(well + S(12) + T(144) + S(12)), 0, TH(26)], align="left",
                              pos=[0, well + S(12), 0, 0]),
                        label(desc, [1, -(well + S(12) + T(144) + S(12)), 0, TH(20)], align="left",
                              textStroke=2,
                              pos=[0, well + S(12), 0, TH(26) + 8]),
                        {**price_button(price), "pos": [1, 0, 1, 0], "anchor": [1, 1]}]},
                   studs=False)


def quest_row(title, desc, progress_text, value, reward_icon=None, reward_text=None, h=114):
    """Quest row: a DARKER-than-body card, centred title + grey desc, grey status
    pill bottom-left, progress text and a thin flush track beside it, reward right."""
    th, dh, pill = TH(22), TH(18), T(34)
    foot = max(pill + S(8), S(10) + S(12) + 8 + dh)  # status pill | progress text over track
    H = max(S(h), S(6) + th + 8 + dh + 8 + foot)
    pw = T(121)
    kids = [label(title, [0.7, 0, 0, th], pos=[0.5, 0, 0, S(6)], anchor=[0.5, 0]),
            label(desc, [0.66, 0, 0, dh], "inkSoft", pos=[0.5, 0, 0, S(6) + th + 8], anchor=[0.5, 0]),
            {**text_button("Status", "In Progress", "grey", 121, 34), "pos": [0, S(10), 1, -S(8)],
             "anchor": [0, 1]},
            label(progress_text, [0, S(240), 0, dh], align="left",
                  pos=[0, pw + S(24), 1, -S(10) - S(12) - 8], anchor=[0, 1]),
            {**bar(value, S(250), S(12)), "pos": [0, pw + S(24), 1, -S(10)], "anchor": [0, 1]}]
    if reward_icon:
        rs = S(40)
        kids.append(icon(reward_icon, [0, rs, 0, rs], pos=[1, -S(22), 1, -S(10) - dh - S(4)],
                         anchor=[1, 1]))
        kids.append(label(reward_text, [0, S(80), 0, dh], pos=[1, -S(6), 1, -S(6)], anchor=[1, 1]))
    return {"type": "panel", "name": "Quest", "colour": "slot", "alpha": 0.15,
            "shadow": False, "corner": CORNER, "size": [1, 0, 0, H], "children": kids}


def bar(value, w, h, colour="green", track="slot"):
    """RA2 progress: a thin dark track with the fill flush inside it, no inset ring."""
    return {"type": "frame", "name": "Track", "colour": track, "size": [0, w, 0, h],
            "corner": 0.5, "children": [
                {"type": "frame", "name": "Fill", "colour": colour, "size": [value, 0, 1, 0],
                 "corner": 0.5, "outline": False}]}


def rarity_bar(name, pct, rarity, w=180, h=34):
    """Odds bar: rarity gradient (rainbow is a real multi-stop gradient) + studs,
    name left, percent right."""
    H = max(S(h), TH(24) + S(8))
    return surface({"type": "panel", "name": f"Odds{name}", "colour": rarity,
                    "size": [0, S(w), 0, H], "children": [
                        label(name, [0.5, 0, 0, TH(24)], align="left", pos=[0, S(10), 0.5, 0],
                              anchor=[0, 0.5]),
                        label(pct, [0.3, 0, 0, TH(24)], align="right", pos=[1, -S(10), 0.5, 0],
                              anchor=[1, 0.5])]})
