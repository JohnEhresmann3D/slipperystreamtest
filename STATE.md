# Project State

## Decisions

<!-- Log accepted decisions here: what was decided, why, and who decided it. -->

### 2026-07-08 — Grim Delivery jam prototype (grim-delivery-gdd.md)

Personas involved: game_designer (design intent), producer (scope), gameplay_engineer (implementation). Human directive: "begin building this using the slipperystream engine."

1. **Adopt GDD recommendations for its open questions** (game_designer, following the
   recommendations written into the GDD by its owner):
   - Auto-scroll forward motion (not player-controlled speed) — simpler to tune in jam scope.
   - No hard fail on missed quota — level always completes with a score, softer for playtesting.
   - Top-down perspective — matches Paperboy reference, easiest lane/house readability.
2. **Houses on the left side only; single throw button throws left** (game_designer).
   The GDD specifies one throw button aimed by lane. Two-sided houses would make one
   button ambiguous; one-sided matches the Paperboy reference exactly.
3. **The one visual tell is the porch light: OFF = marked for death (correct target), ON = innocent (wrong address)** (game_designer). GDD 4.3 requires exactly one consistent tell.
4. **Implementation as a new `crates/grim_delivery` binary in the slipperystream workspace**
   (gameplay_engineer). Reuses sme_platform / sme_core / sme_render + egui for HUD.
   The existing Lua bridge is scoped to move/jump intents for a single platformer actor and
   cannot express spawning, projectiles, or HUD — extending it is engine scope creep the jam
   does not need. Game logic is Rust, fixed-timestep, deterministic (seeded layout, no wall-clock).
   `sme_game` is left untouched as the engine demo.
5. **Scope per GDD §7** (producer): all must-haves; should-haves included (2 obstacle types,
   combo scoring, per-level framing) because they are cheap on this engine; nice-to-haves
   (chasing NPC, charge throw, trick scoring) explicitly not built.
6. **Placeholder art = colored quads composed into shapes; no audio in first pass**
   (producer + gameplay_engineer). The engine renders vertex-colored quads today; no audio
   backend is integrated in the workspace (kira is proposed-only in implementation_decisions).
   Audio would be new engine scope — deferred, flagged as a gap against GDD §6 tone goals.

### 2026-07-09 — SFX assets generated via snessfx (human directive)

1. **snessfx MCP server registered at project scope** (`.mcp.json`, stdio, points at
   `SNESSFX/.venv/Scripts/snessfx.exe`); capability added to MANIFEST.md
   (`sfx_generation`). Pending interactive approval on next Claude Code start.
2. **Ten SNES-style WAV SFX generated for Grim Delivery** into
   `slipperystream/crates/grim_delivery/assets/sfx/` (mapping + regen params in the
   README there). Deterministic (fixed seeds). This stages assets against the GDD §6
   audio gap noted in decision 6 above — it does **not** change that decision: no audio
   backend is integrated, the game does not yet play these files. Wiring audio remains
   engine scope requiring a kira (or equivalent) decision in implementation_decisions.md.

### 2026-07-09 — Audio hookup + web publishing (human directive)

1. **kira accepted as the native audio backend** (was proposed-only). Integrated in
   `grim_delivery` only (`src/sfx.rs`); no shared engine audio crate yet. The sim emits
   `Sfx` events deterministically inside `update_fixed()`; the app shell drains and plays
   them — playback never feeds back into game state.
2. **Web publishing added to the engine**: `wasm32-unknown-unknown` support via trunk.
   Engine changes: `sme_core` time now uses `web-time` (std re-export on native),
   `sme_render::GpuContext` gained `new_async` (WebGL2 backend + downlevel limits on wasm),
   `sme_platform::create_window` appends the canvas on web. `grim_delivery` gets a trunk
   `index.html` and async GPU startup via an event-loop proxy. Build/serve:
   `trunk serve --port 8081` from `crates/grim_delivery`. On wasm, SFX play via
   `HtmlAudioElement`; egui-winit clipboard is native-only (arboard doesn't build on wasm).
   Note: an earlier web deployment ran at 127.0.0.1:8081 but its source was never saved
   into this repo; this entry re-establishes it inside the engine.

## Rejections

<!-- Log rejected proposals here: what was rejected and why. Per BASE_CONSTITUTION §5,
     a rejection recorded here stands until a human explicitly reverses it.
     No persona may re-attempt a rejected action because the conversation moved on. -->

## Open Questions

<!-- Log unresolved ambiguities here for follow-up. -->
