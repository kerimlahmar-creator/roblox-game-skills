# The rules a restyle must keep

Every rule here was a real defect a user had to point out on Egg Raiders (2026-10-24), in
roughly the order they were found. They are why the restyle looks finished instead of
"AI-made". Each says WHERE it is enforced, so you know which check catches it.

## Name contract (the restyle must not break the game)
1. **Every name the game's scripts look up survives**, under the same name, with a compatible
   class: a script that sets `.Image` needs an ImageLabel, `.CurrentCamera` a ViewportFrame,
   `.CanvasSize` a ScrollingFrame. ScreenGuis keep their names (the per-device variants
   `Shop_pc` are renamed back to `Shop` by UIController). → `contract_check.py`.
2. **The game's templates stay single.** A script clones its one row/card template; the extra
   copies a mockup needs carry `PreviewOnly` and UIController destroys them on adopt.
   → build_pages.py + UIController.
3. **Don't double-toggle pages.** Set a HUD button's `opens` only if the game's scripts do NOT
   already toggle that page on click; both together open-then-close it. Same for a page's close
   button: keep the game's name (`close` in the plan) so its own handler still fires.
4. **Never edit the game's scripts** unless the user asked; fix the plan instead. Back up every
   replaced ScreenGui / module (make_installer.py does: ServerStorage.UIBackup_<time>).

## Look (the style)
5. **Everything is in the button style**: every list row is a coloured, studded, glossy surface
   like a HUD button - never dark grey rows, never flat panels. → build_pages.py rows.
6. **An item shows its ICON (or its 3D model), never a flat colour swatch.** Every row has an
   item slot; animals/pets/eggs/items with models go in with `UIStyleKit.viewModel`.
7. **Icons all carry an equally thick black outline, their own dark outline counted in**
   (style kit `OUTLINE_TOTAL`), and the outline is never clipped (the icon group is padded).
   An icon variant with no outline of its own is never used (`icon_match.py` BAD).
8. **One icon family.** Use the icon library (gvesster pack) first; generate only what it
   lacks, in its flat navy-outline look, and look at the set together before shipping.
9. **Text-only buttons have centred text**; a button with an icon puts its name under it.
10. **Text is the style's font with its stroke and shadow**; letters with holes have black,
    not transparent, holes (the shadow-label face).
11. **A notification badge is ONE red circle** (depth 0: no shadow circle under it).
12. **Rarity tiles are dark at the top fading into the rarity colour**; the top tier is the
    rainbow gradient. Unfound items are black silhouettes on that tile, with their odds.

## Layout
13. **Nothing overlaps.** No text on an icon, no text on text, no icon on a neighbour, at any
    device size. → verify_ui.py `text_on_icon` / `sibling_overlap`, then `live_check.lua`.
14. **A window covers the HUD's top tab row completely, or not at all** - never half. The kit
    places windows so the header starts above the tabs. → live_check.lua `[tabs]`.
15. **One layout per device** (pc, phone, console), each passing its own checks: 44pt targets
    and thumbstick/jump zones on phone, TV-safe margins on console, Roblox's player list zone.
16. **A short list gets a window sized to it** (`fit`), not a tall black box with two rows.
17. **An empty page is a real screen**: big icon, what happened, what to do, a button.
18. **The left nav of a grid page sits at the top**, not centred (list alignment matches the
    preview). Category tabs: active green, the rest grey.
19. **Tiles/cards are big enough for their art** - the 3D model or icon fills the middle;
    labels hug the edges.

## Motion and sound
20. **Hover**: the button grows, darkens, a glare sweeps across, neighbours are pushed aside,
    and its icon pops and wiggles. **Press**: squash. **Open**: slide-up with backdrop dim/blur.
    All from the style's theme `motion`, played by UIController. No button has two glare
    layers (cloned rows re-wire, they must not stack). → live_check.lua `[layers]`.
21. **Sounds are soft**: a short click on every press, a bubble pop when a window opens,
    volume ~0.2-0.25, slight pitch variation. Never a loud or long sound for UI.
22. **The tutorial pointer hides while a window covers what it points at.**
