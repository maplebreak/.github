# UE 5.7 RPG & ACT Engineering Architecture Standards (`UE-SPECS`)

- **Suite ID**: `UE-SPECS` (v2.0 — Modular Domain Architecture)
- **Home Repository**: `maplebreak/.github/docs/ue-specs/`
- **Target Engine & Baseline**: Unreal Engine 5.7+ C++ Multiplayer, Lyra architectural patterns, GAS (`GameplayAbilities`), CommonUI + MVVM, PCG, and the `Maple` plugin family (`MapleGAS`, `MapleInput`, `MapleCombat`, `MapleInventory`, `MapleInteraction`, `MapleFactions`).
- **Genre Scope**: **Action (`ACT`)** (arena fighters, character action, third-person melee/ranged brawlers) and **Role-Playing Games (`RPG` / Action-RPG)** (stat/equipment progression, classes/jobs/forms, inventory, quests/interactions, factions, instanced dungeons & open/partitioned worlds).
- **Audience**: Autonomous coding/review agents and UE5 engineers.
- **Normative Keywords**: `MUST`, `MUST NOT`, `SHOULD`, `MAY` follow RFC 2119. Project-specific spec suites extend these documents 1-to-1 and bind concrete project symbols/budgets without relaxing any `MUST` / `MUST NOT` invariant.

---

## 1. Specification Modules & Domain Separation

Each engineering vertical owns an independent specification with explicit cross-domain contracts. **Combat gameplay and Level/Stage design are intentionally decoupled**; **UI** and **Rendering/Shaders/Textures** are strictly isolated from authoritative simulation; **Existing Asset Maintenance** and **New Content Onboarding** share one operational governance spec.

| Spec ID | File | Discipline Scope | Primary Genre Focus |
|---|---|---|---|
| **`UE-CORE`** | [01-core-architecture.md](01-core-architecture.md) | 7-layer dependency DAG, host ownership (PS/Pawn/PC/GS/Subsystems), Lyra 4-stage Pawn `InitState`, 5-channel comms, network security, persistence, verification & Shipping isolation | Shared (`ACT` + `RPG`) |
| **`UE-COMBAT`** | [02-combat-gameplay.md](02-combat-gameplay.md) | GAS / GE / 4-tier Tag ownership, Input → Buffer → Ability atomicity, `AnimNotify -> GA -> Domain` boundary, CMC prediction & `FSavedMove`, Hitbox/Damage/Outcome, Paired Contextual Animations, Linked Anim Layers, RPG Stats/Inventory/Equipment/AI/Factions | `ACT` frame-precision + `RPG` progression/gear |
| **`UE-UI`** | [03-ui-architecture.md](03-ui-architecture.md) | CommonUI + MVVM (`FieldNotify`), 4-tier screen stack, Keyboard/Gamepad focus parity, View/VM/Model boundary, screen lifecycle teardown, Theme decoupling, 3D preview & 0Hz portraits, Slate/Atlas budgets, Localization, DS zero-load | `ACT` low-latency HUD + `RPG` menu-dense UI |
| **`UE-RENDER`** | [04-shader-material-texture.md](04-shader-material-texture.md) | Rendering/PSO/AA baseline, `M_ -> MF_ -> MI_ -> MPC_` material pyramid, permutation & `MID`/`CPD` discipline, Stylized NPR vs PBR & VFX shaders, HLSL rules, Texture naming/packing/compression/streaming/resolution budgets, real-RHI audit | `ACT` 60fps readability + `RPG` large-world streaming |
| **`UE-LEVEL`** | [05-level-stage-pcg.md](05-level-stage-pcg.md) | Combat ↔ Level decoupling contract, World Partition / Streaming / Metrics / Nav / Collision, Stage Hazards & Interactables (`IStageMechanic`), PCG graph architecture (Editor-Baked vs Runtime PCG), non-destructive overrides, ISM/Nanite/Collision proxy validation | `ACT` deterministic arenas + `RPG` dungeons/biomes |
| **`UE-CONTENT`** | [06-asset-lifecycle-onboarding.md](06-asset-lifecycle-onboarding.md) | **Part A**: Existing asset governance (folder/prefix taxonomy, `UAssetManager` zero-load indexing, soft-ref bundles, `CoreRedirects`, validators, regression matrices, LFS). **Part B**: New content onboarding SOPs (Zero-C++ ladder + 6 archetype checklists) | Shared (`ACT` + `RPG`) |

---

## 2. AI Agent Task Routing Table

Before editing code, assets, shaders, levels, or filing Issues/PRs, autonomous agents MUST load **`01-core-architecture.md`** PLUS only the domain specs matched below (keeping context dense and targeted):

| Task Category | Mandatory Org Specs | Paired Project Specs (e.g. `docs/architecture/`) |
|---|---|---|
| Architecture refactor, module/Build.cs, Pawn lifecycle, Net/RPC security, Save/Profile, Automation tests | `01-core-architecture.md` | `01-core-architecture.md` |
| Abilities (`GA`), `GE`, `GameplayTag`, `AnimNotify`, Input/Combo, `CMC`/`FSavedMove`, Melee/Projectile/Damage, Equipment/Inventory, Contextual Interaction, AI StateTree | `01-core-architecture.md`, `02-combat-gameplay.md` | `01-core-architecture.md`, `02-combat-gameplay.md` |
| Widgets (`UMG`/`CommonUI`), `ViewModel` (`MVVM`), HUD, Menus, Dialogs, Input Focus, Theme, 3D Character Preview / Portraits, Localization | `01-core-architecture.md`, `03-ui-architecture.md` | `01-core-architecture.md`, `03-ui-architecture.md` |
| Master Materials, Material Functions/Instances, MPC, HLSL Custom Nodes, Status Overlays, VFX Shaders, Textures, Compression/Mip/Streaming, Render/PSO Settings | `04-shader-material-texture.md` | `04-shader-material-texture.md` |
| Maps, Arenas, Dungeons, World Partition, Lighting/Collision Metrics, Stage Hazards/Mechanisms, Spawn Directors, NavMesh, PCG Graphs & Subgraphs | `01-core-architecture.md`, `05-level-stage-pcg.md` | `01-core-architecture.md`, `05-level-stage-pcg.md` |
| Existing asset cleanup/migration, `DataTable`/`DataAsset` schema edits, `CoreRedirects`, `UAssetManager` catalogs, Asset Validators, Onboarding ANY new Character/Weapon/Skill/Item/Map/UI | `01-core-architecture.md`, `06-asset-lifecycle-onboarding.md` (+ target domain spec) | `01-core-architecture.md`, `06-asset-lifecycle-onboarding.md` (+ target domain spec) |
| Full-repo Code & Asset Review (CR) | All (`01`–`06`) | All (`01`–`06`) |

---

## 3. Genre Convergence & Divergence Reference (`ACT` vs `RPG`)

Where `ACT` and `RPG` projects legitimately diverge, each domain spec marks clauses as **`[ACT]`**, **`[RPG]`**, or **`[ALL]`**:

| Architectural Axis | `[ACT]` (Arena Fighter / Action Brawler) | `[RPG]` (Action-RPG / Dungeon / Open World) |
|---|---|---|
| **Net Tick & Sim Precision** | 60Hz DS preferred (30Hz min); frame-accurate hitboxes, hitstop, coyote/buffer windows, `FSavedMove` flags | 30Hz DS standard; stat scaling, cooldown/resource economy, AoE telegraph & server-authoritative encounter scripting |
| **World & PCG Strategy** | Compact deterministic arenas; **Editor-Baked PCG** mandatory for zero runtime hitch & identical DS/Client collision | World Partition + Data Layers + HLOD; Editor-Baked core structures + bounded **Runtime PCG** for cosmetic scatter/foliage |
| **Rendering Priority** | Zero temporal ghosting & zero motion blur on fast VFX; crisp silhouette readability; aggressive shader/PSO precaching | Scalable GI/Lumen/Nanite/SVT budgets across large vistas; aggressive LOD/HLOD & texture streaming pool control |
| **UI Density & Mode** | Minimalist combat HUD + rapid Lobby/Room/Loadout shell; zero outer-screen memory resident during combat | Deep modal/menu stacks (Inventory, Equipment, Skill Tree, Quest, Crafting, Dialogue) via CommonUI + MVVM |
| **Maple Plugin Profile** | `MapleGAS` + `MapleInput` + `MapleCombat` + `MapleInventory` (optional lightweight custom interaction/team) | Full 6-plugin suite including `MapleInteraction` (SmartObjects/Behaviors) and `MapleFactions` (Reputation/Diplomacy) |
