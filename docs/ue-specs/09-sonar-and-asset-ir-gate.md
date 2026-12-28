# 09 — UE5 Sonar v6.0 Code, Blueprint & AnimBlueprint IR Governance (`UE-SONAR`)

- **Spec ID**: `UE-SONAR`
- **Toolkit Home**: `maplebreak/.github/ue-sonar/`
- **Reusable Cloud CI Workflow**: `maplebreak/.github/.github/workflows/ue-sonar-gate.yml`
- **Schemas**: `ue-sonar/schema/code_scan.schema.json` & `ue-sonar/schema/asset_ir.schema.json` (`v6.0.0`)

---

## 1. Design Mandate (Deterministic Gates + Two-Stage Asset/Graph IR)

1. **Zero Subjective Scoring**: Quality audits MUST report deterministic Sonar severities (`BLOCKER`, `CRITICAL`, `MAJOR`, `MINOR`) and dual-sided architecture slot boundary violations (`slot_found -> canonical_owner`).
2. **Materialized 14-Category Golden Samples**: Every rule MUST be backed by materialized, inspectable `Compliant/`, `NonCompliant/`, and (where applicable) `Exempt/` reference files registered in `ue-sonar/samples/manifest.json`. Both Code Sonar and Asset IR Sonar MUST pass 100% of self-tests (`--self-test`) in `< 1s` with zero UE Editor dependency.
3. **Two-Stage Blueprint & AnimBP IR Decoding**:
   - **Stage 1 (`ue_asset_ir_export.py`)**: Runs read-only inside headless `UnrealEditor-Cmd -NullRHI`. Exports UTF-16 LE `.t3d` text via `ue.Exporter.run_asset_export_task` for Blueprints, AnimLayerInterfaces (`ALI_*`), and AnimBlueprints (`HostMain` / `LinkedLayer` / `Standalone`) and serializes a clean, git-diffable `asset_ir.json` (`schema v6.0.0`) containing **zero rule logic**.
   - **Stage 2 (`ue_asset_sonar_scan.py`)**: Pure Python with zero UE dependency. Consumes `asset_ir.json` + optional `code_scan.json` and evaluates `UE-ASSET-001` through `UE-ASSET-018` in `~0.1s`.
4. **Line-Level Incremental Cloud CI**: Downstream PR workflows MUST run `--diff-base origin/<base> --diff-scope lines --fail-on BLOCKER,CRITICAL` so newly introduced or modified lines are blocked within `2–3s` without tripping over legacy baseline debt.

---

## 2. 14-Category Rule Taxonomy (79 Deterministic Rules)

| # | Category | Rules | Scope |
|---:|---|---|---|
| 01 | `01_CppQuality` | `CPP-S138`, `S3776`, `S2259`, `S2637`, `S5000..S5009`, `S1135` (15) | General C++ & UE5 safety, explicit types, `UBlueprintFunctionLibrary`, weak lambdas, `verify()`, range-for mutation, float equality, hot tag lookup, idle `bCanEverTick` |
| 02 | `02_PawnAndVehicle` | `ARCH-BOUNDARY-003`, `UE-MAPLE-005`, `UE-PAWN-002`, `UE-PAWN-003`, `UE-LYRA-008` | `CharacterBase <=180L` & polymorphism, paired `OnAbilitySystemReady/Cleared`, Vehicle `ICombatSystemInterface`, Pawn `bAlwaysRelevant`, hot `Tick` actor scans |
| 03 | `03_MovementCMC` | `ARCH-BOUNDARY-005`, `UE-CMC-001..004` | CMC isolation & `GetMaxSpeed()` SSOT, no wall-clock `FPlatformTime`, no dual `AddActorWorldOffset`, symmetric `FSavedMove`, no legacy imperative CMC GA calls |
| 04 | `04_Interfaces` | `UE-MAPLE-001`, `UE-MAPLE-003`, `ARCH-BOUNDARY-004`, `UE-IFACE-001` | Blueprint-safe `Implements + Execute_*`, GA zero concrete Character includes/casts, ASC L2->L3 DAG isolation |
| 05 | `05_DataAssets` | `UE-LYRA-001`, `UE-LYRA-002`, `UE-LYRA-005` | Zero hardcoded runtime `/Game/` paths, P1/P2 sync load prevention, `UPROPERTY` GC roots |
| 06 | `06_DataTables` | `UE-DT-001`, `UE-DT-002` | Null-checked `FindRow<T>()`, zero hot-path `GetAllRows`/`ForeachRow` |
| 07 | `07_PlayerState` | `ARCH-BOUNDARY-001`, `UE-PS-001`, `UE-PS-002` | Zero PS visual/physics components, `FFastArraySerializer` `WithNetDeltaSerializer=true`, top-level replicated field cap (`<= 4`) |
| 08 | `08_ViewModel` | `UE-VM-001`, `UE-VM-002`, `UE-VM-003` | Zero `UWidget`/`SWidget` in ViewModel, zero `Tick` polling, symmetric delegate unbinding |
| 09 | `09_WidgetCommonUI` | `ARCH-BOUNDARY-008`, `UE-LYRA-007`, `UE-UI-001` | Zero direct ASC/GameState coupling, CommonUI `GetDesiredInputConfig` & `UCommonButtonBase`, zero gameplay polling in `NativeTick` |
| 10 | `10_GameModeSecurity` | `UE-LYRA-003`, `UE-LYRA-006`, `UE-LYRA-009`, `UE-GM-001` | `Server` RPC `WithValidation`, zero reliable `NetMulticast`, paired `SetTimer/ClearTimer`, `NM_DedicatedServer` visual guard, Fail-Closed `PreLogin` |
| 11 | `11_GAS_GA_GE_GC` | `UE-LYRA-004`, `UE-MAPLE-004`, `ARCH-BOUNDARY-006`, `UE-GAS-001` | UE 5.7 Mixed-mode GAS redlines, zero shadow montages, zero GA `SetActorRotation`, zero non-GA `Infinite` lock GE + `FTimer` |
| 12 | `12_PoolNotifyTests` | `UE-MAPLE-002`, `UE-POOL-001`, `UE-LYRA-010`, `UE-TEST-001..004` | Pooled projectiles, zero non-GA `GenericGameplayEventCallbacks` hijacking, honest tests, double-PIE deadlock guard, `CreateNewWorldContext`, `-NullRHI` `GetImportedSize`, `#if WITH_DEV_AUTOMATION_TESTS` |
| 13 | `13_AnimInstanceAndLayers` | `UE-ANIM-001`, `UE-ANIM-002`, `UE-ANIM-003` | Thread-safe `NativeThreadSafeUpdateAnimation`, zero per-frame tag polling, symmetric `NativeUninitializeAnimation` cleanup |
| 14 | `14_AssetIR_BlueprintsAndAnimBP` | `UE-ASSET-001..018` (18) | Cook/Redirector/C++ cross-check (`001`), GA/GE/Actor/Widget BP (`002..005`), AnimBP (`006`), Materials/VFX/Textures/Montages/Notifies/AnimSeq/DT/Audio (`007..014`), **Blueprint Graph IR (`015`)**, **AnimBP Graph & Fast-Path (`016`)**, **Linked Anim Layer & `ALI_*` Contract (`017`)**, **Lyra Dual-Core Motion Asset Contract (`018`)** |

---

## 3. Downstream Repository Adoption

Any UE5 repository in `maplebreak` can enable the Cloud CI gate with 6 lines of YAML:

```yaml
jobs:
  ue-sonar:
    uses: maplebreak/.github/.github/workflows/ue-sonar-gate.yml@main
    with:
      fail_on: "BLOCKER,CRITICAL"
```

---

## 4. Long-Term IR Evolution Policy

Whenever a new Blueprint, AnimBlueprint, Linked Anim Layer, or content-pipeline failure mode is uncovered in production or code review:
1. Add the minimal read-only fact extraction field to `ue-sonar/ue_asset_ir_export.py` and bump `ue-sonar/schema/asset_ir.schema.json`.
2. Add the deterministic rule in `ue-sonar/ue_asset_sonar_scan.py` (or `ue_sonar_code_scan.py` for C++).
3. Add paired `Compliant/`, `NonCompliant/`, and `Exempt/` fixtures under `ue-sonar/samples/` and register them in `manifest.json`.
4. Submit a PR to `maplebreak/.github` so all downstream projects and global review skills inherit the upgraded check.
