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

## 5. Lyra-Aligned Lighting, Atmosphere & Volumetric / Local Fog Standard (UE 5.7)

Competitive `[ACT]` arenas and `[RPG]` dungeons MUST treat lighting and participating media (fog) as deterministic, gameplay-first systems modeled after **Lyra Starter Game** — prioritizing silhouette readability, bounded GPU frame budgets (60–120 FPS), and clean Scalability degradation over unbudgeted visual clutter.

### 5.1 Core Lighting Rig Laws (`L-01`–`L-06`)
1. **Declarative Lighting Rig Decoupling**: Lights, SkyLight, Fog, and Unbound `APostProcessVolume` MUST be driven declaratively via a Level/Arena Definition DataAsset or dedicated Lighting Scenario sublevel (Lyra pattern) — NEVER scattered as ad-hoc shadow-casting actors hand-tweaked per map.
2. **`L-01` Single Shadow-Casting Key Light & Key/Fill Budget**:
   - Exactly **1** `ADirectionalLight` (`Light_*_KeyDir`) casts real-time dynamic shadows (`Key / Rim >= 4:1`), eliminating multi-shadow jump-height ambiguity and shadow-map pass bloat.
   - Opposing cool bounce `ADirectionalLight` (`RimBounceDir`) and localized accent/lantern `APointLight`s / `ASpotLight`s MUST set `CastShadows = false` with tightly bounded attenuation radius (`<= 300–450 cm` for accent lanterns, `Intensity <= 0.35` for broad ambient fills) so lantern pools enhance architectural depth without washing out key shadows or tinting distant props.
3. **`L-02` Explicit World Rotation & Wall-Cleared Key Angle**:
   - C++ / Python builders MUST call `SetWorldRotation()` explicitly on `UDirectionalLightComponent` to bypass the UE 5.7 `ADirectionalLight` CDO `-46°` relative pitch trap.
   - Key angle (`Pitch`, `Yaw`) MUST be ray-checked against perimeter walls (`|dz/dy| >= H_wall / (Y_wall - Y_deck_outer)`) so playable side decks receive direct sunlight + crisp foreground shadows instead of solid outer-wall blackout, and overhead trusses MUST NOT slash distracting bars across hero signage.
4. **`L-03` Zero Fake Emissive on Structural Surfaces**: Walkable floors, decks, stone, timber, masonry, and structural metal MUST keep `EmissiveScale == 0.0` (only sky domes, water, glowing glass lanterns/lenses, and beacons may emit).
5. **`L-04` Span-Adaptive CSM + Per-Object Character Inset Shadows**: Configure `DynamicShadowDistanceMovableLight` adaptively to arena span, enable `bUseInsetShadowsForMovableObjects = true` for crisp character feet grounding, and force `ContactShadowLength = 0.0` on stylized/chibi characters (prevents face/chin dark blotches).
6. **`L-05` Locked EV100 & Cubemap `ASkyLight`**: Always use `ESkyLightSourceType::SLS_SpecifiedCubemap` (e.g., `DaylightAmbientCubemap`, `bLowerHemisphereIsBlack = false`) — **NEVER `SLS_CapturedScene`** in enclosed or abyss arenas without a sky dome (causes pitch-black cavities). Lock Auto Exposure (`Min == Max == 1.0`) and disable Motion Blur (`0.0`) on `[ACT]` maps.
7. **`L-06` Physical Roughness Separation & Authored Tangent Normals**: Structural surfaces MUST supply Po2 tangent-space normal maps and separated roughness bands (stone/wood/fabric `0.62–0.90`, matte rubber `0.40–0.65`, forged metal `0.32–0.58`, glass/water `0.20–0.30`) — zero flat procedural placeholder blobs.

### 5.2 Fog & Participating Media Architecture (`L-07`–`L-08`, Lyra + UE 5.7 Shader Laws)
UE 5.7 composites atmosphere in strict order: **`SkyAtmosphere` -> `ExponentialHeightFog` -> `LocalFogVolume` -> `VolumetricFog`**. Choose the cheapest tier that achieves the design intent:

| Tier | Actor / Feature | Mandatory Use Case | Competitive `[ACT]` / Lyra Budget Rule |
|---|---|---|---|
| **Tier 1 (Baseline)** | `AExponentialHeightFog` (`bEnableVolumetricFog = false`) | Distant aerial horizon perspective & deep abyss dark floor fade | Always cheapest; on ring-out abyss stages keep `FogInscatteringLuminance <= 0.0015` so abyss cliffs remain unmistakable |
| **Tier 2 (Preferred Localized Mist)** | **UE 5.7 `ALocalFogVolume` (LFV)** | Chasm/pit mist, damp tunnels, localized steam/haze pockets | Analytical per-pixel integration, **0 new master materials**, zero top-down billboard clipping seams, 5–10× cheaper than global voxel fog |
| **Tier 3 (Opt-In Hero Only)** | Global `VolumetricFog` (`bEnableVolumetricFog = true`) | Dynamic god-rays / real-time shadowed light shafts (`[RPG]` hero rooms or Epic-tier cinematics) | **Disabled by default on 60fps `[ACT]` arenas**; when enabled, audit via `stat VolumetricFog`, keep `r.VolumetricFog.GridPixelSize >= 8`, bound shadow distances, and force `r.VolumetricFog = 0` on Low/Mobile Scalability |

#### Mandatory UE 5.7 `ALocalFogVolume` Engineering Invariants (`L-07`)
Verified directly against `Engine/Source/Runtime/Engine/Private/LocalFogVolumeSceneProxy.cpp` & `Engine/Shaders/Private/LocalFogVolumes/LocalFogVolumeCommon.ush`:
1. **Uniform Sphere Geometry (`R = MaxScale * 500 cm`)**: `ALocalFogVolume` ALWAYS evaluates as a **uniform sphere** using `GetMaximumAxisScale() * 500.0f` (`GetBaseVolumeSize()`). Author uniform `(s, s, s)` actor scale — never rely on non-uniform XYZ box stretching.
2. **Multiplicative Radial × Height Coverage**: The shader combines radial transmittance `TR` and height transmittance `TH` multiplicatively (`T = 1 - (1 - TR) * (1 - TH)`). Setting `HeightFogExtinction == 0` forces `TH = 1.0 -> Coverage = 0.0` (100% invisible!). **BOTH `RadialFogExtinction > 0` AND `HeightFogExtinction > 0` MUST be non-zero.**
3. **Vertical Density Gradient Law (*Light Top, Dense Bottom* / 上面淡、下面浓)**:
   - To achieve natural rising depth mist instead of a flat opaque blue slab, anchor the volume center deep inside the chasm/pit (`Z_center << Z_deck`) with a **negative `HeightFogOffset ∈ [-0.65, -0.35]`**, moderate **`HeightFogFalloff ∈ [280, 420]`** (`SafeFallOff = 2.8..4.2` in unit-sphere space), and **unsaturated extinction** (`RadialFogExtinction ∈ [0.45, 0.85]`, `HeightFogExtinction ∈ [1.0, 1.8]`).
   - Verify progressive opacity ramp from top to bottom: **`< 2%` on walkable decks (`Z = 0`) -> `6–15%` gossamer upper veil -> `25–40%` mid chasm -> `70–95%` dense abyss floor**.

#### Lyra LFV Overlap, Visibility & Scalability Guard (`L-08`)
1. **Overlap Cap (`<= 3–4` Non-Stacking LFVs per View)**: Do **NOT** heavily stack/overlap `ALocalFogVolume` spheres in the same camera frustum — overlapping volumes multiply fragment-shader cost per pixel and clamp vertical gradients into flat opaque color.
2. **Competitive Zero-Camouflage Zone**: Strictly confine localized mist below/outside playable combat surfaces (`Z < -40 cm` on arenas) so players and attack telegraphs are NEVER obscured by unintended fog camouflage.
3. **Scalability & Profiling Verification**: Verify GPU cost with `ProfileGPU` / `stat VolumetricFog` and ensure Low/Medium scalability presets cleanly reduce or disable optional volumetric passes without breaking map readability.

---

## 6. Automated Level & PCG Validation Gates

Every new or regenerated level MUST pass automated verification before merge:
1. **NavMesh & Spawn Validity**: Every `APlayerStart` and `ItemSpawnPoint` projects onto valid NavMesh / walkable floor with zero initial capsule penetration (`EncroachingBlockingGeometry == false`).
2. **KillZ & Bounds Sanity**: `KillZ` sits cleanly below the lowest valid recovery plane and above floating-point danger bounds; all arena camera bounds resolve cleanly via `ISpatialProvider`.
3. **Instancing & Draw Call Budget**: Verify PCG output uses `ISM`/`HISM` batching, zero unintended `UseComplexAsSimple` combat floors, and zero missing/default materials under real D3D12 load.
4. **Lighting & Fog Hygiene Audit**: Verify `CastShadows = true` directional key count == 1, `ContactShadowLength == 0`, `MotionBlur == 0`, zero `SLS_CapturedScene` without sky dome, `ALocalFogVolume` count `<= 4` with non-zero radial & height extinction, and clean competitive visibility across all playable surfaces.
5. **Dedicated Server Load Parity**: Headless DS loads the map with zero missing asset warnings, zero UI/VFX hard loads, and passes `IsMechanicReadyForClient` / phase reset cycles cleanly.
