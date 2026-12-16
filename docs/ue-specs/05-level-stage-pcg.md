# UE-LEVEL: Level Design, Stage Mechanics & PCG World Building Specification

- **Spec ID**: `UE-LEVEL`
- **Parent Index**: [INDEX.md](INDEX.md) | **Requires**: [01-core-architecture.md](01-core-architecture.md)
- **Scope**: `[ACT]` + `[RPG]` World/Arena architecture, spatial & collision metrics, stage mechanics & environmental hazards, navigation, spawn/encounter directors, and UE 5.7 PCG (Procedural Content Generation) graph engineering.

---

## 1. Strict Combat ↔ Level Design Separation Contract

Combat Gameplay ([02-combat-gameplay.md](02-combat-gameplay.md)) and Level/Stage Design are **independent architectural domains** that communicate ONLY across narrow `L0` interfaces, GAS `GameplayEffect`s, and `GameplayEvent`s:

```mermaid
flowchart LR
    LVL["Level / Stage Mechanics<br/>(Hazards, Collapsing Floors, Moving Platforms,<br/>Doors, Triggers, Supply Drops, PCG Biomes)"]
    INT["L0 Contracts & GAS Primitives<br/>(IStageMechanic, ISpatialProvider, IInteractable,<br/>GE_HazardDamage, GameplayEvent, NavMesh)"]
    CMB["Combat & Match Core<br/>(Character, ASC, CMC, CombatManager, GameMode)"]

    LVL -- "Applies GE / Emits GameplayEvent / Implements IStageMechanic" --> INT
    INT -- "Uniform Generic Query / Event" --> CMB
    CMB -- "Match Phase / Progress Hooks (Zero Map-Specific Classes)" --> INT
```

### 1.1 Hard Decoupling Laws
1. **Combat MUST Be Map-Agnostic**: `GameMode`, `Character`, `GA`, and `CMC` MUST NEVER `#include` map-specific actor headers (`IronCage`, `BossDoor`, `LavaBridge`) or branch on map name strings (`MapName.Contains(...)`).
2. **Levels MUST Be Character-Internal-Agnostic**: Stage hazards (spikes, fire vents, collapsing platforms, conveyor belts, kill volumes, shrines) MUST NEVER directly mutate `Character` health fields, private movement flags, or inventory arrays. They MUST interact exclusively via:
   - Applying data-driven `UGameplayEffect`s (`Damage`, `Status`, `Knockback` via `DamageOutcome`);
   - Querying/implementing `IStageMechanic` (`OnMatchPhaseChanged`, `OnMatchTimeProgress`, `ResolveCustomStartTransform`, `IsMechanicReadyForClient`);
   - Exposing `IInteractableInterface` (`InteractionTypeTag = Mechanism / Pickup / ContextualMount`);
   - Querying `ISpatialProvider` (production-only `L0` interface for arena zones/camera bounds — NEVER coupled to `#if !UE_BUILD_SHIPPING` debug subsystems).
3. **Physics Floor Integrity on Dynamic Geometry**: When a moving/collapsing platform disables collision or teleports, it MUST force affected standing pawns to refresh floor state (`CMC->FindFloor` / `SetMovementMode(MOVE_Falling)`) on the authority server so characters never float on ghost geometry.

---

## 2. World Architecture: `[ACT]` Arenas vs `[RPG]` Partitioned Worlds

| Dimension | `[ACT]` Competitive Arena / Stage | `[RPG]` Open World / Instanced Dungeon |
|---|---|---|
| **Streaming Model** | Single deterministic map (or tiny sublevel lighting scenario); all combat collision resident before `InMatch` ready gate | **World Partition** (`WP`) with spatial grid cells + **Data Layers** (Gameplay / Environment / Audio / Quest-Phase / VFX) + **HLOD** layers |
| **Authority & Collision** | 100% identical static/dynamic collision on Dedicated Server and Client; zero client-only collidable props | Server loads gameplay-relevant WP cells around active streaming sources (`PlayerController` / `WorldPartitionStreamingSourceComponent`); decorative clutter marked non-colliding client-only |
| **Stage Catalog** | Driven by `DT_MapCatalog` (`RowName` primary key: `MaxPlayers`, `TimeLimit`, `bHasRingOutKillZ`, `SupportedRules`, `ItemDropConfig`, `bSelectableInMatchRoom`) | Driven by `DT_ZoneCatalog` / `UPrimaryDataAsset` (`ZoneId`, streaming bounds, biome tags, encounter tables, music/lighting Data Layers) |
| **Lighting & Sky** | Static-lighting disabled or baked per arena mood; deterministic high-contrast ground-to-character readability | Dynamic Sky/Directional + bounded Lumen / Distance Field Shadows + Data-Layer-switched Weather/Time scenarios |

---

## 3. Spatial Metrics, Collision Profiles & Navigation Standards

Every RPG & ACT project MUST publish a canonical **Spatial Metrics Table** before greyboxing any map or building any PCG module:

1. **Mandatory Metric Constants** (declared once in Project Spec & PCG DataTable):
   - Character standing capsule `(Radius, HalfHeight)` & crouch height;
   - Standard single-jump apex height & horizontal gap clearance;
   - Double-jump / dash-jump / ledge-vault clearance;
   - Minimum corridor width (`>= 3×` character diameter for 1v1, `>= 5×` for multi-combatant arenas/dungeons) and ceiling height (`>= 2.5×` jump apex to prevent camera-boom clipping);
   - Standard KillZ / Out-of-Bounds safety volume margin (below lowest playable/recoverable fall plane, verified identically on server & client).
2. **Collision Channel Hygiene**:
   - Decorative/visual clutter (ground pickups, small debris, foliage, background vistas) MUST set `NoCollision` (zero physics stepping, zero accidental player snagging or stepping-up).
   - Separate custom trace/object channels cleanly (e.g., `Hitbox/Hurtbox`, `HeadSupport`, `InteractableTrigger`, `CameraBlock`) with explicit defaults in `DefaultEngine.ini`.
   - Complex meshes (Nanite or high-poly props) MUST use simplified **Convex / Box Collision Proxies** for gameplay blocking — NEVER `UseComplexAsSimple` on walkable combat arenas.
3. **Navigation (`RecastNavMesh`)**:
   - Every playable arena/dungeon MUST bake valid NavMesh covering all reachable combat surfaces, with explicit `NavLinkProxy` / SmartLinks for drop-downs and jumps.
   - Configure `CrowdManagerClass` deliberately (`None` for non-crowd arenas to avoid teardown warnings; `UCrowdManager` only when RPG horde avoidance is required).

---

## 4. PCG (Procedural Content Generation) Architecture Specification

UE 5.7 PCG MUST be engineered as a modular, deterministic, data-driven pipeline — NEVER as a monolithic single-map spaghetti graph or hardcoded C++ actor spawner.

### 4.1 Editor-Baked vs Runtime PCG Decision Matrix
| Criterion | **Editor-Baked PCG (Mandatory for `[ACT]` & Core `[RPG]` Structures)** | **Hierarchical Runtime PCG (Optional for `[RPG]` Cosmetic World Dressing)** |
|---|---|---|
| **Use Cases** | Competitive arenas, walls, pillars, walkable floors, jump platforms, dungeon room shells, cover geometry, NavMesh-affecting structures, spawn pads | Ground pebbles, grass tufts, non-colliding foliage scatter, micro-decals, distant environmental dressing |
| **Determinism & DS** | Baked into persistent `.umap` / `ISM` actors at build time; **0ms runtime generation cost**; 100% identical collision on DS and Client | Strictly `bIsClientOnly` / `NoCollision`; bounded per-frame budget (`pcg.FrameTime`); MUST NEVER generate collidable gameplay blockers |
| **Reproducibility** | Fixed explicit `Seed` stored on `UPCGComponent` / Definition DataAsset | Deterministic world-cell coordinate hash seed |

### 4.2 Modular PCG Graph Topology
```mermaid
flowchart TD
    DEF["UZone / UArenaDefinitionDataAsset<br/>(Seed, Dimensions, Rules, Theme Overrides)"] --> MASTER
    CAT["DT_PCGModules<br/>(RowName, CategoryTag, SoftMesh, Bounds, CollisionProxy, Tags)"] --> MASTER
    SPL["Designer Overrides<br/>(Closed Splines, Exclusion Volumes, Tagged Actors)"] --> MASTER
    MASTER["PCG_Master_<Archetype> (Shape Grammar / Layout Graph)"]
    MASTER --> SUB1["PCG_Sub_Perimeter & Walls"]
    MASTER --> SUB2["PCG_Sub_Platforms & Walkways"]
    MASTER --> SUB3["PCG_Sub_Props & Dressing"]
    MASTER --> SUB4["PCG_Sub_GameplayMarkers (PlayerStarts, ItemSpawns, Hazards)"]
    SUB1 & SUB2 & SUB3 --> ISM["Instanced Static Meshes (ISM/HISM)<br/>Shared M_Env_Master -> MI_*"]
    SUB4 --> ACT["Tagged Gameplay Actors<br/>(IStageMechanic / SpawnPoints)"]
```

### 4.3 Mandatory PCG Engineering Rules
1. **Data-Driven Module Catalog (`DT_PCGModules`)**: PCG graphs MUST read meshes, module dimensions, weights, biome filters, and gameplay tags from DataTables / `UPCGDataAsset`s — zero hardcoded `/Game/...` mesh paths inside PCG node properties.
2. **Graph Reuse via `UPCGGraphInstance` & Subgraphs**:
   - Build reusable **Subgraphs** (`PCG_Sub_*`) for single concerns (Boundary Grammar, Floor Tiling, Pillar Rhythm, Edge Safety Trim, Prop Scatter, Marker Placement) with clean typed input/output pins.
   - Author map/biome variants as **`UPCGGraphInstance`** overriding exposed parameters (`Seed`, `ArenaSize`, `ModuleTable`, `Density`) rather than duplicating the master `UPCGGraph`.
3. **Non-Destructive Designer Overrides**:
   - Every PCG pipeline MUST accept standard designer override inputs: **Playable Area Spline**, **Exclusion / Keep-Out Volumes** (around spawn pads, camera sightlines, boss gates), and **Hand-Placed Hero Landmark Actors** (via `GetActorData` tag filter) that automatically suppress overlapping procedural points.
4. **Instancing, Materials & Physics Hygiene**:
   - Procedural geometry MUST spawn via **Static Mesh Spawner (`ISM`/`HISM`)** batched by mesh + material instance (`bUsedWithInstancedStaticMeshes=true`), using `PerInstanceCustomData` for color/wear variation (never spawning hundreds of individual `AStaticMeshActor`s).
   - Gameplay actors (SpawnPoints, Stage Hazards, Interactables) spawned by PCG MUST be strictly bounded in count and cleaned up cleanly on regeneration (zero orphan actor accumulation).
   - Propagate semantic `GameplayTag` / PCG attributes (`Surface.Walkable`, `Surface.Wall`, `Hazard.Edge`) through points so downstream spawn/NavMesh/audio rules operate automatically.
5. **Editor Builder Hygiene**: C++ Editor PCG builders (`AmpedEditor` / project editor module) MUST accept a generic `UArenaDefinitionDataAsset` / `UZoneDefinitionDataAsset` input (`BuildMapFromDefinition(Def)`) — NEVER hardcode 500-line single-map geometry builders in C++.

---

## 5. Automated Level & PCG Validation Gates

Every new or regenerated level MUST pass automated verification before merge:
1. **NavMesh & Spawn Validity**: Every `APlayerStart` and `ItemSpawnPoint` projects onto valid NavMesh / walkable floor with zero initial capsule penetration (`EncroachingBlockingGeometry == false`).
2. **KillZ & Bounds Sanity**: `KillZ` sits cleanly below the lowest valid recovery plane and above floating-point danger bounds; all arena camera bounds resolve cleanly via `ISpatialProvider`.
3. **Instancing & Draw Call Budget**: Verify PCG output uses `ISM`/`HISM` batching, zero unintended `UseComplexAsSimple` combat floors, and zero missing/default materials under real D3D12 load.
4. **Dedicated Server Load Parity**: Headless DS loads the map with zero missing asset warnings, zero UI/VFX hard loads, and passes `IsMechanicReadyForClient` / phase reset cycles cleanly.
