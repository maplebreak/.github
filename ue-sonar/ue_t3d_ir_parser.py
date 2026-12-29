#!/usr/bin/env python3
"""Pure-Python Read-Only T3D -> JSON IR Parser for UE5 Blueprints, AnimBlueprints & Materials (v6.1).

Zero UE Editor dependency: imported both by Stage 1 (`ue_asset_ir_export.py` inside UnrealEditor-Cmd)
and by Stage 2 (`ue_asset_sonar_scan.py --self-test`) so raw `.t3d` text parsing itself is directly
unit-tested on materialized golden `.t3d` fixtures in CI without launching Unreal Engine.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List


def extract_named_object_block(t3d: str, object_name: str) -> str:
    """Extract the complete nested Begin Object ... End Object body for a named T3D object using depth tracking."""
    pat = re.compile(rf'Begin Object(?: Class=[^\s]+)? Name="{re.escape(object_name)}"[^\n]*')
    m = pat.search(t3d)
    if not m:
        return ""
    lines = t3d[m.start() :].splitlines()
    depth = 0
    body_lines: List[str] = []
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("Begin Object"):
            depth += 1
            if idx > 0:
                body_lines.append(line)
        elif stripped == "End Object":
            depth -= 1
            if depth <= 0:
                break
            body_lines.append(line)
        else:
            body_lines.append(line)
    return "\n".join(body_lines)


def extract_k2node_blocks(t3d: str, event_name: str) -> List[str]:
    """Extract Begin Object ... End Object blocks matching a K2Node_Event MemberName."""
    blocks: List[str] = []
    for m in re.finditer(r'Begin Object(?: Class=[^\s]+)? Name="K2Node_Event_\d+"[^\n]*\n(.*?)End Object', t3d, re.S):
        body = m.group(1)
        if f'MemberName="{event_name}"' in body:
            blocks.append(body)
    return blocks


def is_k2_event_active(event_body: str) -> bool:
    if "EnabledState=Disabled" in event_body:
        return False
    # Event is active if its exec output pin ("then") is LinkedTo something
    return bool(re.search(r'PinName="then"[^\n]*LinkedTo=\([^\)]+\)', event_body))


def decode_blueprint_graph_t3d(t3d: str) -> Dict[str, Any]:
    """Parse read-only T3D Blueprint text into structured Blueprint Graph IR."""
    if not t3d:
        return {"decoded": False}

    tick_blocks = extract_k2node_blocks(t3d, "ReceiveTick")
    active_tick = any(is_k2_event_active(b) for b in tick_blocks)

    called_funcs = sorted(set(re.findall(r'FunctionReference=\([^\)]*MemberName="([^"]+)"', t3d)))
    event_nodes = len(re.findall(r'Begin Object Class=/Script/BlueprintGraph\.K2Node_', t3d))

    # Dynamic casts to concrete Character subclasses (excluding base engine Character)
    cast_targets: List[str] = []
    for m in re.finditer(r'TargetType="[^"]*\'([^\']+)\'"', t3d):
        tgt = m.group(1)
        short = tgt.split(".")[-1]
        if ("Character" in short) and short not in ("Character", "ACharacter") and short not in cast_targets:
            cast_targets.append(short)

    calls_get_all = any(
        fn in called_funcs for fn in ("GetAllActorsOfClass", "GetAllActorsWithInterface", "GetAllActorsWithTag")
    )
    calls_load_blocking = any(
        fn in called_funcs for fn in ("LoadAsset_Blocking", "LoadClassAsset_Blocking", "TryLoad")
    )
    calls_play_montage = any(fn in called_funcs for fn in ("PlayAnimMontage", "Montage_Play"))
    calls_set_input_mode = any(
        fn in called_funcs
        for fn in (
            "SetInputMode_UIOnly",
            "SetInputMode_UIOnlyEx",
            "SetInputMode_GameOnly",
            "SetInputMode_GameAndUI",
            "SetInputMode_GameAndUIEx",
        )
    )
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


def decode_anim_blueprint_t3d(t3d: str) -> Dict[str, Any]:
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
    update_blocks = extract_k2node_blocks(t3d, "BlueprintUpdateAnimation")
    active_bp_update = any(is_k2_event_active(b) for b in update_blocks)

    # Extract full user EventGraph section via balanced depth tracking (excludes EvaluateGraphExposedInputs_*)
    ev_txt = extract_named_object_block(t3d, "EventGraph")
    ev_k2_nodes = len(re.findall(r'Begin Object(?: Class=[^\s]+)? Name="K2Node_(?!Event_)', ev_txt))

    ev_funcs = sorted(set(re.findall(r'FunctionReference=\([^\)]*MemberName="([^"]+)"', ev_txt)))
    anim_node_funcs = sorted(
        set(
            re.findall(
                r'MemberName="((?:OnBecomeRelevant|OnUpdate|OnInitialUpdate)[A-Za-z0-9_]+)"',
                t3d,
            )
        )
    )

    cast_targets: List[str] = []
    for m in re.finditer(r'TargetType="[^"]*\'([^\']+)\'"', ev_txt):
        short = m.group(1).split(".")[-1]
        if ("Character" in short) and short not in ("Character", "ACharacter") and short not in cast_targets:
            cast_targets.append(short)

    ifaces: List[str] = []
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


def decode_material_t3d(t3d: str) -> Dict[str, Any]:
    """Parse read-only T3D Material text for shader permutation, sampler & inline HLSL governance (UE-RENDER).

    Deduplicates StaticSwitchParameter nodes by unique ParameterName (same switch name reused across
    multiple material pins only adds 1 permutation bit) and deduplicates TextureSample nodes by distinct
    texture source (multi-tap RGSS/bloom reads against one TextureObjectParameter share 1 hardware texture).
    """
    if not t3d:
        return {"decoded": False}

    # If UE5 exported Material.ExpressionCollection, restrict counting to live expression nodes
    m_ec = re.search(r"ExpressionCollection=\(Expressions=\(([^)]*)\)\)", t3d)
    live_names: Optional[set] = None
    if m_ec:
        parsed_live = set(re.findall(r":([A-Za-z0-9_]+)'", m_ec.group(1)))
        if parsed_live:
            live_names = parsed_live

    def _find_prop_body(obj_name: str) -> str:
        blocks = list(
            re.finditer(
                rf'Begin Object(?: Class=[^\s]+)? Name="{re.escape(obj_name)}"[^\n]*\n(.*?)End Object',
                t3d,
                re.S,
            )
        )
        return blocks[-1].group(1) if blocks else ""

    # 1. Unique StaticSwitchParameters (true shader permutation exponent)
    sw_keys: set = set()
    for m in re.finditer(
        r'Begin Object Class=/Script/Engine\.MaterialExpressionStaticSwitchParameter\s+Name="([^"]+)"',
        t3d,
    ):
        node_name = m.group(1)
        if live_names is not None and node_name not in live_names:
            continue
        body = _find_prop_body(node_name)
        pm = re.search(r'ParameterName="([^"]+)"', body)
        sw_keys.add(pm.group(1) if pm else node_name)
    static_switches = len(sw_keys)

    # 2. Distinct TextureObjectParameter names (so multi-tap reads against one RT/TextureObject count once)
    tex_obj_param_names: Dict[str, str] = {}
    for m in re.finditer(
        r'Begin Object Class=/Script/Engine\.MaterialExpressionTextureObject(?:Parameter)?\s+Name="([^"]+)"',
        t3d,
    ):
        obj_name = m.group(1)
        body = _find_prop_body(obj_name)
        pm = re.search(r'ParameterName="([^"]+)"', body)
        tm = re.search(r'Texture="([^"]+)"', body)
        tex_obj_param_names[obj_name] = (
            f"obj_param:{pm.group(1)}" if pm else (f"obj_tex:{tm.group(1)}" if tm else f"obj:{obj_name}")
        )

    # 3. Distinct hardware texture sampler sources across TextureSample* expressions
    sampler_sources: set = set()
    for m in re.finditer(
        r'Begin Object Class=/Script/Engine\.MaterialExpressionTextureSample(?:Parameter(?:2D|Cube|2DArray|SubUV)?)?\s+Name="([^"]+)"',
        t3d,
    ):
        node_name = m.group(1)
        if live_names is not None and node_name not in live_names:
            continue
        body = _find_prop_body(node_name)
        tobj = re.search(r'TextureObject=\(Expression="[^"]*:([A-Za-z0-9_]+)\'"', body)
        pname = re.search(r'ParameterName="([^"]+)"', body)
        tref = re.search(r'Texture="([^"]+)"', body)
        if tobj:
            ref_node = tobj.group(1)
            sampler_sources.add(tex_obj_param_names.get(ref_node, f"obj:{ref_node}"))
        elif pname:
            sampler_sources.add(f"param:{pname.group(1)}")
        elif tref:
            sampler_sources.add(f"tex:{tref.group(1)}")
        else:
            sampler_sources.add(f"node:{node_name}")
    texture_samplers = len(sampler_sources)

    custom_blocks = re.findall(
        r"Begin Object Class=/Script/Engine\.MaterialExpressionCustom\b[^\n]*\n(.*?)End Object",
        t3d,
        re.S,
    )
    max_custom_lines = 0
    for blk in custom_blocks:
        cm = re.search(r'Code="((?:[^"\\]|\\.)*)"', blk)
        if cm:
            code_str = cm.group(1).replace("\\r\\n", "\n").replace("\\n", "\n")
            non_empty = [ln for ln in code_str.splitlines() if ln.strip()]
            max_custom_lines = max(max_custom_lines, len(non_empty))

    return {
        "decoded": True,
        "static_switch_count": static_switches,
        "texture_sampler_count": texture_samplers,
        "custom_hlsl_node_count": len(custom_blocks),
        "max_custom_hlsl_lines": max_custom_lines,
    }


def decode_statetree_t3d(t3d: str) -> Dict[str, Any]:
    """Parse read-only T3D StateTree text (UE 5.7 does not expose schema/editor_data via Python get_editor_property)."""
    if not t3d:
        return {"decoded": False}

    # Find runtime schema object class (exclude StateTreeEditorSchema)
    schema_cls = ""
    for m in re.finditer(r"Begin Object Class=/Script/[A-Za-z0-9_]+\.([A-Za-z0-9_]*Schema)\b", t3d):
        cand = m.group(1)
        if cand != "StateTreeEditorSchema":
            schema_cls = cand
            break

    # Count distinct StateTreeState declarations (Class=... appears once per state object header)
    state_count = len(re.findall(r"Begin Object Class=/Script/StateTreeEditorModule\.StateTreeState\b", t3d))
    evaluator_count = len(re.findall(r"\bEvaluators\(\d+\)=", t3d))

    return {
        "decoded": True,
        "schema_class": schema_cls,
        "schema_missing": not bool(schema_cls),
        "state_count": state_count,
        "evaluator_count": evaluator_count,
    }


def decode_montage_metadata_t3d(t3d: str) -> Dict[str, Any]:
    """Parse read-only T3D AnimMontage MetaData & MotionProfile Segments (UE 5.7 omits UAnimAsset::get_meta_data in Python)."""
    if not t3d:
        return {"decoded": False, "meta_data_classes": [], "motion_profile_segments": []}

    meta_refs = re.findall(r'MetaData\(\d+\)="/Script/[^.]+\.([A-Za-z0-9_]+)\'([^\']+)\'"', t3d)
    meta_classes: List[str] = []
    segments_out: List[Dict[str, Any]] = []

    for cls_name, obj_name in meta_refs:
        meta_classes.append(cls_name)
        if "MotionProfile" in cls_name or "Motion" in cls_name:
            # Find the second Begin Object Name="<obj_name>" block that holds serialized properties
            blocks = list(
                re.finditer(
                    rf'Begin Object Name="{re.escape(obj_name)}"[^\n]*\n(.*?)End Object',
                    t3d,
                    re.S,
                )
            )
            body = blocks[-1].group(1) if blocks else ""
            for sm in re.finditer(r"Segments\(\d+\)=\(([^\r\n]*)\)", body):
                seg_txt = sm.group(1)
                def _f(key: str, default: float = 0.0) -> float:
                    km = re.search(rf"\b{key}=([0-9.eE+-]+)", seg_txt)
                    return round(float(km.group(1)), 4) if km else default
                def _s(key: str, default: str = "None") -> str:
                    km = re.search(rf'\b{key}="?([A-Za-z0-9_]+)"?', seg_txt)
                    return km.group(1) if km else default
                def _b(key: str, default: bool = False) -> bool:
                    km = re.search(rf"\b{key}=(True|False)", seg_txt)
                    return (km.group(1) == "True") if km else default

                segments_out.append({
                    "section_name": _s("SectionName", "None"),
                    "start_time": _f("StartTime", 0.0),
                    "duration": _f("Duration", 0.1),
                    "override_horizontal": _b("bOverrideHorizontal", True),
                    "horizontal_speed": _f("HorizontalSpeed", 0.0),
                    "vertical_mode": _s("VerticalMode", "Keep"),
                    "vertical_speed": _f("VerticalSpeed", 0.0),
                    "suspend_gravity": _b("bSuspendGravity", False),
                    "slide_on_landing": _b("bSlideOnLanding", False),
                })

    return {
        "decoded": True,
        "meta_data_classes": meta_classes,
        "motion_profile_segments": segments_out,
    }
