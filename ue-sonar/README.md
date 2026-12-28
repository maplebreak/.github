# UE5 Sonar v6.0 — C++ x Lyra x Maple + Blueprint/AnimBP Asset IR Governance Suite

Project-agnostic static analysis and two-stage Multi-Asset / Blueprint / AnimBlueprint IR governance kit (zero UE Editor dependency for rule evaluation & Cloud CI).

## Architecture (Two-Stage IR + 14-Category Materialized Golden Samples)

```text
  [C++ Source/ & Plugins/] ──► ue_sonar_code_scan.py (61 rules, 13 categories, <2s)
                                        │
                                  code_scan.json
                                        │
  [Binary .uasset/.umap] ──► Stage 1: ue_asset_ir_export.py (Read-only UE5 T3D->JSON IR)
                                        │
                                  asset_ir.json (schema v6.0.0)
                                        ▼
                             Stage 2: ue_asset_sonar_scan.py (18 UE-ASSET-* rules, 0.1s)
```

## 14 Standardized Categories (79 Deterministic Rules)

| # | Category | Engine | Rule IDs | Golden Samples (`samples/<dir>`) |
|---:|---|---|---|---|
| 01 | `01_CppQuality` | Code Sonar | `CPP-S138`, `S3776`, `S2259`, `S2637`, `S5000..S5009`, `S1135` | `Compliant/`, `NonCompliant/`, `Exempt/` |
| 02 | `02_PawnAndVehicle` | Code Sonar | `ARCH-BOUNDARY-003`, `UE-MAPLE-005`, `UE-PAWN-002`, `UE-PAWN-003`, `UE-LYRA-008` | `Compliant/`, `NonCompliant/` |
| 03 | `03_MovementCMC` | Code Sonar | `ARCH-BOUNDARY-005`, `UE-CMC-001..004` | `Compliant/`, `NonCompliant/` |
| 04 | `04_Interfaces` | Code Sonar | `UE-MAPLE-001`, `UE-MAPLE-003`, `ARCH-BOUNDARY-004`, `UE-IFACE-001` | `Compliant/`, `NonCompliant/`, `Exempt/` |
| 05 | `05_DataAssets` | Code Sonar | `UE-LYRA-001`, `UE-LYRA-002`, `UE-LYRA-005` | `Compliant/`, `NonCompliant/` |
| 06 | `06_DataTables` | Code Sonar | `UE-DT-001`, `UE-DT-002` | `Compliant/`, `NonCompliant/` |
| 07 | `07_PlayerState` | Code Sonar | `ARCH-BOUNDARY-001`, `UE-PS-001`, `UE-PS-002` | `Compliant/`, `NonCompliant/` |
| 08 | `08_ViewModel` | Code Sonar | `UE-VM-001`, `UE-VM-002`, `UE-VM-003` | `Compliant/`, `NonCompliant/` |
| 09 | `09_WidgetCommonUI` | Code Sonar | `ARCH-BOUNDARY-008`, `UE-LYRA-007`, `UE-UI-001` | `Compliant/`, `NonCompliant/` |
| 10 | `10_GameModeSecurity` | Code Sonar | `UE-LYRA-003`, `UE-LYRA-006`, `UE-LYRA-009`, `UE-GM-001` | `Compliant/`, `NonCompliant/`, `Exempt/` |
| 11 | `11_GAS_GA_GE_GC` | Code Sonar | `UE-LYRA-004`, `UE-MAPLE-004`, `ARCH-BOUNDARY-006`, `UE-GAS-001` | `Compliant/`, `NonCompliant/` |
| 12 | `12_PoolNotifyTests` | Code Sonar | `UE-MAPLE-002`, `UE-POOL-001`, `UE-LYRA-010`, `UE-TEST-001..004` | `Compliant/`, `NonCompliant/`, `Exempt/` |
| 13 | `13_AnimInstanceAndLayers` | Code Sonar | `UE-ANIM-001`, `UE-ANIM-002`, `UE-ANIM-003` | `Compliant/`, `NonCompliant/` |
| 14 | `14_AssetIR_BlueprintsAndAnimBP` | Asset IR Sonar | `UE-ASSET-001..018` (incl. Blueprint Graph `015`, AnimBP `016`, Linked Anim Layer / `ALI_*` `017`, Dual-Core Motion `018`) | `Compliant/`, `NonCompliant/`, `Exempt/` |

## Quick Commands

```bash
# 1. Verify all 13 C++ category golden samples (0.3s, zero UE dependency)
python3 .github/ue-sonar/ue_sonar_code_scan.py --self-test

# 2. Verify all Asset / Blueprint / AnimBP / Linked-Layer IR golden samples (0.1s, zero UE dependency)
python3 .github/ue-sonar/ue_asset_sonar_scan.py --self-test

# 3. PR incremental line-level Cloud CI gate (2s)
python3 .github/ue-sonar/ue_sonar_code_scan.py --repo . --diff-base origin/main --fail-on BLOCKER,CRITICAL

# 4. Full Stage-1 Read-Only Blueprint/AnimBP/Asset IR Export (UE 5.7 NullRHI) + Stage-2 Scan
AUDIT_CONTENT_ROOT=/Game ASSET_IR_OUT=asset_ir.json \
  UnrealEditor-Cmd.exe Project.uproject -ExecutePythonScript=.github/ue-sonar/ue_asset_ir_export.py -unattended -NullRHI -NoSound -NoSplash -NoP4
python3 .github/ue-sonar/ue_asset_sonar_scan.py --ir asset_ir.json --code-scan-json code_scan.json
```

## Audited Inline Exemptions

When a rare low-level engine idiom intentionally triggers a rule, annotate the exact line (or line directly above) with an audited inline exemption:

```cpp
// SONAR-EXEMPT(CPP-S5007): Exact -1.0f sentinel required by UE timeline API
if (Sentinel == -1.0f)
```

Every exemption is counted in `metrics.exempted_count` for PR review visibility.
