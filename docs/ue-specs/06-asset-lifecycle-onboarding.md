# UE-CONTENT: Existing Asset Governance & New Content Onboarding Specification

- **Spec ID**: `UE-CONTENT`
- **Parent Index**: [INDEX.md](INDEX.md) | **Requires**: [01-core-architecture.md](01-core-architecture.md)
- **Scope**: `[ALL]` Two distinct operational pillars for RPG & ACT production:
  - **Part A — Existing Asset Maintenance & Governance** (directory/naming standards, zero-load `UAssetManager` catalogs, soft-ref bundles, `CoreRedirects` hygiene, safe schema evolution, validators, regression matrices).
  - **Part B — New Content Onboarding SOPs** (Zero-C++ Data-First ladder, upstream-vs-project decision tree, and step-by-step checklists for onboarding new Characters/Classes, Equipment/Weapons, Skills/Forms, World Items, Arenas/Biomes, and UI Screens).

---

## PART A: Existing Asset Maintenance & Governance

### A.1 Canonical Directory Topology & Asset Naming Prefixes
Assets MUST reside in domain-aligned trees under `/Game/<Project>/` (`Audio/`, `Characters/`, `Combat/`, `Core/`, `Cosmetics/`, `Environment/`, `Equipment/`, `Items/`, `Maps/`, `System/`, `UI/`) using strict ASCII PascalCase prefixes:

| Prefix | Asset Type | Prefix | Asset Type |
|---|---|---|---|
| `M_` / `MI_` / `MF_` / `MPC_` | Master Material / Instance / Function / Param Collection | `DA_` / `DT_` / `ST_` | DataAsset / DataTable / StringTable |
| `T_` | Texture (with `_D`/`_N`/`_ORM`/`_E`/`_M`/`_UI` suffix) | `GA_` / `GE_` / `GCN_` | GameplayAbility / GameplayEffect / GameplayCueNotify |
| `SM_` / `SK_` / `SKEL_` / `PA_` | StaticMesh / SkeletalMesh / Skeleton / PhysicsAsset | `BP_` / `WBP_` | Actor/Component Blueprint / Widget Blueprint |
| `ABP_` / `ALI_` / `AM_` / `AS_` / `BS_` | AnimBP / AnimLayerInterface / AnimMontage / AnimSequence / BlendSpace | `CR_` / `IKR_` / `IKRT_` / `CAS_` | ControlRig / IKRig / IKRetargeter / ContextualAnimScene |
| `NS_` / `NE_` / `SW_` | NiagaraSystem / NiagaraEmitter / SoundWave | `MSS_` / `MSP_` / `MSI_` | MetaSound Source / Patch / Preset |
| `SC_` / `SA_` / `SConc_` / `Submix_` / `CB_` | SoundClass / Attenuation / Concurrency / Submix / ControlBus | `PCG_` / `PCGI_` / `L_` | PCG Graph / Graph Instance / Level Map (`.umap`) |

### A.2 `UAssetManager` Zero-Load Catalog & Soft-Reference Hygiene (Lyra Model)
1. **Single Primary Key Law**: Every `UDataTable` MUST use `RowName` as its sole primary key. Duplicate interior ID columns (`MapId`, `PrizeId`, `ItemId`) MUST be omitted or validator-enforced identical to `RowName`.
2. **Startup Zero-Load Indexing**:
   - Content catalogs (`Class/Profession`, `Equipment/Accessory`, `Form/Henshin`, `WorldItem`, `GameMode`, `Map/Zone`) MUST use `UAssetManager` / `AssetRegistry` with `UPROPERTY(AssetRegistrySearchable)` metadata tags to build both **positive and negative** `FGameplayTag -> FPrimaryAssetId / FSoftObjectPath` caches at startup with **zero synchronous disk loads**.
   - Catalog lookup miss paths MUST NEVER fall back to iterating all catalog entries and calling `LoadSynchronous()` (prevents client hitching and server RPC DoS).
3. **Explicit Client vs Server `AssetBundles`**:
   - Metadata `UPrimaryDataAsset`s MUST hold heavy assets (`USkeletalMesh`, `AnimClass`, `UAnimMontage`, `UMapleGASDataAsset`, `UTexture2D`, VFX, SFX) via `TSoftObjectPtr` / `TSoftClassPtr` annotated with `meta = (AssetBundles = "Client")` or `"Server"` / `"Gameplay"`.
   - `NM_DedicatedServer` MUST load only `"Server"` / `"Gameplay"` bundles — NEVER pulling UI themes, portrait icons, face textures, VFX, or audio banks via transitive `TObjectPtr` chains.
4. **Reference Viewer & Size Map Caps**:
   - Before shipping or merging major asset additions, inspect **Reference Viewer** and **Size Map** on core `GameMode`, `GameState`, `PlayerController`, `Character` CDO, and `DA_UITheme` to confirm zero unintended hard-reference cascades.
   - `Config/*.ini` MUST NOT store localized player-facing `FString` lists (use `FText` in DataTables) or monolithic global object-pool prewarm lists (declare required pooled projectiles/actors on the owning Character/Equipment/Item DataAsset and prewarm on demand per match/zone).

### A.3 Safe Refactoring, Redirectors & Schema Evolution
1. **Redirector Hygiene**: After moving or renaming any `.uasset` in Unreal Editor, engineers MUST execute **Fix Up Redirectors in Folder** and delete obsolete zero-reference `.uasset` redirector stubs prior to commit.
2. **`CoreRedirects` Lifecycle**:
   - Rename/module-move redirects in `DefaultEngine.ini` (`[CoreRedirects]`) MUST carry a brief comment citing the migration issue/date.
   - Run automated redirect-usage audits quarterly (or post-milestone) to prune zero-reference historical redirects once all `.uasset` packages have been resaved.
   - Keep third-party/frozen plugin redirects isolated and clearly commented.
3. **Non-Destructive Struct & DataTable Migration**:
   - Never delete or incompatibly change the type of a serialized `UPROPERTY` in a `FTableRowBase` or `UPrimaryDataAsset` without: (a) keeping a temporary deprecated property or `CoreRedirect` for 1 resave cycle, (b) running an automated Editor Commandlet/Python migration to resave all affected assets, and (c) validating zero deserialization warnings in `Editor.log`.
4. **Dead Field Elimination**: Any asset/DataTable/JSON field with zero runtime consumers MUST either be wired to its intended system or removed.
5. **Git LFS Binary Governance**: All `.uasset`, `.umap`, `.fbx`, `.png`, `.wav`, `.uexp`, `.ubulk` binary files MUST remain tracked under `.gitattributes` LFS patterns; never commit transient `Saved/`, `Intermediate/`, `DerivedDataCache/`, or uncleaned developer sandbox assets into production folders.

### A.4 Automated Maintenance Gates
1. **Fail-Fast Single-Sink Authoring & Cross-Language Calibration (`[ALL]`)**:
   - All `Editor` asset creation, strict package saving (NEVER passing `SAVE_NoError`), GameplayTag validation, Blueprint CDO compile transactions, skeleton compatibility checks, and `WidgetVariableNameToGuidMap` resets MUST route through one project **`L6` Editor Asset Pipeline Function Library** (zero copy-pasted `CreatePackage`/`SavePackage` boilerplate across builders).
   - Every offline Python/Java/Blender content-pipeline script MUST consume unit, coordinate, clock, gravity, and color-space conversions from one shared calibration config + helper module (zero scattered magic literals) and drive authoring from declarative JSON manifests — **zero issue-numbered or single-item one-off patch scripts** (e.g., `ue_fix_<num>_*.py`).
2. **Pre-Submit Asset Validators (`UEditorValidatorBase`)**: Automatically enforce naming prefixes, zero broken soft refs, DataTable key uniqueness, material/texture rules ([04-shader-material-texture.md](04-shader-material-texture.md)), and zero DS->UI hard references.
3. **Content Regression Matrix (`ContentRegressionMatrix.json`)**:
   - Maintain a declarative registry of all production content (Classes, Equipment, Forms, Items, Maps) with explicit **`truth_source`** metadata (e.g., `"original"` vs external reference baseline) so original content is never blocked by legacy reference-only fields while still executing full load, compile, attachment, montage, and gameplay smoke contracts.

---

## PART B: New Content Onboarding SOPs

### B.1 Three-Tier Zero-C++ Onboarding Ladder
Before writing ANY C++ for new game content, follow this mandatory decision ladder:

| Tier | Mechanism | C++ Edits | Approval Gate |
|---|---|---|---|
| **Tier 0: Pure Data (Default)** | Author `UPrimaryDataAsset` / `UDataTable` row / `MI_*` / `AM_*` / `GE_*` / `UPCGGraphInstance` / StateTree asset | **0 lines** | Automated L2 Contract + Visual/DS Smoke |
| **Tier 1: Existing Extension Points** | Add a new focused `UGameplayAbility`, `UItemFragment`, `UDamageOutcome`, `IStageMechanic`, `UMVVMViewModelBase`, or `UMapleCombatAnimNotifyState` | Isolated Leaf Class Only | Domain Spec Check + Unit/Simulation Test |
| **Tier 2: Core L0–L2 or Upstream `Maple*` Evolution** | New narrow `L0` interface, `CMC` primitive, `FormComponent` slot, or upstream plugin feature | Core / Plugin | Architecture Review (RFC/Issue) + Upstream Plugin Tests + 30Hz/60Hz DS Regression |

### B.2 Onboarding Checklists by Content Archetype

#### 1. New Character / Class / Profession / Enemy Archetype
- [ ] **Geometry, Rig & Animation**: Import mesh/animations conforming to [07-animation-rigging.md](07-animation-rigging.md) (canonical skeleton, Interchange FBX, ACL compression tier, `SyncMarkers`, ease-out recovery frames).
- [ ] **Materials, Textures & Audio**: Bind `MI_*` from `M_Char_*` ([04-shader-material-texture.md](04-shader-material-texture.md)) and Mono 3D `MSS_`/Presets + `SoundConcurrency` ([08-audio-metasounds.md](08-audio-metasounds.md)).
- [ ] **GAS Setup (`UMapleGASDataAsset`)**: Configure `DefaultAttributeSets` (with `FAttributeMetaData` row validation), orthogonal single-responsibility `GA_*` list, passive `GE_*`, and Combo `StateTree`.
- [ ] **Definition Asset (`UPrimaryDataAsset`)**: Set `AssetRegistrySearchable` tag, soft refs with `Client`/`Server` bundles, `FAmpedFormCollisionSpec` / collision overrides, `MontageOverrides` map, socket names, and `PooledProjectiles`.
- [ ] **Verification**: Register in `ContentRegressionMatrix.json`, run D3D12 live asset audit + L2 catalog test + real-input combat + 30Hz/60Hz DS test.

#### 2. New Equipment / Weapon / Accessory (Including Paired Contextual-Interaction Gear)
- [ ] **Item DataAsset (`UMapleInventoryItemDataAsset`)**: Compose `UItemFragment_UserInterface` (single truth for localized `DisplayName`/`Icon`), `UItemFragment_Equipment`, `RequirementQuery` (`FGameplayTagQuery`), and `VisualAttachments` (static or skeletal with `LeaderPose`/`LinkedAnimLayerClass` replicated to `SimulatedProxy`).
- [ ] **Abilities, Montages & Audio**: Author independent orthogonal `GA_*`s ([02-combat-gameplay.md](02-combat-gameplay.md)), compliant `AM_*` montages & `Linked Anim Layers` ([07-animation-rigging.md](07-animation-rigging.md)), and MetaSound impact/whoosh presets ([08-audio-metasounds.md](08-audio-metasounds.md)).
- [ ] **If Contextual-Interaction / Grab / Finisher**: Author `UContextualAnimSceneAsset`, bind `HitConfirm` → `OpportunityAttacker/Victim` GEs (`Movement.ExternallyDriven`), acquire `IPairedInteractionCoordinator` lease, configure local-only `MapleCombatCamera` anchor, and test normal completion + 3rd-party interrupt + ring-out + disconnect teardown.
- [ ] **Verification**: Verify zero cross-slot GE purge on multi-slot equip, verify `SimulatedProxy` renders attachments & `LinkedAnimLayers`, verify pooled projectiles prewarm on demand, and pass L3/L4 tests.

#### 3. New Skill / Ability / Combo Branch / Transformation (`Form` / `Henshin`)
- [ ] **Single-Responsibility GA**: Ensure orthogonal `AbilityTriggers` + `ActivationRequired/BlockedTags` (never cram multi-gait branches into an existing GA).
- [ ] **AN Boundary**: `AnimNotify` emits `GameplayEvent` → active `GA` arbitrates → calls narrow command on Authority Domain Component (zero `ASC` switchboard additions).
- [ ] **If Transformation / Form**: Configure `UPrimaryDataAsset` with `FAmpedHenshinPolicy` (accessory/bone/pickup/root-motion-scale flags), `FAttributeMetaData` stats table, `MontageOverrides`, collision spec, and verify sequential `Form A -> Form B` swap & heterogeneous skeleton `GCN_Status` safety.

#### 4. New World Item / Pickup / Consumable / Interactable
- [ ] **Composition**: Assemble from reusable components (`TimedFuse`, `Consumable`, `DetachedLimb`, client-only `PickupPresentation`) + `IInteractableInterface` (`InteractionTypeTag`); visual mesh `NoCollision`, lightweight trigger sphere only.
- [ ] **Catalog**: Add single row to `DT_WorldItemCatalog` (`RowName == ItemTag` leaf, `FText DisplayName`, `CategoryTag`, `bAllowCarryIn`, soft `Icon`, soft `ActorClass`, `PooledProjectiles`).
- [ ] **Verification**: Test pickup, throw/trajectory/drag, consume/detonate, carry-in deduction at `InMatch`, and round-end cleanup across DS + Client.

#### 5. New Arena / Stage / Dungeon / PCG Biome + Stage Hazard
- [ ] **Catalog & Definition**: Add row to `DT_MapCatalog` (`RowName` primary key, rules, timers, drop config, selectability) and author `UArenaDefinitionDataAsset` / `UZoneDefinitionDataAsset` + `UPCGGraphInstance` referencing `DT_PCGModules`.
- [ ] **Stage Mechanics**: Implement `IStageMechanic` (`OnMatchPhaseChanged`, `OnMatchTimeProgress`, `ResolveCustomStartTransform`, `IsMechanicReadyForClient`); hazards affect pawns strictly via `GE` / `GameplayEvent` (zero GameMode hardcoding).
- [ ] **Bake & Validate**: Bake Editor PCG (`ISM`/`HISM` + simplified collision proxies), bake NavMesh, verify `KillZ` & `ISpatialProvider` bounds, pass D3D12 material/texture check & DS load parity.

#### 6. New UI Screen / HUD Widget / Modal
- [ ] **Architecture**: Create `UMVVMViewModelBase` (`FieldNotify` + `GameStateSetEvent` / `InitState` binding + `.RemoveAll(this)` cleanup) and pure `UCommonActivatableWidget` / `UUserWidget` bound to the appropriate `CommonUI` layer (`Game / GameMenu / Menu / Modal`).
- [ ] **Visuals & Perf**: Reuse `UI/Components/` and `DA_UITheme` tokens; localized `FText` from `UStringTable` only; virtualized `UListView`/`UTileView` for lists; `Collapsed` suspension when hidden; zero DS hard references.
- [ ] **Verification**: Assert real rendered `BindWidget` children in automated tests + verify Keyboard/Mouse & Gamepad focus navigation + verify `GetInstantiatedOuterScreenCount() == 0` in combat (for outer screens).
