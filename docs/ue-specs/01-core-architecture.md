# UE-CORE: Core Engineering Architecture, Host Ownership, Security & Verification

- **Spec ID**: `UE-CORE`
- **Parent Index**: [INDEX.md](INDEX.md)
- **Scope**: `[ALL]` Universal architectural backbone for UE 5.7+ RPG & ACT multiplayer projects and `Maple*` plugin repositories.

---

## 1. Module Topology & Strict 7-Layer Dependency DAG

All C++ modules and internal domain folders MUST conform to a strict unidirectional Directed Acyclic Graph (DAG). Lower layers MUST NOT `#include` headers from higher layers, nor directly mutate equal-layer sibling domains without an `L0` narrow interface, GAS Tag/Event, or `EventBus`.

| Layer | Responsibility | Allowed Dependencies | Hard Prohibitions |
|---|---|---|---|
| **L0 Foundation** | Core value types, unit/math/trajectory libraries, collision channels, root `GameplayTags`, narrow `UInterface` contracts, stateless pure rules | Engine Core | Zero gameplay state, zero UI/Cosmetics/Asset refs |
| **L1 Data Contracts** | `UPrimaryDataAsset` schemas, `FTableRowBase` structs, `UDeveloperSettings` catalog interfaces | `L0` | Zero runtime mutation or world-actor coupling |
| **L2 Gameplay Primitives** | `AbilitySystemComponent`, `AttributeSet`, generic `GameplayEffects`, lease utilities, `CharacterMovementComponent`, pure-geometry contact solvers, stateless `InputHandler` base | `L0–L1`, Engine & Maple plugins | MUST NOT `#include` `L3` domain components, `L4` GameModes, or `L5` UI/VFX |
| **L3 Domain Systems** | Vertical gameplay domains (Forms/Loadouts, Combat Scan/Damage/Projectiles/Items, Inventory/Equipment, Interaction, AI, Stage Mechanics) | `L0–L2` | Sibling domains MUST collaborate via `L0` interfaces, GAS Tags/Events, or `EventBus` |
| **L4 Orchestration & Services** | `GameMode`, `GameState`, match/encounter/stage/scoring `UWorldSubsystem`s, `PlayerController`, `PlayerState`, Online/Profile/Save authority | `L0–L3` | Zero dependency on `L5` UI themes, widgets, or client-only VFX/render assets |
| **L5 Client Presentation** | Cosmetics/Appearance, Expression, Client VFX/Ribbon/Audio cues, MVVM `ViewModel`s, UMG/CommonUI Widgets, 3D Preview Studios, UI Themes | `L0–L4` | Zero authoritative gameplay mutation; MUST NOT instantiate or load on `NM_DedicatedServer` |
| **L6 Editor & Verification** | `Editor` builders/validators, `DeveloperTool` automated tests, isolated sandbox/training modules | `L0–L5` | MUST be excluded from `Shipping` targets; zero runtime module dependency on `L6` |

### 1.1 Build, Plugin & C++ Hygiene Invariants
1. **Scoped Include Paths**: `*.Build.cs` MUST NOT accumulate flat `PublicIncludePaths` across unrelated domains; include headers via domain-qualified relative paths so the compiler enforces the DAG.
2. **Zero Dead Module Links**: Every module in `PublicDependencyModuleNames` / `PrivateDependencyModuleNames` MUST have verified direct symbol usage.
3. **Upstream-First Plugin Policy**: Defects or shared features in `Maple*` plugins MUST be fixed in the upstream plugin repository (`maplebreak/Maple*`), backed by `DeveloperTool` `*Tests` specs and downstream 30Hz/60Hz DS regression, before syncing downstream. Plugin source MUST NOT contain downstream project identifiers or non-English comments.
4. **Explicit C++ & Guard Comments**: Business C++ MUST use explicit types (`auto` prohibited) and MUST NOT branch on `GIsAutomationTesting`. Non-trivial `if` guards (authority, nullability, race conditions, priority, security) MUST carry an inline rationale comment explaining what invariant/bug/exploit is guarded.

### 1.2 Single-Sink Pure Function Library Governance (`[ALL]`)
To prevent cross-module formula drift, magic-number proliferation, and parallel re-implementations across C++, Blueprints, Editor builders, automated tests, and offline Python/Java content pipelines:
1. **Layer-Scoped Stateless Libraries**: Projects MUST consolidate recurring pure calculations into dedicated, layer-scoped stateless `UBlueprintFunctionLibrary` classes aligned with the `L0–L6` DAG (NEVER a single monolithic god library):
   - **`L0` Metric / Scale / Clock Library**: Engine ↔ reference unit, coordinate-axis, clock-scale, gravity, and wall-clock ↔ `TimeDilation` conversions (mirrored 1:1 with a shared JSON calibration config and offline Python/Java helper modules, verified by bidirectional `< 1e-4` unit tests).
   - **`L0` Combat Math & Spatial Library**: Damage/stat formulas, feet/model-origin transforms, swept hurtbox/hit-volume math, pawn-blocking occlusion traces, trajectory/drag/bounce physics, and interaction spatial eligibility.
   - **`L0/L4-Pure` Net & Persistence Utility Library**: Account platform allowlists, canonical save-slot key sanitization/hashing, salted password hashing, chat text sanitization (including `\r\n` stripping), rate-limit token buckets, FIFO idempotency rings, and canonical DTO JSON serialization.
   - **`L1/L4-Pure` Match & Progression Rules Library**: Live scoring, `int64` post-match settlement & currency math, rank/grade/streak/achievement evaluation, and room capacity/team balance rules.
   - **`L3` Character Mesh / Form Utility Library**: Cross-system `BVS_ExplicitlyHidden` bone visibility union, dynamic socket resolution, capsule resize + teleport grounding, and shared base cosmetic MID helpers.
   - **`L5` Client Visual Math Library**: Client-only sRGB↔Linear & HDR calibration, VFX opacity/SubUV/blob-shadow curves, UI easing, stacked vital bars, timers, and locale-safe text wrapping (`L0–L4` MUST NOT include `L5`).
   - **`L6` Editor & Test Support Libraries**: Strict Fail-Fast asset creation/saving/CDO compile helpers (no `SAVE_NoError`), and shared real-input test drivers / PIE fixtures / truth loaders.
2. **Strict `UBlueprintFunctionLibrary` vs C++ `namespace` Boundary (Lyra-Aligned, `SR-24`)**:
   - **Cross-File Reusable Static Helpers MUST Be `UBlueprintFunctionLibrary` (`*FunctionLibrary` / `*Statics`)**: Any stateless static helper operating on `AActor*`, `UActorComponent*`, `UGameplayAbility`, `UGameplayEffect`, `UWorld*`, or domain structs/formulas shared across translation units MUST be declared on a layer-scoped `UBlueprintFunctionLibrary` (matching Lyra `ULyraSystemStatics`, `UCommonUIExtensions`, `UAbilitySystemBlueprintLibrary`), NEVER placed in an exposed header `namespace FooHelpers` or `namespace UE::Project::Domain`.
   - **Permitted C++ `namespace` Uses ONLY**: (a) `.cpp`-local **anonymous `namespace {}`** for TU-private implementation details; (b) pure **GameplayTag / `FName` / `constexpr` constant registries** (matching Lyra `namespace LyraGameplayTags`); (c) UObject-free low-level engine math/template primitives (`UE::Math`, `UE::Geometry`).
3. **Normative Flow-to-Sink Binding in Project Specs**: Every project's `docs/architecture/01-core-architecture.md` (and relevant domain specs) MUST maintain an explicit **`Workflow -> Function Library -> Mandatory Sole Function(s)`** contract table stating that each listed flow MUST call that library's function as its sole sink (**唯一收口**).
4. **CI Anti-Drift Enforcement**: Projects MUST enforce static-gate checks across C++, Editor, Tests, and offline pipeline scripts rejecting raw duplicated conversion constants, cross-layer `#include` DAG inversions, exposed cross-file helper `namespace`s (`SR-24`), and proliferation of issue-numbered one-off patch scripts.

---

## 2. Host Layering & Component Ownership (Lyra-Aligned)

### 2.1 Canonical Host Matrix
| Host | Sole Responsibilities | Explicit Prohibitions |
|---|---|---|
| **`UGameInstance` / `UGameInstanceSubsystem`** | Cross-level online services, account/profile authority, save repositories, client session state | MUST NOT retain live world/actor references across `ServerTravel` without world-teardown guards |
| **`AGameModeBase` (Authority Only)** | Thin match/world orchestrator (`PreLogin`, `PostLogin`, `Logout`, `SeamlessTravel`), delegating state machines to focused `UWorldSubsystem`s | MUST NOT become a god class; MUST NOT hardcode map names or concrete game-mode branches |
| **`AGameStateBase`** | Replicated match/world phase, room/roster/encounter state, single global `ActorPoolComponent`, authoritative match telemetry | MUST NOT embed local player input, camera, or UI logic |
| **`APlayerState`** | Cross-respawn generic anchor (`<= 4` top-level `Replicated*` props): `Mixed`-mode `ASC`, `OwnerOnly` `InventoryManagerComponent`, class/loadout/progression identity, `TeamId`, authoritative session account key; all play-mode state MUST live in attached replicated mode components + `FGameplayTagStackContainer` (§2.4) | MUST NOT accumulate play-mode `Replicated*` fields on `APlayerState` directly; MUST NOT own physics collision, skeletal meshes, VFX, or execute/receive writebacks from transient Pawn actions (e.g., in-match emotes) |
| **`APlayerController`** | Input routing (`InputManagerComponent`), camera management, local HUD/UI shell lifecycle, `OwnerOnly` Server RPC security gateway, non-Shipping debug components | MUST NOT embed combat state machines or duplicate `Movement` state |
| **`ACharacter` Base (Thin Shell <= 180L)** | Shared component assembly (C++ default subobjects, never split ad-hoc in Blueprint SCS), narrow interface forwarding, `InitState` orchestration | MUST NOT branch on `UsesPlayerStateAbilitySystem()`; Player (`PS`-borrowed `Mixed` ASC) vs AI (local `Minimal` ASC) MUST be isolated polymorphically |
| **`UWorldSubsystem`** | World-scoped registries, pure-fact `EventBus`, global pool/material coordinators, match flow/boundary/stage subsystems | MUST NOT mix unrelated domains; process-global mutable `static TMap` and raw `FDelegateHandle` are prohibited |

### 2.2 Component Admission & Single-Authority Composition
1. **Admission Criterion**: Persistent replicated entity state → `UActorComponent`; ephemeral audiovisual feedback → `GameplayCue` / pure-client `AnimNotify`; cross-entity world coordination → `UWorldSubsystem`.
2. **Single-Authority Composition Rule**: Whenever multiple domains affect the same physical/visual resource (`SkeletalMesh`, `AnimClass`, `LinkedAnimLayers`, `MeshScale`, `CapsuleSize`, `BoneVisibility`, `OverlayMaterials`), domains MUST NOT mutate the target directly. Each domain submits declarative slot intents to **one Pawn-side Composition Coordinator** that deterministically evaluates priority and applies a single atomic rebuild.
3. **Zero-Tick Default**: Gameplay and cosmetic components MUST default to `bCanEverTick = false`; transitions MUST be event/delegate/GAS-driven.

### 2.3 Lyra 4-Stage Monotonic Pawn `InitState`
To eliminate `BeginPlay` / `PossessedBy` / `OnRep_PlayerState` / `ASC` / `Equipment` / `UI` replication ordering races, every networked Pawn MUST expose a monotonic initialization state machine (`ULyraPawnExtensionComponent` / `IGameFrameworkInitStateInterface` pattern):

```mermaid
stateDiagram-v2
    [*] --> Spawned: Constructor / BeginPlay
    Spawned --> DataAvailable: PlayerState or AI DataAsset replicated/assigned
    DataAvailable --> DataInitialized: ASC InitAbilityActorInfo + Form/Collision/Equipment bound
    DataInitialized --> GameplayReady: Initial GAS Leases granted + Client Presentation/UI bound
    GameplayReady --> TornDown: UnPossessed / OnRep_PlayerState(nullptr) / EndPlay
```

- Dependent components and ViewModels MUST subscribe to state transitions with immediate replay if the target state was already reached.
- Client `OnRep_PlayerState(nullptr)` (detached corpse on respawn) MUST immediately transition to `TornDown`: cancel timers, unbind all listeners from the shared `PlayerState` ASC, and forbid corpse writes from contaminating the newly possessed Pawn.

### 2.4 Lyra Play-Mode Experience Componentization & Architecture Ratchets (`[ALL]`)
Waiting rooms/lobbies, Deathmatch, Team Deathmatch, Training, CTF, Survival, Boss Rush, and future mini-games are **peer Gameplay Experiences**, NOT boolean flags or counters appended onto `APlayerState` or `ACharacter`:
1. **Mode-Scoped `PlayerState` Components**:
   - Mode-specific per-player replicated state (e.g., waiting-room slot/ready/host/team-pref/room-preview-emote in `RoomMemberComponent`; per-match stats in `PlayerMatchStatsComponent`) MUST live in dedicated replicated `UActorComponent`s (`SetIsReplicatedByDefault(true)`) mounted on `APlayerState`, NEVER as top-level `UPROPERTY(Replicated*)` fields on `APlayerState.h`.
   - Maintain unambiguous naming separation between GameMode-side authoritative coordinator components (e.g., `MatchStatsComponent` EventBus scorer) and PlayerState-side replicated per-player components (e.g., `PlayerMatchStatsComponent`).
   - Every PlayerState mode component MUST expose an explicit `CopyFrom()` invoked by `APlayerState::CopyProperties()` across `SeamlessTravel`, preserving cross-travel identity (host/slot/streak) while deterministically zeroing transient per-round state (ready/loadout-editing/room-emote/match-stats/stat-tags).
2. **Extensible `FGameplayTagStackContainer` (`FFastArraySerializer`)**:
   - Per-mode integer counters (captures, waves, revives, boss damage, objectives) SHOULD use a Lyra-style replicated `FGameplayTagStackContainer` inheriting `FFastArraySerializer` so new modes add metrics via `GameplayTag`s with **zero** `APlayerState.h` edits.
   - Modules declaring `FFastArraySerializer` structs MUST explicitly link `"NetCore"` in `PublicDependencyModuleNames`, specialize `TStructOpsTypeTraits<T>::WithNetDeltaSerializer = true`, and maintain an O(1) non-replicated `TMap<FGameplayTag, int32>` index synchronized across ALL three FastArray client callbacks (`PreReplicatedRemove`, `PostReplicatedAdd`, `PostReplicatedChange`).
3. **Transient Pawn Actions Belong to Pawn + GAS (Zero `PlayerState` Writebacks)**:
   - In-match Pawn actions (including social emotes/taunts) MUST execute as Pawn-bound GAS abilities (`UGameplayAbility` with `ActivationOwnedTags` and GAS montage replication), NEVER by mutating `PlayerState` room-emote state or calling `PS->ClearActiveEmote()` from Pawn presentation components.
   - Pawn-less lobby/room 3D preview emotes replicate on `RoomMemberComponent` as a single atomic `(Index, Sequence)` struct over an isolated `OnRoomEmoteTriggered` delegate (never broadcasting global room-state rebuilds).
4. **Hard Architecture & Lyra Behavior Ratchets in CI (`G-ARCH-RATCHET`)**:
   - Relying on soft prompts allows host classes, monolith files, and cross-life behavior leaks to creep back over time. Projects MUST enforce a versioned JSON ratchet baseline (`ArchRatchetBaseline.json` — ceilings may only tighten downward, with integrity tamper guards blocking any loosened `new_file_max_violations > 0` or lifted ceiling) in pre-commit, pre-push, and Cloud CI with synthetic positive/negative `--self-test` probes covering:
     - **`APlayerState` & Thin-Shell Ceilings (`SR-16` / `SR-16B`)**: top-level `Replicated*` property cap (`<= 4`), `ACharacter` base `<= 180` lines, core `ASC` `.cpp` thin-shell cap (`<= 450` lines) PLUS **combined multi-TU ASC line count across all `.cpp` files defining `U*AbilitySystemComponent::` methods** (preventing split-file ratchet bypasses), **zero new `L2 AbilitySystem -> L3 Domain` includes**, zero Pawn-emote-to-`PlayerState` reverse coupling or manual loose `Emoting` tag writes, and `FFastArraySerializer` `WithNetDeltaSerializer` completeness;
     - **Widget MVVM Purity (`SR-17`)**: `0` direct `UAbilitySystemGlobals` / `GetAbilitySystemComponent` / `GetNumericAttribute` / `HasMatchingGameplayTag` / `GetGameState<` / `GetGameState(` / `LoadSynchronous` calls in any new UI Widget `.cpp`;
     - **Single-File Monolith Ceiling (`SR-18`)**: every new runtime C++ file `<= 800` lines, and existing legacy monoliths strictly capped against growth;
     - **Zero Shadow Actions Outside `Abilities/` (`SR-19`)**: forbid raw `PlayAnimMontage` / `Montage_Play` / `CurrentMontageStop` / `Multicast*Montage*` in domain components/subsystems outside `AbilitySystem/Abilities/`, core `ASC`, and non-combat 3D UI preview studios — every transient character action MUST run inside a single-responsibility `UGameplayAbility`;
     - **Symmetric Pawn ↔ Persistent `PlayerState` ASC Lifecycle (`SR-20`)**: every file subscribing to `OnAbilitySystemReady.Add*` MUST symmetrically subscribe to `OnAbilitySystemCleared.Add*` so detaching/dead Pawn corpses immediately release shared `PlayerState` ASC listeners;
     - **Zero External `Infinite` Movement-Lock / RingOut GEs (`SR-21`)**: forbid components/subsystems outside `AbilitySystem/` from applying `Infinite` dynamic-tag / elimination lock GEs alongside manual `FTimerManager` cleanup or writing manual loose `LockTravel`/`LockFacing` tags — transient locks belong to GA `ActivationOwnedTags` or bounded `HasDuration` GEs with `RemovalTagRequirements`;
     - **Zero Inverted AnimNotify Bypass Bus & Zero Rogue Combat Rotation (`SR-22`)**: forbid subscribing to `GenericGameplayEventCallbacks` outside `AbilitySystem/Abilities/` (active GAs own montage notify events and invoke narrow component commands) and forbid raw `SetActorRotation` / `SetControlRotation` inside `Abilities/` or non-CMC `Character/` files (facing must flow through CMC prediction or dedicated authoritative reaction facing SSOT);
     - **Zero Exposed Cross-File Helper `namespace`s (`SR-24`)**: forbid new named C++ `namespace` declarations across runtime/training/editor modules except pure GameplayTag/constant-only registry files and anonymous `.cpp`-local `namespace {}` blocks (all cross-file static helpers MUST be `UBlueprintFunctionLibrary` classes; grandfathered legacy UI builder namespaces are frozen against growth).

---

## 3. Five-Channel Communication Contract

| Channel | Mandatory Use Case | Prohibited Anti-Patterns |
|---|---|---|
| **1. Narrow `UInterface`** (`CannotImplementInterfaceInBlueprint` for C++ hot paths) | O(1) synchronous cross-layer queries or narrow commands eliminating `Cast<>` and `FindComponentByClass<>` | Returning mutable god components; using interfaces for 1-to-N broadcasts |
| **2. GAS `GameplayTag`** | Persistent replicated or mirrored state (`Dead`, `Stunned`, `Blocking`, `Airborne`, `HoldingItem.*`, `ExternallyDriven`) | Mixing replicated GE tags and non-replicated Loose tags on the same explicit leaf; manual `SetLooseGameplayTagCount`; deprecated `AddReplicatedLooseGameplayTags` |
| **3. GAS `GameplayEvent`** | Directed transient intents & montage timeline signals (`Input -> GA`, `AnimNotify -> Active GA`) | Leaving transient event tags resident on ASC; routing unrelated domain events through a monolithic `ASC` `if/else` switchboard |
| **4. Pure-Fact `EventBus` (`UWorldSubsystem`)** | 1-to-N immutable domain facts (`DamageResolved`, `Elimination`, `PhaseChanged`) modeled on Lyra `UGameplayMessageSubsystem` | Mutating upstream state synchronously inside subscribers causing reentrancy; keying shared `PS` ASC bindings without ref-counting |
| **5. `FGameplayTagQuery`** | Extensible eligibility, mitigation, cosmetics routing, and rule matching | String heuristics (`Tag.ToString().Contains/StartsWith`) |

- **Delegate Cleanup**: Every `UObject` subscribing to multicast delegates MUST unbind via `.RemoveAll(this)` in `EndPlay` / `Deinitialize` / `EndAbility`.

---

## 4. Network Security, Match/Session Flow & Persistence

1. **Fail-Closed & `_Validate` / `_Implementation` Split**:
   - `_Validate` MUST be **pure, zero-I/O, O(1)** and reject only deterministic protocol violations (empty tags, `NaN/Inf`, out-of-bounds indices, invalid tag namespace, oversized batches, self-target).
   - Transient gameplay/RTT checks (dead target, distance jitter, `ASC == nullptr`, catalog lookup, **real-time wall-clock** rate limiting via `GetRealTimeSeconds()`, never `TimeDilation`-scaled world time) MUST execute in `_Implementation` with graceful denial + `ForceNetUpdate()` correction.
   - Rate-limit buckets MUST be separated by criticality: critical lifecycle RPCs (`AssetsReady`, `ReturnToRoom`) MUST NOT share buckets with high-frequency chatter/lobby toggles.
2. **PreLogin & Authority Timing**: Password/entitlement/ban state consulted by `PreLogin` MUST be initialized during `InitGame` (before any client joins), NEVER deferred to `BeginPlay` (prevents Fail-Open join windows).
3. **Server-Derived Identity**: Whenever a platform `UniqueNetId` exists (Steam/EOS/Console), server authority MUST derive canonical `AccountKey` from the verified `UniqueNetId` and ignore client-claimed account keys.
4. **Reentrancy-Safe Settlement & Atomic Saves**:
   - Terminal match/quest/transaction settlement MUST guard reentrancy (`TGuardValue<bool>`), flush pending state before phase closure, and exclude disconnecting actors consistently across all phases.
   - Multi-mutation persistence MUST batch into a single atomic save scope (`FAccountWriteScope`), enforce collision-free sanitized physical slot keys (`<Prefix><SafePlatform>_<SafeId>_<Hash8>`), lock async I/O by physical slot name, flush dirty records synchronously before cache eviction, use bounded FIFO idempotency rings, and use `int64` arithmetic for cumulative currency/XP/score.
   - Read-only queries MUST NOT synthesize blank saves or pollute LRU caches. Paid/unlockable entitlements MUST be verified authoritatively on the server before equipping or consuming.
5. **World/GameState Binding**: Client `PlayerController` and `ViewModel`s MUST bind `World->GameStateSetEvent` (never assume `GetGameState()` is non-null during `BeginPlay` or `SeamlessTravel`).

---

## 5. Automated Verification & Shipping Isolation

1. **Four-Tier Test Pyramid**:
   - **L1 Unit**: Pure logic, math, tags, attribute clamping, serialization, security `_Validate` (`DeveloperTool` `BEGIN_DEFINE_SPEC`).
   - **L2 Content & Schema Contract**: Catalog integrity, soft-ref loadability, DataTable primary keys, zero `BS_Error` Blueprint compiles, material/texture/PCG validation.
   - **L3 Simulation & Combat**: Real player input timing and real capsule spacing in PIE / SeamlessTravel; ZERO teleport-to-face (`SetActorLocation` mid-combo) or baseline tampering.
   - **L4 Dedicated Server Regression**: Multi-client against headless 30Hz/60Hz Dedicated Server asserting zero unexpected `Warning` / `Ensure` / `Error` in `server.log`.
2. **Hermetic Isolation & Safety**:
   - Tests MUST use RAII memory/temp-slot overrides (`TestMem_`) with zero writes to production `Saved/SaveGames/`.
   - Heavy screenshot/visual-proof tests MUST NOT pollute `EAutomationTestFlags::ProductFilter`.
   - Every `IAutomationLatentCommand` MUST carry a finite wall-clock timeout; every `AutomationOpenMap` MUST pair with `FEndPlayMapCommand`; async UObject handles MUST use `TStrongObjectPtr` or `TWeakObjectPtr` + valid checks.
3. **Shipping Exclusion**: Debug subsystems, trace broadcasts, ring-buffer flight recorders, visual-proof overrides, and training cheats MUST be compiled out via `#if !UE_BUILD_SHIPPING`.

