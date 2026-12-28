"""Stage 1: Read-only UE5 Multi-Asset + Blueprint/AnimBP Graph IR Decoder (v6.0 — Zero rule logic).

Decodes binary UE5 .uasset/.umap/Config assets into a clean, human-readable,
git-diffable JSON Intermediate Representation (`asset_ir.json`, schema v6.0.0) covering:
  - Blueprints (Actor, Component, GameplayAbility, GameplayEffect, GameplayCue, AnimNotify, WidgetBlueprint)
    WITH deep T3D Graph IR (active ReceiveTick, K2Node calls, concrete Character casts, blocking loads,
    PlayAnimMontage calls, SetInputMode calls, raw UButton vs CommonButtonBase usage)
  - AnimLayerInterfaces (ALI_*) & AnimBlueprints (HostMain / LinkedLayer / Standalone / Template)
    WITH deep AnimGraph T3D IR (ImplementedInterfaces, LinkedAnimLayer nodes, Inertialization, DefaultSlot,
    PropertyAccess, StateMachine, active BlueprintUpdateAnimation logic, AnimNode C++ bind functions,
    TargetSkeleton + CompatibleSkeletons, MultiThreadedAnimationUpdate, WarnAboutBlueprintUsage)
  - Materials & MaterialInstances & MaterialFunctions
  - VFX (NiagaraSystem, ParticleSystem, data-driven *VFX*DataAsset)
  - Textures (Dimensions, Po2, sRGB, Streaming, Compression, LODGroup, MipGen)
  - AnimMontages & AnimSequences + embedded AnimNotify / AnimNotifyState + UAnimMetaData
  - DataTables (RowStruct, RowCount) & DataAssets (StateTree, CAS, IMC, Definitions)
  - Audio (SoundWave / SoundCue / MetaSoundSource)
  - Cook & AssetRegistry Reference Graph (Redirectors, MapsToCook, INI refs, Zero-Ref packages)

Rule evaluation is strictly decoupled into Stage 2 (`ue_asset_sonar_scan.py`),
enabling 0.1s pure-Python JSON positive/negative/exempt self-testing with zero UE Editor dependency.

Usage:
  UnrealEditor-Cmd.exe <Project>.uproject -ExecutePythonScript=<ABS_PATH> -unattended -NullRHI -NoSound -NoSplash -NoP4

Env vars:
  AUDIT_CONTENT_ROOT=/Game           (default: /Game; excludes Developers/Collections/Python)
  ASSET_IR_OUT=<path/asset_ir.json>  (required output path)
  ASSET_IR_DECODE_GRAPHS=1           (default: 1; set 0 to skip T3D graph decode for ultra-fast metadata only)
"""
from __future__ import annotations

import collections
import json
import os
import re
import tempfile
import unreal as ue

EAL = ue.EditorAssetLibrary
AL = ue.AnimationLibrary

EXCLUDED_ROOT_PREFIXES = ("/Game/Developers/", "/Game/Collections/", "/Game/Python/")


def safe_prop(obj, name, default=None):
    try:
        return obj.get_editor_property(name)
    except Exception:
        return default


def safe_enum(val) -> str:
    if val is None:
        return ""
    s = str(val)
    if "." in s:
        s = s.split(".")[-1]
    if ":" in s:
        s = s.split(":")[0]
    return s.strip("<>'\" ")


def safe_obj_path(obj) -> str:
    if obj is None:
        return ""
    try:
        return str(obj.get_path_name())
    except Exception:
        return str(obj)[:160]


def safe_tag(asset_data, key: str) -> str:
    try:
        v = asset_data.get_tag_value(key)
        return str(v) if v is not None else ""
    except Exception:
        return ""


def parse_implemented_interfaces_tag(tag_str: str) -> list[str]:
    if not tag_str:
        return []
    hits = re.findall(r"Interface=\"[^\"]*?'([^']+)'\"", tag_str)
    if not hits:
        hits = re.findall(r"(/Game/[A-Za-z0-9_/\-\.]+|/Script/[A-Za-z0-9_/\-\.]+)", tag_str)
    out = []
    for h in hits:
        pkg = h.split(".")[0]
        if pkg not in out:
            out.append(pkg)
    return out


def export_asset_t3d_text(obj, tmp_dir: str, safe_name: str) -> str:
    """Read-only T3D text export via UE5 AssetExportTask (handles UTF-16 LE automatically)."""
    if obj is None:
        return ""
    out_file = os.path.join(tmp_dir, f"{safe_name}.t3d")
    try:
        task = ue.AssetExportTask()
        task.object = obj
        task.filename = out_file
        task.automated = True
        task.prompt = False
        task.replace_identical = True
        ok = ue.Exporter.run_asset_export_task(task)
        if not ok or not os.path.isfile(out_file):
            return ""
        with open(out_file, "rb") as fh:
            raw = fh.read()
        try:
            os.remove(out_file)
        except OSError:
            pass
        if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
            return raw.decode("utf-16", errors="ignore")
        if b"\x00" in raw[:200]:
            return raw.decode("utf-16-le", errors="ignore")
        return raw.decode("utf-8", errors="ignore")
    except Exception:
        return ""


def _extract_k2node_blocks(t3d: str, event_name: str) -> list[str]:
    """Extract Begin Object ... End Object blocks matching a K2Node_Event MemberName."""
    blocks = []
    # Find K2Node_Event definition bodies containing MemberName="<event_name>"
    for m in re.finditer(r'Begin Object Name="K2Node_Event_\d+"[^\n]*\n(.*?)End Object', t3d, re.S):
        body = m.group(1)
        if f'MemberName="{event_name}"' in body:
            blocks.append(body)
    return blocks


def _is_k2_event_active(event_body: str) -> bool:
    if "EnabledState=Disabled" in event_body:
        return False
    # Event is active if its exec output pin ("then") is LinkedTo something
    return bool(re.search(r'PinName="then"[^\n]*LinkedTo=\([^\)]+\)', event_body))


def decode_blueprint_graph_t3d(t3d: str) -> dict:
    """Parse read-only T3D Blueprint text into structured Blueprint Graph IR."""
    if not t3d:
        return {"decoded": False}

    tick_blocks = _extract_k2node_blocks(t3d, "ReceiveTick")
    active_tick = any(_is_k2_event_active(b) for b in tick_blocks)

    called_funcs = sorted(set(re.findall(r'FunctionReference=\([^\)]*MemberName="([^"]+)"', t3d)))
    event_nodes = len(re.findall(r'Begin Object Class=/Script/BlueprintGraph\.K2Node_', t3d))

    # Dynamic casts to concrete Character subclasses (excluding base engine Character)
    cast_targets = []
    for m in re.finditer(r'TargetType="[^"]*\'([^\']+)\'"', t3d):
        tgt = m.group(1)
        short = tgt.split(".")[-1]
        if ("Character" in short) and short not in ("Character", "ACharacter") and short not in cast_targets:
            cast_targets.append(short)

    calls_get_all = any(fn in called_funcs for fn in ("GetAllActorsOfClass", "GetAllActorsWithInterface", "GetAllActorsWithTag"))
    calls_load_blocking = any(fn in called_funcs for fn in ("LoadAsset_Blocking", "LoadClassAsset_Blocking", "TryLoad"))
    calls_play_montage = any(fn in called_funcs for fn in ("PlayAnimMontage", "Montage_Play"))
    calls_set_input_mode = any(fn in called_funcs for fn in ("SetInputMode_UIOnly", "SetInputMode_UIOnlyEx", "SetInputMode_GameOnly", "SetInputMode_GameAndUI", "SetInputMode_GameAndUIEx"))
    calls_delay_in_tick = active_tick and ("Delay" in called_funcs or "RetriggerableDelay" in called_funcs)

    raw_umg_buttons = len(re.findall(r"Begin Object Class=/Script/UMG\.Button\b", t3d))
    common_buttons = len(re.findall(r"CommonButtonBase|[A-Za-z_]\w*CommonButton", t3d))

    return {
        "decoded": True,
        "active_event_tick": active_tick,
        "event_graph_node_count": event_nodes,
        "calls_get_all_actors": calls_get_all,
        "calls_load_asset_blocking": calls_load_blocking,
        "calls_play_anim_montage": calls_play_montage,
        "calls_set_input_mode": calls_set_input_mode,
        "calls_delay_in_tick": calls_delay_in_tick,
        "casts_to_concrete_character": cast_targets,
        "raw_umg_button_count": raw_umg_buttons,
        "common_button_count": common_buttons,
        "called_functions": called_funcs[:40],
    }


def decode_anim_blueprint_t3d(t3d: str) -> dict:
    """Parse read-only T3D AnimBlueprint text into structured AnimGraph + Linked Layer IR."""
    if not t3d:
        return {"decoded": False}

    anim_graphs = sorted(set(re.findall(r'Begin Object Class=/Script/AnimGraph\.AnimationGraph Name="([^"]+)"', t3d)))
    layer_graphs = [g for g in anim_graphs if g != "AnimGraph"]
    linked_layer_names = sorted(set(re.findall(r'Layer="([^"]+)"', t3d)))

    has_default_slot = bool(re.search(r"AnimGraphNode_Slot\b", t3d))
    has_inertialization = bool(re.search(r"AnimGraphNode_Inertialization\b|AnimGraphNode_DeadBlending\b", t3d))
    has_linked_node = bool(re.search(r"AnimGraphNode_LinkedAnimLayer\b|AnimGraphNode_LinkedAnimGraph\b", t3d))
    has_prop_access = bool(re.search(r"AnimBlueprintExtension_PropertyAccess\b", t3d))
    has_state_machine = bool(re.search(r"AnimGraphNode_StateMachine\b", t3d))

    # Inspect BlueprintUpdateAnimation event activity
    update_blocks = _extract_k2node_blocks(t3d, "BlueprintUpdateAnimation")
    active_bp_update = any(_is_k2_event_active(b) for b in update_blocks)

    # Extract user EventGraph section only (exclude compiler-generated EvaluateGraphExposedInputs_*)
    ev_graph_match = re.search(r'Begin Object Name="EventGraph"[^\n]*\n(.*?)\n   End Object', t3d, re.S)
    ev_txt = ev_graph_match.group(1) if ev_graph_match else ""
    ev_k2_nodes = len(re.findall(r'Begin Object Name="K2Node_(?!Event_)', ev_txt))

    ev_funcs = sorted(set(re.findall(r'FunctionReference=\([^\)]*MemberName="([^"]+)"', ev_txt)))
    anim_node_funcs = sorted(
        set(
            re.findall(
                r'MemberName="((?:OnBecomeRelevant|OnUpdate|OnInitialUpdate)[A-Za-z0-9_]+)"',
                t3d,
            )
        )
    )

    cast_targets = []
    for m in re.finditer(r'TargetType="[^"]*\'([^\']+)\'"', ev_txt):
        short = m.group(1).split(".")[-1]
        if ("Character" in short) and short not in ("Character", "ACharacter") and short not in cast_targets:
            cast_targets.append(short)

    ifaces = []
    for m in re.finditer(r'ImplementedInterfaces\([^)]*\)=\([^\n]*Interface="[^\"]*\'([^\']+)\'"', t3d):
        pkg = m.group(1).split(".")[0]
        if pkg not in ifaces:
            ifaces.append(pkg)

    return {
        "decoded": True,
        "anim_graphs": anim_graphs,
        "implemented_layer_graphs": layer_graphs,
        "linked_layer_names": linked_layer_names,
        "implemented_interfaces_t3d": ifaces,
        "has_default_slot": has_default_slot,
        "has_inertialization": has_inertialization,
        "has_linked_anim_layer_node": has_linked_node,
        "has_property_access": has_prop_access,
        "has_state_machine": has_state_machine,
        "active_bp_update_animation": active_bp_update,
        "bp_update_node_count": ev_k2_nodes,
        "calls_get_all_actors": any(fn in ev_funcs for fn in ("GetAllActorsOfClass", "GetAllActorsWithInterface")),
        "calls_load_asset_blocking": any(fn in ev_funcs for fn in ("LoadAsset_Blocking", "LoadClassAsset_Blocking")),
        "casts_to_concrete_character": cast_targets,
        "anim_node_functions": anim_node_funcs[:32],
    }


def decode_notifies(anim_asset) -> list[dict]:
    out = []
    try:
        events = AL.get_animation_notify_events(anim_asset) or []
    except Exception:
        return out
    for ev in events:
        notify_obj = safe_prop(ev, "notify")
        state_obj = safe_prop(ev, "notify_state_class")
        target = notify_obj or state_obj
        is_state = state_obj is not None
        cname = target.get_class().get_name() if target else ""
        notify_name = str(safe_prop(ev, "notify_name", "") or "")
        start_t = 0.0
        dur = 0.0
        try:
            start_t = float(AL.get_anim_notify_event_trigger_time(ev))
        except Exception:
            pass
        try:
            dur = float(AL.get_anim_notify_event_duration(ev))
        except Exception:
            pass
        tick_type = safe_enum(safe_prop(ev, "montage_tick_type", ""))
        trig_ds = bool(safe_prop(ev, "trigger_on_dedicated_server", True))
        ext = None
        if target:
            ext = safe_prop(target, "b_enable_external_scheduling", None)
            if ext is None:
                ext = safe_prop(target, "enable_external_scheduling", None)
        out.append({
            "class": cname,
            "is_state": bool(is_state),
            "notify_name": notify_name,
            "start_time": round(start_t, 4),
            "duration": round(dur, 4),
            "end_time": round(start_t + dur, 4),
            "montage_tick_type": tick_type,
            "trigger_on_dedicated_server": trig_ds,
            "external_scheduling": ext,
        })
    return out


def parse_config_cook_graph(proj_dir: str) -> dict:
    cfg_dir = os.path.join(proj_dir, "Config")
    ini_text = ""
    if os.path.isdir(cfg_dir):
        for fn in sorted(os.listdir(cfg_dir)):
            if fn.endswith(".ini"):
                try:
                    with open(os.path.join(cfg_dir, fn), "r", encoding="utf-8", errors="ignore") as fh:
                        ini_text += "\n" + fh.read()
                except Exception:
                    pass
    return {
        "maps_to_cook": re.findall(r'MapsToCook=\(FilePath="([^"]+)"\)', ini_text),
        "primary_asset_types": re.findall(r'PrimaryAssetType="([^"]+)"', ini_text),
        "always_cook_dirs": re.findall(r'DirectoriesToAlwaysCook=\(Path="([^"]+)"\)', ini_text),
        "gameplay_cue_paths": [p.strip() for p in re.findall(r"GameplayCueNotifyPaths=([^\r\n]+)", ini_text)],
        "ini_refs": sorted(set(re.findall(r"/Game/[A-Za-z0-9_/\-]+", ini_text))),
    }


def collect_broken_deps(ar, pkg_name, content_root: str, all_pkg_set: set[str], ref_opts):
    deps = ar.get_dependencies(pkg_name, ref_opts) or []
    dep_strs = [str(d) for d in deps]
    broken = []
    for ds in dep_strs:
        if ds.startswith(content_root + "/") and ds not in all_pkg_set and not EAL.does_asset_exist(ds):
            broken.append(ds)
    return dep_strs, broken


def main() -> None:
    content_root = os.environ.get("AUDIT_CONTENT_ROOT", "/Game").rstrip("/") or "/Game"
    out_path = os.environ.get("ASSET_IR_OUT", "")
    decode_graphs = os.environ.get("ASSET_IR_DECODE_GRAPHS", "1") != "0"
    proj_dir = ue.Paths.project_dir()

    ar = ue.AssetRegistryHelpers.get_asset_registry()
    raw_assets = ar.get_assets(ue.ARFilter(package_paths=[content_root], recursive_paths=True))
    all_assets = [
        a for a in raw_assets
        if not any(str(a.package_name).startswith(pref) for pref in EXCLUDED_ROOT_PREFIXES)
    ]

    ref_opts = ue.AssetRegistryDependencyOptions(
        include_soft_package_references=True,
        include_hard_package_references=True,
        include_searchable_names=False,
        include_soft_management_references=True,
        include_hard_management_references=True,
    )

    all_pkg_set = {str(a.package_name) for a in all_assets}
    class_counts = collections.Counter(str(a.asset_class_path.asset_name) for a in all_assets)

    ir = {
        "schema_version": "6.0.0",
        "content_root": content_root,
        "total_registry_entries": len(all_assets),
        "class_distribution": dict(class_counts.most_common()),
        "redirectors": [],
        "blueprints": [],
        "anim_layer_interfaces": [],
        "anim_blueprints": [],
        "materials": [],
        "vfx": [],
        "textures": [],
        "anim_montages": [],
        "anim_sequences": [],
        "data_tables": [],
        "data_assets": [],
        "audio": [],
        "cook_graph": parse_config_cook_graph(proj_dir),
    }

    skip_orphan_cls = {
        "World", "MapBuildDataRegistry",
        "BlueprintGeneratedClass", "AnimBlueprintGeneratedClass", "WidgetBlueprintGeneratedClass",
    }
    zero_ref_assets = []
    seen_pkgs = set()
    for a in all_assets:
        pkg = str(a.package_name)
        cls = str(a.asset_class_path.asset_name)
        if pkg in seen_pkgs or cls in skip_orphan_cls:
            continue
        seen_pkgs.add(pkg)
        refs = ar.get_referencers(a.package_name, ref_opts) or []
        if not refs:
            zero_ref_assets.append({"pkg": pkg, "class": cls})

    ir["cook_graph"]["existing_packages"] = sorted(all_pkg_set)
    ir["cook_graph"]["zero_referencer_assets"] = zero_ref_assets

    with tempfile.TemporaryDirectory(prefix="ue_asset_ir_t3d_") as tmp_dir:
        for idx, a in enumerate(all_assets):
            cls = str(a.asset_class_path.asset_name)
            pkg = str(a.package_name)
            name = str(a.asset_name)

            if cls == "ObjectRedirector":
                ir["redirectors"].append(pkg)
                continue

            if cls in ("BlueprintGeneratedClass", "AnimBlueprintGeneratedClass", "WidgetBlueprintGeneratedClass"):
                continue

            # 1. Blueprints & WidgetBlueprints
            if cls in ("Blueprint", "WidgetBlueprint"):
                parent_cls = safe_tag(a, "ParentClass")
                native_parent = safe_tag(a, "NativeParentClass")
                bp_type = safe_tag(a, "BlueprintType")
                ifaces = parse_implemented_interfaces_tag(safe_tag(a, "ImplementedInterfaces"))
                deps, broken = collect_broken_deps(ar, a.package_name, content_root, all_pkg_set, ref_opts)

                cat = "Widget" if cls == "WidgetBlueprint" else "Object"
                if name.startswith("GA_") or "GameplayAbility" in parent_cls or "GameplayAbility" in native_parent:
                    cat = "GameplayAbility"
                elif name.startswith("GE_") or "GameplayEffect" in parent_cls or "GameplayEffect" in native_parent:
                    cat = "GameplayEffect"
                elif name.startswith("GCN_") or "GameplayCueNotify" in parent_cls or "GameplayCueNotify" in native_parent:
                    cat = "GameplayCue"
                elif "AnimNotifyState" in parent_cls or "AnimNotify" in parent_cls:
                    cat = "AnimNotify"
                elif "ActorComponent" in parent_cls or "SceneComponent" in parent_cls:
                    cat = "Component"
                elif any(tok in parent_cls or tok in native_parent for tok in ("Actor", "Pawn", "Character", "Projectile")):
                    cat = "Actor"

                rec = {
                    "pkg": pkg,
                    "name": name,
                    "asset_class": cls,
                    "category": cat,
                    "parent_class": parent_cls,
                    "native_parent_class": native_parent,
                    "blueprint_type": bp_type,
                    "implemented_interfaces": ifaces,
                    "dependencies_count": len(deps),
                    "broken_deps": broken,
                    "graph": {"decoded": False},
                }

                bp_obj = EAL.load_asset(pkg) if decode_graphs else None
                if decode_graphs and bp_obj is not None:
                    t3d = export_asset_t3d_text(bp_obj, tmp_dir, f"bp_{idx}")
                    rec["graph"] = decode_blueprint_graph_t3d(t3d)

                if cls == "WidgetBlueprint":
                    rec["depends_on_common_ui"] = any("CommonUI" in d for d in deps)
                    rec["depends_on_raw_umg"] = any("/Script/UMG" in d for d in deps)
                else:
                    gc = EAL.load_blueprint_class(pkg)
                    cdo = ue.get_default_object(gc) if gc else None
                    if cdo is not None:
                        if cat == "GameplayAbility":
                            rec["ga"] = {
                                "net_execution_policy": safe_enum(safe_prop(cdo, "net_execution_policy", "")),
                                "net_security_policy": safe_enum(safe_prop(cdo, "net_security_policy", "")),
                                "replication_policy": safe_enum(safe_prop(cdo, "replication_policy", "")),
                                "instancing_policy": safe_enum(safe_prop(cdo, "instancing_policy", "")),
                                "has_followup_or_landing_montage": bool(
                                    safe_prop(cdo, "followup_montage") or safe_prop(cdo, "landing_montage")
                                ),
                            }
                        elif cat == "GameplayEffect" and isinstance(cdo, ue.GameplayEffect):
                            dur_pol = safe_enum(safe_prop(cdo, "duration_policy", ""))
                            period_prop = safe_prop(cdo, "period")
                            period_val = 0.0
                            if period_prop is not None:
                                m = re.search(r"Value=([0-9.eE+-]+)", period_prop.export_text())
                                if m:
                                    period_val = float(m.group(1))
                            ge_comps = list(safe_prop(cdo, "ge_components", []) or [])
                            comp_names = [c.get_class().get_name() for c in ge_comps if c]
                            add_fx_count = 0
                            asset_tags_txt = ""
                            target_tags_txt = ""
                            for c in ge_comps:
                                if not c:
                                    continue
                                cn = c.get_class().get_name()
                                if cn == "AdditionalEffectsGameplayEffectComponent":
                                    add_fx_count += len(list(safe_prop(c, "on_application_gameplay_effects", []) or []))
                                elif cn == "AssetTagsGameplayEffectComponent":
                                    try:
                                        asset_tags_txt += str(c.get_editor_property("inheritable_asset_tags").export_text())
                                    except Exception:
                                        pass
                                elif cn == "TargetTagsGameplayEffectComponent":
                                    try:
                                        target_tags_txt += str(c.get_editor_property("inheritable_granted_tags_container").export_text())
                                    except Exception:
                                        pass
                            mods = list(safe_prop(cdo, "modifiers", []) or [])
                            execs = list(safe_prop(cdo, "executions", []) or [])
                            cues = list(safe_prop(cdo, "gameplay_cues", []) or [])
                            rec["ge"] = {
                                "duration_policy": dur_pol,
                                "period": period_val,
                                "modifiers_count": len(mods),
                                "executions": [str(e)[:120] for e in execs],
                                "ge_components": comp_names,
                                "additional_effects_count": add_fx_count,
                                "cues_count": len(cues),
                                "asset_tags_text": asset_tags_txt[:300],
                                "target_tags_text": target_tags_txt[:300],
                            }
                        elif cat == "GameplayCue":
                            rec["gc"] = {
                                "auto_destroy_on_remove": bool(safe_prop(cdo, "auto_destroy_on_remove", False)),
                                "is_actor_cue": "Actor" in native_parent or "Looping" in native_parent,
                            }
                        elif cat == "Actor":
                            pat = safe_prop(cdo, "primary_actor_tick", None)
                            can_tick = bool(safe_prop(pat, "can_ever_tick", False)) if pat is not None else False
                            start_tick = bool(safe_prop(pat, "start_with_tick_enabled", False)) if pat is not None else False
                            rec["actor"] = {
                                "can_ever_tick": can_tick,
                                "start_with_tick_enabled": start_tick,
                                "replicates": bool(safe_prop(cdo, "replicates", False)),
                                "always_relevant": bool(safe_prop(cdo, "always_relevant", False)),
                            }
                ir["blueprints"].append(rec)
                continue

            # 2. AnimBlueprints & AnimLayerInterfaces (ALI_*)
            if cls == "AnimBlueprint":
                deps, broken = collect_broken_deps(ar, a.package_name, content_root, all_pkg_set, ref_opts)
                abp = EAL.load_asset(pkg)
                parent_cls = safe_tag(a, "ParentClass")
                native_parent = safe_tag(a, "NativeParentClass")
                bp_type = safe_tag(a, "BlueprintType")
                is_interface = (bp_type == "BPTYPE_Interface") or ("AnimLayerInterface" in parent_cls) or ("AnimLayerInterface" in native_parent)

                t3d = export_asset_t3d_text(abp, tmp_dir, f"abp_{idx}") if (decode_graphs and abp is not None) else ""
                graph_ir = decode_anim_blueprint_t3d(t3d)

                if is_interface:
                    ir["anim_layer_interfaces"].append({
                        "pkg": pkg,
                        "name": name,
                        "declared_layers": graph_ir.get("implemented_layer_graphs", []),
                        "dependencies_count": len(deps),
                        "broken_deps": broken,
                    })
                    continue

                skel = safe_prop(abp, "target_skeleton", None) if abp else None
                skel_path = safe_obj_path(skel) or safe_tag(a, "TargetSkeleton")
                compat_skels = []
                if skel is not None:
                    for cs in list(safe_prop(skel, "compatible_skeletons", []) or []):
                        p_str = safe_obj_path(cs)
                        if p_str:
                            compat_skels.append(p_str)
                is_tmpl = bool(safe_prop(abp, "is_template", False)) if abp else False
                ifaces_tag = parse_implemented_interfaces_tag(safe_tag(a, "ImplementedInterfaces"))
                ifaces_t3d = graph_ir.get("implemented_interfaces_t3d", [])
                merged_ifaces = sorted(set(ifaces_tag + ifaces_t3d))

                role = "Standalone"
                if is_tmpl:
                    role = "Template"
                elif "Layer" in name or "LayerAnimInstance" in parent_cls or "LayerAnimInstance" in native_parent:
                    role = "LinkedLayer"
                elif graph_ir.get("has_linked_anim_layer_node") or graph_ir.get("has_default_slot"):
                    role = "HostMain"

                ir["anim_blueprints"].append({
                    "pkg": pkg,
                    "name": name,
                    "role": role,
                    "parent_class": parent_cls,
                    "native_parent_class": native_parent,
                    "blueprint_type": bp_type,
                    "is_template": is_tmpl,
                    "target_skeleton": skel_path,
                    "skeleton_missing": (not is_tmpl) and (skel is None) and not bool(safe_tag(a, "TargetSkeleton")),
                    "compatible_skeletons": compat_skels,
                    "use_multi_threaded_update": bool(safe_prop(abp, "use_multi_threaded_animation_update", False)) if abp else False,
                    "warn_about_blueprint_usage": bool(safe_prop(abp, "warn_about_blueprint_usage", False)) if abp else False,
                    "implemented_interfaces": merged_ifaces,
                    "linked_layer_names": graph_ir.get("linked_layer_names", []),
                    "implemented_layer_graphs": graph_ir.get("implemented_layer_graphs", []),
                    "graph": {
                        "decoded": graph_ir.get("decoded", False),
                        "has_default_slot": graph_ir.get("has_default_slot", False),
                        "has_inertialization": graph_ir.get("has_inertialization", False),
                        "has_linked_anim_layer_node": graph_ir.get("has_linked_anim_layer_node", False),
                        "has_property_access": graph_ir.get("has_property_access", False),
                        "has_state_machine": graph_ir.get("has_state_machine", False),
                        "active_bp_update_animation": graph_ir.get("active_bp_update_animation", False),
                        "bp_update_node_count": graph_ir.get("bp_update_node_count", 0),
                        "calls_get_all_actors": graph_ir.get("calls_get_all_actors", False),
                        "calls_load_asset_blocking": graph_ir.get("calls_load_asset_blocking", False),
                        "casts_to_concrete_character": graph_ir.get("casts_to_concrete_character", []),
                        "anim_node_functions": graph_ir.get("anim_node_functions", []),
                    },
                    "dependencies_count": len(deps),
                    "broken_deps": broken,
                })
                continue

            # 3. Materials, MaterialInstances, MaterialFunctions
            if cls == "Material":
                deps, broken = collect_broken_deps(ar, a.package_name, content_root, all_pkg_set, ref_opts)
                mat = EAL.load_asset(pkg)
                ir["materials"].append({
                    "pkg": pkg,
                    "kind": "Material",
                    "material_domain": safe_enum(safe_prop(mat, "material_domain", "")) if mat else "",
                    "blend_mode": safe_enum(safe_prop(mat, "blend_mode", "")) if mat else "",
                    "shading_model": safe_enum(safe_prop(mat, "shading_model", "")) if mat else "",
                    "two_sided": bool(safe_prop(mat, "two_sided", False)) if mat else False,
                    "used_with_skeletal_mesh": bool(safe_prop(mat, "used_with_skeletal_mesh", False)) if mat else False,
                    "broken_deps": broken,
                })
                continue

            if cls == "MaterialInstanceConstant":
                deps, broken = collect_broken_deps(ar, a.package_name, content_root, all_pkg_set, ref_opts)
                mi = EAL.load_asset(pkg)
                par = safe_prop(mi, "parent", None) if mi else None
                ir["materials"].append({
                    "pkg": pkg,
                    "kind": "MaterialInstanceConstant",
                    "parent": safe_obj_path(par),
                    "parent_missing": par is None,
                    "scalar_params_count": len(list(safe_prop(mi, "scalar_parameter_values", []) or [])) if mi else 0,
                    "vector_params_count": len(list(safe_prop(mi, "vector_parameter_values", []) or [])) if mi else 0,
                    "texture_params_count": len(list(safe_prop(mi, "texture_parameter_values", []) or [])) if mi else 0,
                    "broken_deps": broken,
                })
                continue

            # 4. VFX (NiagaraSystem / ParticleSystem / *VFX*DataAsset)
            if cls in ("NiagaraSystem", "ParticleSystem") or ("VFX" in cls and "DataAsset" in cls):
                deps, broken = collect_broken_deps(ar, a.package_name, content_root, all_pkg_set, ref_opts)
                obj = EAL.load_asset(pkg)
                rec = {"pkg": pkg, "kind": cls, "broken_deps": broken, "game_dependencies": [d for d in deps if d.startswith("/Game/")]}
                if cls == "NiagaraSystem" and obj is not None:
                    et = safe_prop(obj, "effect_type", None)
                    rec["niagara"] = {
                        "has_effect_type": et is not None,
                        "effect_type": safe_obj_path(et),
                        "warmup_time": round(float(safe_prop(obj, "warmup_time", 0.0) or 0.0), 3),
                        "fixed_bounds_set": bool(safe_prop(obj, "fixed_bounds_set", False)),
                    }
                elif "VFX" in cls and "DataAsset" in cls and obj is not None:
                    layers = list(safe_prop(obj, "layers", []) or [])
                    skel_layers = list(safe_prop(obj, "skeletal_layers", []) or [])
                    trails = list(safe_prop(obj, "ribbon_trails", []) or [])
                    is_ctrl = any(
                        bool(safe_prop(obj, flag, False))
                        for flag in (
                            "b_enable_pose_trail", "enable_pose_trail",
                            "b_enable_alter_image_glow", "enable_alter_image_glow",
                            "b_trigger_camera_quake", "trigger_camera_quake",
                        )
                    )
                    rec["vfx_preset"] = {
                        "layers_count": len(layers),
                        "skeletal_layers_count": len(skel_layers),
                        "ribbon_trails_count": len(trails),
                        "is_control_preset": is_ctrl,
                    }
                ir["vfx"].append(rec)
                continue

            # 5. Textures
            if cls == "Texture2D":
                tex = EAL.load_asset(pkg)
                if tex is not None:
                    sx = int(tex.blueprint_get_size_x())
                    sy = int(tex.blueprint_get_size_y())
                    is_pow2 = (sx > 0 and (sx & (sx - 1)) == 0) and (sy > 0 and (sy & (sy - 1)) == 0)
                    ir["textures"].append({
                        "pkg": pkg,
                        "width": sx,
                        "height": sy,
                        "is_pow2": is_pow2,
                        "srgb": bool(safe_prop(tex, "srgb", True)),
                        "never_stream": bool(safe_prop(tex, "never_stream", False)),
                        "compression": safe_enum(safe_prop(tex, "compression_settings", "")),
                        "lod_group": safe_enum(safe_prop(tex, "lod_group", "")),
                        "mip_gen": safe_enum(safe_prop(tex, "mip_gen_settings", "")),
                    })
                continue

            # 6. AnimMontages & AnimSequences
            if cls == "AnimMontage":
                am = EAL.load_asset(pkg)
                if am is not None:
                    skel = am.get_skeleton() if hasattr(am, "get_skeleton") else safe_prop(am, "skeleton", None)
                    meta_classes = [m.get_class().get_name() for m in (am.get_meta_data() or []) if m] if hasattr(am, "get_meta_data") else []
                    ir["anim_montages"].append({
                        "pkg": pkg,
                        "play_length": round(float(am.get_play_length()), 4),
                        "skeleton": safe_obj_path(skel),
                        "skeleton_missing": skel is None,
                        "enable_auto_blend_out": bool(safe_prop(am, "enable_auto_blend_out", True)),
                        "blend_out_trigger_time": round(float(safe_prop(am, "blend_out_trigger_time", -1.0) or -1.0), 4),
                        "meta_data_classes": meta_classes,
                        "notifies": decode_notifies(am),
                    })
                continue

            if cls == "AnimSequence":
                seq = EAL.load_asset(pkg)
                if seq is not None:
                    skel = seq.get_skeleton() if hasattr(seq, "get_skeleton") else safe_prop(seq, "skeleton", None)
                    num_frames = 0
                    try:
                        num_frames = int(AL.get_num_frames(seq))
                    except Exception:
                        pass
                    play_len = round(float(seq.get_play_length()), 4)
                    ir["anim_sequences"].append({
                        "pkg": pkg,
                        "play_length": play_len,
                        "num_frames": num_frames,
                        "effective_fps": round(num_frames / play_len, 2) if play_len > 0.001 else 0.0,
                        "skeleton": safe_obj_path(skel),
                        "skeleton_missing": skel is None,
                        "enable_root_motion": bool(safe_prop(seq, "enable_root_motion", False)),
                        "notifies": decode_notifies(seq),
                    })
                continue

            # 7. DataTables & DataAssets
            if cls == "DataTable":
                deps, broken = collect_broken_deps(ar, a.package_name, content_root, all_pkg_set, ref_opts)
                dt = EAL.load_asset(pkg)
                rs = safe_prop(dt, "row_struct", None) if dt else None
                row_names = []
                if dt is not None:
                    try:
                        row_names = [str(r) for r in ue.DataTableFunctionLibrary.get_data_table_row_names(dt)]
                    except Exception:
                        pass
                ir["data_tables"].append({
                    "pkg": pkg,
                    "row_struct": safe_obj_path(rs),
                    "row_struct_missing": rs is None,
                    "row_count": len(row_names),
                    "broken_deps": broken,
                })
                continue

            if "DataAsset" in cls or cls in ("StateTree", "ContextualAnimSceneAsset", "InputMappingContext", "InputAction"):
                deps, broken = collect_broken_deps(ar, a.package_name, content_root, all_pkg_set, ref_opts)
                ir["data_assets"].append({
                    "pkg": pkg,
                    "kind": cls,
                    "dependencies_count": len(deps),
                    "broken_deps": broken,
                })
                continue

            # 8. Audio
            if cls in ("SoundWave", "SoundCue", "MetaSoundSource"):
                deps, broken = collect_broken_deps(ar, a.package_name, content_root, all_pkg_set, ref_opts)
                snd = EAL.load_asset(pkg)
                if snd is not None:
                    sc = safe_prop(snd, "sound_class_object", None)
                    att = safe_prop(snd, "attenuation_settings", None)
                    conc = list(safe_prop(snd, "concurrency_set", []) or [])
                    ir["audio"].append({
                        "pkg": pkg,
                        "kind": cls,
                        "duration": round(float(safe_prop(snd, "duration", 0.0) or 0.0), 3),
                        "has_sound_class": sc is not None,
                        "has_attenuation": att is not None,
                        "concurrency_count": len(conc),
                        "broken_deps": broken,
                    })

    if not out_path:
        raise RuntimeError("ASSET_IR_OUT env var is required")
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(ir, fh, ensure_ascii=False, indent=2)
    ue.log(
        f"[AssetIR v6.0] Exported {out_path}: "
        f"bp={len(ir['blueprints'])} ali={len(ir['anim_layer_interfaces'])} abp={len(ir['anim_blueprints'])} "
        f"mat={len(ir['materials'])} vfx={len(ir['vfx'])} tex={len(ir['textures'])} "
        f"am={len(ir['anim_montages'])} seq={len(ir['anim_sequences'])} dt={len(ir['data_tables'])} "
        f"da={len(ir['data_assets'])} aud={len(ir['audio'])} redir={len(ir['redirectors'])}"
    )


if __name__ == "__main__":
    main()
