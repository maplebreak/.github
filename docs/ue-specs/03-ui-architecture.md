# UE-UI: UI Architecture & Engineering Specification (`CommonUI` + `MVVM`)

- **Spec ID**: `UE-UI`
- **Parent Index**: [INDEX.md](INDEX.md) | **Requires**: [01-core-architecture.md](01-core-architecture.md)
- **Scope**: `[ALL]` Client presentation layer (`L5`) for HUD, menus, inventory/equipment/character sheets, lobby/room shells, dialogs, 3D previews, localization, and Slate performance in RPG & ACT games.

---

## 1. Architectural Pattern: Strict MVVM + `CommonUI`

```mermaid
flowchart LR
    M["L3/L4 Domain Model<br/>(ASC / GameState / PlayerState / Inventory / Profile)"]
    VM["L5 ViewModel<br/>(UMVVMViewModelBase + FieldNotify)"]
    V["L5 Pure View<br/>(UCommonActivatableWidget / UUserWidget)"]
    CMD["PlayerController / Subsystem Command<br/>(Validated RPC / Intent)"]

    M -- "Delegates / GAS Tags / EventBus" --> VM
    VM -- "UE_MVVM_BROADCAST_FIELD_VALUE_CHANGED" --> V
    V -- "User Input Action" --> CMD
    CMD -- "Authoritative Mutation" --> M
```

### 1.1 Hard Layer Boundaries
1. **Pure View (`UUserWidget` / `UCommonActivatableWidget`)**:
   - Owns layout, visual state transitions, animations, and binding to ViewModel `FieldNotify` properties.
   - MUST NOT directly mutate `AttributeSet`, `Inventory`, `Profile`, `GameState`, or call `LoadSynchronous()` on heavy gameplay/character assets inside `NativeTick` or `NativePaint`.
   - **CI MVVM Boundary & Monolith Ratchet**: Per [01-core-architecture.md](01-core-architecture.md) §2.4, new UI Widget `.cpp` files MUST pass static CI verification with `0` direct `UAbilitySystemGlobals` / `GetAbilitySystemComponent` / `GetNumericAttribute` / `HasMatchingGameplayTag` / `GetGameState<` / `LoadSynchronous` calls and stay `<= 800` lines.
   - MUST NOT poll gameplay state in `NativeTick` (Zero-Tick UI invariant: `Tick` is allowed ONLY for smooth client-only visual interpolation such as damage-bar trailing, combo decay, or active transition curtains, and MUST disable/suspend when idle or `Collapsed`).
2. **ViewModel (`UMVVMViewModelBase`)**:
   - Sole adapter between `L3/L4` domain objects and `L5` Views.
   - Subscribes to `ASC` attribute/tag delegates, `CombatEventBus`, `World->GameStateSetEvent`, and `Pawn InitState` (`GameplayReady`/`TornDown`), translating them into clean `FieldNotify` properties (`UE_MVVM_SET_PROPERTY_VALUE`).
   - MUST NOT directly mutate gameplay equipment/state on authority fallback (route through Controller/Subsystem RPCs) or block the game thread with synchronous asset/mesh compilation (`FinishCompilation`).
   - MUST unbind all delegates via `.RemoveAll(this)` on `Deinitialize` / `Unbind` and hold non-owning world references via `TWeakObjectPtr` (or `TStrongObjectPtr` only when explicitly owning a child VM with deterministic release).
3. **Single-Sink Visual Math, Match Rules & Sanitization (`[ALL]`)**:
   - Per [01-core-architecture.md](01-core-architecture.md) §1.2, all client color-space conversions (`sRGB↔Linear`/HDR), UI easing, stacked vital-bar math, timer formatting, CJK-safe wrapping, and stat-bar display calculations MUST route through the project's `L5` Visual Math Function Library; all scoring/currency/grade/rank formulas MUST route through the `L1/L4` Match Rules Function Library (exposed via ViewModel `FieldNotify`, NEVER re-implemented in Widgets); all chat/text input sanitization (including `\r\n` stripping) MUST route through the `L0/L4` Net & Persistence Function Library.
4. **Dedicated Server Zero-Load Isolation**:
   - UI widgets, ViewModels, `DA_UITheme`, UI textures, fonts, and 3D preview studios MUST NEVER instantiate, tick, or be transitively referenced by `L0–L4` gameplay classes on `NM_DedicatedServer`.

---

## 2. Screen Stack, Layer Topology & Input Routing (`CommonUI`)

All RPG & ACT front-end shells and in-game overlays MUST organize screens into **4 canonical `CommonUI` layers** (modeled on Lyra `UPrimaryGameLayout` + `UCommonActivatableWidgetStack` / `Queue`):

| Layer Tag | Purpose | Example (`ACT`) | Example (`RPG`) | Input Config |
|---|---|---|---|---|
| **`UI.Layer.Game`** | Non-blocking HUD elements | Vitals, Timer, Combo Counter, Callouts, Chat Feed | Health/Stamina, Minimap, Hotbar, Quest Tracker | `GameOnly` |
| **`UI.Layer.GameMenu`** | In-session interactive overlays | Pause Menu, Quick Chat Input, Scoreboard | Inventory, Equipment, Skill Tree, Map, Crafting | `GameAndMenu` / `MenuOnly` |
| **`UI.Layer.Menu`** | Full-screen front-end flows | Login, Lobby, Match Room, Profile/Loadout, Result | Title, Character Creation, Save Select, Settings | `MenuOnly` |
| **`UI.Layer.Modal`** | Blocking confirmations & critical alerts | Disconnect Notice, Password Prompt, Visitor Modal | Purchase Confirm, Keybind Capture, System Error | `MenuOnly` (Focus Capture) |

### 2.1 Input Mode & Keyboard/Mouse/Gamepad Parity
1. **CommonUI Viewport**: `DefaultEngine.ini` sets `GameViewportClientClassName=/Script/CommonUI.CommonGameViewportClient`. Input mode transitions (`GameOnly` ↔ `MenuOnly`) MUST be driven by the top active `UCommonActivatableWidget::GetDesiredInputConfig()`, NEVER by ad-hoc scattered `SetInputMode` / `SetIgnoreMoveInput` pairs that leak across `SeamlessTravel`.
2. **Gamepad & Keyboard First-Class Navigation**:
   - Every interactive screen MUST implement `NativeGetDesiredFocusTarget()` and declarative navigation (`Escape` / `B` = Back, `Tab` / `LB/RB` = Category Switch, `Confirm` / `A` = Primary Action).
   - Action glyphs MUST resolve dynamically from `CommonInput` active input type (`MouseAndKeyboard` vs `Gamepad`) + `EnhancedInput` bindings — zero hardcoded key strings in UI text.
3. **SeamlessTravel Cleanup**: Exiting to/from matches MUST deterministically reset input locks (`ResetIgnoreMoveInput`, `ResetIgnoreLookInput`), clear transient modal/callout overlays, and cancel stalled transition curtains on match abort.

---

## 3. Screen Lifecycle, Memory Teardown & 3D Preview Budgets

1. **Lazy Creation & Outer-Screen Teardown (`[ACT]` critical; `[RPG]` recommended)**:
   - Outer-shell screens (`Login`, `Lobby`, `Room`, `Loadout`, `Result`) MUST be lazily instantiated on first navigation.
   - Upon entering active combat (`InMatch`), non-combat outer-shell widget trees MUST be **destroyed/released** (verified by non-allocating diagnostic assertions `GetInstantiatedOuterScreenCount() == 0`) so combat frame pacing pays zero layout/memory overhead.
2. **Collapsed-Screen Suspension**: Any hidden or `Collapsed` widget (e.g., Lobby/Room screen behind Profile overlay or during transition) MUST suspend expensive refreshes (`RefreshSlots`, 3D scene captures, list rebuilds) until visible again.
3. **3D Character Preview & Dynamic Portraits (`USceneCaptureComponent2D`)**:
   - Real-time 3D preview stages (Lobby/Room/Loadout/Equipment inspection) MUST share one pooled preview subsystem, pause capture whenever obscured/collapsed, and enforce strict `RenderTarget` caps (e.g., `<= 512×512` for small slots, `<= 1024×1024` for hero full-body stage; `bCaptureEveryFrame = false` for static slots).
   - **0Hz On-Demand Portraits**: In-combat HUD character portraits MUST use **0Hz on-demand capture** triggered strictly on form/equipment/emote changes — NEVER `bCaptureEveryFrame = true` per player during combat.
   - **Lobby/Room 3D Preview Emote Isolation & Adaptive Capture Boost**: Waiting-room 3D preview emotes MUST replicate via a single atomic `(Index, Sequence)` struct on a dedicated lightweight delegate (`OnRoomEmoteTriggered`, NEVER broadcasting global room-state rebuilds that clear chat/rule widget trees), paired with async `FStreamableManager` emote preload and adaptive phase-accumulated `SceneCapture` frequency boosting (e.g., `60Hz` for `<= 2` active emoting slots, capped at `30Hz` when `>= 3` slots emote concurrently, reverting to `15Hz` idle).

---

## 4. Theme Decoupling, Design Tokens & Reusable Component Library

1. **Pure 2D UI Theme (`DA_UITheme`)**:
   - MUST contain ONLY 2D UI primitives: color semantic tokens (`MakeSRGB`), 3-tier composite font definitions, 9-slice chrome brushes, standard button/panel styles, and HUD frame sprites.
   - MUST NOT store combat VFX/materials, character emotes, 3D stage dioramas, map thumbnails, item icons, or prize/medal icons (those belong in their respective domain DataTables as `TSoftObjectPtr<UTexture2D>`).
2. **Reusable Atomic Component Library**:
   - Any control reused across `>= 2` screens (buttons, tabs, headers, status pills, item slot tiles, stat bars, modal chrome, tooltips) MUST live in `UI/Components/` with strict style tokens; business screens perform only data orchestration and layout composition.
   - Runtime C++ MUST NOT hardcode `/Game/...` texture/font asset paths or raw uncalibrated linear RGB literals.
3. **Async Soft-Loaded Icons (`[RPG]` inventory/catalog critical)**:
   - Grid/list item tiles (`UListView` / `UTileView` with widget virtualization) MUST load `TSoftObjectPtr<UTexture2D>` icons asynchronously via `FStreamableManager` with a lightweight placeholder brush and generation-counter guard against recycled-entry race conditions.
4. **AI-First C++ Layout Shells & Two-Stage Visual Sign-Off (`[ALL]`)**:
   - In AI-maintained or C++-first UI codebases, extract shared structural shells (`ModalWindowLayout`, `TopNavSplitLayout`, `SectionCardLayout`, `SegmentedBar`, `KeycapBadge`) into `UI/Layouts/` rather than duplicating scrims, riveted shells, flush-top headers, or segmented toggles inside screen widgets. All structural margins, alignments, and ratios stay 100% text-diffable (zero binary WBP layout drift) while theme colors, textures, fonts, and button styles remain data-driven in `DA_UITheme` / `UCommonButtonStyle`.
   - **Dual-Tier Control Taxonomy**: Strictly separate (a) **3D tactile primary CTAs** (confirm, submit, close, top nav), (b) **single-layer flat segmented switches** (mutually exclusive selectors), and (c) **hairline flat cards/rows** (list entries, stat cells, loadout slots) — never wrap every list row or selector in heavy 3D buttons or double-bordered frames.
   - **Two-Stage Sign-Off**: Always approve **Stage 1 (Atomic Component Gallery / Reference-vs-Slice Proof)** before **Stage 2 (Full-Screen Assembly)** so shared control proportions, corner radii, text centering, and hover/pressed states converge once across all screens.
   - **Dual-Column & Sibling Baseline Alignment**: Side-by-side primary cards (e.g., Profile vs Wardrobe, Standings vs Personal Result) MUST align both outer bounds and inner bottom baselines within `<= 4–6px`; sibling slots in grids (occupied, empty, closed) MUST share identical outer chrome and row height.
5. **UE5 Slate 9-Slice Physics & Offline Simulation Contract (`ElementBatcher` Invariant)**:
   - UE 5.x `FSlateElementBatcher::AddBoxElements` computes 9-slice corner pixel dimensions directly from **raw `UTexture2D` pixel dimensions × `FMargin`** (`LeftMarginX = TextureWidth * Margin.Left`, `TopMarginY = TextureHeight * Margin.Top`), **ignoring `FSlateBrush::ImageSize`**.
   - **Stretchable `Box` (9-Slice) Textures**: Export at **1× Slate logical pixel scale** calibrated so corner pixels neither collapse into sharp 90° rectangles (e.g., modal shells `>= 200×200`, rounded buttons `>= 128×64` at 1080p design space) nor clamp vertically (`TextureHeight * (Margin.Top + Margin.Bottom) <= MinRenderedHeight`).
   - **Pill Progress Bars**: Export track and fill textures at `TextureHeight <= MinRenderedHeight` (e.g., `72×18` with `FMargin(0.125, 0.28)` for `18–26px` bars) and set `EProgressBarFillStyle::Scale`; oversized textures (e.g., `280×72` with `0.44` vertical margin) clamp vertically while keeping wide horizontal caps, pinching bar ends into sharp needle/almond tips.
   - **Fixed-Aspect Sprites (`Image`)**: Single-char keycaps, rank/medal emblems, icons, radial wheels, and decorative grilles (e.g., speaker vents) MUST draw with `ESlateBrushDrawType::Image` at native aspect ratio — NEVER stretch via `Box` 9-slice or rotate non-square sprites via `SetRenderTransformAngle` (supply dedicated upright/compact variants instead).
   - **Pre-Import Offline 9-Slice Simulation**: Whenever modifying 9-slice textures or `FMargin` values, run an offline script implementing the exact `ElementBatcher` formula across all target rendered sizes and inspect the simulated output before D3D12 import.

---

## 5. Slate Performance, Paint Budgets & Localization

1. **Widget Virtualization**: Any list exceeding ~15 entries (RPG inventories, quest logs, server browsers, leaderboards, cosmetics wardrobes) MUST use `UListView` / `UTileView` / `UTreeView` — never `UScrollBox` populated with hundreds of live `UUserWidget`s.
2. **Invalidation & Retainer Discipline**:
   - Static or infrequently changing HUD chrome SHOULD be wrapped in `UInvalidationBox` (volatile sub-elements marked `IsVolatile = true`).
   - `URetainerBox` MUST be reserved strictly for post-process/masking effects or low-frequency heavy subtrees with explicit `Phase`/`PhaseCount` throttling (never wrap rapidly changing 60Hz elements in a RetainerBox, which doubles GPU RT cost).
   - Avoid `ESlateVisibility::Hidden` on complex inactive subtrees (still ticks layout/prepass); use **`ESlateVisibility::Collapsed`**.
3. **Localization & Typography**:
   - 100% of player-visible strings MUST be `FText` sourced from `UStringTable` (`LOCTABLE`) or DataTable `FText` columns. Concatenating `FString`s or hardcoding English/Chinese literals in UI C++ is prohibited.
   - Composite `UFont` assets MUST bundle offline `UFontFace` sub-fonts covering Latin, Numerals, and target CJK glyphs with explicit fallback scaling; zero runtime OS font path lookup.
4. **WidgetTree Asset Rebuilding & UI Verification**:
   - Editor scripts rebuilding `UWidgetBlueprint` `WidgetTree`s MUST remove/rename old child widgets into `GetTransientPackage()` prior to reconstruction to prevent class-mismatch crashes.
   - Automated UI tests MUST assert real rendered **`BindWidget` child widget text/visibility/state** (not merely C++ ViewModel cached getters) and validate real D3D12 layout snapshots on layout changes.

---

## 6. Automated Multi-Dimension Visual Parity Hard Gate & Dynamic Semantics Check

Relying on soft prompts or palette-only checks allows structural regressions ("grey-painted legacy tables", floating double-framed headers, bottom deadspace, pinched progress bars) to pass green. Projects implementing design-mockup-to-engine UI parity MUST enforce a declarative blueprint gate (`*.blueprint.json` + runtime `.layout.json` + D3D12 capture) with built-in adversarial self-test probes:

| Dimension | Hard Invariants Enforced |
|---|---|
| **D0 · Pure Viewport** | Exact target resolution, zero Editor chrome leakage, root coverage `>= 98%`. |
| **D1 · Region Geometry** | Normalized bounding boxes, min/max width & height ratios, zero unintended overlaps, parent containment. |
| **D2 · Grid & Typography** | Exact rendered `cols × rows` cluster count, tile aspect/height bounds, alignment, and minimum font size (`>= 12pt`). |
| **D3 · Palette Area Budget** | Locked palette pixel-area bounds plus forbidden off-palette / cold-blue / neon-green caps. |
| **D4 · Craft Binding** | Required real texture bindings (`forbid_solid_fallback`), forbidden ad-hoc `RoundedBox` draw types. |
| **D5 · Structural Inventory** | Declarative `must_exist` and `must_not_exist` widget/text lists blocking legacy element leaks. |
| **D6 · Spacing & Alignment** | Left-align columns, inset paddings, max deadspace vertical gaps, popover anchor offsets. |
| **D7 · 3D Viewport & Scale** | Live 3D preview/portrait widgets verified against 2D static fallback; minimum interactive element hit sizes. |
| **D8 · Physics & Mockup Parity** | Rivet corner clearance (`D8A`), strict child-in-parent containment (`D8B`), button height/font fit (`D8C`), color probes (`D8D`), masked tile diff vs mockup (`D8E`), `0px` flush-top modal headers (`D8F`), uniform sibling slot heights (`D8G`), dual-column bottom-baseline alignment (`D8I`), and `ElementBatcher` 9-slice texture-to-render ratio & sprite aspect lock (`D8J`). |

### 6.1 Dual-Track Verification (Static Visual + Dynamic Gameplay State)
- Single-frame visual captures cannot prove dynamic state transitions (e.g., multi-tier HP bar color separation from `100→51 HP`, elemental status portrait tint surviving `ApplyEliminated(false)`, or root visibility `SelfHitTestInvisible` preserving modal click hit-testing).
- Every UI visual refactor MUST pass BOTH the Visual Parity Hard Gate AND dynamic automated state-machine tests; cross-PR merges touching shared HUD/Vitals widgets MUST undergo semantic review even when Git reports zero textual conflict.
