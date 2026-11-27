# Roblox game skills for Claude Code

A set of [Claude Code skills](https://docs.claude.com/en/docs/claude-code/skills) that take a Roblox game
from a genre idea to a built, playable, published game: research, design, code, map, 3D models, UI,
animation, VFX, sound, assembly in Studio, playtest and publish.

Most stages run **headlessly** and **prove their output** before anything reaches Studio. Code passes
four gates, maps go through a reachability prover, and sounds are measured in Studio before use.

Read [GAME-DESIGN.md](GAME-DESIGN.md) for the design and engineering lessons behind them.

## The skills

| Skill | What it does |
|---|---|
| `create-roblox-game` | The front door. Runs a game one section per session (research and plan → code → art → sound → playtest → publish) with a `HANDOFF.md` between sessions |
| `roblox-build-orchestrator` | Runs the whole pipeline as a timed, logged build and fans the asset stages out to subagents |
| `roblox-code` | Server-authoritative Luau with Rojo, Wally and Knit, plus four gates (rojo build, lune test, selene, stylua) |
| `roblox-map` | Maps and arenas from a JSON spec, with a prover that checks what players can and can't reach |
| `roblox-3d-model` | Text → concept image → mesh → decimated, UV'd, painted MeshPart |
| `roblox-texture-gen` | AI textures and skins applied in Studio through the Roblox Studio MCP |
| `roblox-animation` | R15/R6 animations authored headlessly in Blender from a pose spec, rendered for verification |
| `roblox-ui` | HUDs, shops and inventories from a JSON spec, as a PNG mockup, Rojo model and Luau builder |
| `roblox-ui-style` | Learns a UI style once (palette, components, motion) and reuses it |
| `roblox-ui-restyle` | Restyles an existing game's whole UI without breaking its scripts |
| `roblox-vfx` | Builds a searchable library of particle recipes from VFX packs you own |
| `roblox-sfx` | Finds and verifies Creator Store audio by asset id, with no upload needed |
| `roblox-skills-setup` | Checks your tools and writes each skill's local config |

## Install

```bash
git clone https://github.com/kerimlahmar-creator/roblox-game-skills.git
cp -R roblox-game-skills/skills/* ~/.claude/skills/
```

Then ask Claude Code to "set up the roblox skills" (this runs `roblox-skills-setup`). It checks for
Python, Rojo, Wally, Lune, Selene, StyLua, Blender and the Roblox Studio MCP, and writes a `LOCAL.md`
for each skill from its `LOCAL.template.md`. `LOCAL.md` holds your own paths and is never committed.

**Icons:** the UI skills use the free [Free Icon Pack by gvesster](https://gvesster.itch.io/free-icon-pack).
Its licence doesn't allow redistribution, so the icons aren't in this repo. Download the pack and run:

```bash
python3 ~/.claude/skills/roblox-ui-restyle/scripts/setup_icons.py "<path to the zip>"
```

## Credits and notes

- The `raise-animals` UI style is *inspired by* the look of Raise Animals 2. It contains no art or assets
  from that game, and this project isn't affiliated with it.
- Fredoka font: SIL Open Font License 1.1.
- Don't run the GPU stages on Kaggle. Its terms forbid this use (see the note in `roblox-3d-model`).

MIT licensed. See [LICENSE](LICENSE).
