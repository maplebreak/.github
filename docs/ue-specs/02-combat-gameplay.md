# UE-COMBAT: Action & RPG Combat Gameplay Architecture

- **Spec ID**: `UE-COMBAT`
- **Parent Index**: [INDEX.md](INDEX.md) | **Requires**: [01-core-architecture.md](01-core-architecture.md)
- **Scope**: `[ACT]` + `[RPG]` Authoritative combat simulation, GAS, locomotion prediction, animation-driven hit/reaction windows, equipment/stats/progression, and AI combat behavior.
- **Explicit Boundaries (Zero Duplication)**:
  - Level geometry, World Partition, PCG, and stage hazards are governed by [05-level-stage-pcg.md](05-level-stage-pcg.md) (combat MUST NEVER hardcode map names or stage actor classes).
  - Animation asset structure (Skeletons, ACL compression, `Fast Path` AnimGraph, `Linked Anim Layers` authoring, Montage slot/blend/track layout, `ContextualAnim` alignment, Control Rig/URO/DS mesh ticking) is governed by [07-animation-rigging.md](07-animation-rigging.md).
  - Audio mastering, MetaSounds graphs, concurrency, and mixing are governed by [08-audio-metasounds.md](08-audio-metasounds.md).
  - **Single-Sink Calculation Mandate (`[ALL]`)**: Per [01-core-architecture.md](01-core-architecture.md) §1.2, all unit/clock/gravity/coordinate conversions MUST route through the project's `L0` Metric Function Library, and all damage/stat formulas, feet/origin offsets, hurtbox sweeps, pawn-blocking occlusion traces, trajectory/drag/bounce physics, and interaction spatial eligibility MUST route through the project's `L0` Combat Math Function Library — zero scattered magic literals or duplicate helpers across GAs, GEs, CMC, Notifies, or projectiles.

---

## 1. GAS, AttributeSet & 4-Tier GameplayTag Governance

### 1.1 GameplayTag 4-Tier Ownership
1. **Active Ability Tags**: Owned solely by `UGameplayAbility::ActivationOwnedTags` (automatic grant on activate, automatic revoke on end/cancel).
2. **Cross-Ability / Timed / Status Tags**: Owned solely by data-driven `UGameplayEffect` (`Instant` / `HasDuration` / `Infinite`) via UE5 native `GEComponent`s (`UTargetTagsGameplayEffectComponent`, `UTargetTagRequirementsGameplayEffectComponent`, `UAssetTagsGameplayEffectComponent`, `URemoveOtherGameplayEffectComponent`).
3. **Physics / Attribute Mirror Tags**: Maintained at one authoritative point via paired `AddLooseGameplayTag` / `RemoveLooseGameplayTag` (`+1/-1`) guarded by a local boolean. Manual `SetLooseGameplayTagCount` patching is prohibited.
4. **Replication Hygiene (UE 5.7)**:
   - MUST NOT mix replicated GE tags and non-replicated Loose tags on the same explicit leaf tag (use parent/child bucketing).
   - MUST NOT call deprecated `AddReplicatedLooseGameplayTags` / `RemoveReplicatedLooseGameplayTags`; use paired `AddLooseGameplayTags` / `RemoveLooseGameplayTags(..., EGameplayTagReplicationState::TagAndCountToAll)`.
   - Extensible families (`State.HoldingItem.<Type>`, `Profession.<Id>`, `Form.<Id>`, `Status.<Type>`) MUST use parent/child hierarchies so generic cleanup and queries match by parent tag with zero C++ leaf enumeration.

### 1.2 Persistent PS-ASC, Stacking & Attribute Clamping
1. **Persistent ASC Safety**: Alive `PlayerState`-owned `Mixed` ASCs MUST NEVER execute irreversible `DestroyActiveState()` during Pawn swaps/respawns; clear transient replicated montage state cleanly instead.
2. **GE Stacking**: Elemental status, debuff, periodic regen, and buff GEs MUST explicitly declare `StackingType` (`AggregateByTarget`, `StackLimitCount = 1` or bounded `N`) and refresh policies to prevent unbounded tick/effect stacking.
3. **AttributeSet Invariants (`[ACT]` + `[RPG]`)**:
   - `[RPG]` Layer attributes cleanly via GAS aggregator channels: **Base (Class/Level)** → **Equipment/Gear Passive GEs** → **Temporary Buff/Debuff GEs** → **Form/Transformation Overrides**.
   - On `MaxHealth` / `MaxResource` updates, preserve valid current/overheal bounds `[0, AllowedCap]` instead of silently truncating buffs or leaving `Health > MaxHealth` inconsistently.
   - Resource costs deducted from `Health` MUST either clamp above survival floor or explicitly route through the authoritative death pipeline on reaching `0`.
   - Composite grant leases (`FAbilityAndEffectLease`) MUST apply passive Effects/Tags **before** calling `GiveAbility` so `OnGiveAbility` sees consistent state.

### 1.3 UE 5.7 `Mixed`-Mode GAS Replication & Dynamic Montage Invariants (`[ALL]`)
When hosting a persistent `Mixed`-mode ASC on `APlayerState` (Lyra standard) and replicating transient Pawn abilities (e.g., in-match emotes, social poses, dynamic sequence playback) to `AutonomousProxy` and `SimulatedProxy` over 30Hz/60Hz Dedicated Servers:
1. **`ActivationOwnedTags` Are Invisible on `SimulatedProxy`**: In UE 5.7 (`GameplayAbility.cpp`), `UGameplayAbility::ActivationOwnedTags` replicates with `EGameplayTagReplicationState::CountToOwner` (or `None`), **never** `TagAndCountToAll`. Remote `SimulatedProxy` presentation MUST observe replicated Montages, GEs, or GameplayCues rather than querying `ActivationOwnedTags`.
2. **`Mixed`-Mode `GameplayCue` Strips `RawMagnitude`**: Under `EGameplayEffectReplicationMode::Mixed`, `FMinimalGameplayCueReplicationProxy::NetSerialize` serializes ONLY `GameplayCueTag` and `Location` to `SimulatedProxy` — `Parameters.RawMagnitude` is **not replicated**. Never pass discrete indices (e.g., emote/pose IDs) to `SimulatedProxy` via `RawMagnitude` on a `Mixed` ASC.
3. **UE 5.7 Native Dynamic Montage Replication (`PlaySlotAnimationAsDynamicMontage*`)**:
   - Looping sequence-based abilities MUST call `ASC->PlaySlotAnimationAsDynamicMontage_WithFractionalLoops(..., PlayCount)` (which natively serializes `PlayCount` in `FGameplayAbilityRepAnimMontage::NetSerialize` and dispatches `PlaySlotAnimationAsDynamicMontage_WithFractionalLoopsSimulated` on `SimulatedProxy`).
   - Non-looping **hold-last-frame** dynamic montages MUST signal hold-pose semantics via `BlendOutTime <= 0.0f` (which IS serialized by `FGameplayAbilityRepAnimMontage::NetSerialize`) and override `ASC::PlaySlotAnimationAsDynamicMontageSimulated` to set `bEnableAutoBlendOut = false` on **both** the created `UAnimMontage` AND its active `FAnimMontageInstance` (engine default creates a fresh montage with `bEnableAutoBlendOut = true` on `SimulatedProxy`).
   - Broadcast a narrow ASC delegate (e.g., `OnSimulatedDynamicMontagePlayed(AnimAsset, DynamicMontage)`) from the `*Simulated` overrides so client presentation components (e.g., facial expressions) can resolve sequence metadata via zero-load soft-path lookup and attach `Montage_SetEndDelegate` without polling timers or `PlayerState` bridges.
   - `ServerInitiated` event-triggered abilities (`HandleGameplayEvent`) replicate `TriggerEventData` to `AutonomousProxy` via `ClientActivateAbilitySucceedWithEventData`, and setting `bRetriggerInstancedAbility = true` chains `EndAbility` → `ActivateAbility` cleanly on same-frame switches (e.g., `F1 → F8`).
   - On 30Hz/60Hz DS, immediately invoke `FlushAuthoritativeMontageReplication()` (`Owner->ForceNetUpdate()` + `Avatar->ForceNetUpdate()`) after both authoritative dynamic montage start (`PlaySlotAnimationAsDynamicMontage*`) and cancellation (`StopMontageIfCurrent`) so `SimulatedProxy` starts and cancels without waiting for slow `PlayerState` net ticks.
4. **Universal Core Ability Granting (Zero Per-Class `.uasset` Duplication)**:
   - Cross-class intrinsic Pawn abilities (such as in-match emotes) SHOULD be granted idempotently on authority via a single `ASC::EnsureCoreAbilitiesGranted()` hook — tracked in `PersistentAvatarHandles.DefaultAbilityHandles` on persistent PlayerState ASCs and re-invoked after AI hot-swap `ClearAllAbilities()` — avoiding redundant manual edits across every class DataAsset.

---

## 2. Input → Buffer → Security Gateway → Atomic Ability Pipeline

```mermaid
flowchart LR
    EI[EnhancedInput] --> IH[Stateless InputHandler]
    IH --> BUF[Single InputBufferComponent]
    BUF --> GW[InputManagerComponent<br/>Allowlist + RateLimit]
    GW --> GA[Single-Responsibility GA<br/>Triggers + Required/Blocked Tags]
```

1. **Stateless `UMapleInputHandler`**: Converts raw keys/chords + read-only directional context into intent `GameplayEvent`s. MUST NOT hold per-manager mutable `TMap` caches or embed cooldown/mana/combat state machines.
2. **Single Unified Input Buffer (`[ACT]` critical)**:
   - One authoritative buffer component owns pre-input queuing, chord upgrades, and combo `LastCommand` staging; individual `UGameplayAbility` classes MUST NOT build private secondary input queues by scanning `UAnimMontage::Notifies`.
   - Deferred `NextTick` dispatches MUST preserve full `FInputActionValue` magnitude and press/release edges (never drop a button release occurring between tag removal and deferred flush).
   - Hit-reaction / stun abilities MUST clear the victim's local input buffer on hit confirmation so buffered pre-hit inputs do not fire after recovery.
3. **Server Magnitude Sanitization**: Client-supplied `GameplayEventData::EventMagnitude` MUST be clamped or ignored on the server when driving durations, speeds, or costs.
4. **Atomic Orthogonal Abilities (Zero "Bloated" GAs)**:
   - Every distinct gait/entry move (e.g., Standing Special vs Running Special, Ground Heavy vs Jump Heavy) MUST be an independent `UGameplayAbility` routed purely by `AbilityTriggers` + `ActivationRequiredTags` / `ActivationBlockedTags`, even when sharing one `UAnimMontage`.
   - `Guard` or defensive abilities MUST NOT reflectively inspect sibling abilities or hijack `Special` inputs; fallback routing (e.g., insufficient resource → Guard) belongs in upstream command policy or tag-blocked fallback triggers.
   - All `ServerInitiated` + `ServerOnlyTermination` montage GAs MUST guard `OnAnimationFinished` / `OnAnimationCancelled` with `HasAuthority()`.

---

## 3. Canonical `AnimNotify` ↔ Active `GA` ↔ Domain Component Boundary

| Layer | Allowed Responsibility | Prohibited Anti-Patterns |
|---|---|---|
| **`AnimNotify` / `AnimNotifyState`** | Pure timeline signal emitter (`bEnableExternalScheduling = true` for authoritative gameplay windows) | Calling `FindComponentByClass` to mutate `Inventory`, `HeldItem`, `Form`, `BodyParts`, or `AttributeSet` |
| **Core `AbilitySystemComponent`** | Generic GAS replication, montage sync, generic primitives (`ResourceCost`, `TagWindow`, bitmask handles) | Acting as an 8-way `if/else` domain router for `AnimNotify` gameplay events (`L2 -> L3` inversion) |
| **Active Owning `UGameplayAbility`** | Sole lifecycle arbitrator of its active montage; receives scheduled notify / `WaitGameplayEvent`, verifies authority & non-cancelled state, issues narrow commands to the Authority Domain Component | Mutating visual-only presentation directly on Dedicated Server or `#include`-ing `L5` VFX/Cosmetic actors (e.g., burst VFX pools) from `L2` combat abilities |
| **Authority Domain Component** | Executes validated domain mutation (`DropItem`, `DetonateFuse`, `ConsumeItem`, `ShiftForm`) and replicates authoritative state | Polling montage playback positions in `Tick` or bypassing the Active Owning `GA` to subscribe directly to raw `AnimNotify` gameplay events |

- **CI-Enforced Lyra Behavior Ownership Invariants** (see [01-core-architecture.md](01-core-architecture.md) §2.4.4):
  1. **Zero Shadow Actions**: Transient character actions (item break stun, transformation entry, ring-out elimination, emotes) MUST execute as single-responsibility `UGameplayAbility`s (or bounded `HasDuration` GEs with `RemovalTagRequirements`) — never via external `PlayAnimMontage`/`Multicast*Montage` + `Infinite` lock GEs + `FTimerManager`.
  2. **Zero Inverted Notify Bypass**: Domain components and `ASC` MUST NOT subscribe to `GenericGameplayEventCallbacks` to intercept montage notifies behind an active GA's back; active GAs consume their own timeline events and invoke narrow component commands, eliminating `IsActiveAbilityEventForBoundASC` patches and corpse cross-talk.
  3. **Single Authoritative Death Pipeline**: All lethal paths (direct hit, recurring DoT/self-cost, ring-out/environmental kill) MUST converge into one authoritative Health/Death pipeline rather than scattering separate `Dead` GEs and `EventBus` calls across `ASC`, `DamageManager`, and stage subsystems.
- Montage notify track layout, `BranchingPoint` vs `Queued` tick-type budgets, `>= 5ms` spacing, and terminal finisher track hygiene are specified in [07-animation-rigging.md](07-animation-rigging.md) §4.3.

---

## 4. Locomotion Prediction, Displacement & Contact (`CMC` & `FSavedMove`)

1. **Pure `CMC::GetMaxSpeed()`**: Dynamic speed modifiers (sprint, block, carry, slow, buff, crouch) MUST derive deterministically inside `GetMaxSpeed()` from replicated attributes/tags and respect `IsCrouching()`. Callback-driven mutation of `MaxWalkSpeed` is prohibited (breaks client prediction reconciliation).
2. **Lyra Dual-Core Displacement Boundary & Single-Source Ownership (`[ALL]`)**:
   - **Prohibited Legacy Pattern**: MUST NOT drive capsule velocity, gravity suspension, or landing slides via `AnimNotifyState` callbacks (`TickPose` / `AnimNotifyState_CombatMovementControl` / `ICombatMotionControlInterface` in CMC). Visual `TickPose` runs outside `PerformMovement` and is never replayed by `FSavedMove_Character::ReplayMoves`, causing 30Hz/60Hz DS drift and CMC bloat.
   - **Core 1 — Grounded Deterministic Footwork → Baked Animation Root Motion (`bEnableRootMotion = true`)**:
     - Purely grounded moves with **no takeoff/airborne transition, no gravity switching, and no dynamic mid-air landing-slide branching** MUST bake horizontal displacement offline into the skeleton Root bone (absorbing original root micro-wobble into Pelvis/child bone and dividing by mesh scale). Zero custom runtime C++ is required; UE5 `ConstrainAnimRootMotionVelocity` natively preserves gravity `Z` when stepping off arena ledges.
   - **Core 2 — Airborne, Takeoff, Gravity-Switch, Dynamic Landing-Slide & Combat Reactions → GA-Owned `FRootMotionSource` + `LaunchCharacter`**:
     - Moves involving takeoff parabolas, anti-gravity hover/dives, variable terrain/height landing transitions (`ACharacter::LandedDelegate`), mid-air hit-confirm cutoffs, or combat reactions (block push, straight-line knockback, timed ground slide, hit rebound) MUST be owned by the active `UGameplayAbility` and driven into UE5 CMC physics via:
       - Ballistic gravity arcs: `ACharacter::LaunchCharacter` (initial `Z` impulse) paired with `FRootMotionSource_ConstantForce` (`bEnableGravity = true` → `IgnoreZAccumulate`, XY-only control);
       - Anti-gravity hover / fixed-slope dive: `FRootMotionSource_ConstantForce` (`bEnableGravity = false`, full XYZ override);
       - Ground slides / block pushes: `FRootMotionSource_ConstantForce` (`bEnableGravity = true` + optional `StrengthOverTime` decay curve).
     - **Passive Per-Montage Data Carrier (`UAnimMetaData`)**: Multi-segment moves and multi-montage GAs (`FollowupMontage`, `LandingMontage`, form/transformation swaps) SHOULD store read-only segment tables in a passive `UAnimMetaData` subclass attached to `UAnimMontage::MetaData` (zero `Tick`, zero `AnimInstance` callbacks), queried actively by the owning `GA` upon montage start to spawn/teardown its `UAbilityTask`.
     - **UE 5.7 Interrupt Guard (Mandatory)**: In UE 5.7, `RemoveRootMotionSourceByID` sets `MarkedForRemoval`, and `CleanUpInvalidRootMotion` STILL executes `FinishVelocityParams` (`SetVelocity` / `ClampVelocity`). GA `RootMotionTask` wrappers MUST neutralize `FinishVelocityParams` (reset to `MaintainLastRootMotionVelocity`) before removing the source on non-natural interruption/cancellation/death.
     - **Mutual Exclusion**: Any single `UAnimMontage` MUST NOT simultaneously enable `bEnableRootMotion = true` AND carry a `MotionProfile` `UAnimMetaData` (zero dual-driving; zero fallback `AddActorWorldOffset` / `SetActorLocation`).
3. **Input Conditioning vs CMC Physics Boundary**:
   - Hardware/keyboard signal conditioning (e.g., 1-frame / `16ms` diagonal key-swap directional release debounce to avoid dropping sprint) belongs strictly in the **local Input Layer** (`EnhancedInput` Modifier / `MapleInput` Handler) *before* `AddMovementInput` — never inside CMC, `FSavedMove`, or `CompressedFlags`. Bridging the micro-gap before `AddMovementInput` lets native `FSavedMove_Character::Acceleration` replicate it automatically with zero CMC state pollution.
4. **`FSavedMove` Hygiene & Frame-Event Preservation (`[ACT]` critical)**:
   - Pack custom saved-move fields into a single POD snapshot struct rather than manually copying 20+ loose fields across `Clear`/`SetMoveFor`/`CombineWith`/`PrepMoveFor`, and collapse repetitive GAS tag mirror booleans into compact bitmasks + descriptor tables.
   - Custom compressed movement flags (`FLAG_Custom_0..3`) that represent frame-triggering state (e.g., voluntary jump initiation, ledge-exit sprint coyote) MUST be snapshotted **before** `PerformMovement` transitions clear them; `PostUpdate` MUST NOT overwrite outgoing flags with post-landing/post-fall cleared values.
   - `PrepMoveFor` during replay MUST NOT clobber server-replicated authoritative slide/knockdown velocities.
5. **Networked Rotation & Collision**:
   - Authoritative facing/turn rate MUST be enforced inside CMC (`PhysicsRotation` / root motion); high-frequency client `SetActorRotation` timers (e.g. 100Hz aim timers) are prohibited.
   - `IsWalkable`, head-surface support, and body-to-body contact MUST delegate geometry/policy to a single authoritative collision component (`CMC` keeps only thin virtual dispatchers); `SimulatedProxy` MUST sync vertical support geometry to prevent visual interpenetration.
   - Cosmetic VFX (dust puffs, visual spin) and network correction telemetry MUST live in client Appearance components and World/FlightRecorder subsystems — never inside CMC.

---

## 5. Hit Detection, Damage Execution, Outcomes & EventBus

1. **Geometry-Agnostic Hit Detection**: Melee scans and projectile hits MUST query an `L0` narrow hit-volume interface (`ICombatantHitVolumeInterface` exposing hurtboxes, model origin, and height bounds) rather than `Cast<ACharacter>` + hardcoded global capsule constants. This guarantees uniform support for scaled characters, transformed forms, bosses, summons, and destructible objects.
2. **Explicit Multi-Hit Grouping**: Multi-window scans MUST carry an explicit `HitGroupId` for per-swing hit deduplication (never infer grouping from notify indices or timers).
3. **Damage Execution & Attribution**:
   - `UGameplayEffectExecutionCalculation` MUST resolve team/faction affiliation via `SourceASC->GetOwnerActor()` (`PlayerState`) as fallback when the instigator Pawn has already died (post-death projectiles/bombs MUST still respect friendly-fire rules).
   - Standardized elemental/impact reactions (knockback, launch, knockdown, burn, shock, freeze, poison, guard-break) MUST route through data-driven `DA_Damage` `DamageOutcome` rules + `HitReaction` + `GameplayCue` — never hardcoded per-skill special cases.
4. **Pure-Fact `CombatEventBus`**: Emit immutable facts (`DamageResolved`, `HitConfirmed`, `GuardBroken`, `Elimination`) consumed independently by Match Stats, Impact Cosmetics/VFX, HUD ViewModels, Audio, and AI/Training sensors. Bindings keyed by shared `PlayerState` ASC MUST be reference-counted across Pawn respawns.
5. **Local vs Replicated Cues**: Transient hit sparks/SFX MUST use `ExecuteGameplayCueLocally` (never replicated `ExecuteGameplayCue` from server for every hit); persistent statuses use GE-attached `AGameplayCueNotify_Actor`. Audio mastering, concurrency caps, MetaSound Parameter Interfaces, and looping teardown follow [08-audio-metasounds.md](08-audio-metasounds.md).

---

## 6. Paired Contextual Animations & Linked Anim Layers (`[ACT]` + `[RPG]`)

For grabs, finishers, backstabs, counters, mounts, and contextual-interaction equipment (using `OpportunityAttack` / `UContextualAnimSceneAsset` / `MapleCombatCamera`):

1. **6-Link Closed-Loop Pipeline**:
   - **Link 1 (Trigger)**: Hit-confirm / interaction trigger retains authoritative `VictimActor` and selects branch via data table.
   - **Link 2 (Authority State Lock)**: Server applies paired GEs (`OpportunityAttacker` + `OpportunityVictim`) granting `Movement.ExternallyDriven` + `LockTravel` + `LockFacing`.
   - **Link 3 (Point-to-Point Collision Exemption)**: Acquire a lease-keyed partner-only collision exemption via `IPairedInteractionCoordinator` (NEVER disable global Pawn collision; third-party actors MUST continue to collide and be able to interrupt).
   - **Link 4 (Synchronized Animation)**: Execute `UContextualAnimSceneAsset` + equipment `LinkedAnimLayer` replicated to all clients (including `SimulatedProxy`).
   - **Link 5 (Client-Only Camera)**: Trigger local-only camera anchor/blend (`MapleCombatCamera`); Dedicated Server spawns ZERO camera actors.
   - **Link 6 (Atomic Teardown)**: Release collision lease, remove paired GEs, restore locomotion, and clean camera on normal completion, 3rd-party interrupt, ring-out, death, or disconnect.
2. **Equipment Pose Layering Policy**: Weapon/equipment/held-item locomotion and contextual poses MUST replicate `LinkedAnimLayerClass` to all proxies (`SimulatedProxy` included) rather than branching in the base locomotion `AnimBP` (graph & `IAnimLayerInterface` implementation rules live in [07-animation-rigging.md](07-animation-rigging.md) §3.3).

---

## 7. RPG Progression, Inventory, Equipment, Interaction & AI Contracts (`[RPG]` + `[ACT]`)

1. **Composition via `ItemFragment` (`MapleInventory`)**:
   - Equipment, consumables, quest items, and accessories MUST compose reusable `UItemFragment`s (`Equipment`, `UserInterface`, `RequirementQuery`, `ActiveAbilities`, `VisualAttachments`, `PooledProjectiles`).
   - `InventoryManagerComponent` (`OwnerOnly` on `PlayerState`) owns persistence; `EquipmentManagerComponent` (on Pawn) binds replicated active visuals/abilities and supports multi-slot attachments without `StaticClass()` cross-slot GE purges.
2. **Form / Loadout Synthesis**: Class/Profession, Equipment, Body/Cosmetic overrides, and Transformation/Henshin forms MUST submit declarative descriptors to a single Pawn-side Form Coordinator (`Transformation > Equipment > BodyOverride > BaseClass`).
3. **Interaction & Factions**:
   - `[RPG]` Complex world interactions (chests, NPCs, shrines, levers, dialogue) SHOULD adopt `MapleInteraction` (`SmartObjects` + `GameplayBehaviors`); `[ACT]` instant pickups MAY use a lightweight `IInteractableInterface` with explicit `InteractionTypeTag` (`Pickup / Mechanism / ContextualMount`).
   - `[RPG]` Multi-faction diplomacy/reputation SHOULD adopt `MapleFactions`; `[ACT]` arena team rules MAY use a lightweight `TeamSubsystem` + `PlayerState::TeamId`.
4. **AI & StateTree**:
   - AI Pawns own a local `Minimal`-mode ASC and share the **exact same** input/ability/combat entry points as players (zero parallel "AI-only cheat damage" paths).
   - All AI StateTree / BehaviorTree movement & attack tasks MUST respect `LockTravel`, `LockFacing`, `Stunned`, `Dead`, and `Movement.ExternallyDriven` tags.

---

## 8. Dedicated Server Determinism Gate

- Authoritative combat logic, melee scans, projectile arcs, hit confirms, and montage scheduled events MUST execute identically under headless `-nullrhi` Dedicated Server (`30Hz` or `60Hz`) with **zero** dependency on material loads, audio banks ([08-audio-metasounds.md](08-audio-metasounds.md) §5), or client HUD/Camera state (combat mesh DS pose-refresh settings follow [07-animation-rigging.md](07-animation-rigging.md) §5.3).
