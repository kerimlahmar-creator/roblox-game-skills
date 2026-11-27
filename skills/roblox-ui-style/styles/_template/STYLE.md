# Style: <name>

> Learned from: <what the references were, e.g. "6 screenshots of Raise Animals 2: HUD, shop, index, rewards">
> Learned on: <YYYY-MM-DD>. Reference images are NOT kept; this file and theme.json ARE the style.

## In one sentence
<What a player would say it looks like. e.g. "Dark translucent windows with candy-coloured headers, chunky white outlined text, glossy green buy buttons.">

## Mood and density
- Light or dark ground: 
- How busy: (sparse / medium / packed grids)
- Corner feel: (soft pills / chunky rounded / sharp)

## Colour roles (exact hexes live in theme.json `palette`)
| Role | Palette name | Where it appears |
|---|---|---|
| Window body | panel | |
| Window header | | |
| Slot / well | slot | |
| Primary action (buy) | green | |
| Secondary action | | |
| Close button | red | |
| Currency text | | |
| Rarity colours | | common > ... > secret |

## Typography
- Font: (closest of FredokaOne / BuilderSans / SourceSans / Montserrat / Merriweather)
- Headings: case, stroke weight, colour
- Body: stroke or not, colour
- Numbers: (abbreviated 1.2K? coloured? stroke?)

## Surfaces
- Outline: thickness relative to a 1280x720 frame, colour
- Shadow / depth: offset, colour
- Gradient: top-lit? how strong?
- Pattern layer: (stripes / dots / none) with opacity
- Translucency: panel alpha

## Components (how THIS style draws each one)
- **Window**: header shape, title placement, close button position + shape
- **Buy / price button**:
- **Tab**: active vs inactive
- **Item tile / card**: icon size, name placement, rarity strip, price placement
- **Slot**:
- **Progress bar**:
- **HUD currency pill**:
- **Side menu buttons**: (icon-only? label under? stacked left?)
- **Notification / popup**:

## Motion (measured with frames.js + track.py; say which numbers are by eye)
- Open: (slide/pop/instant) offset or start scale, easing, settle time; do parts fade in later?
- Close:
- Backdrop: world dim (0..1), blur
- Hover:
- Press:
- Idle: (glare sweeps, pulses) period, random or in sync

## Devices
- What the PC layout keeps from the reference, and what phone / console change
  (and why: touch targets, thumbstick zone, TV-safe margin)

## Layout conventions
- Where the HUD lives (corners, side bars)
- Window size relative to screen, centred?
- Grid columns, gaps

## Icons
- Style: (3D-rendered glossy / flat with outline / emoji-like)
- Outline: 
- Prompt anchor for roblox-ui's icon manifest `style` field:

## Signature details (the 3-5 things that make it THIS game)
1. 
2. 
3. 

## Do not
- 

## Known gaps vs the references
<What the roblox-ui renderer could not reproduce, found when building golden.png. Be honest here.>
