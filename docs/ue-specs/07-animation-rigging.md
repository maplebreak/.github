# UE-ANIM: Animation, Rigging, AnimGraph & Runtime Evaluation Specification

- **Spec ID**: `UE-ANIM`
- **Parent Index**: [INDEX.md](INDEX.md) | **Requires**: [01-core-architecture.md](01-core-architecture.md)
- **Scope**: `[ACT]` + `[RPG]` Technical animation engineering: skeletons & rigging, FBX/Interchange import, sequence compression & additive hygiene, worker-thread `Fast Path` AnimGraph & State Machines, `Linked Anim Layers`, `AnimMontage` slot/blend/track authoring, `ContextualAnim` pose alignment, procedural solvers (Control Rig / IK / RBAN / Cloth), and CPU scaling (`URO` / DS tick modes).
- **Orthogonal Boundary (Zero Duplication)**: Gameplay state arbitration (`AnimNotify -> Active GA -> Domain Component`), hitbox/cancel eligibility rules, and authoritative capsule displacement ownership live exclusively in [02-combat-gameplay.md](02-combat-gameplay.md). `UE-ANIM` governs **motion asset structure, pose continuity, blending quality, thread-safe evaluation, and CPU/memory budgets**.

---

## 1. Skeleton, Rigging & Import Invariants

1. **Canonical Skeleton Discipline**:
   - All humanoid classes/archetypes sharing proportions MUST share **one canonical `USkeleton`** to maximize animation, BlendMask, and AnimLayer reuse.
   - Heterogeneous rigs (monsters, bosses, transformations with distinct bone counts/hierarchies) MUST declare explicit `UIKRigDefinition` (`IKR_*`) and `UIKRetargeter` (`IKRT_*`) assets when sharing motions, and MUST NOT silently attach main-skeleton-only overlay meshes without skeleton-compatibility checks.
2. **Hierarchy, Scale & Socket Taxonomy**:
   - Standardize orientation (`+X` forward, `+Z` up) and unit rest-pose scale (`1.0`). Authoring pipelines baking scaled rigs MUST compute parent-first topological transforms; explicitly distinguish rigid skeletons from stylized stretchy-limb chains (never apply destructive scale stripping to approved stretchy bone chains).
   - Standardize sockets (`Socket_Weapon_R/L`, `Socket_Attach_*`, `Socket_Head`, `Socket_Hair`, `Socket_VFX_*`, `Socket_Camera_*`) and Virtual Bones (`VB_*`) for IK effectors — gameplay/UI code reads socket names from DataAssets, never hardcoded bone literals.
3. **UE 5.7 Interchange FBX & Root Motion Hygiene**:
   - Import animations via **UE 5.7 default Interchange FBX** (never toggle legacy FBX overrides inconsistently across assets).
   - **Zero Double-Translation**: Root-motion animations MUST extract locomotion strictly on the Root bone (`bEnableRootMotion = true` where authoritative) without duplicating world displacement on the Pelvis/Hips bone.

---

## 2. Animation Sequences, Compression, Curves & BlendSpaces

1. **ACL Bone & Curve Compression Tiers (`UAnimBoneCompressionSettings`)**:
   - Never ship uncompressed raw 60fps sequences. Assign explicit ACL compression presets by visual/gameplay precision:
     - **Tier A — Hero Combat / Precision Contact**: Tight translation/rotation tolerance (`<= 0.05–0.1cm` on contact/weapon/root bones) to preserve foot planting, weapon tips, and root-motion distance truth.
     - **Tier B — Standard Locomotion / Reactions**: Balanced ACL compression.
     - **Tier C — Background NPC / Facial / Idle**: Higher compression ratio with explicit error verification.
   - Strip unused animation curves on import; standardize retained curve prefixes (`MoveSpeed`, `DistanceToTarget`, `TurnYaw`, `FootPlant_L/R`, `Material.*`, `Morph.*`).
2. **Additive Animation Hygiene**:
   - Explicitly specify `AAT_LocalSpaceBase` (breathing, minor recoil, facial overlay) vs `AAT_RotationOffsetMeshSpace` (aim offsets, upper-body flinch/hit-reacts, lean).
   - Pin Additive `RefPose` explicitly to a stable canonical pose (`BasePoseType = ABPT_AnimScaled` / `RefFrameIndex`) so editing a base idle animation never explodes downstream additive offsets.
3. **BlendSpace & Sync-Group Integrity**:
   - Multi-speed locomotion `BlendSpace`s (`BS_*`) MUST author foot-phase **`SyncMarkers`** (`LeftFootDown`, `RightFootDown`) and participate in a shared `SyncGroup` so walk/run/strafe transitions NEVER moonwalk or foot-slide.
   - Configure bounded `TargetWeightInterpolationSpeedPerSec` to prevent instant pose snapping on digital keyboard direction reversals (`[ACT]` critical).

---

## 3. AnimGraph, State Machines & `Linked Anim Layers` (`ABP_` / `ALI_`)

```mermaid
flowchart TD
    DATA["NativeThreadSafeUpdateAnimation<br/>(Pure Data Snapshot — Zero GameThread Cast)"] --> PA["Property Access (Fast Path Green Bolts)"]
    PA --> BASE["Base Locomotion State Machine (Depth <= 2)<br/>Idle / Start / Cycle / Stop / Pivot / Jump / Land"]
    BASE --> LAYER["IAnimLayerInterface (ALI_*)<br/>On-Demand Linked Anim Layers (Weapon / HeldItem / Form)"]
    LAYER --> SLOTS["Montage Slots + BlendMasks<br/>FullBody -> UpperBody -> AdditiveOverlay"]
    SLOTS --> INERT["Inertialization + Control Rig / IK (LOD-Gated) + RBAN/Cloth"]
```

1. **100% Worker-Thread `Fast Path` (`ULyraAnimInstance` Pattern)**:
   - AnimGraph evaluation MUST run on animation worker threads with **Fast Path** enabled.
   - `EventGraph` MUST NOT perform per-frame `TryGetPawnOwner -> Cast<> -> FindComponentByClass` chains. Compute minimal movement/gait/aim state inside C++ `NativeThreadSafeUpdateAnimation()` and bind via **Property Access** (`BlueprintThreadSafe` pure accessors).
2. **State Machine Complexity Caps**:
   - Base locomotion `ABP_` owns ONLY universal movement states (`Idle`, `Start`, `Cycle`, `Stop`, `Pivot`, `Jump`, `Fall`, `Land`) using Distance Matching / Orientation Warping / Stride Warping (`[RPG]`/`[ACT]` smooth footing).
   - Maximum State Machine nesting depth: **`<= 2`**. Avoid sprawling `AnyState` spider-webs; prefer **`Inertialization`** at the AnimGraph root over legacy cross-fade pose snapshots where transitions jump arbitrarily.
   - Combat attacks, hit reactions, and one-shot actions MUST NOT be added as states inside the locomotion State Machine — they play via `AnimMontage` Slots.
3. **Modular `Linked Anim Layers` (`IAnimLayerInterface`)**:
   - Weapon-specific, equipment-specific, held-item, and form-specific locomotion/idle/contextual poses MUST be authored as separate `ABP_Layer_*` assets implementing `ALI_*` and linked via `LinkAnimClassLayers` (`TSoftClassPtr` loaded on demand, replicated to all clients including `SimulatedProxy`).
   - Appending per-weapon `BlendListByBool` chains into the base locomotion `ABP_` is **prohibited** (keeps base ABP evaluation O(1) at 5 or 500 weapons).

---

## 4. `AnimMontage` & `ContextualAnim` Asset Authoring Standards

*(Strictly asset structure, blending & track hygiene — combat state rules belong to [02-combat-gameplay.md](02-combat-gameplay.md).)*

1. **Slot & `BlendMask` Topology**:
   - Standardize canonical Slots: `DefaultGroup.FullBody`, `DefaultGroup.UpperBody`, `DefaultGroup.AdditiveHit`, `DefaultGroup.PairedInteraction`.
   - Partial-body blends (`LayeredBlendPerBone`) MUST reference reusable **`USkeleton` `BlendMasks`** rather than hand-typed per-bone filter lists inside each AnimGraph node.
2. **Pose Continuity & Blending Quality**:
   - Author smooth ease-out recovery frames between a move's peak pose (especially stretched/scaled limbs) and idle recovery, paired with explicit `BlendIn` / `BlendOut` / `UBlendProfile` settings — NEVER freeze a peak distorted pose on the final frame with a `0.05s` hard snap.
   - When retargeting or replacing a Montage's sequence (`RetargetMontageAnimation`), ALWAYS verify `Montage->GetSkeleton() == NewSequence->GetSkeleton()` and clamp `Notify` / `NotifyState` start/end links without collapsing duration to zero.
3. **Notify Track Layout, `UAnimMetaData` & Tick-Type Discipline**:
   - Enforce consistent track ordering across all Montages: `01_CombatWindows`, `02_CancelBuffer`, `03_VFX`, `04_Audio`, `05_CameraExpression`.
   - **Zero Motion-Control NotifyStates**: Do NOT author capsule velocity or gravity overrides via `AnimNotifyState` tracks (e.g., `AnimNotifyState_CombatMovementControl`). Purely grounded footwork MUST bake Root Motion into the Root bone (`bEnableRootMotion = true`); airborne, gravity-switching, or landing-slide profiles MUST be attached as passive read-only `UAnimMetaData` on `UAnimMontage::MetaData` (strictly mutually exclusive with `bEnableRootMotion = true`; segment timings MUST NOT overlap or exceed montage length) and consumed by the owning GA ([02-combat-gameplay.md](02-combat-gameplay.md) §4.2).
   - Use **`BranchingPoint`** (or external scheduling) ONLY on frame-critical gameplay tracks (`CombatWindows`, `CancelBuffer`) and keep adjacent branching-point windows separated by **`>= 5ms`** to avoid same-frame ordering ambiguity.
   - Pure audiovisual tracks (`VFX`, `Audio`, `Expression`) MUST use **`Queued`** tick type (minimizes montage evaluation fragmentation).
   - Terminal moves with no follow-up branches MUST NOT retain empty/unused `InputBuffer` notify states.
4. **Paired Contextual Animation Assets (`UContextualAnimSceneAsset`, `CAS_*`)**:
   - Define explicit Roles (`Attacker`, `Victim`), exact **Sync Frame** contact alignment, Warp Target pivot anchors, and clean Entry/Exit poses compatible with base locomotion `Inertialization`.

---

## 5. Procedural Solvers, Secondary Physics & CPU Budgets

1. **Control Rig & IK LOD Gating**:
   - Foot Placement IK, Slope Warping, Hand/Weapon 2-Bone IK, and LookAt Control Rigs MUST declare explicit **`LODThreshold`** cutoffs (e.g., active at `LOD 0–1`, disabled at `LOD >= 2`).
   - Never run expensive full-body IK on distant background NPCs or hidden/culled actors.
2. **Secondary Motion (`RBAN` / `Chaos Cloth` / `AnimDynamics`)**:
   - Cap simulated rigid bodies (`<= 12–16` per hero rig) and cloth proxy vertices; disable simulation past mid-range LOD.
   - Teleportation, respawn, `FindTeleportSpot`, and form swaps MUST invoke `ResetDynamics(ETeleportType::ResetPhysics)` so capes, hair, and accessories never stretch across the arena.
3. **Runtime Evaluation Scaling (Client vs Dedicated Server)**:
   - **Client**: Enable `UpdateRateOptimizations (URO)` (distance/screen-size frame-skipping buckets with interpolation) and/or `UAnimBudgetAllocator` for `[RPG]` crowds and multi-player `[ACT]` rooms; pause animation ticking on collapsed 3D preview stages.
   - **Dedicated Server**: Set `VisibilityBasedAnimTickOption = AlwaysTickPoseAndRefreshBones` ONLY on authoritative combat character meshes (guaranteeing deterministic montage notifies & hurtbox bone transforms under `-nullrhi`); cosmetic/preview meshes MUST NOT exist or tick on DS.
   - **Bone Visibility Hygiene**: Cross-system bone hiding MUST query `BVS_ExplicitlyHidden` (never `BVS_HiddenByParent`) to avoid O(N²) visibility rebuilds and forced `TickAnimation(0.f, false)` stalls.
