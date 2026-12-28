#!/usr/bin/env python3
"""Stage 2: Pure-Python UE5 Asset & Blueprint/AnimBP Graph Sonar Engine (v6.0 — Zero UE Editor dependency).

Consumes readable `asset_ir.json` (schema v6.0.0) exported by Stage 1 (`ue_asset_ir_export.py`) plus
optional `code_scan.json` from `ue_sonar_code_scan.py`, evaluates 18 deterministic `UE-ASSET-*` rules:
  - UE-ASSET-001: Redirectors, broken deps, C++ <-> Cook MISSING_ASSET / UNCOOKED_CPP_STRING_REF
  - UE-ASSET-002: GameplayAbility BP net security & replication policies
  - UE-ASSET-003: GameplayEffect BP periodic/instant/empty/zero-mod AllowZeroDamageHit semantics
  - UE-ASSET-004: Actor BP bAlwaysRelevant bandwidth hygiene
  - UE-ASSET-005: WidgetBlueprint CommonUI vs raw UMG governance
  - UE-ASSET-006: AnimBlueprint TargetSkeleton & MultiThreadedAnimationUpdate fast-path
  - UE-ASSET-007: Material / MaterialInstanceConstant null parent & translucent overdraw
  - UE-ASSET-008: Niagara EffectType / WarmupTime / FixedBounds & VFX DataAsset emptiness
  - UE-ASSET-009: Texture2D normal sRGB, world compression/Po2, streaming
  - UE-ASSET-010: AnimMontage skeleton & BlendOutTriggerTime safety
  - UE-ASSET-011: Embedded AnimNotify / AnimNotifyState external scheduling, zero-duration, DS flags
  - UE-ASSET-012: AnimSequence skeleton, oversample FPS, airborne root motion
  - UE-ASSET-013: DataTable missing RowStruct & empty tables
  - UE-ASSET-014: Audio SoundClass / Attenuation / Concurrency & true orphan assets
  - UE-ASSET-015: [v6.0] Blueprint Graph IR Sonar (live EventTick + GetAllActors/Delay/LoadAssetBlocking,
                         non-GA PlayAnimMontage, Widget SetInputMode/raw UButton, concrete Character casts)
  - UE-ASSET-016: [v6.0] AnimBlueprint Graph & Fast-Path IR Sonar (missing DefaultSlot on HostMain,
                         missing Inertialization with LinkedAnimLayer, heavy BlueprintUpdateAnimation EventGraph,
                         blocking load / GetAllActors / concrete Character casts inside AnimBP)
  - UE-ASSET-017: [v6.0] Linked Anim Layer & AnimLayerInterface (ALI_*) Contract Sonar
                         (empty ALI interface, LinkedLayer missing ALI interface, LinkedLayer missing
                          layer graph implementation, HostMain linking undeclared layer or incompatible skeleton)
  - UE-ASSET-018: [v6.0] Lyra Dual-Core Motion Asset Contract (legacy AnimNotifyState_CombatMovementControl
                         forbidden on migrated montages; air/jump montages use UAnimMetaData, not legacy notifies)

Usage:
  python ue_asset_sonar_scan.py --self-test [--samples-dir <path>]
  python ue_asset_sonar_scan.py --ir <asset_ir.json> [--code-scan-json <code_scan.json>] [--out-json <report.json>]
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

SEVERITY_ORDER = {"BLOCKER": 0, "CRITICAL": 1, "MAJOR": 2, "MINOR": 3}


def add_finding(
    findings: List[Dict[str, Any]],
    rule_id: str,
    severity: str,
    category: str,
    asset: str,
    message: str,
    detail: str = "",
) -> None:
    findings.append(
        {
            "rule_id": rule_id,
            "severity": severity,
            "category": category,
            "asset": asset,
            "message": message,
            "detail": detail[:180],
        }
    )


def evaluate_asset_ir(
    ir: Dict[str, Any],
    code_scan: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    cook = ir.get("cook_graph", {}) or {}
    existing_pkgs: Set[str] = set(cook.get("existing_packages", []) or [])
    ini_refs: Set[str] = set(cook.get("ini_refs", []) or [])
    zero_ref_map: Dict[str, str] = {
        z["pkg"]: z.get("class", "") for z in (cook.get("zero_referencer_assets", []) or []) if isinstance(z, dict)
    }

    # UE-ASSET-001: Redirectors, broken deps, C++ <-> Cook reachability
    for redir in ir.get("redirectors", []) or []:
        add_finding(findings, "UE-ASSET-001", "MAJOR", "Asset / Cook", redir, "Unfixed ObjectRedirector remains in Content")

    def check_broken(records: List[Dict[str, Any]], label: str) -> None:
        for r in records or []:
            pkg = r.get("pkg", "")
            for bd in r.get("broken_deps", []) or []:
                add_finding(
                    findings, "UE-ASSET-001", "BLOCKER", "Asset / Cook", pkg,
                    f"{label} has broken dependency reference -> {bd}", f"broken_dep={bd}",
                )

    check_broken(ir.get("blueprints", []), "Blueprint")
    check_broken(ir.get("anim_layer_interfaces", []), "AnimLayerInterface")
    check_broken(ir.get("anim_blueprints", []), "AnimBlueprint")
    check_broken(ir.get("materials", []), "Material")
    check_broken(ir.get("vfx", []), "VFX")
    check_broken(ir.get("data_tables", []), "DataTable")
    check_broken(ir.get("data_assets", []), "DataAsset")
    check_broken(ir.get("audio", []), "Audio")

    code_ref_pkgs: Set[str] = set()
    if code_scan:
        for ref in code_scan.get("runtime_cpp_game_refs", []) or []:
            pkg = ref.get("pkg", "")
            if not pkg:
                continue
            code_ref_pkgs.add(pkg)
            loc = f"{ref.get('file', '')}:{ref.get('line', 0)}"
            if existing_pkgs and pkg not in existing_pkgs:
                add_finding(
                    findings, "UE-ASSET-001", "BLOCKER", "Asset / Cook", pkg,
                    f"MISSING_ASSET referenced by runtime C++ ({loc})", loc,
                )
            elif pkg in zero_ref_map and pkg not in ini_refs:
                add_finding(
                    findings, "UE-ASSET-001", "BLOCKER", "Asset / Cook", pkg,
                    f"UNCOOKED_CPP_STRING_REF: 0 AssetRegistry referencers and absent from Config/*.ini ({loc})", loc,
                )

    # UE-ASSET-002..005 & UE-ASSET-015: Blueprints & Blueprint Graph IR Sonar
    for bp in ir.get("blueprints", []) or []:
        pkg = bp.get("pkg", "")
        cat = bp.get("category", "")
        graph = bp.get("graph", {}) or {}

        if cat == "GameplayAbility":
            ga = bp.get("ga", {}) or {}
            net_exec = str(ga.get("net_execution_policy", ""))
            net_sec = str(ga.get("net_security_policy", ""))
            rep_pol = str(ga.get("replication_policy", ""))
            if "SERVER_INITIATED" in net_exec and "SERVER_ONLY_TERMINATION" not in net_sec and "SERVER_ONLY" not in net_sec:
                add_finding(
                    findings, "UE-ASSET-002", "CRITICAL", "GAS Blueprint", pkg,
                    f"ServerInitiated GA missing ServerOnlyTermination security policy (exec={net_exec}, sec={net_sec})",
                )
            if ga.get("has_followup_or_landing_montage") and "REPLICATE_NO" in rep_pol:
                add_finding(
                    findings, "UE-ASSET-002", "CRITICAL", "GAS Blueprint", pkg,
                    "GA defines followup/landing montage but sets ReplicationPolicy=ReplicateNo",
                )

        elif cat == "GameplayEffect":
            ge = bp.get("ge", {}) or {}
            dur_pol = str(ge.get("duration_policy", ""))
            period = float(ge.get("period", 0.0) or 0.0)
            mods_n = int(ge.get("modifiers_count", 0) or 0)
            execs = ge.get("executions", []) or []
            comps = ge.get("ge_components", []) or []
            cues_n = int(ge.get("cues_count", 0) or 0)
            add_fx = int(ge.get("additional_effects_count", 0) or 0)
            asset_tags = str(ge.get("asset_tags_text", ""))

            if period > 0.0 and add_fx > 0:
                add_finding(
                    findings, "UE-ASSET-003", "CRITICAL", "GAS Blueprint", pkg,
                    f"PERIODIC_WITH_ADDITIONAL: periodic GE (period={period}) fires OnApplication additional effects",
                )
            if "INSTANT" in dur_pol and "TargetTagsGameplayEffectComponent" in comps:
                add_finding(
                    findings, "UE-ASSET-003", "CRITICAL", "GAS Blueprint", pkg,
                    "INSTANT_WITH_TARGET_TAGS: Instant GE cannot grant persistent TargetTags",
                )
            if mods_n == 0 and not execs and cues_n == 0 and not comps:
                add_finding(
                    findings, "UE-ASSET-003", "MAJOR", "GAS Blueprint", pkg,
                    "EMPTY_SHELL_GE: GameplayEffect has 0 modifiers, 0 executions, 0 cues, and 0 GE components",
                )
            if execs and mods_n == 0:
                if (
                    ("Opportunity" in asset_tags or "Grab" in pkg)
                    and "AllowZeroDamageHit" not in asset_tags
                    and "Damage.FixedPower" not in asset_tags
                    and "SetByCaller" not in str(execs)
                ):
                    add_finding(
                        findings, "UE-ASSET-003", "CRITICAL", "GAS Blueprint", pkg,
                        "ZERO_MOD_EXEC_MISSING_ALLOW_ZERO_DAMAGE: zero-modifier grab/opportunity execution GE lacks AllowZeroDamageHit",
                    )

        elif cat == "Actor":
            act = bp.get("actor", {}) or {}
            if act.get("always_relevant") and "gamestate" not in pkg.lower() and "gamemode" not in pkg.lower():
                add_finding(
                    findings, "UE-ASSET-004", "MAJOR", "Blueprint Netcode", pkg,
                    "Actor Blueprint sets bAlwaysRelevant=true (verify bandwidth justification; avoid on high-count actors)",
                )

        elif cat == "Widget":
            parent_cls = str(bp.get("parent_class", ""))
            if bp.get("depends_on_raw_umg") and not bp.get("depends_on_common_ui") and "UserWidget" in parent_cls:
                add_finding(
                    findings, "UE-ASSET-005", "MINOR", "UI Blueprint", pkg,
                    f"WidgetBlueprint inherits raw UserWidget without CommonUI dependency (parent={parent_cls})",
                )

        # UE-ASSET-015: Deep Blueprint Graph IR Sonar
        if graph.get("decoded"):
            if graph.get("active_event_tick") and graph.get("calls_get_all_actors"):
                add_finding(
                    findings, "UE-ASSET-015", "CRITICAL", "Blueprint Graph", pkg,
                    "Blueprint EventGraph connects live ReceiveTick to GetAllActorsOfClass/Interface (O(N) per-frame scan)",
                )
            if graph.get("calls_delay_in_tick"):
                add_finding(
                    findings, "UE-ASSET-015", "MAJOR", "Blueprint Graph", pkg,
                    "Blueprint EventGraph combines live ReceiveTick with Delay/RetriggerableDelay (use FTimerHandle/events)",
                )
            if graph.get("calls_load_asset_blocking"):
                add_finding(
                    findings, "UE-ASSET-015", "CRITICAL", "Blueprint Graph", pkg,
                    "Blueprint Graph invokes synchronous LoadAsset_Blocking (use AsyncLoadAsset / DataAsset preload)",
                )
            if graph.get("calls_play_anim_montage") and cat != "GameplayAbility" and "preview" not in pkg.lower():
                add_finding(
                    findings, "UE-ASSET-015", "CRITICAL", "Blueprint Graph", pkg,
                    "Non-GA Blueprint calls PlayAnimMontage directly (violates Lyra single-responsibility GA montage ownership)",
                )
            if cat == "Widget" and graph.get("calls_set_input_mode"):
                add_finding(
                    findings, "UE-ASSET-015", "MAJOR", "Blueprint Graph", pkg,
                    "WidgetBlueprint calls raw SetInputMode (must route via CommonUI GetDesiredInputConfig)",
                )
            if cat == "Widget" and int(graph.get("raw_umg_button_count", 0) or 0) > 0 and int(graph.get("common_button_count", 0) or 0) == 0:
                add_finding(
                    findings, "UE-ASSET-015", "MAJOR", "Blueprint Graph", pkg,
                    f"WidgetBlueprint places {graph.get('raw_umg_button_count')} raw UButton(s) with 0 CommonButtonBase",
                )
            conc_casts = graph.get("casts_to_concrete_character", []) or []
            if conc_casts and cat in ("GameplayAbility", "Component", "Widget"):
                add_finding(
                    findings, "UE-ASSET-015", "MAJOR", "Blueprint Graph", pkg,
                    f"{cat} Blueprint hard-casts to concrete character(s) {conc_casts} (use narrow UInterface instead)",
                )

    # Index AnimLayerInterfaces (ALI_*) for cross-checking against HostMain & LinkedLayer ABPs
    ali_by_pkg: Dict[str, Set[str]] = {}
    for ali in ir.get("anim_layer_interfaces", []) or []:
        pkg = ali.get("pkg", "")
        declared = list(ali.get("declared_layers", []) or [])
        ali_by_pkg[pkg] = set(declared)
        if not declared:
            add_finding(
                findings, "UE-ASSET-017", "MAJOR", "Linked Anim Layer", pkg,
                "AnimLayerInterface declares 0 AnimationGraph layer slots",
            )

    # UE-ASSET-006, UE-ASSET-016, UE-ASSET-017: AnimBlueprints & Linked Anim Layers IR Sonar
    for abp in ir.get("anim_blueprints", []) or []:
        pkg = abp.get("pkg", "")
        role = str(abp.get("role", "Standalone"))
        graph = abp.get("graph", {}) or {}
        ifaces = list(abp.get("implemented_interfaces", []) or [])
        impl_layers = set(abp.get("implemented_layer_graphs", []) or [])
        linked_layers = list(abp.get("linked_layer_names", []) or [])

        if abp.get("skeleton_missing"):
            add_finding(findings, "UE-ASSET-006", "CRITICAL", "AnimBlueprint", pkg, "AnimBlueprint has missing TargetSkeleton")
        if not abp.get("use_multi_threaded_update", True):
            add_finding(
                findings, "UE-ASSET-006", "MAJOR", "AnimBlueprint", pkg,
                "AnimBlueprint disables bUseMultiThreadedAnimationUpdate (blocks Lyra animation fast-path)",
            )

        # UE-ASSET-016: AnimBlueprint Graph Topology & Fast-Path Hygiene
        if graph.get("decoded"):
            if role == "HostMain" and not graph.get("has_default_slot", False):
                add_finding(
                    findings, "UE-ASSET-016", "CRITICAL", "AnimBlueprint Graph", pkg,
                    "HostMain AnimBlueprint missing AnimGraphNode_Slot (DefaultSlot required for GA montage playback)",
                )
            if graph.get("has_linked_anim_layer_node") and not graph.get("has_inertialization", False):
                add_finding(
                    findings, "UE-ASSET-016", "MAJOR", "AnimBlueprint Graph", pkg,
                    "AnimBlueprint uses LinkedAnimLayer without Inertialization/DeadBlending node (causes hard pose snap on layer swap)",
                )
            if graph.get("active_bp_update_animation") and int(graph.get("bp_update_node_count", 0) or 0) >= 6:
                add_finding(
                    findings, "UE-ASSET-016", "MAJOR", "AnimBlueprint Graph", pkg,
                    f"AnimBlueprint executes heavy BlueprintUpdateAnimation EventGraph ({graph.get('bp_update_node_count')} K2Nodes; move logic to C++ NativeThreadSafeUpdateAnimation)",
                )
            if graph.get("calls_get_all_actors"):
                add_finding(
                    findings, "UE-ASSET-016", "CRITICAL", "AnimBlueprint Graph", pkg,
                    "AnimBlueprint EventGraph calls GetAllActorsOfClass/Interface on animation thread/tick",
                )
            if graph.get("calls_load_asset_blocking"):
                add_finding(
                    findings, "UE-ASSET-016", "CRITICAL", "AnimBlueprint Graph", pkg,
                    "AnimBlueprint EventGraph invokes synchronous LoadAsset_Blocking",
                )
            if graph.get("casts_to_concrete_character"):
                add_finding(
                    findings, "UE-ASSET-016", "MAJOR", "AnimBlueprint Graph", pkg,
                    f"AnimBlueprint EventGraph hard-casts to concrete character {graph.get('casts_to_concrete_character')} (read cached C++ AnimInstance properties instead)",
                )

        # UE-ASSET-017: Linked Anim Layer Interface Contract
        if role == "LinkedLayer":
            if not ifaces:
                add_finding(
                    findings, "UE-ASSET-017", "CRITICAL", "Linked Anim Layer", pkg,
                    "LinkedLayer AnimBlueprint does not implement any AnimLayerInterface (ALI_*)",
                )
            if graph.get("decoded") and not impl_layers:
                add_finding(
                    findings, "UE-ASSET-017", "CRITICAL", "Linked Anim Layer", pkg,
                    "LinkedLayer AnimBlueprint implements 0 layer AnimationGraphs",
                )
            for iface_pkg in ifaces:
                if iface_pkg in ali_by_pkg and graph.get("decoded"):
                    missing = sorted(ali_by_pkg[iface_pkg] - impl_layers)
                    if missing:
                        add_finding(
                            findings, "UE-ASSET-017", "MAJOR", "Linked Anim Layer", pkg,
                            f"LinkedLayer missing {len(missing)} layer graph(s) declared in {iface_pkg}: {missing[:5]}",
                        )

        if role == "HostMain" and linked_layers:
            declared_union: Set[str] = set()
            for iface_pkg in ifaces:
                declared_union |= ali_by_pkg.get(iface_pkg, set())
            if declared_union:
                undeclared = sorted(set(linked_layers) - declared_union)
                if undeclared:
                    add_finding(
                        findings, "UE-ASSET-017", "CRITICAL", "Linked Anim Layer", pkg,
                        f"HostMain references LinkedAnimLayer slot(s) not declared in its ALI interfaces: {undeclared[:5]}",
                    )

    # UE-ASSET-007: Materials
    for mat in ir.get("materials", []) or []:
        pkg = mat.get("pkg", "")
        kind = mat.get("kind", "")
        if kind == "MaterialInstanceConstant" and mat.get("parent_missing"):
            add_finding(findings, "UE-ASSET-007", "CRITICAL", "Material", pkg, "MaterialInstanceConstant has null Parent material")
        elif kind == "Material":
            if mat.get("material_domain") == "MD_SURFACE" and mat.get("blend_mode") == "BLEND_TRANSLUCENT" and mat.get("two_sided"):
                add_finding(
                    findings, "UE-ASSET-007", "MINOR", "Material", pkg,
                    "Two-sided translucent surface Master Material (verify GPU overdraw budget)",
                )

    # UE-ASSET-008: VFX
    for vx in ir.get("vfx", []) or []:
        pkg = vx.get("pkg", "")
        kind = vx.get("kind", "")
        if kind == "NiagaraSystem":
            ng = vx.get("niagara", {}) or {}
            if not ng.get("has_effect_type"):
                add_finding(
                    findings, "UE-ASSET-008", "MAJOR", "VFX / Niagara", pkg,
                    "NiagaraSystem missing UNiagaraEffectType (no scalability/culling budget assigned)",
                )
            if float(ng.get("warmup_time", 0.0) or 0.0) > 2.0:
                add_finding(
                    findings, "UE-ASSET-008", "MAJOR", "VFX / Niagara", pkg,
                    f"NiagaraSystem WarmupTime={ng.get('warmup_time')}s exceeds 2.0s spawn-hitch cap",
                )
            if not ng.get("fixed_bounds_set", True):
                add_finding(
                    findings, "UE-ASSET-008", "MINOR", "VFX / Niagara", pkg,
                    "NiagaraSystem uses dynamic bounds instead of FixedBounds (risks off-screen pop or CPU bounds overhead)",
                )
        elif "VFX" in kind and "DataAsset" in kind:
            vp = vx.get("vfx_preset", {}) or {}
            is_ctrl = bool(vp.get("is_control_preset", False))
            has_any_layer = (
                int(vp.get("layers_count", 0) or 0)
                + int(vp.get("skeletal_layers_count", 0) or 0)
                + int(vp.get("ribbon_trails_count", 0) or 0)
            ) > 0
            if not is_ctrl and not has_any_layer and len(vx.get("game_dependencies", []) or []) == 0:
                add_finding(
                    findings, "UE-ASSET-008", "MAJOR", "VFX / DataAsset", pkg,
                    f"{kind} has 0 layers, 0 control flags, and 0 /Game/ dependencies (empty unconfigured VFX preset)",
                )

    # UE-ASSET-009: Textures
    for tex in ir.get("textures", []) or []:
        pkg = tex.get("pkg", "")
        sx = int(tex.get("width", 0) or 0)
        sy = int(tex.get("height", 0) or 0)
        is_pow2 = bool(tex.get("is_pow2", True))
        srgb = bool(tex.get("srgb", True))
        never_stream = bool(tex.get("never_stream", False))
        comp = str(tex.get("compression", ""))
        lod = str(tex.get("lod_group", ""))

        if pkg.endswith("_N") and srgb:
            add_finding(findings, "UE-ASSET-009", "CRITICAL", "Texture", pkg, "Normal map (*_N) has sRGB=true (corrupts lighting normals)")
        is_ui = ("/UI/" in pkg) or ("/Icons/" in pkg) or ("/Avatars/" in pkg) or ("/T_Icon_" in pkg)
        is_pixel_face = ("/Faces/" in pkg) and max(sx, sy) <= 64 and comp == "TC_EDITOR_ICON"
        is_micro_vfx = (lod == "TEXTUREGROUP_EFFECTS") and max(sx, sy) <= 16 and is_pow2
        if not is_ui and not is_pixel_face and not is_micro_vfx and (
            comp in ("TC_EDITOR_ICON", "TC_USER_INTERFACE2D") or lod == "TEXTUREGROUP_UI" or (not is_pow2)
        ):
            add_finding(
                findings, "UE-ASSET-009", "MAJOR", "Texture", pkg,
                f"World texture uses UI compression/LOD or non-Po2 ({sx}x{sy}, {comp}, {lod})",
            )
        if max(sx, sy) <= 512 and max(sx, sy) > 0 and not never_stream:
            add_finding(
                findings, "UE-ASSET-009", "MINOR", "Texture", pkg,
                f"Small texture ({sx}x{sy}) has NeverStream=false (risks low-mip blur on UI/props)",
            )

    # UE-ASSET-010, UE-ASSET-011, UE-ASSET-018: AnimMontages & Embedded Notifies & Dual-Core Motion
    for am in ir.get("anim_montages", []) or []:
        pkg = am.get("pkg", "")
        play_len = float(am.get("play_length", 0.0) or 0.0)
        if am.get("skeleton_missing"):
            add_finding(findings, "UE-ASSET-010", "CRITICAL", "Animation", pkg, "AnimMontage has missing Skeleton")
        bt = float(am.get("blend_out_trigger_time", -1.0) or -1.0)
        if bt > play_len + 0.05 and play_len > 0.01:
            add_finding(
                findings, "UE-ASSET-010", "MAJOR", "Animation", pkg,
                f"BlendOutTriggerTime={bt}s exceeds montage PlayLength={play_len}s",
            )
        for n in am.get("notifies", []) or []:
            ncls = str(n.get("class", ""))
            is_state = bool(n.get("is_state", False))
            dur = float(n.get("duration", 0.0) or 0.0)
            st = float(n.get("start_time", 0.0) or 0.0)
            ext = n.get("external_scheduling", None)
            trig_ds = bool(n.get("trigger_on_dedicated_server", True))
            if ext is True:
                add_finding(
                    findings, "UE-ASSET-011", "CRITICAL", "AnimNotify", pkg,
                    f"{ncls} enables bEnableExternalScheduling=true (unreliable under 30Hz DS / montage interrupt)",
                )
            if is_state and dur <= 0.001:
                add_finding(
                    findings, "UE-ASSET-011", "MAJOR", "AnimNotify", pkg,
                    f"AnimNotifyState {ncls} has near-zero duration ({dur}s)",
                )
            if play_len > 0.05 and st > play_len + 0.02:
                add_finding(
                    findings, "UE-ASSET-011", "MAJOR", "AnimNotify", pkg,
                    f"Notify {ncls} start_time={st}s exceeds montage PlayLength={play_len}s",
                )
            if any(k in ncls for k in ("MeleeScan", "CombatMovement", "ComboWindow", "ResourceCost")) and not trig_ds:
                add_finding(
                    findings, "UE-ASSET-011", "CRITICAL", "AnimNotify", pkg,
                    f"Gameplay authority notify {ncls} disables bTriggerOnDedicatedServer (breaks headless DS combat)",
                )
            # UE-ASSET-018: Legacy AnimNotifyState_CombatMovementControl forbidden under Lyra Dual-Core Motion
            if "CombatMovementControl" in ncls:
                add_finding(
                    findings, "UE-ASSET-018", "CRITICAL", "Animation Motion", pkg,
                    f"Legacy {ncls} present on montage (migrate to baked ground RootMotion or UAnimMetaData motion profile)",
                )

    # UE-ASSET-012: AnimSequences
    for seq in ir.get("anim_sequences", []) or []:
        pkg = seq.get("pkg", "")
        if seq.get("skeleton_missing"):
            add_finding(findings, "UE-ASSET-012", "CRITICAL", "Animation", pkg, "AnimSequence has missing Skeleton")
        fps = float(seq.get("effective_fps", 0.0) or 0.0)
        if fps > 125.0:
            add_finding(
                findings, "UE-ASSET-012", "MINOR", "Animation", pkg,
                f"Oversampled AnimSequence ({fps} FPS > 120 FPS; wastes cooked memory)",
            )
        if seq.get("enable_root_motion") and any(tok in pkg.lower() for tok in ("jump", "_air", "fall", "hover")):
            add_finding(
                findings, "UE-ASSET-012", "MAJOR", "Animation", pkg,
                "Air/Jump AnimSequence enables bEnableRootMotion=true (verify against Lyra dual-core MotionProfileMetaData)",
            )

    # UE-ASSET-013: DataTables
    for dt in ir.get("data_tables", []) or []:
        pkg = dt.get("pkg", "")
        if dt.get("row_struct_missing"):
            add_finding(findings, "UE-ASSET-013", "CRITICAL", "DataTable", pkg, "DataTable has null RowStruct")
        if int(dt.get("row_count", 0) or 0) == 0:
            add_finding(findings, "UE-ASSET-013", "MINOR", "DataTable", pkg, "DataTable contains 0 rows")

    # UE-ASSET-014: Audio & Orphan Assets
    for aud in ir.get("audio", []) or []:
        pkg = aud.get("pkg", "")
        is_ui_2d = ("/Audio/UI/" in pkg) or ("/UI/" in pkg)
        if not aud.get("has_sound_class"):
            add_finding(findings, "UE-ASSET-014", "MAJOR", "Audio", pkg, "Audio asset missing SoundClass (bypasses volume mixer)")
        if not is_ui_2d and not aud.get("has_attenuation"):
            add_finding(findings, "UE-ASSET-014", "MINOR", "Audio", pkg, "World/Combat audio missing SoundAttenuation")
        if not is_ui_2d and int(aud.get("concurrency_count", 0) or 0) == 0:
            add_finding(findings, "UE-ASSET-014", "MINOR", "Audio", pkg, "World/Combat audio missing SoundConcurrency cap")

    gc_paths = [p.rstrip("/") for p in (cook.get("gameplay_cue_paths", []) or []) if p]
    for zpkg, zcls in sorted(zero_ref_map.items()):
        if zpkg in ini_refs or zpkg in code_ref_pkgs:
            continue
        if any(zpkg.startswith(gp + "/") for gp in gc_paths):
            continue
        if any(tok in zpkg for tok in ("/Maps/", "/Blueprints/BP_", "/GameMode", "GCN_")):
            continue
        add_finding(
            findings, "UE-ASSET-014", "MINOR", "Asset / Cook", zpkg,
            f"Unreferenced orphan asset ({zcls})",
        )

    findings.sort(key=lambda f: (SEVERITY_ORDER.get(f["severity"], 9), f["rule_id"], f["asset"]))
    qg = collections.Counter(f["severity"] for f in findings)
    by_rule = collections.Counter(f["rule_id"] for f in findings)
    return {
        "schema_version": "6.0.0",
        "content_root": ir.get("content_root", ""),
        "quality_gate": {sev: qg.get(sev, 0) for sev in ("BLOCKER", "CRITICAL", "MAJOR", "MINOR")},
        "by_rule": dict(sorted(by_rule.items())),
        "findings": findings,
    }


def run_self_test(samples_dir: Optional[pathlib.Path] = None) -> int:
    """Verify all materialized JSON IR golden fixtures under samples/14_AssetIR_BlueprintsAndAnimBP/."""
    base_dir = samples_dir or (pathlib.Path(__file__).resolve().parent / "samples")
    manifest_path = base_dir / "manifest.json"
    if not manifest_path.is_file():
        print(f"ERROR: Missing asset sample manifest: {manifest_path}", file=sys.stderr)
        return 1

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    asset_cases = manifest.get("asset_ir_cases", [])
    if not asset_cases:
        print("ERROR: No asset_ir_cases defined in manifest.json", file=sys.stderr)
        return 1

    probes: List[Tuple[str, bool, str]] = []
    for case in asset_cases:
        name = case["name"]
        ir_file = base_dir / case["ir_file"]
        ir_data = json.loads(ir_file.read_text(encoding="utf-8"))
        code_scan = None
        if case.get("code_scan_file"):
            code_scan = json.loads((base_dir / case["code_scan_file"]).read_text(encoding="utf-8"))
        rep = evaluate_asset_ir(ir_data, code_scan=code_scan)
        actual_by_rule = rep["by_rule"]
        kind = case["kind"]
        if kind in ("compliant", "exempt"):
            ok = len(rep["findings"]) == 0
            detail = "0 findings" if ok else f"UNEXPECTED: {rep['findings']}"
        else:
            expected_rules: Dict[str, int] = case.get("expected_rules", {})
            missing = []
            for rid, min_cnt in expected_rules.items():
                got = actual_by_rule.get(rid, 0)
                if got < min_cnt:
                    missing.append(f"{rid}(got={got}<{min_cnt})")
            unexpected = [rid for rid in actual_by_rule if rid not in expected_rules]
            ok = (not missing) and (not unexpected)
            detail = f"rules={actual_by_rule}" if ok else f"missing={missing} unexpected={unexpected} got={actual_by_rule}"
        probes.append((name, ok, detail))

    passed = sum(1 for _, ok, _ in probes if ok)
    for name, ok, detail in probes:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    print(f"UE_ASSET_SONAR_V6_SELFTEST={'PASS' if passed == len(probes) else 'FAIL'} ({passed}/{len(probes)})")
    return 0 if passed == len(probes) else 1


def print_summary(rep: Dict[str, Any]) -> None:
    qg = rep["quality_gate"]
    print(f"=== UE5 ASSET & BLUEPRINT/ANIMBP SONAR v{rep['schema_version']} ({rep['content_root']}) ===")
    print(f"Quality Gate : BLOCKER={qg['BLOCKER']}  CRITICAL={qg['CRITICAL']}  MAJOR={qg['MAJOR']}  MINOR={qg['MINOR']}  (Total={sum(qg.values())})")
    print("[Findings by Rule ID]")
    for rid, cnt in rep["by_rule"].items():
        print(f"  {rid:<18s} : {cnt:4d}")
    blockers = [f for f in rep["findings"] if f["severity"] in ("BLOCKER", "CRITICAL")]
    if blockers:
        print(f"\n[Top BLOCKER/CRITICAL Findings] ({len(blockers)})")
        for f in blockers[:20]:
            print(f"  [{f['severity']}][{f['rule_id']}] {f['asset']} — {f['message']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Stage 2 Pure-Python UE5 Asset & Blueprint/AnimBP Sonar Engine (v6.0)")
    parser.add_argument("--ir", default=None, help="Path to Stage-1 asset_ir.json")
    parser.add_argument("--code-scan-json", default=None, help="Optional code_scan.json for C++ <-> Cook cross-check")
    parser.add_argument("--out-json", default=None, help="Optional output JSON report")
    parser.add_argument("--samples-dir", default=None, help="Override path to Sonar samples directory")
    parser.add_argument("--self-test", action="store_true", help="Run materialized JSON IR positive/negative/exempt self-test suite")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test(pathlib.Path(args.samples_dir) if args.samples_dir else None)

    if not args.ir:
        parser.error("--ir is required unless --self-test is set")

    ir = json.loads(pathlib.Path(args.ir).read_text(encoding="utf-8"))
    code_scan = json.loads(pathlib.Path(args.code_scan_json).read_text(encoding="utf-8")) if args.code_scan_json else None
    rep = evaluate_asset_ir(ir, code_scan=code_scan)
    print_summary(rep)
    if args.out_json:
        out_p = pathlib.Path(args.out_json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nJSON report written to: {out_p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
