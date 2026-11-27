# Roblox game design: what I learned building games with AI agents

Notes from building several Roblox games (a ranch sim, an American-football club builder, an egg-stealing
game, a game-dev tycoon) with Claude Code and the skills in this repo. Some of it is design and some of it
is engineering, because on Roblox the two are hard to separate.

## 1. Core loops

A loop is **action → reward → spend → stronger action**. A player has to feel it within the first 60 seconds.

| Loop | Time scale | Example |
|---|---|---|
| Moment | seconds | the verb that feels good: throw, swing, open, catch |
| Session | minutes | earn → upgrade → unlock the next thing to do |
| Long | days | collections, rebirths, seasons, leaderboards |

- Have **one clear verb**, and make everything else feed it.
- Every earn needs a visible place to spend it, and every spend should make the verb visibly better.
- Keep the next goal on screen at all times ("next unlock in…", progress bars).
- **Put progress in the 3D world** (your stadium, your pets, your base). Games where progress only shows in
  menus get short sessions.
- Combine idle and active play: idle income brings players back, and active play keeps them in the session.

## 2. Economy

- **Faucets** (income, rewards, offline earnings) need **sinks** (packs, upgrades, cosmetics). A faucet
  with no sink causes inflation, and inflation kills goals.
- Scale rewards to income ("2 minutes of income") so they stay meaningful at every stage.
- Build price ladders from one formula (`base × growth^tier`), not hand-picked numbers.
- For random rolls, show the odds (Roblox requires this for paid random items), keep the RNG on the
  server, and add pity / bad-luck protection for rare pulls.
- Set sell-back to about 40% of value so resale can't be exploited.
- Pay offline earnings at a partial rate (about 25%), capped in hours, with a minimum break before the
  popup shows.
- **Simulate weeks of play headlessly** (Lune) before you tune anything by feel.

## 3. Code that survives a real playtest

- **The server is authoritative.** The client sends *intents* (`BuyPack`, `SellCard`, `PlayMatch`), and
  the server checks price, ownership and cooldowns, with a minimum interval of about 0.2 s per remote.
- Put every rule that can be pure in a **pure Core module** with a headless spec. Inject the RNG so specs
  are deterministic.
- Keep every tunable in `Config`. Tune formulas with simulations, not by hand.
- Prove code on disk before Studio sees it, with four gates: `rojo build`, `lune run test`, `selene`,
  `stylua`. They run in about a second.
- Send dense arrays over remotes (use 0 for empty). Sparse tables don't survive the trip.
- Pay out results *after* the reveal animation finishes, so the UI never spoils it.
- DataStores return 502 errors sometimes. Retry 4 times, then tell the player "nothing is lost, rejoin".

## 4. UI

- Design for phone first, then PC and console. Give each device its own layout, not one layout scaled.
- Restyle over the existing UI at runtime, so every name a script depends on keeps working, and keep one
  switch that turns the restyle off.
- Pixel/LED fonts are wide. Use them only for short capitals; set sentences in a bold normal font, and
  always give text a solid dark outline.
- Glow or haze behind text kills contrast. Darken the screen behind the text instead.
- When a label overflows, widen the tile. Don't shrink the text.
- After any global rule change, check every page.
- Use real icon packs, not AI-generated icons. Players can tell.

## 5. Performance

A map with 649 humanoids, 1,213 lights and 2,075 SurfaceGuis was unplayable. What fixed it:

- `EvaluateStateMachine = false` on NPC humanoids
- `MaxDistance` on SurfaceGuis
- PointLights culled by distance
- decoration parts that nobody would miss, removed

Also, **never let two parts share a face plane.** It causes z-fighting (flickering surfaces). The map
tools in this repo check for it.

## 6. Roblox gotchas

- `SelectionImageObject` is drawn in the wrong place under a `UIScale`. Draw the gamepad highlight inside
  the selected button instead.
- With a `UIScale` on a root, `AbsoluteSize` is no longer the design size.
- Pop-in animations make elements measure tiny at creation. Defer measurements.
- `TextScaled` without a `UITextSizeConstraint` gives a meaningless `TextSize`.
- R6 Motor6D names have spaces (`"Right Shoulder"`).
- `UIListLayout` sorts by Name unless you set `LayoutOrder`.
- Build maps at runtime from code (a Workspace node with no `$path`), so Rojo doesn't wipe them.
- Long builders should yield every ~30 ms to avoid script timeouts.
- Rojo can die silently, after which your edits stop arriving. Always verify the sync.

## 7. Working with an AI agent

- **One section per session.** Research and plan, code, art, sound, playtest and publish each get their
  own chat, with a `HANDOFF.md` between them. Long single sessions drift.
- Write a **design contract** (`design/game.json`) before any code. Every later stage reads it.
- **Prove, don't eyeball.** The map stage runs a reachability prover with the game's real jump and walk
  numbers. Sounds are checked in Studio for a real length before they're used. Animations are rendered
  to contact sheets.
- The asset stages (map, meshes, UI, animation, VFX, sound) are independent, so they can run in parallel.
  Every write to Studio stays on one thread.
- When the agent would have to guess what something should look like, it should ask first.
