---
name: roblox-ui-restyle
description: Restyle an EXISTING Roblox game's whole UI - HUD, every page, every button, whatever they are for (shops, pets, rebirth, codes, settings, trading, quests, inventories, leaderboards, spins) - into a learned polished style (default the Raise Animals 2 look from roblox-ui-style), end to end - read the current UI and the names its scripts depend on, draft a plan by role, pick and outline icons, build one layout per device, keep every script-referenced name and class so the game still works, install it with a backup, add hover/press/open motion and soft click sounds, and prove it in a Studio play test (no overlaps, windows fully cover or clear the top tabs, one-circle badges, no doubled glare). Use whenever the user wants their game's UI to "look like Raise Animals / like this style", "make all my UI look like the buttons", "restyle / reskin / redo / polish my UI", "make the UI not look AI-made", "apply my UI style to every page", or names any menu that should match the rest. For a single new page in a learned style use roblox-ui-style; to learn a new style from references use roblox-ui-style LEARN first.
---

# Restyle a whole game's UI, whatever it is for

This skill turns the process that restyled Egg Raiders into one any game can go through.
It sits on top of two skills and never duplicates them:

| Skill | Gives this one |
|---|---|
| `roblox-ui-style` | the STYLE: `styles/<name>/kit.py` components, theme, icons, motion. Default `raise-animals` |
| `roblox-ui` | the BUILDER: `ui_build.py` (spec to PNG + .model.json + Luau), `verify_ui.py`, `UIController` |

What makes this one different: the game ALREADY has UI and scripts that drive it. The
restyle is decided **by role, not by purpose** (a row of a list, a card of a grid, a tile on
the HUD's side) and it must **keep every name the scripts use**. Read
`references/rules.md` before starting: 22 rules, each one a defect a user had to point out.

```
S=~/.claude/skills/roblox-ui-restyle/scripts
inventory.lua  (Studio, read-only)  -> inventory.json
propose_plan.py inventory.json      -> plan.json  (draft)  -> YOU fix it from the game's scripts
icon_match.py install / upload-list / record                -> every icon present, outlined, uploaded
build_pages.py plan.json --out ui/  -> per-device specs, PNG mockups, Luau installers, verify_ui
contract_check.py inventory.json ui/build                   -> every script name survives
make_installer.py -> install_all.lua (Studio, backs up the old UI) + runtime modules
live_check.lua (Studio play test)                           -> overlaps, tabs, badges, layers
```

---

## 0. One-time setup (per machine)
The icon library is not shipped (the pack's licence does not allow sharing its files). If
`icon-library/catalog.json` is missing, ask the user to download gvesster's free icon pack
(https://gvesster.itch.io/free-icon-pack) and run
`python3 $S/setup_icons.py "<path to the zip or folder>"`. It builds the library and restores
the raise-animals style's pack icons. Icons then need uploading once (step 4).

## 1. Read the game's UI (read-only)
Studio open with the place (Studio MCP). Run `scripts/inventory.lua` with `execute_luau` on
the **Edit** datamodel and save the returned JSON verbatim as `inventory.json`. A big UI
overflows one result: set `ONLY` at the top to one ScreenGui name and run it once per gui,
then merge the `guis` arrays. It returns:
- `guis` - each ScreenGui's tree with positions on a 1280x720 screen, text, images, layouts
- `names` - every quoted name the game's scripts look up (the **name contract**)
- `scripts` - every script that touches UI. **Read them** (script_read / script_grep): how
  each page is opened and closed, which template is cloned, what each label is set to,
  which properties are set on which node (`.Image`, `.CurrentCamera`, `.Text`...).

A Rojo/files project: also read the UI scripts from disk. Note the reference points too:
where the game's own HUD stats, currencies and timers come from.

## 2. Draft the plan
```bash
python3 $S/propose_plan.py inventory.json --out plan.json
```
It guesses tabs / side tiles / actions / currencies by position, pages by "starts hidden +
has a close button", list vs grid by layout or repeated children, the row/card template and
its labels, the close button's name, and an icon per button. Schema:
`references/plan-schema.md`; a full example: `examples/plan.example.json`.

## 3. Fix the plan from the scripts (this is the real work)
Go page by page with the scripts open:
- **Names**: every UI name in `_script_names` must be in the plan where the script expects
  it - `hud.name`, `row.container`, `row.names`, `slot.image`, `grid.names`, `close`,
  button names. A name the script sets `.Image` on is `slot.image` (a plain ImageLabel); a
  ViewportFrame a script frames a model in is `grid.names.art_class: "ViewportFrame"`.
- **Who opens pages**: if the game's script already toggles a page on its button, do NOT
  give that button `opens` (rule 3). If nothing opens it except an `Enabled = true`, either
  works; `opens` gets the style's open animation.
- **Templates**: `template_hidden: true` when the script keeps its template invisible.
- **Samples**: the LONGEST real values each label will show (from the script's format
  strings), so text fit is checked against reality. Fixed captions use `text`/`title`.
- **Kind**: `grid` for collections (pets, items, an index, a backpack), `list` for
  shops/quests/settings/codes/rewards/upgrades; `fit: true` for short lists; `empty` for any
  page that can be empty; `input` for a text field (codes, amounts, names); `progress` for
  anything with progress; `sections` for grouped lists; `nav`/`search` for big collections.
- Delete the `_` keys when done (or leave them: the builder ignores them).
Ask the user only what the scripts cannot tell you (e.g. which of two HUDs to restyle).

## 4. Icons
```bash
python3 $S/icon_match.py plan plan.json            # each icon key: ok / MISSING, suggested library icon
python3 $S/icon_match.py install plan.json         # copy missing ones from the library into the style
python3 $S/icon_match.py upload-list plan.json --stage ui/upload   # the ones without an asset id
```
The library is gvesster's Free Icon Pack (~388 outlined icons after setup, `icon-library/catalog.json`,
`icon-library/gvesster/LICENSE.txt`: fine for commercial games, never edit, resell or
redistribute the files). `icon_match.py suggest "Daily Spin"` shows what it would pick. Nothing fitting:
generate it with roblox-ui's `gen_icons_cf.py` in the pack's look (head "flat cel-shaded
cartoon game icon, ONE single object, centered on plain flat grey", tail "very thick dark
navy outline, two flat tones per colour, small white highlight streak, bold saturated colours,
no drop shadow, no text"), cut it out with `icon_cutout.py`, and LOOK at it beside the pack.
Upload: serve `ui/` (`python3 -m http.server <port> --bind 127.0.0.1`, background), call
the Studio MCP `upload_image` with the staged URLs, save its JSON result, then
`icon_match.py record result.json` (writes the style's `icon_ids.json`). Uploading puts
assets on the user's Roblox account: ask once before the first upload of a restyle.

## 5. Build and check headlessly
```bash
python3 $S/build_pages.py plan.json --out ui/            # all pages x pc/phone/console, verify_ui
python3 $S/contract_check.py inventory.json ui/build      # the name contract
```
Both must PASS. A failure is fixed in the PLAN (or the style kit, if the kit is wrong for
every game) - never by weakening a check. Then LOOK at the PNG mockups
(`ui/build/<Page>_pc.png`, and the phone ones once): labels show their first sample.
Compare against rules.md's Look and Layout sections by name.

## 6. Install (backup first)
Rojo project: copy `ui/build/*.model.json` into the StarterGui folder, and
`runtime/*.lua` + `ui/Icons.lua` into ReplicatedStorage / StarterPlayerScripts as named.
Otherwise:
```bash
python3 $S/make_installer.py plan.json --out ui/ --port 34879
cd ui && python3 -m http.server 34879 --bind 127.0.0.1        # background
```
then `execute_luau` (Edit datamodel), with HttpEnabled toggled on and restored after:
`local m = Instance.new("ModuleScript"); m.Source = HttpService:GetAsync(".../install_all.lua", true); return require(m)`.
It moves every replaced ScreenGui and module into `ServerStorage.UIBackup_<time>` (disabled,
never deleted), installs the page variants, the runtime modules and the `UIController`
LocalScript. Never do this during a play test (stop it first). Tell the user where the
backup is.

**Runtime** (`runtime/`): `UIController` (device variants, scaling, open/close, motion,
glare, hover push, icon pop, click/open sounds, removes `PreviewOnly` mockup rows),
`UIBind` (find/need/setText/paint/list), `UIStyleKit` (`setIcon`, `viewModel`, `input`,
`search`, `tabs`, `rarity`, `empty`, `sound`), `Sfx` + `SoundBank` (a soft verified click
and bubble pop; retune volumes in SoundBank only), `Icons` (generated).
Where the plan added something the game's scripts do not drive yet (an item slot's icon,
a 3D model in a card, an empty state, a search box, category tabs, a code TextBox), add
the few lines to the game's own UI script with UIStyleKit **if the user asked for the
pages to be finished**; otherwise list them for the user.

## 7. Prove it in a play test
Start play, wait for load, run `scripts/live_check.lua` on the **Client** datamodel (set
`TABS_NAME` if the top row has another name). It opens every page and reports overlaps
(glyph boxes, icons, 3D views), half-covered tabs, two-circle badges, doubled glare layers
and icons still pending an asset id. Then look with your own eyes: screenshot the HUD and
each page (computer-use `app_screenshot` of RobloxStudio works in the background; zoom on
tiles and rows), hover a button (real mouse) to see grow/darken/glare/push/icon pop, and
check the console for errors. Stop the play test when done.

## 8. Hand over
Tell the user what changed page by page, where the backup is, what still needs their game
code (step 6's list), and what you could not verify (sound by ear, phone on a real device).

---

## Notes
- **No style yet?** Learn one with roblox-ui-style LEARN, or use `raise-animals`. The kit
  must provide the components listed in `build_pages.py load_kit()`; raise-animals is the
  reference kit.
- **Corrections from the user** go into the style kit / theme (every game benefits), the
  builder (every plan benefits), or rules.md - not into one game's output by hand.
- Tested 2026-10-24 on Egg Raiders (the original), the example pet-miner plan, and a
  plain default-style UI inventory (`examples/inventory.example.json`: draft -> build ->
  contract PASS -> installed in a play test -> live_check PASS).
