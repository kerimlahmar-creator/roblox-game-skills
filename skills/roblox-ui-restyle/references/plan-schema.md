# Restyle plan (plan.json)

One file describes the whole game's UI by ROLE, using the game's own instance names.
`propose_plan.py` drafts it from the inventory; you correct it; `build_pages.py` builds it.
A complete working example: `examples/plan.example.json`. Keys starting with `_` are notes
the draft leaves for you (ignored by the builder).

```jsonc
{
 "game": "My Game",
 "style": "raise-animals",          // a learned roblox-ui-style style (kit + theme + icons)
 "replaces": ["OldMenu"],           // extra ScreenGuis the installer backs up and removes
 "runtime_parent": "RS",            // where runtime modules go (RS = ReplicatedStorage)
 "hud": {
  "name": "MainHUD",                // the game's HUD ScreenGui name
  "wallet": {                       // bottom-left: stats over the currencies (biggest last)
   "stats":    [{"name": "SpeedLabel", "samples": ["Speed 9999"]}],
   "currency": [{"name": "CoinsLabel", "icon": "coins", "samples": ["999.9T coins"], "colour": "cash", "row": "CoinsRow"}]
  },
  "tabs": [                         // top-centre row (3 = the middle one is wider on PC)
   {"name": "ShopButton", "text": "Shop", "colour": "hdrBlue", "opens": "Shop"}
  ],
  "timers": [{"name": "EventLabel", "samples": ["2X COINS 4:59"], "gradient": "goldText"}],
  "left_tiles":  [{"name": "PetsButton", "text": "Pets", "icon": "pets", "colour": "hdrPurple", "opens": "Pets"}],
  "right_tiles": [{"name": "GiftButton", "text": "Gifts", "icon": "gift", "colour": "hdrPurple",
                   "badge": "GiftBadge"}],          // badge: true (named Badge) or the game's name
  "actions": [{"name": "AutoButton", "samples": ["Auto: ON", "Auto: OFF"], "w": 240, "hidden": false}]
 },
 "pages": [
  {"name": "Shop", "title": "Shop", "accent": "hdrBlue", "kind": "list",
   "w": 660, "h": 480,              // PC size; the kit scales per device
   "fit": false,                    // true: window height fits the example rows (short lists)
   "close": "CloseButton",          // the game's close-button name (default "Close")
   "note": {"name": "RestockLabel", "samples": ["Restock in 4:59"]},   // header right
   "row": {
    "container": "List",            // the game's list frame (becomes a ScrollingFrame)
    "names": {"row": "ItemTemplate", "title": "ItemName", "sub": "ItemDesc"},
    "template_hidden": false,       // true if the game keeps its template invisible
    "slot": {"frame": "Well", "image": "Icon"},   // image: the game's ImageLabel (plain, it sets .Image)
                                    // or {"name": "Well"}: an outlined icon you set with UIStyleKit.setIcon
    "colour": "cardBlue",           // row surface colour (palette name)
    "examples": ["boost", "luck", "vip"],         // icons for the mockup rows
    "title_samples": ["x2 Coins"], "sub_samples": ["Doubles coins"],  // or "title"/"sub": fixed text
    "input": {"name": "CodeBox", "hint": "Type a code..."},           // instead of a subtitle
    "progress": {"w": 150, "name": "Track", "text": "Progress"},      // a bar left of the buttons
    "sections": ["Daily"],          // a heading template ("section_name", default "Section")
    "buttons": [{"name": "BuyButton", "samples": ["R$ 499", "Owned"], "colour": "gold", "w": 120},
                {"name": "Info", "text": "Info", "colour": "grey", "w": 90}]
   },
   "empty": {"icon": "egg", "text": "Nothing here yet!", "sub": "Do X to get one.",
             "button": {"name": "GoButton", "text": "Go"}, "name": "Empty", "frame": "EmptyState"}
  },
  {"name": "Pets", "title": "Pets", "accent": "hdrPurple", "kind": "grid",
   "grid": {
    "container": "Grid", "card": "PetCard", "template_hidden": false,
    "names": {"name": "PetName", "odds": "PetBoost", "art": "PetImage", "art_class": "ViewportFrame"},
    "nav": [{"name": "AllTab", "text": "All"}, {"name": "EquippedTab", "text": "Equipped"}],
    "nav_heading": "- Pets -",
    "nav_notes": [{"name": "PetCount", "samples": ["99/100"]}],
    "search": true,                 // a header search box (UIStyleKit.search wires it)
    "side": 106,                    // tile size at PC
    "rarities": ["common", "rare", "epic", "legendary", "rainbow"],   // mockup tile colours
    "odds_samples": ["x99.9"], "name_samples": ["Golden Dragon"], "examples": ["pets"]
   }}
 ]
}
```

Palette names come from the style's theme.json (raise-animals: `hdrBlue hdrPink hdrGreen
hdrPurple hdrOrange cardBlue cardOrange cardTan cardCrimson purple green gold red blue grey
common rare epic legendary rainbow`). Icon keys are files in the style's `icons/` folder;
`icon_match.py install` fills missing ones from the library.
