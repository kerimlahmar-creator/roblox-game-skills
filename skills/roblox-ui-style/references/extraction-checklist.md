# What to pull out of each reference image

Work through every image with this list. Write findings straight into the style's
STYLE.md; measure colours with `scripts/colours.py`, never guess a hex.

## 1. Get the scale right first
- `colours.py info ref.png` - the real pixel size. You see the image scaled down;
  every coordinate you pass to `sample`/`region` must be in REAL pixels.
- Convert measured sizes to the 1280x720 reference frame roblox-ui authors in:
  `px_at_720 = px_in_ref * 720 / ref_height`. A stroke that is 6px on a 1080p
  screenshot is 4 at 720. Record the 720-frame value.

## 2. Colours (sample, do not eyeball)
- `colours.py dominant` for the overall palette, then `sample` / `region` on:
  window body, header, slot, outline, shadow, each button colour, text fill, text
  stroke, currency text, each rarity colour.
- Sample a FLAT interior point, never an edge (anti-aliasing) or a gradient end.
  For a gradient, sample top and bottom and note both.
- Translucent panels: sample over a dark and a light bit of world if possible;
  the difference tells you the alpha.

## 3. Geometry
- Corner radius as a fraction of the element's short side (roblox-ui `corner` is a scale).
- Outline thickness, shadow offset, padding inside windows, gap between tiles.
- Window size as a fraction of the screen.

## 4. Type
- Pick the closest font roblox-ui supports. Rounded chunky = FredokaOne.
- Is heading text outlined? How thick vs the letter height? All caps?
- Body text: outlined or plain?

## 5. Components
For each of: window, header, close, tab, tile, slot, buy button, bar, HUD pill,
side buttons - one line on how it is built in terms of the depth stack (shadow,
face, gradient, stroke, pattern). If a component cannot be built from roblox-ui's
elements, say so in "Known gaps".

## 6. The signature
After all images, name the 3-5 details that would make someone say "that's
<game>" - these are what golden.png must reproduce, and what BUILD mode checks
every page against.

## Ownership note
A style is a *language* - colours, shapes, proportions. Do not copy another
game's logo, mascot art, icon images or exact wordmarks into a build; generate
your own icons with roblox-ui in the learned icon style.

## 7. Motion (from recordings, not stills)
Record one interaction per clip (idle, hover, press, open, close), find the event on a
10 fps overview sheet, then pull 60 fps frames around it. For each moving element pick a
flat colour from the SETTLED frame and run `track.py`; for brightness changes (hover,
backdrop) use `track.py --lum` on a small patch. Write down per event:
- what moves first and what follows (a header fading in after the body is `openFade`)
- start offset / scale, overshoot, settle time, and the fitted easing
- brightness ratios (hover darken, backdrop dim)
- anything moving with NO input: period, and whether elements move together or at random
Mark every number judged by eye (blur strength, glare opacity) as such.
