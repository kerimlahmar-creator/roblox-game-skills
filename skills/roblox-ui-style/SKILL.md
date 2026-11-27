---
name: roblox-ui-style
description: Learn a Roblox UI style ONCE from a reference game or reference images - measured palette, theme, component kit, written style guide, golden mockups AND its animations (window open/close, hover, press, idle shine, backdrop dim) measured frame by frame from screen recordings - and save it inside this skill, so every later Roblox UI is built in that style with NO reference images needed, as one layout per device (phone, PC, console). Two modes - LEARN (screenshots + recordings in, saved style out) and BUILD (any HUD, shop, inventory, index, quest or popup page in the remembered style, via roblox-ui). Use whenever the user shares UI reference images or screenshots, names a game whose UI they want copied, says "make my UI look like this / like <game>", "learn this style", "remember this UI style", "copy the animations", or asks for any Roblox UI page after a style has been learned ("make a shop", "build the rebirth popup in my style"). Also use to list, switch or refine learned styles.
---

# Roblox UI in a learned style

This skill sits ON TOP of `roblox-ui`. `roblox-ui` builds pages from a JSON spec
and a theme; this skill decides what that theme, those components and their
MOTION should be, by learning them from a reference once and writing the answer
down here.

**The memory is the `styles/<name>/` folder, not the images or videos.** After
LEARN they can be deleted. Everything BUILD needs is in:

| File | What it remembers |
|---|---|
| `STYLE.md` | The written guide: colour roles, type, surfaces, every component, layout, motion, signature details, do-nots, known gaps |
| `theme.json` | Measured numbers in `roblox-ui`'s theme format: palette (incl. multi-stop gradients), stroke, corner, shadow, font, and the measured `motion` block |
| `kit.py` | `roblox-ui`'s `ui_kit` with this style's components, **sized per device** (`use_device("pc"/"phone"/"console")`) |
| `golden.py` -> `golden.png`, `golden_phone.png`, `golden_console.png` | The style's pages rebuilt for every device, each passing its own device's checks. The style's visual memory |

```bash
S=~/.claude/skills/roblox-ui-style/scripts
python3 $S/style.py list          # learned styles, * = active
```

Start every use with `style.py list`. **No style learned -> LEARN. Otherwise -> BUILD.**
If the user names a style, use it; new images or recordings of the same game -> REFINE.

---

## LEARN: reference -> saved style

### 1. Collect stills
- Images in chat: get the file paths (`colours.py` needs files on disk); screenshots
  dragged into chat usually sit in `~/Desktop` / `~/Downloads`, newest first.
- A game the user names: open it (`open "roblox://placeId=<id>"`), take control with
  the computer-use tools, and capture each screen losslessly with
  `screencapture -x -o -l <windowid> ref.png` (the window id is in the computer-use
  screenshot result). Background app clicks only HOVER in Roblox - take full-screen
  control. Never spend currency or Robux: click only free buttons.
- Aim for the HUD plus every window type (shop, index, rewards, upgrade, quests,
  popups). Copy into the scratchpad, never the skill folder.

```bash
python3 $S/style.py new <name>     # scaffolds styles/<name>/ from styles/_template
```

### 2. Read and measure each still
Work through `references/extraction-checklist.md` per image, then MEASURE:

```bash
python3 $S/colours.py info ref.png                   # real size - you see it scaled
python3 $S/colours.py sample ref.png 412,96 640,300  # real-pixel coords, flat interiors
python3 $S/colours.py region ref.png 300,80,900,140
python3 $S/colours.py dominant ref.png --k 12
```

**Never write a hex you did not sample.** Convert every size to the 1280x720 frame
(`px * 720 / game_area_height`). Multi-colour gradients (rainbow bars, gradient
headings) are sampled as a row/column of points and written as multi-stop palette
entries (see roblox-ui "Gradients beyond two stops").

### 3. Record and measure the MOTION
Stills cannot show animation. Record the game while you drive it, then measure:

```bash
screencapture -v -V 10 -x rec.mov &          # 10 s of screen video (run in background)
#   ...meanwhile: idle 3 s, hover a button 1.5 s, move off, press-and-hold, open a
#   window, wait 2 s, close it. One recording per interaction is easiest to read.
osascript -l JavaScript $S/frames.js "$PWD/rec.mov" "$PWD/ov" 10 0 10 480   # overview frames
python3 $S/sheet.py ov ov.png --cols 10                                       # ONE look: find the events
osascript -l JavaScript $S/frames.js "$PWD/rec.mov" "$PWD/f" 60 3.3 4.7 900  # 60 fps around one event
python3 $S/sheet.py f win.png --crop 190,160,710,470 --every 2               # see what moves
python3 $S/track.py f --hex ED5300 --tol 30 --region 150,150,750,250         # position/scale/fade of one element
python3 $S/track.py f --lum 700,440,830,520                                  # backdrop dim (world brightness)
```

`frames.js` is JavaScript for Automation + AVFoundation (ships with macOS; ffmpeg and
a matching Swift toolchain are often missing). `track.py` follows one element by a
flat colour sampled from the settled frame and prints its box per frame plus a
summary: start, settle time, start scale/offset, overshoot, coverage (a fade shows
as coverage rising at constant size) and the closest Roblox EasingStyle.

Measure each of these and write them into `theme.json` `motion` (key list in
roblox-ui "Motion is data too") and STYLE.md's Motion section:
- **open**: slide or pop? offset/scale at the first frame, overshoot, settle time,
  and whether parts (the header) fade in LATER than the body - that is `openFade`.
- **close**: count frames - many games close in one.
- **backdrop**: `--lum` on a patch of world beside the window -> `dim` = 1 - final/initial.
- **hover / press**: `--lum` on the button. Brightness change = `darken`; size change = `scale`.
- **idle**: anything moving with no input (glare sweeps, pulsing badges) - note the
  period and whether elements move together or at random.
Blur strength and glare opacity can only be judged by eye; say so in the theme comment.

### 4. Write the style
- `theme.json`: palette with `roblox-ui`'s role names (`panel`, `panelAlt`, `slot`,
  `gold`, `green`, `red`, `blue`, `ink`, `inkSoft`, `onDark`, ...) plus extra roles
  (`cash`, rarity colours, gradient text). `ink` is text ON panels - white if panels
  are dark. The measured `motion` block.
- `STYLE.md`: every template section. Signature details, Motion and Known gaps
  matter most later.
- `kit.py`: components the reference draws differently from `ui_kit`, written in
  the reference's **PC sizes** and passed through the device helpers - `S(v)` scale,
  `T(v)` clickable (never under the device's minimum target), `TH(v)` label height
  (never under its text floor), `G(v)` gap (never under 8px). Copy the
  `DEVICES` table and helpers from an existing style's kit. Mark surfaces that
  shine with `shine=True` and the header group with `canvas` + `openFade`.

### 5. Prove it: golden pages on every device
Edit `golden.py` so its pages mirror the reference screens in PC proportions, then:

```bash
python3 ~/.claude/skills/roblox-ui-style/styles/<name>/golden.py   # builds + verifies all devices
python3 $S/compare.py --refs <refs...> --built styles/<name>/golden/Hud_pc.png ... --out compare.png
```

`golden.py` exits non-zero if any device variant fails its `verify_ui` profile -
fix the KIT (never weaken a check), then look at `compare.png` once per round.
Look at `golden_phone.png` / `golden_console.png` once too: a phone layout may need
a different arrangement (bars side by side to clear the thumbstick), not just a
bigger one. Anything `roblox-ui` cannot render goes in **Known gaps**, honestly.

### 5b. Match component by component in Figma (when it "still looks off")
Whole-screen comparisons hide WHY a style reads wrong. Cut each component from a 720p-scaled
reference (a tile, a bar, a tab, a header, a card), put it in a Figma file beside a rebuild
made ONLY from layers roblox-ui can emit (gradient, sheen band, inner lip, studs image,
outline, stroked text), and tune the rebuild until the pair matches at 5x zoom. Then port the
numbers into theme.json / kit.py. The raise-animals pass found what no metric had: a light
sheen band (not a dark corner), an inner lip (not a shadow slab), dark-topped headers and
rarity tiles. Keep the file's link in STYLE.md.

### 6. Prove the motion in Studio
The PNG cannot show motion or catch Roblox-only render bugs (a text stroke in
`Border` mode drew boxes round every label, invisible in every PNG). With the user's
OK, in a PLAY session (changes are discarded when it stops): build one test page
into the player's PlayerGui on the Client datamodel, start the controller there
(filtered to screens carrying `UIDevice`, so the game's own UI is untouched), sample
Position / GroupTransparency / camera effects every 40 ms through open and close,
screenshot, then destroy everything you added. `loadstring` and HTTP are usually
off, so send the builder code itself; keep the test page small.

### 7. Seal it
- Show the user `compare.png` + the device sheets; corrections go into the style files.
- `python3 $S/style.py use <name>` if it should be the default.
- Delete the references; never copy them into the skill. Learn the language, not
  the assets.

### REFINE (more references of a learned style)
Steps 2-6 on the new material, EDITING the existing files; note what was added
and when in STYLE.md's header.

---

## BUILD: any page in the remembered style

1. `python3 $S/style.py show [<name>]` - read STYLE.md fully, look at `golden.png`
   once. That is the whole reference.
2. Write page functions that `from kit import *` and build with `window()`,
   `hud_tile()`, ... in **PC sizes**, then loop the devices - exactly as `golden.py`
   does:

   ```python
   for device in DEVICE_NAMES:          # "pc", "phone", "console"
       use_device(device)
       spec = shop()                    # page("Shop", ...) -> ScreenGui "Shop_<device>"
   ```
   Never import `ui_kit` directly, never hardcode a hex. If the game already has a UI
   generator, extend it and point it at the style's kit/theme.
3. Build and check each spec with `roblox-ui` (all its rules apply - sentinel labels,
   layout hygiene; each variant against its own device profile):

   ```bash
   python3 ~/.claude/skills/roblox-ui/scripts/ui_build.py Shop_pc.json --out build --icons <icons>
   python3 ~/.claude/skills/roblox-ui/scripts/verify_ui.py Shop_pc.json
   ```
4. Ship `references/UIController.client.lua` from `roblox-ui` (one LocalScript) - it
   picks the device variant, scales, and plays the style's motion from attributes.
5. **Style check** before showing the user: go through STYLE.md's Signature details,
   Motion and Do-not lists by name, then `compare.py --refs golden.png --built
   <page>.png` and look once.
6. A component the kit lacks goes INTO `kit.py` (so the next page gets it), sized
   with `S/T/TH/G`.

Icons: the style's `icons/` folder (pass `--icons styles/<name>/icons`). For new icons,
add them to the style's `icons.json` and run roblox-ui's pipeline with it -
`gen_icons_cf.py` (a manifest may set `head`/`tail` to replace the flat-vector framing),
`icon_cutout.py`, then `scripts/deshadow.py` here (strips the shadows, discs and
pedestals image models bake in even when told not to), and LOOK at the set on a dark
panel. Keys: `CF_ACCOUNT_ID` / `CF_API_TOKEN`; never print them.

---

## Rules
- **Styles live in `~/.claude/skills/roblox-ui-style/styles/`** - that is what makes
  them remembered across projects and sessions.
- **Measured, not guessed**: every hex from `colours.py`, every size converted to
  the 1280x720 frame, every motion number from `track.py` (say which are by eye).
- **Every device passes its own checks.** Faithful on PC, 44pt on phone, TV-safe on
  console - one per-device layout, never one compromise layout.
- **A style without golden sheets is unverified** - `style.py list` says so.
- **Learn the language, not the assets**: no logos, mascots, icon images or wordmarks.
- Corrections go into the STYLE files, not just one page.
