"""<style> kit: roblox-ui's ui_kit with the components the reference draws
differently, sized PER DEVICE. Pages import THIS, never ui_kit directly.

    import sys; sys.path.insert(0, "<this folder>")
    from kit import *
    for device in DEVICE_NAMES:
        use_device(device)          # "pc" | "phone" | "console"
        spec = page("Shop", [...])  # -> ScreenGui "Shop_pc", UIDevice="pc", UIPage="Shop"

EVERY SIZE YOU PASS IS A PC SIZE: the size measured off the reference at the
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
    "pc": {"u": 1.0, "target": 24, "textH": 20, "mx": 8, "my": 44, "mb": 12, "winH": 640},
    "phone": {"u": 1.6, "target": 88, "textH": 36, "mx": 12, "my": 44, "mb": 12, "winH": 690},
    "console": {"u": 1.3, "target": 44, "textH": 30, "mx": 80, "my": 44, "mb": 44, "winH": 620},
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
    """A gap: scaled, and never under roblox-ui's 8px - RA2 packs things 6px apart,
    which reads the same at this size, and verify_ui holds every page to 8."""
    return max(S(v), 8)


# The reference's surface print, if it has one (roblox-ui patterns.py names).
STUDS = {"name": "dots", "colour": "#000000", "opacity": 0.1, "tile": 64}
SPLIT = {"name": "sheen", "colour": "#FFFFFF", "opacity": 0.15}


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


def surface(node, studs=True, shine=False):
    """The RA2 print on a coloured panel/button: studs, else the split. shine opts
    the surface into the idle glare sweep (UIController plays it)."""
    node["pattern"] = STUDS if studs else SPLIT
    if shine:
        node["shine"] = True
    return node


def button(name, colour, w, h, children=None, **kw):
    """A clickable surface at PC size w x h, sized for the device."""
    return ui_kit.button(name, colour, [0, T(w) if w else 0, 0, T(h)], children or [], **kw)


def caption(text, h, scale=0.8, **kw):
    """A centred caption inside a control of PC height h."""
    return centred(label(text, [1, -S(10), 0, TH(h)], scale=scale, **kw))


# --- the style's components go below, written in the reference's PC sizes with
# S / T / TH / G. A minimal window to start from:

def window(title, w, h, accent="blue", body=None, close=True):
    hh = max(S(64), T(48) + 2 * S(8))
    kids = [label(title, [0, S(300), 0, TH(34)], align="left", pos=[0, S(18), 0, hh // 2],
                  anchor=[0, 0.5])]
    if close:
        kids.append(ui_kit.button("Close", "red", [0, T(48), 0, T(48)], [caption("X", 30)],
                                  pos=[1, -S(8), 0, hh // 2], anchor=[1, 0.5], closes=True))
    if body:
        kids.append(body)
    return {"type": "panel", "name": "Window", "colour": "panel", "modal": True,
            "size": [0, min(S(w), 1240), 0, min(S(h), M["winH"])],
            "pos": [0.5, 0, 0.5, 0], "anchor": [0.5, 0.5], "children": kids}
