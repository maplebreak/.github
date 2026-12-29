# UE 5.7 RPG & ACT Engineering Architecture Standards (`UE-SPECS`)

- **Suite ID**: `UE-SPECS` (v2.5 — 9-Domain Modular Architecture + UE5 Sonar v6.1 19-Category All-7-Maple-Plugin Samples & Deep Multi-Asset/T3D IR Governance)
- **Home Repository**: `maplebreak/.github/docs/ue-specs/`
- **Target Engine & Baseline**: Unreal Engine 5.7+ C++ Multiplayer, Lyra architectural patterns, GAS (`GameplayAbilities`), CommonUI + MVVM, PCG, Animation (`ACL` / `Linked Anim Layers` / `Control Rig`), Audio (`MetaSounds` / `AudioModulation` / `Quartz`), and the 7-plugin `Maple` family (`MapleGAS`, `MapleInput`, `MapleCombat`, `MapleInventory`, `MapleBot`, `MapleInteraction`, `MapleFactions`).
- **Genre Scope**: **Action (`ACT`)** (arena fighters, character action, third-person melee/ranged brawlers) and **Role-Playing Games (`RPG` / Action-RPG)** (stat/equipment progression, classes/jobs/forms, inventory, quests/interactions, factions, instanced dungeons & open/partitioned worlds).
- **Audience**: Autonomous coding/review agents and UE5 engineers.
- **Normative Keywords**: `MUST`, `MUST NOT`, `SHOULD`, `MAY` follow RFC 2119. Project-specific spec suites extend these documents 1-to-1 and bind concrete project symbols/budgets without relaxing any `MUST` / `MUST NOT` invariant.

---

## 1. Specification Modules & Domain Separation

Each engineering vertical owns an independent specification with **orthogonal lenses and zero duplication (SSOT)**: when two disciplines touch the same asset (e.g., `AnimMontage`, `AnimBP`, `SoundWave`), each spec governs strictly its own engineering dimension and cross-references the sibling spec rather than duplicating clauses.

| Spec ID | File | Orthogonal Engineering Lens | Primary Genre Focus |
|---|---|---|---|
| **`UE-CORE`** | [01-core-architecture.md](01-core-architecture.md) | 7-layer dependency DAG, **Single-Sink Pure Function Library Governance (§1.2)**, host ownership & **Lyra Play-Mode Componentization + CI Architecture Ratchets (§2.4)**, Lyra 4-stage Pawn `InitState`, 5-channel comms, network security, persistence, verification & Shipping isolation | Shared (`ACT` + `RPG`) |
| **`UE-COMBAT`** | [02-combat-gameplay.md](02-combat-gameplay.md) | **Gameplay Simulation & Authority Lens**: GAS/GE/4-tier Tags, **UE 5.7 `Mixed`-Mode GAS Replication & Dynamic Montage Invariants (§1.3)**, Input → Buffer → atomic GAs, `AN -> GA -> Domain` state arbitration, **Lyra Dual-Core Displacement Boundary (`AnimRootMotion` vs `UAnimMetaData` + GA `FRootMotionSource`/`LaunchCharacter`, Input Conditioning vs CMC, §4)**, Hitbox/Damage/EventBus, paired interaction state/collision contract, RPG stats/equipment/AI | `ACT` frame-precision + `RPG` progression/gear |
| **`UE-UI`** | [03-ui-architecture.md](03-ui-architecture.md) | **Client UI Presentation Lens**: CommonUI 4-layer stack + MVVM (`FieldNotify`) + **CI MVVM Boundary Ratchet**, Keyboard/Gamepad focus parity, pure View/VM/Model boundary, screen teardown, Theme decoupling, 3D preview & 0Hz portraits & **adaptive room-emote capture**, Slate/Atlas budgets, Localization, DS zero-load | `ACT` low-latency HUD + `RPG` menu-dense UI |
| **`UE-RENDER`** | [04-shader-material-texture.md](04-shader-material-texture.md) | **Rendering & Surface Pipeline Lens**: Rendering/PSO/AA baseline, `M_ -> MF_ -> MI_ -> MPC_` pyramid, permutation & `CPD`/`MID` discipline, Stylized NPR/PBR/VFX shaders, HLSL rules, Texture naming/packing/compression/streaming/budgets, real-RHI audit | `ACT` 60fps readability + `RPG` large-world streaming |
| **`UE-LEVEL`** | [05-level-stage-pcg.md](05-level-stage-pcg.md) | **World, Stage, Lighting & Spatial Lens**: Combat ↔ Level decoupling, World Partition/Streaming/Metrics/Nav/Collision, Stage Hazards (`IStageMechanic`), PCG modular graph architecture (Editor-Baked vs Runtime), **Lyra-aligned Lighting (`L-01`–`L-06`) & UE 5.7 Volumetric / `ALocalFogVolume` Standards (`L-07`–`L-08`)**, ISM/Collision validation | `ACT` deterministic arenas + `RPG` dungeons/biomes |
| **`UE-CONTENT`** | [06-asset-lifecycle-onboarding.md](06-asset-lifecycle-onboarding.md) | **Asset Ops & Onboarding Governance Lens**: **Part A** existing asset maintenance (folders/prefixes, `UAssetManager` zero-load index, Client/Server bundles, `CoreRedirects`, validators, regression matrices, LFS). **Part B** Zero-C++ onboarding ladder & 6 archetype checklists | Shared (`ACT` + `RPG`) |
| **`UE-ANIM`** | [07-animation-rigging.md](07-animation-rigging.md) | **Technical Animation & Runtime Evaluation Lens**: Skeleton/IKRig/Interchange FBX, ACL compression & Additive/SyncMarker hygiene, worker-thread `Fast Path` ABP & State Machines & `Linked Anim Layers`, Montage slot/blend/track/Contextual asset authoring, ControlRig/IK/RBAN/Cloth/URO/DS-ticking | `ACT` pose/contact precision + `RPG` multi-rig scale |
| **`UE-AUDIO`** | [08-audio-metasounds.md](08-audio-metasounds.md) | **Audio Signal, DSP & Mix Lens**: WAV mastering/Mono 3D/LUFS/streaming, `MSP_ -> MSS_ -> Preset` MetaSounds pyramid & Parameter Interfaces, Concurrency/Attenuation/voice caps, `Submix`/`AudioModulation` ducking/`Quartz` music, loop teardown & DS zero-audio | `ACT` clash clarity + `RPG` interactive soundscape |
| **`UE-SONAR`** | [09-sonar-and-asset-ir-gate.md](09-sonar-and-asset-ir-gate.md) | **Automated Sonar & Multi-Asset/Blueprint/AnimBP/Material/Level IR Gate Lens**: 19-category materialized golden sample library (98 rules covering all 7 Maple plugins + Lyra/UE 5.7), Stage-1 read-only UE5 T3D->JSON IR decoder (`ue_asset_ir_export.py` + unit-tested `ue_t3d_ir_parser.py` covering `Blueprints`, `AnimBP`, `Linked Anim Layers`, `ALI_*`, `UAnimMetaData`, `Materials`, `Levels`, `StateTree`, Maple DataAssets), Stage-2 zero-UE pure-Python Asset Sonar, line-level incremental Cloud CI reusable workflow | Shared (`ACT` + `RPG`) |

---

## 2. AI Agent Task Routing Table

Before editing code, assets, shaders, levels, or filing Issues/PRs, autonomous agents MUST load **`01-core-architecture.md`** PLUS only the domain specs matched below (keeping context dense and targeted):

| Task Category | Mandatory Org Specs | Paired Project Specs (e.g. `docs/architecture/`) |
|---|---|---|
| Architecture refactor, Single-Sink Function Libraries (§1.2), module/Build.cs, Pawn lifecycle, Net/RPC security, Save/Profile, Automation tests | `01-core-architecture.md` | `01-core-architecture.md` |
| Abilities (`GA`), `GE`, `GameplayTag`, `AnimNotify`, Input/Combo, `CMC`/`FSavedMove`, Melee/Projectile/Damage, Equipment/Inventory, Contextual Interaction, AI StateTree | `01-core-architecture.md`, `02-combat-gameplay.md` | `01-core-architecture.md`, `02-combat-gameplay.md` |
| Widgets (`UMG`/`CommonUI`), `ViewModel` (`MVVM`), HUD, Menus, Dialogs, Input Focus, Theme, 3D Character Preview / Portraits, Localization | `01-core-architecture.md`, `03-ui-architecture.md` | `01-core-architecture.md`, `03-ui-architecture.md` |
| Master Materials, Material Functions/Instances, MPC, HLSL Custom Nodes, Status Overlays, VFX Shaders, Textures, Compression/Mip/Streaming, Render/PSO Settings | `04-shader-material-texture.md` | `04-shader-material-texture.md` |
| Maps, Arenas, Dungeons, World Partition, Lighting/Collision Metrics, Stage Hazards/Mechanisms, Spawn Directors, NavMesh, PCG Graphs & Subgraphs | `01-core-architecture.md`, `05-level-stage-pcg.md` | `01-core-architecture.md`, `05-level-stage-pcg.md` |
| Existing asset cleanup/migration, `DataTable`/`DataAsset` schema edits, `CoreRedirects`, `UAssetManager` catalogs, Asset Validators, Onboarding ANY new Character/Weapon/Skill/Item/Map/UI | `01-core-architecture.md`, `06-asset-lifecycle-onboarding.md` (+ target domain spec) | `01-core-architecture.md`, `06-asset-lifecycle-onboarding.md` (+ target domain spec) |
| Skeletons, `IKRig`/`Retargeter`, `AnimSequence` compression, `BlendSpace`, `AnimBP` State Machines, `Linked Anim Layers`, `AnimMontage` slots/blends/tracks, `ContextualAnim` assets, Control Rig/IK/Cloth/URO | `07-animation-rigging.md` (+ `02-combat-gameplay.md` if altering combat triggers) | `07-animation-rigging.md` (+ `02-combat-gameplay.md` if altering combat triggers) |
| `SoundWave` mastering, `MetaSounds` (`MSS_`/`MSP_`/Presets), `SoundConcurrency`, `SoundAttenuation`, `Submix`, `AudioModulation` ducking, `Quartz` interactive music, looping audio teardown | `08-audio-metasounds.md` | `08-audio-metasounds.md` |
| Full-repo Code & Asset Review (CR) / CI Sonar & Asset IR Gates | All (`01`–`09`) | All (`01`–`08`) + `.github/ue-sonar/` |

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
