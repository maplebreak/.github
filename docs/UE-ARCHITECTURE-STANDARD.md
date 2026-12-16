# UE 5.7 Multiplayer Architecture Standard (Lyra × Maple Baseline)

- **Document ID**: `UE-ARCH-STD`
- **Scope**: Organization-wide engineering constitution for all Unreal Engine 5.7+ C++ multiplayer projects and Maple plugin repositories (`maplebreak/*`, intended home: `maplebreak/.github/docs/UE-ARCHITECTURE-STANDARD.md`).
- **Audience**: Autonomous coding/review agents and UE5 engineers.
- **Normative Keywords**: `MUST`, `MUST NOT`, `SHOULD`, `MAY` follow RFC 2119 semantics. Project-specific specs (`*-architecture-spec.md`) extend and bind these clauses to concrete project symbols without relaxing any `MUST` / `MUST NOT` invariant.

---

## UE-KS-1: Module Topology & Dependency DAG

### 1.1 Unidirectional 7-Layer Dependency Hierarchy
All C++ domains MUST conform to a strict Directed Acyclic Graph (DAG). Lower layers MUST NOT `#include` headers from equal-domain siblings (without an `L0` interface) or higher layers.

| Layer | Scope | Allowed Dependencies | Hard Prohibitions |
|---|---|---|---|
| **L0 Foundation** | Core types, math/unit libraries, collision channels, root `GameplayTags`, narrow `UInterface` contracts, stateless rules | Engine Core | Zero gameplay state, zero UI/Cosmetics/Asset refs |
| **L1 Data Contracts** | `UPrimaryDataAsset` definitions, `FTableRowBase` structs, `UDeveloperSettings` catalog interfaces | `L0` | Zero runtime business logic or world mutation |
| **L2 Gameplay Primitives** | `AbilitySystemComponent`, `AttributeSet`, generic `GameplayEffects`, lease utilities, `CharacterMovementComponent`, pure-geometry contact solvers, stateless `InputHandler` base | `L0–L1`, Engine/Maple plugins | MUST NOT `#include` `L3` domain components, `L4` GameModes, or `L5` UI/VFX |
| **L3 Domain Systems** | Vertical gameplay domains (Character Forms/Henshin, Combat Scan/Damage/Projectiles/Items, Inventory/Equipment, Interaction) | `L0–L2` | Sibling domains MUST collaborate via `L0` interfaces, GAS Tags/Events, or `EventBus` — zero direct cross-domain mutation |
| **L4 Orchestration & Services** | `GameMode`, `GameState`, match/stage/scoring `UWorldSubsystem`s, `PlayerController`, `PlayerState`, Online/Profile/Save authority | `L0–L3` | Zero direct dependency on `L5` UI theme/widgets or client-only VFX/render assets |
| **L5 Client Presentation** | Cosmetics/Appearance, Expression, Client VFX/Ribbon/Audio cues, MVVM `ViewModel`s, UMG Widgets, 3D Preview Stages, UI Themes | `L0–L4` | Zero authoritative gameplay mutation; MUST NOT instantiate or load on `NM_DedicatedServer` |
| **L6 Editor & Verification** | `Editor` builders/validators, `DeveloperTool` automated tests, standalone sandbox/training modules | `L0–L5` | MUST be excluded from `Shipping` targets; zero runtime module dependency on `L6` |

### 1.2 Build & Upstream Governance Rules
1. **Scoped Include Paths**: `*.Build.cs` MUST NOT accumulate flat `PublicIncludePaths` across unrelated domains; headers SHOULD be included with explicit domain-qualified paths to let the compiler enforce DAG boundaries.
2. **Zero Dead Dependencies**: Modules listed in `PublicDependencyModuleNames` / `PrivateDependencyModuleNames` MUST have verified direct symbol usage; zero-reference links MUST be removed.
3. **Upstream-First Plugin Policy**: Shared `Maple*` plugin defects MUST be fixed, unit-tested in the plugin's `DeveloperTool` `*Tests` module, verified in downstream 30Hz DS regression, and merged upstream before syncing downstream. Plugin source MUST NOT contain downstream project identifiers or non-English comments.
4. **C++ Hygiene**: Explicit types MUST be used in business C++ (`auto` is prohibited). Runtime `GIsAutomationTesting` branches in production code are prohibited. Non-trivial guard `if` statements (authority, nullability, races, priority) MUST include concise rationale comments.

---

## UE-KS-2: Host Layering, Component Boundaries & Lyra Pawn InitState

### 2.1 Canonical Host Ownership Matrix (Lyra-Aligned)
| Host | Sole Responsibilities | Explicit Prohibitions |
|---|---|---|
| **`UGameInstance` / `UGameInstanceSubsystem`** | Cross-level online services, local/server profile authority, save repositories, client session state | MUST NOT store live match/actor state across worlds without explicit world teardown guards |
| **`AGameModeBase` (Authority Only)** | Thin match orchestrator: `PreLogin`, `PostLogin`, `Logout`, `SeamlessTravel`, delegating state machines to focused `UWorldSubsystem`s | MUST NOT become a god class; MUST NOT hardcode single-map or two-mode branches |
| **`AGameStateBase`** | Replicated match phase, room/roster config, shared global `ActorPoolComponent`, authoritative match telemetry | MUST NOT contain player-local input or UI logic |
| **`APlayerState`** | Persistent cross-respawn state: `Mixed`-mode `ASC`, `OwnerOnly` `InventoryManagerComponent`, loadout/profession identity, team ID, match stats | MUST NOT hold physics collision, skeletal meshes, VFX, or directly mutate Pawn visuals/components |
| **`APlayerController`** | Input routing (`InputManagerComponent`), camera management, local HUD/shell lifecycle, `OwnerOnly` Server RPC security gateway, non-Shipping debug components | MUST NOT contain combat state machines or duplicate `Movement` state |
| **`ACharacter` Base (Thin Shell <= 180L)** | Shared component assembly (C++ default subobjects, never split ad-hoc in Blueprint SCS), narrow interface forwarding, InitState coordination | MUST NOT branch on `UsesPlayerStateAbilitySystem()`; Player (`PS`-borrowed `Mixed` ASC) vs AI (local `Minimal` ASC) MUST be isolated via polymorphism |
| **`UWorldSubsystem`** | World-scoped registries, pure-fact `EventBus`, global material/VFX pool coordination, match flow/boundary/stage subsystems | MUST NOT mix unrelated duties; process-global mutable `static TMap` and raw `FDelegateHandle` are prohibited |

### 2.2 Component Admission & Single-Authority Composition
- **Admission Criterion**: Persistent replicated entity state → `UActorComponent`; ephemeral audiovisual state → `GameplayCue` / pure-client `AnimNotify`; cross-entity world coordination → `UWorldSubsystem`.
- **Single-Authority Composition Rule**: When multiple gameplay systems affect the same physical/visual resource (`SkeletalMesh`, `AnimClass`, `LinkedAnimLayers`, `MeshScale`, `CapsuleSize`, `BoneVisibility`, `OverlayMaterials`), those systems MUST NOT mutate the target directly. They MUST submit declarative slot intents to a **single Pawn-side Composition Coordinator** that deterministically evaluates priority and applies one atomic update.
- **Zero-Tick Discipline**: Gameplay and cosmetic components MUST default to `bCanEverTick = false`; state transitions MUST be event/delegate/GAS-driven.

### 2.3 Lyra-Aligned 4-Stage Monotonic Pawn InitState
To eliminate `BeginPlay` / `PossessedBy` / `OnRep_PlayerState` / `ASC` / `Equipment` / `UI` replication ordering races, every networked Pawn MUST expose a monotonic initialization state machine (modeled on `ULyraPawnExtensionComponent` / `IGameFrameworkInitStateInterface`):

```mermaid
stateDiagram-v2
    [*] --> Spawned: Constructor / BeginPlay
    Spawned --> DataAvailable: PlayerState or AI DataAsset replicated/assigned
    DataAvailable --> DataInitialized: ASC InitAbilityActorInfo + Form/Collision/Equipment bound
    DataInitialized --> GameplayReady: Initial GAS Leases granted + Client Presentation/UI bound
    GameplayReady --> TornDown: UnPossessed / OnRep_PlayerState(nullptr) / EndPlay
```

1. Dependent components and ViewModels MUST subscribe to state transitions (with immediate replay if already reached) rather than one-shot `BeginPlay` / `OnActorSpawned` attempts.
2. When `OnRep_PlayerState` transitions to `nullptr` on a client (detached corpse during respawn), the Pawn MUST immediately enter `TornDown`: cancel pending timers, unbind all components from the shared `PlayerState` ASC, and prevent corpse collision/tag writes from contaminating the newly spawned live Pawn.

---

## UE-KS-3: Interface Design & 5-Channel Communication Contract

### 3.1 Five-Channel Decision Matrix
| Channel | Mandatory Use Case | Anti-Patterns (Prohibited) |
|---|---|---|
| **1. Narrow `UInterface`** (`CannotImplementInterfaceInBlueprint` preferred for C++ hot paths) | O(1) synchronous cross-layer queries or narrow single-purpose commands eliminating `Cast<>` and `FindComponentByClass<>` | Exposing mutable god components through getters; using interfaces for 1-to-N broadcasts |
| **2. GAS `GameplayTag`** | Persistent replicated/mirrored state (`Dead`, `KnockedDown`, `Blocking`, `Airborne`, `HenshinActive`, `HoldingItem.*`, `ExternallyDriven`) | Mixing replicated GE tags and non-replicated Loose tags on the same explicit leaf tag (use UE 5.7 parent/child bucketing); manual `SetLooseGameplayTagCount` patches; deprecated `AddReplicatedLooseGameplayTags` (use `AddLooseGameplayTags(..., TagAndCountToAll)`) |
| **3. GAS `GameplayEvent`** | Directed transient intents & timeline signals (`Input -> GA`, `AnimNotify -> Active GA`, combo/reaction triggers) | Leaving transient event tags on ASC; routing 5+ unrelated domain events through a monolithic `if/else` switch inside core `ASC` |
| **4. Pure-Fact `EventBus` (`UWorldSubsystem`)** | 1-to-N immutable domain facts (`DamageResolved`, `Elimination`, `AbilityTriggered`, `PhaseChanged`) modeled on Lyra `UGameplayMessageSubsystem` | Mutating upstream state synchronously inside subscribers in ways that re-enter the publisher; keying shared `PlayerState` ASC bindings without ref-counting |
| **5. Data-Driven `FGameplayTagQuery`** | Extensible eligibility, mitigation, cosmetics routing, and rule matching | String heuristics (`Tag.ToString().Contains(...)` / `StartsWith(...)`) |

### 3.2 GameplayTag 4-Tier Ownership & Hierarchy Rules
1. **Active Ability Tags**: Owned exclusively by `UGameplayAbility::ActivationOwnedTags`.
2. **Cross-Ability / Timed State Tags**: Owned exclusively by `UGameplayEffect` (`UTargetTagsGameplayEffectComponent`).
3. **Physics / Attribute Mirror Tags**: Maintained at a single authoritative point via paired `AddLooseGameplayTag` / `RemoveLooseGameplayTag` (`+1/-1`) guarded by a local boolean.
4. **Hierarchical Category Tags**: Extensible state families (e.g., `State.HoldingItem.<Type>`, `Profession.<Id>`, `Accessory.<Id>`, `Henshin.<Id>`) MUST use parent/child hierarchies so generic cleanup and queries match by parent tag without enumerating leaf tags in C++.
5. **Delegate Teardown**: All `UObject` multicast delegate bindings MUST unbind via `.RemoveAll(this)` in `EndPlay` / `Deinitialize` / `EndAbility`.

---

## UE-KS-4: Asset, DataTable, INI & Schema Governance

### 4.1 Core Schema Invariants (Lyra `UAssetManager` Model)
1. **Single Primary Key Law**: Every `UDataTable` MUST use `RowName` as its sole canonical key. Duplicate interior ID fields (`MapId`, `ModuleId`, `PrizeId`) MUST either be omitted or enforced equal to `RowName` by automated validation and a single lookup helper.
2. **Zero-Load Catalog Indexing**: Content catalogs MUST use `UAssetManager` / `AssetRegistry` with `UPROPERTY(AssetRegistrySearchable)` metadata tags to build positive and negative `Tag -> FPrimaryAssetId / FSoftObjectPath` indexes at startup with **zero synchronous loading**. Catalog miss paths MUST NEVER fall back to iterating and `LoadSynchronous()`-ing all entries.
3. **Hard-Reference Hygiene & Client/Server Bundles**:
   - Metadata/catalog `UPrimaryDataAsset`s MUST use `TSoftObjectPtr` / `TSoftClassPtr` with explicit `meta = (AssetBundles = "Client" | "Server")` for heavy runtime graphs (`AnimBP`, `UMapleGASDataAsset`, `UAnimMontage`, `USkeletalMesh`, VFX, SFX, UI textures).
   - Dedicated Server MUST NEVER pull UI themes, icons, face textures, VFX presets, or preview dioramas into memory via transitive `TObjectPtr` chains.
4. **Zero God-Theme Assets**: A UI Theme asset MUST hold only 2D UI styling primitives (9-slice chrome, buttons, fonts, palette). Combat presentation materials/VFX, character emotes, avatars, 3D stage dioramas, map thumbnails, grade icons, and prize sprites MUST live in their own domain assets/DataTables (eliminating duplicate definitions across Theme vs DataTable).
5. **Composition Over Inheritance**:
   - Extensible items/world objects MUST compose orthogonal `UActorComponent`s or `ItemFragment`s (e.g., `TimedFuse`, `Consumable`, `Equipment`, `UserInterface`, `ProfessionRequirement`) instead of mutually exclusive C++ Actor subclass trees.
   - Equipment and held-item locomotion/contextual poses MUST use UE5 **Linked Anim Layers (`IAnimLayerInterface` + `LinkAnimClassLayers`)** replicated to all clients (including `SimulatedProxy`) rather than appending `BlendListByBool` chains and per-item booleans to the main locomotion `AnimBP`.
6. **Zero Dead Fields & Schema Discipline**:
   - Unused asset/DataTable/JSON fields MUST either be consumed by runtime code or removed.
   - `Config/*.ini` MUST NOT store localized player-facing `FString` tables (`FText` in `UDataTable` / `UPrimaryDataAsset` MUST be used) or monolithic global projectile prewarm lists (declare required pooled projectiles on the owning Profession/Accessory/Item asset and prewarm on demand per match).
   - Authoring/Editor scripts and `ContentAuthoringLibrary` MUST be **Fail-Fast**: invalid `GameplayTag`, missing required asset, failed `SaveAssetPackage`, or `BS_Error` Blueprint compile MUST log `Error` and return `false`. Rebuilding `WidgetTree` assets MUST remove/rename old child `UWidget`s to transient before reconstructing to prevent class-mismatch crashes.

---

## UE-KS-5: Core Runtime Pipeline Invariants (Anti-"Whack-a-Mole" Rules)

Every runtime pipeline MUST enforce strict unidirectional flow: **Upstream emits intent/spec → Authoritative owner arbitrates state → Downstream consumes immutable facts**.

### 5.1 Input → Buffer → Security Gateway → Ability
- `UMapleInputHandler` MUST remain thin and stateless (zero per-manager mutable `TMap` caches; zero cooldown/mana/combat logic).
- One unified Input Buffer owns pre-input queuing and chord upgrades, preserving full `FInputActionValue`/magnitude and handling press/release edges across deferred `NextTick` dispatches (never dropping a release that occurs between tag removal and next-tick flush).
- `UMapleInputManagerComponent` is the single RPC allowlist and throttling gateway; client-supplied event magnitudes MUST be clamped or ignored on the server when driving timers/durations.
- Abilities MUST be single-responsibility and orthogonal via `AbilityTriggers` + `ActivationRequired/BlockedTags`. A `Guard` ability MUST NOT reflectively inspect sibling abilities or hijack `Special` commands; fallback routing belongs in an upstream command policy.

### 5.2 Ability ↔ AnimNotify ↔ Domain Component (Canonical AN Boundary)
- **AnimNotify (`AN`) / AnimNotifyState (`ANS`)**: Pure timeline signal emitter ONLY (`bEnableExternalScheduling = true` for authoritative gameplay events). MUST NOT call `FindComponentByClass` to mutate domain components directly.
- **Core `ASC`**: MUST NOT act as a domain-specific `if/else` switchboard for `AnimNotify` gameplay events.
- **Active Owning `UGameplayAbility`**: Sole lifecycle arbitrator of its playing montage. Receives timeline `GameplayEvent`s via `WaitGameplayEvent` / scheduled notify callbacks, verifies authority and non-cancelled state, and invokes narrow commands on the owning Authority Domain Component (`HeldItem`, `BodyParts`, `Henshin`, etc.).
- **Dual-Path Safety**: Scheduled `AN`/`ANS` subclasses MUST either implement `ExecuteNotify_Implementation` fallback or emit an explicit Warning when placed on non-scheduled montages; `ANS` tag windows MUST sweep `[PrevPosition, CurrentPosition]` across `TickTask` to prevent 30Hz single-frame skip and MUST track start/end sections.

### 5.3 GAS Effect, Lease & Death Invariants
1. **Grant Order**: Leases and initialization routines MUST apply `DefaultGameplayEffects` and `InitialGameplayTags` **before** calling `GiveAbility`, ensuring tag-gated passive abilities activate reliably on first grant.
2. **Passive Lifecycle Parity**: Passive tag checks (`Combat.Ability.Passive` / `Ability.Passive`) MUST be unified across `ClearDefaults`, `Sanitize`, and `RevokeAll` (non-interrupting revokes MUST still cancel passive abilities).
3. **Mandatory Stacking**: All status/DoT/periodic regen GEs MUST explicitly declare `StackingType`, `StackLimitCount`, and duration refresh policy (zero accidental unbounded `None` stacking). Competing `Override` modifiers on the same attribute MUST be resolved via multiplicative scaling or explicit priority rather than application-order accidents.
4. **Overheal & Self-Cost**: `MaxHealth` attribute changes or standard heals MUST NOT silently truncate active overheal. Self-inflicted health costs reaching `0` MUST either route through the unified lethal death pipeline or clamp to a positive survival floor — zero `0 HP` living zombies.
5. **Authority Termination**: Every `ServerInitiated` + `ServerOnlyTermination` montage ability MUST guard `OnAnimationFinished` / `OnAnimationCancelled` with `HasAuthority(&CurrentActivationInfo)` so AutonomousProxy local blend-outs never prematurely strip movement locks.
6. **Persistent Instigator Resolution**: Damage executions and timed fuses MUST fall back from `AvatarActor` to `SourceASC->GetOwnerActor()` (`APlayerState`) / `Instigator` so friendly-fire and kill attribution remain valid after the attacker dies or unpossesses.

### 5.4 Movement, Prediction (`CMC`) & Collision
1. **Single Pipeline**: All movement, gait timers (`DeltaSeconds`, zero wall-clock `GetTimeSeconds()`), rotation, and combat displacement MUST execute inside `PerformMovement`. `TickPose` `SafeMoveUpdatedComponent` and client 100Hz `SetActorRotation` timers are prohibited; migrate combat displacement/slides/pushback to UE5 native `FRootMotionSource`.
2. **Pure Derived Speed**: `GetMaxSpeed()` MUST be a pure function of attributes (`MoveSpeedScale`) and movement state; callbacks MUST NOT mutate `MaxWalkSpeed`.
3. **`FSavedMove` Symmetry**:
   - Outgoing compressed flags MUST reflect pre-step / step-triggering states; `PostUpdate(PostUpdate_Record)` MUST NOT clobber frame-triggering flags cleared during `PerformMovement` (e.g., landing frame `bVoluntaryJump` or ledge-exit `bGroundRunning`).
   - `PrepMoveFor` MUST NOT overwrite replicated authoritative movement overrides (e.g., knockdown slide) with stale pre-arrival snapshots across replay loops; `CanCombineWith` MUST inspect snapshot fields only, never live component state.
4. **Collision Single Truth**: Walkability checks (`IsWalkable`), head-support gating, and `SimulatedProxy` collision MUST share one source of truth on `BodyCollisionComponent`. All combat occlusion/floor/projectile traces MUST respect both `ECC_WorldStatic` and Pawn-blocking `ECC_WorldDynamic` (for dynamic arena platforms/doors).

### 5.5 Form Composition & Paired Contextual-Interaction Pipeline
- **Form Composition**: `FormComponent` computes `{Mesh, ABP, AnimLayers, Scale, Capsule (with FindTeleportSpot on growth), HeadSurface, BoneVisibility (BVS_ExplicitlyHidden-aware union)}` atomically, then broadcasts a single `OnFormRebuilt` event consumed by `AppearanceComponent` (replaying active overlays across mesh swaps), `ExpressionComponent`, and `3D Preview`.
- **Contextual Interaction Animations**: Follow 6 mandatory links — ① Hit-confirm retains `VictimActor` → ② Bidirectional Authority GEs (`Attacker` + `Victim` with `ExternallyDriven` + control locks) → ③ Point-to-point `PairedInteractionIgnore` collision lease (excluding only the partner, preserving walls and third-party combatants) → ④ Synchronized `ContextualAnimation` + `SimulatedProxy`-replicated `LinkedAnimLayers` → ⑤ Local-only camera anchor (DS zero instantiation) → ⑥ Atomic teardown of GEs, collision lease, and camera on completion, third-party interrupt, death, or disconnect.

### 5.6 Match Lifecycle, Map Travel & Atomic Persistence
- **Experience/Mode-Driven Flow**: `GameMode` consumes `MapCatalogRow` and `ModeDefinition`/`RulePolicy` (zero hardcoded map/mode/2-team branches); map switching uses `ServerTravel` + `HandleSeamlessTravelPlayer`.
- **Reentrancy & Disconnect Integrity**: `FinishMatch` MUST hold a `TGuardValue<bool>` reentrancy guard before flushing ring-outs; `InMatch` `Logout` MUST mark `LeavingPS` eliminated and archive its stats snapshot *before* evaluating match-end conditions (because UE invokes `Logout` prior to `RemovePlayerState`).
- **Non-Reversible Consumption**: Carry-in items or consumables MUST be deducted only upon entering irreversible `InMatch`, never during abortable `Starting` phases.
- **Batched Atomic Persistence**: Multi-key profile mutations (init, carry-in consume, loadout save, match settlement) MUST wrap writes in a batch scope flushing once at commit; read-only queries MUST NOT create save objects or pollute LRU; LRU eviction MUST synchronously flush dirty entries before removal; idempotency trackers MUST use bounded FIFO ring buffers (never full `.Reset()` mid-match); score arithmetic MUST execute in `int64` clamped to `int32`.

---

## UE-KS-6: Use-Case Verification & Honest Testing Architecture

### 6.1 Four-Tier Test Pyramid
| Tier | Filter | Scope & Requirements |
|---|---|---|
| **L1 Pure Unit** | `ProductFilter` | Zero `UWorld`, millisecond feedback: scoring, grades, curves, `FSavedMove` symmetry, save-slot hashing/migration, hit-counter/eligibility rules |
| **L2 Catalog Contract** | `ProductFilter` | Dynamically iterates live catalog (zero hardcoded 4-class/N-item counts): validates asset schemas, bone/socket existence, equip/unequip zero-leak roundtrips, reflection scan of all `FUNC_NetServer` RPCs (`WithValidation` + negative bounds tests), optional legacy parity (`truth_source: "kar" \| "original"`) |
| **L3 Honest DS Scenarios** | `ProductFilter` | Real 30Hz/60Hz weak-net DS (`-LagMs 60..100`), real inputs, positive ability/montage/pool-reuse activation assertions, `server.log` zero unexpected `Warning`/`Ensure`/`Error` |
| **L4 VisualProof / Perf** | `PerfFilter` / Dedicated | Screenshot/video capture, shader compilation, stress benchmarks — MUST NEVER pollute `ProductFilter` |

### 6.2 Six Mandatory Test Hygiene Invariants
1. **In-Memory Save Isolation**: All profile/save tests MUST use an RAII in-memory slot-prefix override; writing to production `Saved/SaveGames` or fixed developer accounts is prohibited.
2. **Bounded Execution & Teardown**: Every `IAutomationLatentCommand` MUST enforce a `GetCurrentRunTime() > MaxTimeout` guard with full cleanup (release held keys, destroy dummies, revert forms); every `AutomationOpenMap` MUST pair with `FEndPlayMapCommand`.
3. **GC & Lambda Safety**: Non-`UObject` latent commands holding `UObject`s MUST use `TStrongObjectPtr` / `TWeakObjectPtr` and store/remove all delegate handles in destructors (zero raw `TObjectPtr`, zero unremoved `[this]` lambdas).
4. **Fail-Loud Preconditions**: Missing HUD, null actors, missing assets, or skipped setup MUST call `Test.AddError` / `Test.TestNotNull` — zero silent `if (!Valid) return true;` fake greens.
5. **Honest Physics & Assertions**: Mid-action `TeleportTo`, manual LooseTag injection for GE-owned states, and overwriting tested CDO properties without verifying original defaults are prohibited.
6. **Locale Independence**: Assertions MUST inspect enums, `GameplayTag`s, or structured error codes rather than localized UI strings.

---

## UE-KS-7: Performance Budgets & Fail-Closed Security Model

### 7.1 Measurable Production Budgets
| Dimension | Hard Budget | Verification Gate |
|---|---|---|
| **Dedicated Server Asset Footprint** | 0 UI themes/textures, 0 client VFX presets, 0 `UTextureRenderTarget2D`, 0 `SceneCapture` | Static include check + DS startup asset log audit |
| **Main-Thread Synchronous I/O** | 0 `LoadSynchronous()` in `_Validate`, combat ticks, or UI typing loops; match prewarm loads only active match loadout/map assets asynchronously | Code audit + `Starting::LoadingAssets` profiler trace |
| **Per-Step Physics Queries (8P 60Hz)** | 0 unconditional `ECC_Pawn` overlap queries during isolated flat locomotion; 0 debug traces in `Shipping` | `Stat SceneQuery` + Shipping trace-listener assertion |
| **Client VRAM & Object Pools** | 0 active lobby/room 3D stages during `InMatch`; 0 `Tick` on inactive pooled actors; bounded safety TTL on looping VFX (never infinitely renewed); `ClearParameterValues()` on MID reuse | Pool invariant unit test + match-transition memory snapshot |
| **Replication & UI Overhead** | 0 unused auto-spawned replicated plugin components; 0 `ClearChildren` same-`FName` widget reconstruction; virtualized/debounced catalog grids (`UTileView`) for 100+ items | Component audit + `NetProfiler` + `StaticAllocateObject` log check |

### 7.2 Fail-Closed Multiplayer Security Matrix
| Surface | Mandatory Standard |
|---|---|
| **PreLogin & Room Auth** | Sync room password into session subsystem in `InitGame` (zero `InitGame -> BeginPlay` Fail-Open gap). Never pass plaintext passwords or unsanitized options in `OpenLevel` URLs. |
| **Identity & Save Slot Isolation** | Authoritative platform `UniqueNetId`-derived keys MUST override client-submitted local keys on first sync (preventing lockout deadlocks). Physical save slot filenames MUST encode `<Prefix><SafePlatform>_<SafeRawId>_<Hash8>` and serialize async I/O by physical slot name. |
| **Server RPC Layered Validation** | `_Validate`: strictly zero-I/O deterministic protocol/range/namespace-tag checks. `_Implementation`: authority phase checks + real-time (`GetRealTimeSeconds()`) sliding-window rate limits + hard entity spawn caps. Critical lifecycle barriers (`AssetsReady`, `ReturnToRoom`) MUST NOT share rate-limit buckets with high-frequency lobby edits. |
| **Economy & Paid Entitlements** | Every paid cosmetic/stage/item equip request MUST verify authoritative ownership before persistence or replication; client-side UI locks alone are insufficient. |
| **Shipping Compile Isolation** | All debug components, debug RPCs, visual-proof freeze hooks, flight-recorder ring allocations, and combat trace broadcasts MUST compile out cleanly under `#if !UE_BUILD_SHIPPING`. |
