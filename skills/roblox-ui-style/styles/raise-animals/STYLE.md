# Style: raise-animals

> Learned from: Raise Animals 2 (place 131471702049565), 2026-10-24 - 10 in-game
> screenshots (HUD, Daily Rewards, Halloween Daily, offline popup, Store, Index, Upgrade,
> Skills tree, Quests, Lasso) and 3 screen recordings (window open/close, hover, press,
> idle) measured at 60 fps with frames.js + track.py.
> Refined 2026-10-24: per-device layouts (pc/phone/console), measured motion, multi-stop
> gradients, gradient headings, selected rim. Verified in a Studio play session.
> Reference images and recordings are NOT kept; this file, theme.json, kit.py and the
> golden sheets ARE the style.

## In one sentence
Chunky voxel-toy UI: dark see-through windows under bright colour-coded header bands
printed with a faint brick-stud texture, gradient tiles split by a darker diagonal
corner, fat white FredokaOne text with a heavy black outline on everything - and windows
that rise into place while the 3D world dims and blurs behind them.

## Mood and density
- Dark ground: window bodies are near-black and see-through (~22% transparency). Colour
  lives in headers, tiles and buttons, never in bodies.
- Medium-packed: 4-column grids, side nav at the left of a window, rows stacked tight.
- Corners: small and blocky (~0.06-0.08 of the short side). Never pill-shaped except
  progress bars and the notification badge.

## Colour roles (exact hexes in theme.json `palette`; [top, bottom] gradients)
| Role | Palette name | Where it appears |
|---|---|---|
| Window body | panel (alpha 0.22) | every window, quest list |
| Inner row / list bg | panelAlt, slot | quest rows, lasso list |
| Header: rewards/daily | hdrOrange | Daily Rewards, Play button |
| Header: shop/store | hdrBlue | Store window, Store HUD bar, Edit Zoo |
| Header: index/quests | hdrPink | Index, Quests |
| Header: upgrade | hdrGreen | Upgrade, Upgrade tile |
| Header: skills/event | hdrPurple | Skills tile, Lasso odds |
| Primary action / active tab / price | green | Buy, Claim, 1M$, active nav entry |
| Inactive tab / locked / status | grey | side nav, Locked, In Progress |
| Secondary tab | blue (dark steel) | Weekly |
| Premium price | gold | x10 799 bundle buttons |
| Close / Sell | red | X button, Sell |
| Badge | badge | red number circle on HUD tiles |
| Rarity | common, rare, epic, legendary, **rainbow** (horizontal 4-stop) | index tiles, odds bars, reward cards |
| Gradient headings | goldText (DAY 6), prismText (DAY 7) | `textGradient` on labels |
| Selected rim | rim | light frame round the claimable / special card |
| Money text | cash `#8AFC4D` | the big cash counter |
| Stat text | statText `#FBE897` | "Zoo Value : 1$/s" |
| Accent heading | accentText `#FFFE54` | "- Index -" nav title, "Featured" |

## Typography
- Font: FredokaOne (RA2 uses a near-identical rounded heavy face).
- Almost all text: white, Title Case, heavy black stroke (textStroke 3; 4 on the cash
  counter). Even text on bright buttons is white+stroke, never dark ink.
- Sub-text (quest descriptions): grey `inkSoft`, no stroke.
- Numbers: unit glued on: `14.5K$`, `1M$`. Odds as `1 in 26`.
- Window titles LEFT-aligned in the header; everything else centred.

## Surfaces (re-matched 2026-10-24 in Figma: https://www.figma.com/design/Ia1edITs2OjgSzR983dOXW)
Each component was rebuilt in Figma on top of a cut of the real RA2 component until they
matched; the "Match" page holds the pairs, "References" the full screens and our v2 pages.
What that pass corrected, and what kit.surface() now does:
- **Lip, not shadow**: a darker strip (bottom colour x0.62) INSIDE the bottom edge; no
  separate shadow slab under the element (`depth: 0`, `lip`).
- **Sheen band, not a dark corner**: buttons carry a hard-edged light band across the face at
  45 degrees, from 30% to 60% of the diagonal, ~45% opaque (`sheen`). Bands/headers and rarity
  tiles have none.
- **Dark-top surfaces**: window headers and rarity tiles run DARK at the top to bright at the
  bottom (hdrPink #991E1C -> #C92A59; common #0B0F03 -> #6FC03E). Buttons are light-topped
  and bright at the bottom (green #B2DA6E -> #74DD44); the lip supplies the dark.
- **Studs**: dark "L" marks ~16px apart (tile 64), ~1.6px strokes, 30% black - clearly
  visible, as on RA2's tiles and bars (second pass, after user feedback: 22px/16% was too faint).
- **Corners**: nearly square - 2px (kit CORNER), not a fraction of the size.
- **Third pass (user feedback, 7x zoom of RA2 buttons)** - the button construction is:
  3px black outline (theme stroke 3) / light 2px RIM inside it (bars and buttons only, not
  square tiles) / saturated, fairly flat BODY / soft GLOSS image (pattern "gloss": light below
  a curved hill edge, cut by a diagonal) in the body's own hue lifted 55%, ~85% on buttons,
  ~35% on square tiles / FAINT studs (14%, ~19px apart) / inner LIP. Button text: 4px ROUND
  outline (theme textJoin Round). The hard 45-degree sheen band was wrong and is no longer used.
- **Fourth pass (user feedback)**: font is **Gotham Black** (Roblox GothamSSm, weight Heavy);
  every label is a black stroked SHADOW copy with the coloured face nudged (-1,-2) up-left -
  shadow to the bottom-right, thin outline elsewhere, BLACK letter holes (theme textShadow;
  UIController / UIKit.label mirror .Text/.TextColor3 onto the Face). Corners square (kit
  CORNER 0 + theme strokeJoin Miter). A translucent WHITE rim (45%) inside every outline.
  Studs: two-tone (light rounded square + dark L down the left and along the bottom), 4x4
  per tile, TileSize = the tile's own size so they align to its edges. Glare: whitest in the
  bottom-left and top-right corners, fading toward the label. Icons are OFF for now
  (kit SHOW_ICONS = False leaves empty IconSlot frames).
- **Fifth pass (user feedback, measured)**: outline 3.5px (RA2 measured 3.2-3.5px at 720p),
  round-joined, corner 2px -> a soft ~5.5px outer corner. Text: 3.5px black shadow-copy stroke
  + 1.5px stroke on the face. Studs are ROBLOX'S OWN studs texture, rbxassetid://3014551673
  (Creator Store decal 3014551680, "straight from the game files"), 2x2 studs per image,
  22% opacity, TileSize = tile/2 so square tiles show exactly 4x4. Captions keep 7-9px off
  the outline so text never touches it.
- **Caption placement (measured)**: button captions centre at 57% of the button height
  (kit native_caption, UIKit.button); tile names end ~12% of the tile above its bottom edge
  at textScale 0.74 on PC (phone keeps 0.78 / 8% so names stay >= 11pt).
- **Sixth pass (user feedback + measured)**: palette bodies +10% brighter (RA2 Buy body
  v=0.89 vs ours 0.84); white rim 3px at 60% (RA2: ~2px near-white); studs on bars/buttons
  smaller and fainter (TileSize 24 = ~12px studs, 13%), square tiles keep 4x4 at 22%;
  square tiles get a light diagonal triangle over the lower-right corner (pattern "split",
  white 28%) instead of the corner gloss. Checked and NOT different: bottom outline
  (3.6 vs 3.2px) and visible button gap (4.4px).
- **Hover (user request, 2026-10-24: "make it satisfying")**: grow to 1.08 with Back easing
  (0.16 s), darken 16%, a glare sweeps across (0.35 s), and the other buttons with the same
  parent slide 5px away (theme hover.glare / hover.push). Press squashes to 0.93.
- **Top row**: the middle button is 24% wider than its neighbours (RA2 Edit Zoo 161 vs 130px);
  phones keep equal widths so the row clears the player list.
- **Gaps**: Roblox draws the outline OUTSIDE the button, so a visible 4px gap needs
  10px between frames (kit pc gap 10).
- **Packing**: HUD buttons 4px apart on PC (verify_ui's pc profile allows 4; phone keeps 8),
  HUD tiles 74px, top buttons 144x41 at 720p.
- Game code that recolours a rarity card must keep the dark-top look:
  `UIBind.paint(card, colour, "rarity")`.

- Outline: thin black (stroke 2 at 1280x720) on every panel and button.
- Depth: a darker "lip" below headers and cards (shadowOffset 5), from the depth stack.
- Gradient: strong top-light, light top -> saturated bottom.
- `studs` pattern (S2): faint black "L" brick marks, tile 64, opacity 0.13 - headers, HUD
  bars/tiles, index tiles, odds bars.
- `split` pattern (S3): black triangle over the bottom-right at 0.16 - buttons, reward and
  upgrade cards.

## Components (kit.py function in brackets; all sizes are PC sizes, scaled per device)
- **Window** [`window`]: header band ~64 tall, 16px WIDER than the body, 6px above its
  top, title left, optional extras (search, timer, Reset); red close inside the right end.
  The header sits in a CanvasGroup marked `openFade`. Body: dark see-through panel.
- **Close** [`close_button`]: red square (corner 0.06), stroked white "X" text.
- **Buy / price** [`price_button`]: green split button, price as text with unit ("5M$").
  Premium prices use `gold`.
- **Tab / side nav** [`tab`]: grey split bars 118x34, active one green; a yellow
  "- Section -" accentText heading above a nav group.
- **Index tile** [`index_tile`]: 91 square, rarity gradient + studs, "1 in N" top,
  silhouette centre, name bottom. Shines.
- **Reward card** [`reward_card`]: "DAY n" heading (gradient on special days) above a split
  rarity card, art + amount, status button at its foot; `selected` adds the light rim.
- **Upgrade card** [`upgrade_card`]: full-width split card (cardBlue / cardOrange), dark
  icon well left, title + description, green price bottom-right.
- **Quest row** [`quest_row`]: darker card, centred title + grey desc, grey "In Progress"
  pill bottom-left, progress text over a thin flush track beside it, reward right.
- **Odds bar** [`rarity_bar`]: rarity gradient + studs, name left, percent right.
- **HUD** [`hud_bar`, `hud_tile`, `badge`, `stat_line`, `cash`]: wide Store (hdrBlue)
  and Play (cardOrange) bars with the icon POPPING above the bar, a 2x2 grid of studded
  67px tiles (Upgrade, Lasso, Skills, Index) with red badges proud of the corner; a right
  column of the same tiles; Buy / Edit Zoo / Sell split buttons top-centre; stats and
  cash bottom-left as bare stroked text.

## Layout conventions (measured on the PC HUD, fractions of screen height)
- Top action row ~0.12 down, centred. Left menu starts ~0.31 down (Store icon pops above
  it). Right column ~0.31 down. Cash bottom ~0.95. Hotbar bottom-centre.
- Windows centred, ~640x470 at 1280x720; grids 4 columns, 8px gaps.

## Motion (theme.json `motion`; measured from 60 fps recordings unless marked)
- **Open** (`slide`): the window appears at full size and opacity 40px LOW and rises into
  place with Back easing (3px overshoot), settled by ~0.28 s. The HEADER fades in after
  it: starts ~0.22 s in, 0.16 s fade (`openFade` CanvasGroup).
- **Close**: instant - gone in one frame.
- **Backdrop**: the 3D world (not the HUD) dims to ~37% brightness (`dim` 0.63) over
  0.2 s and blurs (`blur` 12 - judged by eye); reverses over 0.2 s on close.
- **Hover**: the whole control - face, text, icon - darkens to 74% (`darken` 0.26)
  within one frame (0.05 s). No grow, no tilt.
- **Press**: clears the hover darkening in ~0.07 s. No scale pop.
- **Idle shine**: a white diagonal glare sweeps each tile/card independently, ~0.25 s per
  sweep, random gaps of 2-5 s (opacity 0.55 / width 0.18 judged by eye).
- Verified in Studio 2026-10-24: slide 50 -> 7 -> 10 px, header 1 -> 0 at 0.28-0.45 s,
  tint 0.37, blur 12, close instant with backdrop back in 0.25 s, hover shade 0.74.

## Devices (kit.py `DEVICES`; every golden page passes its own verify_ui profile)
- **pc**: RA2's real proportions (u 1.0, targets >= 24px). This is the reference look.
- **phone**: u 1.6, every control >= 88px (44pt), text >= 11pt. Store/Play share one row
  and carry no icon so the menu clears the thumbstick zone; HUD tiles 112px; right column
  2x2; Daily shows 4 cards a row.
- **console**: u 1.3, controls >= 44px (64px on the TV), text >= 24px on the TV, HUD
  inside the 5% TV-safe margin; the page fills the TV (scale cap 1.5); B closes, the
  first button is selected for the gamepad.

## Icons (`icons/` - 17 generated + star/close/lock glyphs; manifest `icons.json`)
- Style: glossy 3D toy objects with a thick dark outline, saturated colour, glossy
  highlight, NO baked shadow (roblox-ui adds one). The art FILLS its tile (~62%) and
  stroked labels sit over it.
- Locked/unknown animals are flat near-black silhouettes (`silhouette`, flattened in post).
- Pipeline (2026-10-24, ~5,500 Cloudflare neurons including rerolls):
  `gen_icons_cf.py --manifest icons.json` -> `icon_cutout.py --size 256` -> flatten
  `silhouette` to #0E0C12 -> `scripts/deshadow.py` (strips baked shadows/discs/pedestals)
  -> look at the set on a DARK panel (a white sheet hides halos) -> copy file by file.
- Lessons: the model ignores "no drop shadow" about half the time (deshadow fixes it);
  white or grey subjects get eaten by the cutout (milk became strawberry milk, the bowl
  went blue); "bent into a circle" tripped the NSFW filter (reword, never retry).
- Not uploaded to Roblox yet: the ImageLabels carry `PendingIcon`; upload with
  roblox-ui's `upload_icons.py` (needs an Open Cloud key) to get real asset ids.

## Signature details (check every new page against these)
1. **S1** Colour-coded header band per window, slightly wider than its dark see-through body, title left.
2. **S2** Faint brick-stud "L" texture on coloured surfaces.
3. **S3** Diagonal two-tone: darker triangle in the bottom-right of buttons and cards.
4. **S4** White text with a heavy black stroke everywhere, including on bright buttons.
5. **S5** Square red close button with a text "X" inside the header.
6. **S6** HUD as chunky studded tiles with red number badges; money as bare lime text.
7. **S7** Motion: windows RISE (not pop) with the header fading in after; hover DARKENS;
   idle glare sweeps at random; the world dims and blurs behind an open window.

## Do not
- Do not show an item as a flat colour square: every list row has an `item_slot()` with the
  item's ICON (or the animal's 3D model via UIKit.viewModel). (user, 2026-10-24)
- Do not use dark grey rows: every row is a coloured, studded, glossy surface like a button.
- Do not let a window half-cover the HUD's top tabs: `window()` either covers the whole row
  (default, `window_top`) or none of it.
- Do not leave an empty page as one line of text: show a big icon, what to do, and a button.
- Do not put colour or patterns on window bodies; they stay dark and see-through.
- Do not use dark ink text on buttons; it's always white with a stroke.
- Do not use pill-shaped buttons; corners stay small and blocky.
- Do not put a panel behind the cash/stat readouts.
- Do not mix stroke weights: outline 2, text stroke 3 (4 only for the cash number).
- Do not scale buttons on hover or press - RA2 changes brightness, not size.
- Do not dim the HUD with the backdrop - only the world.

## Known gaps vs the references
- **Spacing**: RA2 packs some elements 6px apart; the kit uses 8px (roblox-ui's minimum).
  Not visible at this size.
- **Phone / console** are deliberately not pixel copies of PC (see Devices).
- **Blur strength and glare opacity/width** were judged by eye, not measured.
- **Toasts** ("Claimed 228$ offline money!") and the floating "+1$" cash popups were
  seen but not measured or built yet.
- **Icons** are generic look-alikes generated for this style, not RA2's art (by design),
  and not yet uploaded to Roblox.
- `verify_ui` warns `wrapper_box` on quest progress tracks - intended (a dark track holding
  its fill).
