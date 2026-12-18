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
2. **Normative Flow-to-Sink Binding in Project Specs**: Every project's `docs/architecture/01-core-architecture.md` (and relevant domain specs) MUST maintain an explicit **`Workflow -> Function Library -> Mandatory Sole Function(s)`** contract table stating that each listed flow MUST call that library's function as its sole sink (**唯一收口**).
3. **CI Anti-Drift Enforcement**: Projects MUST enforce static-gate checks across C++, Editor, Tests, and offline pipeline scripts rejecting raw duplicated conversion constants, cross-layer `#include` DAG inversions, and proliferation of issue-numbered one-off patch scripts.

---

## 2. Host Layering & Component Ownership (Lyra-Aligned)

### 2.1 Canonical Host Matrix
| Host | Sole Responsibilities | Explicit Prohibitions |
|---|---|---|
| **`UGameInstance` / `UGameInstanceSubsystem`** | Cross-level online services, account/profile authority, save repositories, client session state | MUST NOT retain live world/actor references across `ServerTravel` without world-teardown guards |
| **`AGameModeBase` (Authority Only)** | Thin match/world orchestrator (`PreLogin`, `PostLogin`, `Logout`, `SeamlessTravel`), delegating state machines to focused `UWorldSubsystem`s | MUST NOT become a god class; MUST NOT hardcode map names or concrete game-mode branches |
| **`AGameStateBase`** | Replicated match/world phase, room/roster/encounter state, single global `ActorPoolComponent`, authoritative match telemetry | MUST NOT embed local player input, camera, or UI logic |
| **`APlayerState`** | Persistent cross-respawn state: `Mixed`-mode `ASC`, `OwnerOnly` `InventoryManagerComponent`, class/loadout/progression identity, team/faction ID, match stats | MUST NOT own physics collision, skeletal meshes, VFX, or mutate Pawn visuals directly |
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
