#!/usr/bin/env python3
"""UE5 + SonarSource C++ x Epic Lyra x Maple Reference-Contract Static Code Engine (v6.1).

Zero-UE-Editor dependency. Scans UE5 C++ (runtime + automation tests) across 18 standardized
C++ categories (76 deterministic rules covering all 7 Maple plugins + Lyra/UE 5.7) and verifies
all materialized Compliant / NonCompliant / Exempt samples under `.github/ue-sonar/samples/`.

Categories:
  01_CppQuality            : CPP-S138, S3776, S2259, S2637, S5000..S5009, S1135 (15 rules)
  02_PawnAndVehicle        : ARCH-BOUNDARY-003, UE-MAPLE-005, UE-PAWN-002, UE-PAWN-003, UE-LYRA-008
  03_MovementCMC           : ARCH-BOUNDARY-005, UE-CMC-001..004
  04_Interfaces            : UE-MAPLE-001, UE-MAPLE-003, ARCH-BOUNDARY-004, UE-IFACE-001
  05_DataAssets            : UE-LYRA-001, UE-LYRA-002, UE-LYRA-005
  06_DataTables            : UE-DT-001, UE-DT-002
  07_PlayerState           : ARCH-BOUNDARY-001, UE-PS-001, UE-PS-002
  08_ViewModel             : UE-VM-001, UE-VM-002, UE-VM-003
  09_WidgetCommonUI        : ARCH-BOUNDARY-008, UE-LYRA-007, UE-UI-001
  10_GameModeSecurity      : UE-LYRA-003, UE-LYRA-006, UE-LYRA-009, UE-GM-001
  11_GAS_GA_GE_GC          : UE-LYRA-004, UE-MAPLE-004, ARCH-BOUNDARY-006, UE-GAS-001
  12_PoolNotifyTests       : UE-MAPLE-002, UE-POOL-001, UE-LYRA-010, UE-TEST-001..004
  13_AnimInstanceAndLayers : UE-ANIM-001, UE-ANIM-002, UE-ANIM-003
  15_MapleInput            : UE-INPUT-001, UE-INPUT-002, UE-INPUT-003
  16_MapleInventory        : UE-INV-001, UE-INV-002, UE-INV-003
  17_MapleBotAI            : UE-AI-001, UE-AI-002, UE-AI-003
  18_MapleInteraction      : UE-INTERACT-001, UE-INTERACT-002, UE-INTERACT-003
  19_MapleFactions         : UE-FACTION-001, UE-FACTION-002, UE-FACTION-003

Usage:
  python ue_sonar_code_scan.py --self-test [--samples-dir <path>]
  python ue_sonar_code_scan.py --repo <PROJECT_ROOT> [--include-plugins] [--diff-base <REF>]
                               [--staged] [--fail-on BLOCKER,CRITICAL] [--out-json <FILE>]
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional, Set, Tuple

LIVE_GAMEPLAY_HOTPATH_DIRS = {
    "abilitysystem",
    "combat",
    "character",
    "cosmetics",
    "inventory",
    "presentation",
    "interaction",
    "animation",
}

UI_PREVIEW_WARMPATH_DIRS = {"ui"}

UI_BUSINESS_WIDGET_SUBDIRS = {
    "widgets",
    "modals",
    "hud",
    "lobby",
    "room",
    "profile",
    "result",
    "settings",
    "transition",
}

SEVERITY_ORDER = {"BLOCKER": 0, "CRITICAL": 1, "MAJOR": 2, "MINOR": 3}

HOT_METHOD_RE = re.compile(
    r"\b(?:Tick|TickComponent|NativeTick|PhysicsRotation|CalcVelocity|PhysWalking|"
    r"NativeUpdateAnimation|NativeThreadSafeUpdateAnimation)\s*\("
)

CHAINED_NULL_ACCESSOR_RE = re.compile(
    r"(?:\b(?P<acc>GetWorld|GetOwner|GetCharacterMovement|GetAbilitySystemComponent|"
    r"GetPlayerState|GetFirstPlayerController)\s*\(\s*\)|"
    r"\bCast\s*<[^>]+>\s*\([^()]+\))\s*->"
)

UE_ENGINE_CONST_BRIDGE_RE = re.compile(
    r"(?:GetPredictionData_Client|ClientMovement|OptionalObject|SourceObject|"
    r"GetAttributeSubobject|EffectContext|FGameplayCueParameters|Instigator|"
    r"MeleeScan|ProjectileRequest|AbilityComponent)"
)

TEST_LOOSE_TAG_EXEMPT_FILE_TOKENS = (
    "gasnetcode",
    "tagreplication",
    "visualparitycapture",
    "visualproof",
    "visualux",
    "settlementcinematic",
)
TEST_LOOSE_TAG_EXEMPT_LINE_RE = re.compile(
    r"(?:Rule::|[A-Za-z_]\w*\.Rule\.|MatchInputFrozen|MatchDamageDisabled|VictoryCelebration|"
    r"LocalOnlyTag|AndroidTag|Tag_Test|RequestGameplayTag\s*\(\s*FName\s*\(\s*TEXT\(\s*\"Test\.)"
)

SAFE_CHECK_CALL_RE = re.compile(
    r"^\s*(?:IsValid|IsValidLowLevel|IsInGameThread|IsInRenderingThread|HasAuthority|"
    r"IsEmpty|Num|Contains|IsNearlyEqual|IsNearlyZero|IsA|Implements|FMath::|"
    r"IsValidIndex|IsNetMode|IsLocallyControlled|IsPendingKillPending|"
    r"Get|Find|Has|Can|Should|Is)[A-Za-z0-9_:]*\s*\("
)

SONAR_EXEMPT_RE = re.compile(r"//\s*SONAR-EXEMPT\s*\(([^)]+)\)\s*:\s*\S+")

TAG_OR_CONST_NS_RE = re.compile(
    r"(?:Tag|Tags|Const|Constants|Math|Detail|Private|Internal|Config|Defaults|Limits|Keys|Names)$",
    re.IGNORECASE,
)


def strip_cpp_comments_preserve_lines(text: str) -> str:
    """Replace // and /* */ comments with spaces while preserving exact line numbers."""
    out: List[str] = []
    i = 0
    n = len(text)
    in_str = False
    in_char = False
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
        elif in_char:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == "'":
                in_char = False
            i += 1
        elif ch == '"':
            in_str = True
            out.append(ch)
            i += 1
        elif ch == "'":
            in_char = True
            out.append(ch)
            i += 1
        elif ch == "/" and nxt == "/":
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
        elif ch == "/" and nxt == "*":
            out.append("  ")
            i += 2
            while i < n:
                if text[i] == "*" and i + 1 < n and text[i + 1] == "/":
                    out.append("  ")
                    i += 2
                    break
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def classify_source_file(rel_posix: str) -> Tuple[str, str]:
    """Return (kind, scope): kind in {runtime, test, editor, debug}; scope in {'project', 'plugin:<Name>'}."""
    parts = list(pathlib.PurePosixPath(rel_posix).parts)
    low = [p.lower() for p in parts]
    scope = "project"
    module = ""
    if len(parts) >= 4 and low[0] == "plugins" and low[2] == "source":
        scope = f"plugin:{parts[1]}"
        module = low[3]
    elif len(parts) >= 2 and low[0] == "source":
        module = low[1]

    if "tests" in module or "automationtests" in module or "tests" in low:
        return "test", scope
    if module.endswith("editor") or "editor" in module:
        return "editor", scope
    if "debug" in low:
        return "debug", scope
    return "runtime", scope


def detect_arch_slot(rel_posix: str) -> Optional[str]:
    """Project a runtime file onto a neutral UE5/Lyra reference architecture slot."""
    p = pathlib.PurePosixPath(rel_posix)
    parts = [x.lower() for x in p.parts]
    stem = p.stem.lower()
    if "playerstate" in stem:
        return "SLOT-01:PlayerState"
    if "playercontroller" in stem:
        return "SLOT-02:PlayerController"
    if "characterbase" in stem:
        return "SLOT-03:CharacterBase"
    if "abilitysystemcomponent" in stem:
        return "SLOT-04:AbilitySystemComponent"
    if ("charactermovement" in stem or "movementwindows" in stem) and "vehicle" not in stem:
        return "SLOT-05:HumanoidCMC"
    if "abilities" in parts:
        return "SLOT-06:GameplayAbility"
    if "vehicle" in stem or "vehicles" in parts:
        return "SLOT-07:Vehicle"
    if "viewmodels" in parts or stem.endswith("viewmodel"):
        return "SLOT-08:ViewModel"
    if "ui" in parts and any(x in UI_BUSINESS_WIDGET_SUBDIRS for x in parts) and "viewmodels" not in parts and "preview" not in parts:
        return "SLOT-09:UIWidget"
    if "gamemode" in stem:
        return "SLOT-11:GameMode"
    if "animinstance" in stem or "animlayer" in stem:
        return "SLOT-12:AnimInstance"
    if "inputhandler" in stem or ("input" in parts and "handlers" in parts):
        return "SLOT-13:InputHandler"
    if "inputmanager" in stem:
        return "SLOT-14:InputManager"
    if "aicontroller" in stem or "botcontroller" in stem or "botaicontroller" in stem:
        return "SLOT-15:AIController"
    if any(tok in stem for tok in ("statetree", "bttask", "btservice", "btdecorator")):
        return "SLOT-16:AITaskOrEval"
    if "inventory" in parts or "inventory" in stem:
        return "SLOT-17:Inventory"
    if "interaction" in parts or "interaction" in stem:
        return "SLOT-18:Interaction"
    if "faction" in parts or "faction" in stem:
        return "SLOT-19:Faction"
    return None


def classify_sync_load_tier(rel_posix: str) -> str:
    parts = [p.lower() for p in pathlib.PurePosixPath(rel_posix).parts]
    if any(p in LIVE_GAMEPLAY_HOTPATH_DIRS for p in parts):
        return "p1_live_gameplay"
    if any(p in UI_PREVIEW_WARMPATH_DIRS for p in parts):
        return "p2_ui_preview"
    return "cold_init"


def is_ui_business_widget_file(rel_posix: str) -> bool:
    parts = [p.lower() for p in pathlib.PurePosixPath(rel_posix).parts]
    return (
        "ui" in parts
        and any(p in UI_BUSINESS_WIDGET_SUBDIRS for p in parts)
        and "viewmodels" not in parts
        and "preview" not in parts
    )


def is_ui_file(rel_posix: str) -> bool:
    parts = [p.lower() for p in pathlib.PurePosixPath(rel_posix).parts]
    return "ui" in parts


def parse_unified_diff_lines(diff_text: str) -> Dict[str, Set[int]]:
    """Parse `git diff -U0` output into {rel_posix_path: set(added_or_modified_1based_lines)}."""
    changed: Dict[str, Set[int]] = {}
    cur_file: Optional[str] = None
    hunk_re = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            cur_file = line[6:].strip().replace("\\", "/")
            changed.setdefault(cur_file, set())
        elif line.startswith("+++ /dev/null"):
            cur_file = None
        elif cur_file is not None and line.startswith("@@ "):
            m = hunk_re.match(line)
            if m:
                start = int(m.group(1))
                count = int(m.group(2)) if m.group(2) is not None else 1
                if count > 0:
                    for ln in range(start, start + count):
                        changed[cur_file].add(ln)
    return changed


def get_changed_lines(repo: pathlib.Path, diff_base: Optional[str], staged: bool) -> Dict[str, Set[int]]:
    """Return {rel_posix: set(lines)} for changed files; empty set for newly untracked files means all lines."""
    changed: Dict[str, Set[int]] = {}
    try:
        if staged:
            diff_out = subprocess.check_output(
                ["git", "diff", "--cached", "-U0", "--diff-filter=AM"],
                cwd=repo,
                text=True,
                stderr=subprocess.DEVNULL,
            )
            changed.update(parse_unified_diff_lines(diff_out))
        elif diff_base:
            diff_out = subprocess.check_output(
                ["git", "diff", "-U0", "--diff-filter=AM", f"{diff_base}...HEAD"],
                cwd=repo,
                text=True,
                stderr=subprocess.DEVNULL,
            )
            changed.update(parse_unified_diff_lines(diff_out))
            wt_diff = subprocess.check_output(
                ["git", "diff", "-U0", "--diff-filter=AM"],
                cwd=repo,
                text=True,
                stderr=subprocess.DEVNULL,
            )
            for k, v in parse_unified_diff_lines(wt_diff).items():
                changed.setdefault(k, set()).update(v)
            untracked = subprocess.check_output(
                ["git", "ls-files", "--others", "--exclude-standard"],
                cwd=repo,
                text=True,
                stderr=subprocess.DEVNULL,
            )
            for u in untracked.splitlines():
                rel = u.strip().replace("\\", "/")
                if rel:
                    # Sentinel {-1} means brand-new file: all lines are in diff scope
                    changed[rel] = {-1}
    except Exception:
        return {}
    return changed


def parse_config_cook_info(repo: pathlib.Path) -> Dict[str, Any]:
    config_dir = repo / "Config"
    ini_text = ""
    if config_dir.exists():
        for ini in sorted(config_dir.glob("*.ini")):
            ini_text += "\n" + ini.read_text(encoding="utf-8", errors="ignore")
    maps_to_cook = re.findall(r'MapsToCook=\(FilePath="([^"]+)"\)', ini_text)
    primary_types = re.findall(r'PrimaryAssetType="([^"]+)"', ini_text)
    always_cook_dirs = re.findall(r'DirectoriesToAlwaysCook=\(Path="([^"]+)"\)', ini_text)
    cue_paths = re.findall(r"GameplayCueNotifyPaths=([^\r\n]+)", ini_text)
    ini_game_refs = set(re.findall(r"/Game/[A-Za-z0-9_/\-]+", ini_text))
    return {
        "maps_to_cook": maps_to_cook,
        "primary_asset_types": primary_types,
        "always_cook_dirs": always_cook_dirs,
        "gameplay_cue_paths": [p.strip() for p in cue_paths],
        "ini_game_ref_count": len(ini_game_refs),
        "_ini_game_refs": ini_game_refs,
    }


def analyze_cpp_functions(clean_lines: List[str]) -> List[Dict[str, Any]]:
    """Lightweight brace-depth tracker for function length, max nesting, and method semantics."""
    funcs: List[Dict[str, Any]] = []
    depth = 0
    ns_depths: Set[int] = set()
    cur_func: Optional[Dict[str, Any]] = None

    for idx, line in enumerate(clean_lines, 1):
        stripped = line.strip()
        if not stripped:
            continue
        opens = stripped.count("{")
        closes = stripped.count("}")

        if cur_func is None:
            if re.match(r"^namespace\b", stripped) and opens > closes:
                depth += opens - closes
                ns_depths.add(depth)
                continue
            base_depth = max(ns_depths) if ns_depths else 0
            if depth == base_depth and opens > 0 and "(" in stripped and not re.match(
                r"^(?:class|struct|enum|if|for|while|switch|else|catch|try)\b", stripped
            ):
                if opens > closes:
                    sig_line = stripped
                    if idx > 1 and not re.search(r"\w+\s*\(", sig_line):
                        sig_line = clean_lines[idx - 2].strip() + " " + sig_line
                    cur_func = {
                        "start_line": idx,
                        "sig": sig_line[:110],
                        "base_depth": base_depth + 1,
                        "max_rel_depth": 0,
                        "deepest_line": idx,
                        "is_hot": bool(HOT_METHOD_RE.search(sig_line)),
                        "hot_actor_scan_lines": [],
                        "hot_dt_scan_lines": [],
                        "hot_tag_req_lines": [],
                        "is_get_max_speed_or_ctor": bool(re.search(r"::(?:GetMaxSpeed\s*\(|U\w+Movement\w*\s*\()", sig_line)),
                        "is_thread_safe_anim": "NativeThreadSafeUpdateAnimation" in sig_line,
                        "is_any_anim_update": ("NativeUpdateAnimation" in sig_line or "NativeThreadSafeUpdateAnimation" in sig_line),
                        "is_native_tick": "::NativeTick" in sig_line,
                        "is_pre_login": "::PreLogin" in sig_line,
                    }
                    depth += opens - closes
                    continue
                elif opens == closes:
                    # Single-line function body `{ ... }`
                    sig_line = stripped
                    funcs.append(
                        {
                            "start_line": idx,
                            "end_line": idx,
                            "length": 1,
                            "sig": sig_line[:110],
                            "base_depth": base_depth + 1,
                            "max_rel_depth": 0,
                            "deepest_line": idx,
                            "is_hot": bool(HOT_METHOD_RE.search(sig_line)),
                            "hot_actor_scan_lines": [idx] if (HOT_METHOD_RE.search(sig_line) and re.search(r"\b(?:TActorIterator|GetAllActorsOfClass)\b", stripped)) else [],
                            "hot_dt_scan_lines": [idx] if (HOT_METHOD_RE.search(sig_line) and re.search(r"\b(?:GetAllRows|ForeachRow)\b", stripped)) else [],
                            "hot_tag_req_lines": [idx] if (HOT_METHOD_RE.search(sig_line) and "RequestGameplayTag" in stripped) else [],
                            "is_get_max_speed_or_ctor": bool(re.search(r"::(?:GetMaxSpeed\s*\(|U\w+Movement\w*\s*\()", sig_line)),
                            "is_thread_safe_anim": "NativeThreadSafeUpdateAnimation" in sig_line,
                            "is_any_anim_update": ("NativeUpdateAnimation" in sig_line or "NativeThreadSafeUpdateAnimation" in sig_line),
                            "is_native_tick": "::NativeTick" in sig_line,
                            "is_pre_login": "::PreLogin" in sig_line,
                        }
                    )
                    continue
            elif depth == base_depth and stripped == "{" and idx > 1:
                prev_sig = " ".join(l.strip() for l in clean_lines[max(0, idx - 5) : idx - 1])
                if ")" in prev_sig and not re.search(r"\b(?:class|struct|enum|namespace)\b", prev_sig):
                    sig_str = clean_lines[idx - 2].strip()[:110]
                    cur_func = {
                        "start_line": idx,
                        "sig": sig_str,
                        "base_depth": base_depth + 1,
                        "max_rel_depth": 0,
                        "deepest_line": idx,
                        "is_hot": bool(HOT_METHOD_RE.search(prev_sig)),
                        "hot_actor_scan_lines": [],
                        "hot_dt_scan_lines": [],
                        "hot_tag_req_lines": [],
                        "is_get_max_speed_or_ctor": bool(re.search(r"::(?:GetMaxSpeed\s*\(|U\w+Movement\w*\s*\()", prev_sig)),
                        "is_thread_safe_anim": "NativeThreadSafeUpdateAnimation" in prev_sig,
                        "is_any_anim_update": ("NativeUpdateAnimation" in prev_sig or "NativeThreadSafeUpdateAnimation" in prev_sig),
                        "is_native_tick": "::NativeTick" in prev_sig,
                        "is_pre_login": "::PreLogin" in prev_sig,
                    }
                    depth += opens - closes
                    continue
            depth = max(0, depth + opens - closes)
            ns_depths = {d for d in ns_depths if d <= depth}
        else:
            if cur_func["is_hot"]:
                if re.search(r"\b(?:TActorIterator|GetAllActorsOfClass)\b", stripped):
                    cur_func["hot_actor_scan_lines"].append(idx)
                if re.search(r"\b(?:GetAllRows|ForeachRow)\b", stripped):
                    cur_func["hot_dt_scan_lines"].append(idx)
                if "RequestGameplayTag" in stripped:
                    cur_func["hot_tag_req_lines"].append(idx)
            depth += opens
            rel_depth = depth - cur_func["base_depth"]
            if rel_depth > cur_func["max_rel_depth"]:
                cur_func["max_rel_depth"] = rel_depth
                cur_func["deepest_line"] = idx
            depth = max(0, depth - closes)
            if depth < cur_func["base_depth"]:
                cur_func["end_line"] = idx
                cur_func["length"] = idx - cur_func["start_line"] + 1
                funcs.append(cur_func)
                cur_func = None
                ns_depths = {d for d in ns_depths if d <= depth}
    return funcs


def is_line_null_guarded(
    clean_line: str,
    match: re.Match,
    clean_lines: List[str],
    line_idx_0: int,
) -> bool:
    prefix = clean_line[: match.start()]
    if "&&" in prefix or "?" in prefix or "||" in prefix:
        return True
    acc = match.group("acc")
    if not acc:
        m_cast = re.search(r"Cast\s*<\s*([UAIF]\w+)\s*>\s*\(\s*(\w+)\s*\)", match.group(0))
        if m_cast:
            var = m_cast.group(2)
            for back in range(1, 4):
                pi = line_idx_0 - back
                if pi >= 0 and var in clean_lines[pi] and ("IsA" in clean_lines[pi] or "Implements" in clean_lines[pi]):
                    return True
        return False
    acc_call = f"{acc}()"
    seen_close = 0
    for back in range(1, 7):
        prev_idx = line_idx_0 - back
        if prev_idx < 0:
            break
        prev = clean_lines[prev_idx]
        if "}" in prev and "{" not in prev:
            seen_close += 1
            if seen_close >= 2:
                break
        if acc_call in prev:
            if any(tok in prev for tok in ("check(", "checkf(", "ensure(", "ensureMsgf(", "if (", "&&", "IsValid(")):
                return True
    return False


def has_unsafe_raw_lambda_capture(cap: str) -> bool:
    """Return True if a C++ lambda capture clause captures raw `this`, `&`, or `&var`.

    Properly distinguishes C++14 init-captures like `[InstanceDataRef = Context.GetInstanceDataStructRef(*this)]`
    (where `*this` is evaluated immediately at lambda construction, not stored as raw `this`) and weak-pointer
    captures (`WeakThis = TWeakObjectPtr<...>(this)`).
    """
    if not cap or not cap.strip():
        return False
    # Split on top-level commas outside (...) and <...>
    items: List[str] = []
    buf: List[str] = []
    p_depth = 0
    a_depth = 0
    for ch in cap:
        if ch == "(":
            p_depth += 1
        elif ch == ")":
            p_depth = max(0, p_depth - 1)
        elif ch == "<":
            a_depth += 1
        elif ch == ">":
            a_depth = max(0, a_depth - 1)
        elif ch == "," and p_depth == 0 and a_depth == 0:
            items.append("".join(buf).strip())
            buf = []
            continue
        buf.append(ch)
    if buf:
        items.append("".join(buf).strip())

    has_weak = any("Weak" in it for it in items)
    for it in items:
        if not it:
            continue
        if "=" in it:
            lhs, rhs = it.split("=", 1)
            lhs_s = lhs.strip()
            rhs_s = rhs.strip()
            if lhs_s.startswith("&"):
                return True
            if rhs_s == "this" and not has_weak:
                return True
            continue
        if it == "&" or it.startswith("&"):
            return True
        if it in ("this", "*this") and not has_weak:
            return True
    return False


def is_in_legacy_engine_else_branch(raw_lines: List[str], line_idx_1: int) -> bool:
    """Return True if line sits inside an `#else` branch of an `#if ... ENGINE_MINOR_VERSION / ENGINE_MAJOR_VERSION` guard."""
    saw_else = False
    for back in range(1, 10):
        idx = line_idx_1 - 1 - back
        if idx < 0:
            break
        s = raw_lines[idx].strip()
        if s.startswith("#endif"):
            return False
        if s.startswith("#else"):
            saw_else = True
        elif saw_else and s.startswith("#if") and ("ENGINE_MINOR_VERSION" in s or "ENGINE_MAJOR_VERSION" in s):
            return True
    return False


def has_inline_exemption(raw_lines: List[str], line_idx_1: int, rule_id: str) -> bool:
    """Check current or immediately preceding line for audited `// SONAR-EXEMPT(RULE_ID): reason`."""
    for check_ln in (line_idx_1, line_idx_1 - 1):
        if 1 <= check_ln <= len(raw_lines):
            m = SONAR_EXEMPT_RE.search(raw_lines[check_ln - 1])
            if m:
                ids = {tok.strip() for tok in m.group(1).split(",")}
                if rule_id in ids:
                    return True
    return False


def add_finding(
    findings: List[Dict[str, Any]],
    exempted: List[Dict[str, Any]],
    raw_lines: List[str],
    rule_id: str,
    severity: str,
    category: str,
    scope: str,
    rel: str,
    line: int,
    message: str,
    snippet: str = "",
    slot_found: Optional[str] = None,
    canonical_owner: Optional[str] = None,
) -> None:
    if has_inline_exemption(raw_lines, line, rule_id):
        exempted.append({"rule_id": rule_id, "file": rel, "line": line})
        return
    rec: Dict[str, Any] = {
        "rule_id": rule_id,
        "severity": severity,
        "category": category,
        "scope": scope,
        "file": rel,
        "line": max(1, int(line)),
        "message": message,
        "snippet": snippet.strip()[:120],
    }
    if slot_found:
        rec["slot_found"] = slot_found
    if canonical_owner:
        rec["canonical_owner"] = canonical_owner
        rec["contract_type"] = "BOUNDARY_VIOLATION"
    findings.append(rec)


def scan_repo(
    repo: pathlib.Path,
    diff_base: Optional[str] = None,
    staged: bool = False,
    include_plugins: bool = False,
    diff_scope: str = "lines",
) -> Dict[str, Any]:
    changed_map: Optional[Dict[str, Set[int]]] = None
    if staged or diff_base:
        changed_map = get_changed_lines(repo, diff_base, staged)

    cook_info = parse_config_cook_info(repo)
    ini_refs: Set[str] = cook_info.pop("_ini_game_refs")

    findings: List[Dict[str, Any]] = []
    exempted: List[Dict[str, Any]] = []
    runtime_cpp_game_refs: List[Dict[str, Any]] = []
    files_scanned = collections.Counter()
    scopes_scanned = collections.Counter()
    slot_counts = collections.Counter()

    metrics: Dict[str, Any] = {
        "server_rpc_total": 0,
        "net_multicast_total": 0,
        "sync_loads_cold_init": 0,
        "actor_scans_non_hot_runtime": 0,
        "always_relevant_runtime": 0,
        "can_ever_tick_runtime": 0,
        "cast_total_runtime": 0,
        "find_component_total_runtime": 0,
        "exempted_count": 0,
        "top_cast_files": [],
        "top_find_component_files": [],
    }

    scan_roots: List[pathlib.Path] = []
    if (repo / "Source").exists():
        scan_roots.append(repo / "Source")
    if include_plugins and (repo / "Plugins").exists():
        for plugin_dir in sorted((repo / "Plugins").iterdir()):
            psrc = plugin_dir / "Source"
            if psrc.exists():
                scan_roots.append(psrc)

    all_files: List[pathlib.Path] = []
    for sr in scan_roots:
        all_files.extend(sr.rglob("*.cpp"))
        all_files.extend(sr.rglob("*.h"))
    all_files = sorted(set(all_files))

    # Discover C++-only UINTERFACE(meta=(CannotImplementInterfaceInBlueprint)) declarations across Source/ and Plugins/
    cpp_only_interfaces: Set[str] = set()
    iface_header_roots: List[pathlib.Path] = list(scan_roots)
    if (repo / "Plugins").exists():
        for plugin_dir in sorted((repo / "Plugins").iterdir()):
            psrc = plugin_dir / "Source"
            if psrc.exists() and psrc not in iface_header_roots:
                iface_header_roots.append(psrc)
    cpp_only_iface_re = re.compile(
        r"UINTERFACE\s*\([^\n]*CannotImplementInterfaceInBlueprint[^\n]*\)\s*class\s+(?:[A-Z0-9_]+\s+)?U([A-Za-z_]\w*Interface)\b",
    )
    for hr in iface_header_roots:
        for hp in hr.rglob("*.h"):
            htxt = hp.read_text(encoding="utf-8", errors="ignore")
            if "CannotImplementInterfaceInBlueprint" not in htxt:
                continue
            for im in cpp_only_iface_re.finditer(htxt):
                cpp_only_interfaces.add("I" + im.group(1))

    cast_counts: List[Tuple[int, str]] = []
    fc_counts: List[Tuple[int, str]] = []

    for path in all_files:
        rel = path.relative_to(repo).as_posix()
        if changed_map is not None and rel not in changed_map:
            continue
        kind, scope = classify_source_file(rel)
        files_scanned[kind] += 1
        scopes_scanned[scope] += 1

        raw = path.read_text(encoding="utf-8", errors="ignore")
        clean = strip_cpp_comments_preserve_lines(raw)
        raw_lines = raw.splitlines()
        clean_lines = clean.splitlines()
        nlines = len(raw_lines)
        is_cpp = rel.endswith(".cpp")
        is_h = rel.endswith(".h")
        rel_low = rel.lower()
        stem = path.stem.lower()

        def emit(
            rule_id: str,
            severity: str,
            category: str,
            line: int,
            message: str,
            snippet: str = "",
            slot_found: Optional[str] = None,
            canonical_owner: Optional[str] = None,
        ) -> None:
            add_finding(
                findings,
                exempted,
                raw_lines,
                rule_id,
                severity,
                category,
                scope,
                rel,
                line,
                message,
                snippet=snippet,
                slot_found=slot_found,
                canonical_owner=canonical_owner,
            )

        # =====================================================================
        # CATEGORY 12 (Test Files): Honest Tests & UE 5.7 Automation Hygiene
        # =====================================================================
        if kind == "test":
            if is_cpp:
                # UE-LYRA-010: Precision-calibrated combat-state LooseTag cheat scan
                if not any(tok in rel_low for tok in TEST_LOOSE_TAG_EXEMPT_FILE_TOKENS):
                    for m in re.finditer(r"\b(?:Add|Set)LooseGameplayTag(?:s|Count)?\s*\(", clean):
                        ln = clean.count("\n", 0, m.start()) + 1
                        raw_ln = raw_lines[ln - 1]
                        if TEST_LOOSE_TAG_EXEMPT_LINE_RE.search(raw_ln):
                            continue
                        emit(
                            "UE-LYRA-010", "MAJOR", "12_PoolNotifyTests", ln,
                            "Combat test injects state via LooseGameplayTag instead of real input/GE",
                            raw_ln,
                        )
                # UE-TEST-001: Double-PIE deadlock (AutomationOpenMap + FStartPIECommand)
                if "AutomationOpenMap" in clean and "FStartPIECommand" in clean:
                    m = re.search(r"\bFStartPIECommand\b", clean)
                    ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                    emit(
                        "UE-TEST-001", "CRITICAL", "12_PoolNotifyTests", ln,
                        "Test combines AutomationOpenMap and FStartPIECommand (causes double-PIE deadlock/hang)",
                        raw_lines[ln - 1],
                    )
                # UE-TEST-002: UWorld::CreateWorld without CreateNewWorldContext
                if "UWorld::CreateWorld(" in clean and "CreateNewWorldContext(" not in clean:
                    m = re.search(r"UWorld::CreateWorld\s*\(", clean)
                    ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                    emit(
                        "UE-TEST-002", "CRITICAL", "12_PoolNotifyTests", ln,
                        "Transient UWorld::CreateWorld() missing GEngine->CreateNewWorldContext() (crashes GAS/PIE lookups)",
                        raw_lines[ln - 1],
                    )
                # UE-TEST-003: -NullRHI texture GetSizeX()/GetSizeY() instead of GetImportedSize()
                for m in re.finditer(r"(?:Texture|Tex|Icon|Portrait|Sprite|Img)\w*\s*->\s*GetSize[XY]\s*\(\s*\)", clean):
                    ln = clean.count("\n", 0, m.start()) + 1
                    emit(
                        "UE-TEST-003", "MAJOR", "12_PoolNotifyTests", ln,
                        "Texture->GetSizeX/Y() returns 0 under -NullRHI headless CI (use Texture->Source.GetSizeX() or GetImportedSize())",
                        raw_lines[ln - 1],
                    )
                # UE-TEST-004: Automation test registration missing #if WITH_DEV_AUTOMATION_TESTS guard
                if re.search(r"\b(?:BEGIN_DEFINE_SPEC|IMPLEMENT_SIMPLE_AUTOMATION_TEST|IMPLEMENT_COMPLEX_AUTOMATION_TEST)\b", clean):
                    if not re.search(r"^\s*#\s*if\b[^\n]*WITH_DEV_AUTOMATION_TESTS", clean, re.MULTILINE):
                        m = re.search(r"\b(?:BEGIN_DEFINE_SPEC|IMPLEMENT_SIMPLE_AUTOMATION_TEST|IMPLEMENT_COMPLEX_AUTOMATION_TEST)\b", clean)
                        ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                        emit(
                            "UE-TEST-004", "MAJOR", "12_PoolNotifyTests", ln,
                            "Automation test spec missing #if WITH_DEV_AUTOMATION_TESTS Shipping exclusion guard",
                            raw_lines[ln - 1],
                        )
            continue

        if kind != "runtime":
            continue

        slot = detect_arch_slot(rel)
        if slot:
            slot_counts[slot] += 1

        # =====================================================================
        # CATEGORY 01: C++ Quality & Maintainability (SonarSource C++ + UE5)
        # =====================================================================
        # CPP-S1135: Untracked TODO/FIXME/HACK without #<digits>
        for idx, raw_ln in enumerate(raw_lines, 1):
            if re.search(r"//.*\b(?:TODO|FIXME|HACK)\b", raw_ln) and not re.search(r"#\d+", raw_ln):
                emit(
                    "CPP-S1135", "MINOR", "01_CppQuality", idx,
                    "Untracked TODO/FIXME/HACK comment missing #<issue> reference", raw_ln,
                )

        # CPP-S5001: Forbidden `auto` declarations in runtime C++
        for idx, c_ln in enumerate(clean_lines, 1):
            if re.search(r"\b(?:const\s+)?auto\s*(?:&{1,2}|\*)?\s+[A-Za-z_]\w*\s*(?:=|:)", c_ln):
                emit(
                    "CPP-S5001", "MAJOR", "01_CppQuality", idx,
                    "Implicit `auto` declaration violates explicit C++ typing standard (specify concrete UE type)",
                    raw_lines[idx - 1],
                )

        # CPP-S5002: Production code branching on GIsAutomationTesting
        for m in re.finditer(r"\bGIsAutomationTesting\b", clean):
            ln = clean.count("\n", 0, m.start()) + 1
            emit(
                "CPP-S5002", "CRITICAL", "01_CppQuality", ln,
                "Runtime code branches on GIsAutomationTesting (zero test pollution allowed in production logic)",
                raw_lines[ln - 1],
            )

        # CPP-S5003: Public header bare business namespace exporting functions (use UBlueprintFunctionLibrary)
        if is_h and "UE_DECLARE_GAMEPLAY_TAG" not in raw:
            for m in re.finditer(r"^\s*namespace\s+([A-Za-z_]\w*)\s*\{", clean, re.MULTILINE):
                ns_name = m.group(1)
                if TAG_OR_CONST_NS_RE.search(ns_name):
                    continue
                ln = clean.count("\n", 0, m.start()) + 1
                # Look ahead inside namespace block for free function declaration
                after = clean[m.end() : m.end() + 1200]
                if re.search(r"(?:^|\n)\s*(?:[A-Z0-9_]+_API\s+)?(?:inline\s+|static\s+)?(?:void|bool|int32|float|double|F[A-Z]\w+|U[A-Z]\w+\*|A[A-Z]\w+\*)\s+[A-Za-z_]\w*\s*\(", after):
                    emit(
                        "CPP-S5003", "MAJOR", "01_CppQuality", ln,
                        f"Public header exposes bare business namespace `{ns_name}` with free functions (use UBlueprintFunctionLibrary)",
                        raw_lines[ln - 1],
                    )

        # CPP-S5004: Unsafe raw [this] / [&] capture in asynchronous delegate/lambda bindings
        if is_cpp:
            for m in re.finditer(r"\b(?:AddLambda|CreateLambda|AsyncTask)\s*\([^\n;]*\[([^\]]*)\]", clean):
                cap = m.group(1)
                if has_unsafe_raw_lambda_capture(cap):
                    ln = clean.count("\n", 0, m.start()) + 1
                    emit(
                        "CPP-S5004", "CRITICAL", "01_CppQuality", ln,
                        "Async delegate/lambda captures raw [this]/[&] (UObject UAF crash risk; use TWeakObjectPtr or AddWeakLambda)",
                        raw_lines[ln - 1],
                    )

        # CPP-S5005: Raw C++ `new U.../A...` or `FMemory::Memcpy` on non-trivial UE types
        if is_cpp:
            for m in re.finditer(r"\bnew\s+[UA][A-Z][A-Za-z0-9_]+\s*\(", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "CPP-S5005", "CRITICAL", "01_CppQuality", ln,
                    "Allocates UObject/AActor via raw C++ `new` (must use NewObject<> or SpawnActor<>)",
                    raw_lines[ln - 1],
                )
            for m in re.finditer(r"\b(?:FMemory::Memcpy|memcpy)\s*\([^;\n]*\b(?:FString|TArray|TMap|FGameplayTagContainer)\b", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "CPP-S5005", "CRITICAL", "01_CppQuality", ln,
                    "Memcpy on non-trivial UE container/FString corrupts heap ownership",
                    raw_lines[ln - 1],
                )

        # CPP-S2637: Side-effecting call inside check()/checkf() (stripped in Shipping)
        if is_cpp:
            for m in re.finditer(r"\bcheckf?\s*\(\s*([^;\n)]+\([^;\n]*\))", clean):
                inner = m.group(1).strip()
                if SAFE_CHECK_CALL_RE.match(inner):
                    continue
                # Skip simple boolean expression calling only Is*/Get*/Has*/Find*/Num()/IsEmpty()/Implements<...>()
                calls = re.findall(r"(?:->|\.)\s*([A-Za-z_]\w*)(?:\s*<[^>()]*>)?\s*\(", inner)
                if calls and all(re.match(r"^(?:Is|Get|Has|Find|Can|Num|Contains|IsEmpty|Implements)", c) for c in calls):
                    continue
                if "->" in inner or "." in inner or re.match(r"^[A-Z][A-Za-z0-9_]+\s*\(", inner):
                    ln = clean.count("\n", 0, m.start()) + 1
                    emit(
                        "CPP-S2637", "CRITICAL", "01_CppQuality", ln,
                        "Side-effecting function call inside check()/checkf() is stripped in Shipping builds (use verify() or assign bool first)",
                        raw_lines[ln - 1],
                    )

        # CPP-S5006: Mutating TArray inside range-based for over the same container (brace-scoped)
        if is_cpp:
            for idx, c_ln in enumerate(clean_lines):
                m_for = re.match(r"^\s*for\s*\([^:]+:\s*([A-Za-z_]\w*)\s*\)", c_ln)
                if m_for:
                    arr_name = m_for.group(1)
                    mut_re = re.compile(rf"\b{re.escape(arr_name)}\s*\.\s*(?:Remove|RemoveAt|RemoveSingle|RemoveAtSwap|Add|Emplace|Empty|Reset)\s*\(")
                    # Track exact brace scope of the range-based for body
                    for_depth = c_ln.count("{") - c_ln.count("}")
                    entered = for_depth > 0
                    for scan_i in range(idx + 1, min(nlines, idx + 40)):
                        s_ln = clean_lines[scan_i]
                        if not entered:
                            if "{" in s_ln:
                                entered = True
                                for_depth += s_ln.count("{") - s_ln.count("}")
                            elif s_ln.strip() and not s_ln.strip().startswith("//"):
                                # Single-statement for body without braces
                                if mut_re.search(s_ln):
                                    emit(
                                        "CPP-S5006", "MAJOR", "01_CppQuality", scan_i + 1,
                                        f"Mutates container `{arr_name}` during range-based for iteration (iterator invalidation; use reverse index loop or RemoveAll)",
                                        raw_lines[scan_i],
                                    )
                                break
                        else:
                            if mut_re.search(s_ln):
                                emit(
                                    "CPP-S5006", "MAJOR", "01_CppQuality", scan_i + 1,
                                    f"Mutates container `{arr_name}` during range-based for iteration (iterator invalidation; use reverse index loop or RemoveAll)",
                                    raw_lines[scan_i],
                                )
                            for_depth += s_ln.count("{") - s_ln.count("}")
                            if for_depth <= 0:
                                break

        # CPP-S5007: Exact floating-point equality against non-zero float literal
        if is_cpp:
            for idx, c_ln in enumerate(clean_lines, 1):
                if re.search(r"(?:==|!=)\s*-?(?:0\.[0-9]*[1-9][0-9]*|[1-9][0-9]*\.[0-9]+)[fF]\b", c_ln):
                    emit(
                        "CPP-S5007", "MAJOR", "01_CppQuality", idx,
                        "Exact floating-point equality/inequality against non-zero literal (use FMath::IsNearlyEqual)",
                        raw_lines[idx - 1],
                    )

        # CPP-S5009: bCanEverTick = true in Actor/Component ctor with no Tick/TickComponent implementation
        if is_cpp and re.search(r"\bPrimary(?:Actor|Component)Tick\.bCanEverTick\s*=\s*true\s*;", clean):
            if (
                not re.search(r"::(?:Tick|TickComponent)\s*\(", clean)
                and not re.search(r"\bPrimary(?:Actor|Component)Tick\.bStartWithTickEnabled\s*=\s*false\s*;", clean)
            ):
                m = re.search(r"\bPrimary(?:Actor|Component)Tick\.bCanEverTick\s*=\s*true\s*;", clean)
                ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                emit(
                    "CPP-S5009", "MAJOR", "01_CppQuality", ln,
                    "Enables bCanEverTick=true without implementing Tick()/TickComponent() (wastes per-frame tick registration)",
                    raw_lines[ln - 1],
                )

        # Function-level analyses (CPP-S138, S3776, S5008, UE-LYRA-008, UE-DT-002, UE-ANIM-001/002, UE-UI-001, UE-GM-001)
        funcs: List[Dict[str, Any]] = []
        if is_cpp:
            if nlines > 800:
                emit(
                    "CPP-S138", "MAJOR", "01_CppQuality", 1,
                    f"Runtime source file exceeds 800L monolith cap ({nlines}L)",
                )
            funcs = analyze_cpp_functions(clean_lines)
            for fn in funcs:
                if fn["length"] > 120:
                    emit(
                        "CPP-S138", "MAJOR", "01_CppQuality", fn["start_line"],
                        f"Function body exceeds 120L ({fn['length']}L): {fn['sig']}", fn["sig"],
                    )
                if fn["max_rel_depth"] >= 5:
                    emit(
                        "CPP-S3776", "MAJOR", "01_CppQuality", fn["deepest_line"],
                        f"Deep control-flow nesting (depth={fn['max_rel_depth']} >= 5) in {fn['sig']}",
                        raw_lines[fn["deepest_line"] - 1],
                    )
                for scan_ln in fn["hot_actor_scan_lines"]:
                    emit(
                        "UE-LYRA-008", "MAJOR", "02_PawnAndVehicle", scan_ln,
                        f"World actor scan inside hot method ({fn['sig']})", raw_lines[scan_ln - 1],
                    )
                for dt_ln in fn["hot_dt_scan_lines"]:
                    emit(
                        "UE-DT-002", "MAJOR", "06_DataTables", dt_ln,
                        f"DataTable GetAllRows/ForeachRow inside hot method ({fn['sig']})", raw_lines[dt_ln - 1],
                    )
                for tag_ln in fn["hot_tag_req_lines"]:
                    emit(
                        "CPP-S5008", "MAJOR", "01_CppQuality", tag_ln,
                        f"Dynamic FGameplayTag::RequestGameplayTag inside hot method ({fn['sig']}) — cache native UE_DEFINE_GAMEPLAY_TAG",
                        raw_lines[tag_ln - 1],
                    )

        # CPP-S2259: Chained null-deref on UE accessors
        if is_cpp:
            for idx, c_ln in enumerate(clean_lines):
                for m in CHAINED_NULL_ACCESSOR_RE.finditer(c_ln):
                    if not is_line_null_guarded(c_ln, m, clean_lines, idx):
                        emit(
                            "CPP-S2259", "CRITICAL", "01_CppQuality", idx + 1,
                            "Unchecked chained dereference on nullable UE accessor", raw_lines[idx],
                        )
                        break

        # CPP-S5000: Mutable static containers, C-style UObject casts, non-UE-bridge const_cast
        for m in re.finditer(
            r"\bstatic\s+(?!const\b)(?:TMap|TArray|TSet|TMultiMap)\s*<[^;{}()]+>\s+[A-Za-z_]\w*\s*(?:[=;\{]|$)",
            clean,
        ):
            ln = clean.count("\n", 0, m.start()) + 1
            emit(
                "CPP-S5000", "CRITICAL", "01_CppQuality", ln,
                "Mutable process-level static container leaks across PIE worlds and bypasses GC",
                raw_lines[ln - 1],
                slot_found=slot or "Global/FileScope",
                canonical_owner="SLOT-10:WorldSubsystem",
            )
        for m in re.finditer(
            r"(?:[=(,?:!+\-*/]|\breturn)\s*\(\s*(?:const\s+)?[UA][A-Z]\w+\s*\*\s*\)\s*(?!(?:const|override|final|noexcept)\b)[A-Za-z_(&]",
            clean,
        ):
            ln = clean.count("\n", 0, m.start()) + 1
            emit(
                "CPP-S5000", "CRITICAL", "01_CppQuality", ln,
                "C-style cast on UObject/AActor pointer bypasses UE reflection Cast<>",
                raw_lines[ln - 1],
            )
        for m in re.finditer(r"\bconst_cast\s*<", clean):
            ln = clean.count("\n", 0, m.start()) + 1
            ctx = "\n".join(clean_lines[max(0, ln - 6) : min(nlines, ln + 2)])
            if not UE_ENGINE_CONST_BRIDGE_RE.search(ctx):
                emit(
                    "CPP-S5000", "MINOR", "01_CppQuality", ln,
                    "const_cast<> breaks const contract (verify necessity or use mutable/non-const API)",
                    raw_lines[ln - 1],
                )

        # =====================================================================
        # CATEGORY 02: Pawn, CharacterBase & Vehicle Boundaries
        # =====================================================================
        # ARCH-BOUNDARY-003: CharacterBase branching on UsesPlayerStateAbilitySystem or >180L thin-shell
        if slot == "SLOT-03:CharacterBase" and is_cpp:
            for m in re.finditer(r"\bif\s*\([^)]*(?:UsesPlayerStateAbilitySystem|bUsePlayerStateASC)\b", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "ARCH-BOUNDARY-003", "CRITICAL", "02_PawnAndVehicle", ln,
                    "CharacterBase branches on PlayerState ASC ownership (isolate via PlayerCharacter vs AICharacter polymorphism)",
                    raw_lines[ln - 1],
                    slot_found="SLOT-03:CharacterBase",
                    canonical_owner="SLOT-03:PolymorphicSubclasses",
                )
            if nlines > 180:
                emit(
                    "ARCH-BOUNDARY-003", "MAJOR", "02_PawnAndVehicle", 1,
                    f"CharacterBase exceeds Lyra 180L thin-shell ceiling ({nlines}L)",
                    slot_found="SLOT-03:CharacterBase",
                    canonical_owner="SLOT-03:ThinShell<=180L",
                )

        # UE-MAPLE-005: Asymmetric OnAbilitySystemReady subscription without OnAbilitySystemCleared
        if is_cpp and re.search(r"OnAbilitySystemReady\s*\.\s*Add", clean):
            if "OnAbilitySystemCleared" not in clean:
                m = re.search(r"OnAbilitySystemReady\s*\.\s*Add", clean)
                ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                emit(
                    "UE-MAPLE-005", "CRITICAL", "02_PawnAndVehicle", ln,
                    "Subscribes OnAbilitySystemReady without paired OnAbilitySystemCleared (corpse can hijack shared PlayerState ASC)",
                    raw_lines[ln - 1],
                )

        # UE-PAWN-002: Vehicle header implementing ICombatSystemInterface without mandatory GetCombatManager_Implementation (or GetCombatMesh_Implementation on non-ACharacter APawn)
        if slot == "SLOT-07:Vehicle" and is_h and re.search(r"public\s+ICombatSystemInterface\b", clean):
            inherits_character = bool(re.search(r"public\s+ACharacter\b", clean))
            missing_mgr = "GetCombatManager_Implementation" not in clean
            missing_mesh_on_pawn = (not inherits_character) and ("GetCombatMesh_Implementation" not in clean)
            if missing_mgr or missing_mesh_on_pawn:
                m = re.search(r"public\s+ICombatSystemInterface\b", clean)
                ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                emit(
                    "UE-PAWN-002", "CRITICAL", "02_PawnAndVehicle", ln,
                    "Vehicle implements ICombatSystemInterface without GetCombatManager_Implementation / GetCombatMesh_Implementation",
                    raw_lines[ln - 1],
                )

        # UE-PAWN-003: Pawn/Character hardcoding bAlwaysRelevant = true
        if is_cpp and ("character" in rel_low or "pawn" in rel_low) and "gamestate" not in rel_low:
            for m in re.finditer(r"\bbAlwaysRelevant\s*=\s*true\s*;", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-PAWN-003", "MAJOR", "02_PawnAndVehicle", ln,
                    "Pawn/Character hardcodes bAlwaysRelevant=true (causes O(N^2) net relevancy bandwidth bloat)",
                    raw_lines[ln - 1],
                )

        # =====================================================================
        # CATEGORY 03: CharacterMovementComponent (CMC) & Displacement SSOT
        # =====================================================================
        if slot == "SLOT-05:HumanoidCMC" and is_cpp:
            # ARCH-BOUNDARY-005: Vehicle/UI concrete includes (exempting L0 *Interface.h) or MaxWalkSpeed mutation outside GetMaxSpeed()/ctor
            for m in re.finditer(r'#include\s+"([^"]*(?:Vehicle|UserWidget|CommonActivatableWidget)[^"]*\.h)"', clean):
                inc_hdr = m.group(1)
                if inc_hdr.endswith("Interface.h"):
                    continue
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "ARCH-BOUNDARY-005", "CRITICAL", "03_MovementCMC", ln,
                    f"Humanoid CMC includes misplaced concrete Vehicle/UI domain header ({inc_hdr})",
                    raw_lines[ln - 1],
                    slot_found="SLOT-05:HumanoidCMC",
                    canonical_owner="SLOT-07:Vehicle / SLOT-09:UIWidget",
                )
            for fn in funcs:
                if fn["is_get_max_speed_or_ctor"]:
                    continue
                body = "\n".join(clean_lines[fn["start_line"] - 1 : fn["end_line"]])
                m_spd = re.search(r"\bMaxWalkSpeed\s*=", body)
                if m_spd:
                    ln = fn["start_line"] + body.count("\n", 0, m_spd.start())
                    emit(
                        "ARCH-BOUNDARY-005", "CRITICAL", "03_MovementCMC", ln,
                        f"Mutates MaxWalkSpeed directly outside GetMaxSpeed()/ctor in {fn['sig']} (breaks CMC rollback prediction)",
                        raw_lines[ln - 1],
                        slot_found="SLOT-05:HumanoidCMC(Callback)",
                        canonical_owner="SLOT-05:HumanoidCMC::GetMaxSpeed()",
                    )
            # UE-CMC-001: Wall-clock FPlatformTime::Seconds / FApp::GetCurrentTime in CMC
            for m in re.finditer(r"\b(?:FPlatformTime::Seconds|FApp::GetCurrentTime)\s*\(", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-CMC-001", "CRITICAL", "03_MovementCMC", ln,
                    "CMC uses wall-clock FPlatformTime/FApp time (breaks deterministic prediction & rollback; use simulation/world time)",
                    raw_lines[ln - 1],
                )
            # UE-CMC-003: Asymmetric FSavedMove_Character subclass
            if re.search(r"::SetMoveFor\s*\(", clean) and not re.search(r"::PrepMoveFor\s*\(", clean):
                m = re.search(r"::SetMoveFor\s*\(", clean)
                ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                emit(
                    "UE-CMC-003", "CRITICAL", "03_MovementCMC", ln,
                    "FSavedMove subclass implements SetMoveFor without paired PrepMoveFor (corrupts network replay/rollback)",
                    raw_lines[ln - 1],
                )

        # UE-CMC-002: Dual-displacement AddActorWorldOffset in CMC or GameplayAbility
        if is_cpp and slot in ("SLOT-05:HumanoidCMC", "SLOT-06:GameplayAbility"):
            for m in re.finditer(r"\bAddActorWorldOffset\s*\(", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-CMC-002", "CRITICAL", "03_MovementCMC", ln,
                    "Direct AddActorWorldOffset bypasses CMC prediction / RootMotionSource single-source displacement",
                    raw_lines[ln - 1],
                )

        # UE-CMC-004: GameplayAbility calling legacy imperative CMC motion helpers
        if is_cpp and slot == "SLOT-06:GameplayAbility":
            for m in re.finditer(r"\b(?:StartCombatMovementControl|ClearCombatMovementControl|StopGroundRun)\s*\(", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-CMC-004", "CRITICAL", "03_MovementCMC", ln,
                    "GameplayAbility invokes legacy imperative CMC motion API (use baked RootMotion or UAbilityTask_MotionProfile)",
                    raw_lines[ln - 1],
                )

        # =====================================================================
        # CATEGORY 04: UInterface, L2/L3 DAG & Decoupling
        # =====================================================================
        # UE-MAPLE-001: Raw Cast<I(Combat|Maple|Inventory|Interaction|Faction|Bot|Input|Perception)*Interface>
        if is_cpp:
            for m in re.finditer(
                r"\bCast\s*<\s*(I(?:Combat|Maple|Inventory|Interaction|Faction|Bot|Input|Perception)\w*Interface)\s*>",
                clean,
            ):
                iface_name = m.group(1)
                if iface_name in cpp_only_interfaces:
                    continue
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-MAPLE-001", "MAJOR", "04_Interfaces", ln,
                    f"Raw Cast<{iface_name}> bypasses Blueprint interface implementations (use Implements<U*Interface>() + Execute_*)",
                    raw_lines[ln - 1],
                )

        # UE-MAPLE-003: GameplayAbility reverse-including concrete *Character.h
        if slot == "SLOT-06:GameplayAbility":
            for m in re.finditer(r'#include\s+"([^"]*Character\.h)"', clean):
                inc = m.group(1)
                if inc.endswith("GameFramework/Character.h") or inc.endswith("MapleGASCharacter.h"):
                    continue
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-MAPLE-003", "MAJOR", "04_Interfaces", ln,
                    f"GameplayAbility reverse-includes concrete Character header ({inc}) — collaborate via FGameplayAbilityActorInfo & narrow interface",
                    raw_lines[ln - 1],
                    slot_found="SLOT-06:GameplayAbility",
                    canonical_owner="SLOT-03:NarrowInterface",
                )

        # ARCH-BOUNDARY-004: ASC (L2) reverse-including L3 domain headers
        if slot == "SLOT-04:AbilitySystemComponent":
            for m in re.finditer(r'#include\s+"([^"]*(?:Vehicle|Lobby|Training|Widget|Hud|HUD|MatchFlow|StageMechanic)[^"]*\.h)"', clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "ARCH-BOUNDARY-004", "CRITICAL", "04_Interfaces", ln,
                    f"ASC (L2) reverse-includes L3 domain header ({m.group(1)})",
                    raw_lines[ln - 1],
                    slot_found="SLOT-04:AbilitySystemComponent",
                    canonical_owner="SLOT-04:L0Interface",
                )

        # UE-IFACE-001: Combat/Ability code hard-casting concrete PlayerCameraManager or PlayerCharacter
        if is_cpp and slot == "SLOT-06:GameplayAbility":
            for m in re.finditer(r"\bCast\s*<\s*A(?!Character\b|Pawn\b|Actor\b|PlayerController\b|Controller\b)[A-Za-z_]\w*(?:PlayerCameraManager|PlayerCharacter|HeroCharacter)\s*>", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-IFACE-001", "MAJOR", "04_Interfaces", ln,
                    "GameplayAbility hard-casts to concrete PlayerCharacter/CameraManager (use narrow UInterface instead)",
                    raw_lines[ln - 1],
                )

        # =====================================================================
        # CATEGORY 05: DataAssets, Soft References & GC
        # =====================================================================
        # UE-LYRA-001: Runtime non-Debug hardcoded TEXT("/Game/...")
        for m in re.finditer(r'TEXT\(\s*"(/Game/[^"]+)"\s*\)', clean):
            ln = clean.count("\n", 0, m.start()) + 1
            asset_path = m.group(1)
            pkg = asset_path.split(".")[0]
            in_ini = pkg in ini_refs
            runtime_cpp_game_refs.append({"file": rel, "line": ln, "scope": scope, "path": asset_path, "pkg": pkg})
            emit(
                "UE-LYRA-001", "BLOCKER" if not in_ini else "MAJOR", "05_DataAssets", ln,
                f"Runtime hardcoded /Game/ string ({'NOT in Config/*.ini — Shipping Cook drop risk' if not in_ini else 'in INI but fragile on rename'}): {asset_path}",
                raw_lines[ln - 1],
                slot_found=slot or "RuntimeCpp",
                canonical_owner="SLOT-10:AssetPipeline(DataAsset/DeveloperSettings)",
            )

        # UE-LYRA-002: Runtime Sync Loads split by P1 Live Gameplay vs P2 UI Preview vs Cold Init
        tier = classify_sync_load_tier(rel)
        for m in re.finditer(
            r"(?:\b(?:LoadSynchronous|StaticLoadObject)\s*\(|\b(?:LoadObject|LoadClass)\s*<[^>]+>\s*\(|\.\s*TryLoad\s*\()",
            clean,
        ):
            ln = clean.count("\n", 0, m.start()) + 1
            if tier == "cold_init":
                metrics["sync_loads_cold_init"] += 1
            elif tier == "p1_live_gameplay":
                emit(
                    "UE-LYRA-002", "CRITICAL", "05_DataAssets", ln,
                    "P1 live gameplay/combat/character/VFX/anim hot-path synchronous asset load (use RequestAsyncLoad preload)",
                    raw_lines[ln - 1],
                )
            else:
                emit(
                    "UE-LYRA-002", "MAJOR", "05_DataAssets", ln,
                    "P2 UI/Preview synchronous asset load (prefer async preload to avoid tab-switch hitch)",
                    raw_lines[ln - 1],
                )

        # UE-LYRA-005: Non-UPROPERTY UObject*/TObjectPtr members inside brace-tracked UCLASS/USTRUCT
        if is_h:
            pending_utype = False
            in_utype = False
            utype_depth = 0
            for idx, line in enumerate(clean_lines):
                if "UCLASS(" in line or "USTRUCT(" in line:
                    pending_utype = True
                opens = line.count("{")
                closes = line.count("}")
                if pending_utype and opens > 0:
                    in_utype = True
                    pending_utype = False
                    utype_depth = opens - closes
                    if utype_depth <= 0:
                        in_utype = False
                        utype_depth = 0
                    continue
                if in_utype:
                    if re.match(
                        r"^\s*(?:TObjectPtr<\s*[UA][A-Z]\w+\s*>|[UA][A-Z]\w+\s*\*)\s+\w+\s*(?:=\s*nullptr)?\s*;",
                        line,
                    ):
                        if not any(tok in line for tok in ("static ", "const ", "TWeakObjectPtr", "TSoftObjectPtr")):
                            prev = "\n".join(clean_lines[max(0, idx - 4) : idx])
                            if "UPROPERTY(" not in prev:
                                emit(
                                    "UE-LYRA-005", "CRITICAL", "05_DataAssets", idx + 1,
                                    "UObject*/TObjectPtr member inside UCLASS/USTRUCT without UPROPERTY (use UPROPERTY or TWeakObjectPtr)",
                                    raw_lines[idx],
                                )
                    utype_depth += opens - closes
                    if utype_depth <= 0:
                        in_utype = False
                        utype_depth = 0

        # =====================================================================
        # CATEGORY 06: DataTables
        # =====================================================================
        # UE-DT-001: Unchecked FindRow<T>(...)-> direct dereference
        if is_cpp:
            for idx, c_ln in enumerate(clean_lines, 1):
                if re.search(r"\bFindRow\s*<[^>]+>\s*\([^;]*\)\s*->", c_ln):
                    emit(
                        "UE-DT-001", "CRITICAL", "06_DataTables", idx,
                        "Unchecked chained dereference on DataTable->FindRow<T>()-> (null-check row pointer first)",
                        raw_lines[idx - 1],
                    )

        # =====================================================================
        # CATEGORY 07: PlayerState Modularity & FFastArraySerializer
        # =====================================================================
        if slot == "SLOT-01:PlayerState":
            # ARCH-BOUNDARY-001: Visual/collision/montage symbols in PlayerState
            for m in re.finditer(r"\b(?:USkeletalMeshComponent|UStaticMeshComponent|UCapsuleComponent|PlayAnimMontage|Montage_Play)\b", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "ARCH-BOUNDARY-001", "CRITICAL", "07_PlayerState", ln,
                    f"PlayerState references visual/collision/montage symbol ({m.group(0)}) belonging to Character/GA",
                    raw_lines[ln - 1],
                    slot_found="SLOT-01:PlayerState",
                    canonical_owner="SLOT-03:Character / SLOT-06:GameplayAbility",
                )
                break
            # UE-PS-002: Top-level PlayerState replicated field bloat (> 4)
            if is_h:
                rep_props = list(re.finditer(r"UPROPERTY\s*\([^)]*\bReplicated(?:Using)?\b[^)]*\)", clean))
                if len(rep_props) > 4:
                    ln = clean.count("\n", 0, rep_props[4].start()) + 1
                    emit(
                        "UE-PS-002", "MAJOR", "07_PlayerState", ln,
                        f"PlayerState declares {len(rep_props)} top-level Replicated properties (> 4 Lyra cap; extract gameplay state to UActorComponent / FGameplayTagStackContainer)",
                        raw_lines[ln - 1],
                        slot_found="SLOT-01:PlayerState",
                        canonical_owner="SLOT-01:PlayerStateComponent",
                    )

        # UE-PS-001: FFastArraySerializer subclass missing WithNetDeltaSerializer trait
        if is_h:
            for m in re.finditer(r"\bstruct\s+(?:[A-Z0-9_]+\s+)?(F[A-Za-z_]\w*)\s*:\s*public\s+FFastArraySerializer\b", clean):
                struct_name = m.group(1)
                if not re.search(rf"TStructOpsTypeTraits\s*<\s*{re.escape(struct_name)}\s*>[\s\S]{{0,300}}WithNetDeltaSerializer\s*=\s*true", clean):
                    ln = clean.count("\n", 0, m.start()) + 1
                    emit(
                        "UE-PS-001", "CRITICAL", "07_PlayerState", ln,
                        f"FFastArraySerializer `{struct_name}` missing TStructOpsTypeTraits with WithNetDeltaSerializer = true",
                        raw_lines[ln - 1],
                    )

        # =====================================================================
        # CATEGORY 08: MVVM ViewModels
        # =====================================================================
        if slot == "SLOT-08:ViewModel":
            # UE-VM-001: ViewModel holding or referencing UWidget / SWidget
            for m in re.finditer(r"\b(?:UUserWidget|UWidget|SWidget|UCommonActivatableWidget|UButton)\b", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-VM-001", "CRITICAL", "08_ViewModel", ln,
                    f"MVVM ViewModel references UI Widget type `{m.group(0)}` (inverts MVVM dependency; push state via FieldNotify)",
                    raw_lines[ln - 1],
                    slot_found="SLOT-08:ViewModel",
                    canonical_owner="SLOT-09:UIWidget",
                )
                break
            # UE-VM-002: ViewModel using Tick / FTickableGameObject polling
            for m in re.finditer(r"\b(?:FTickableGameObject|::Tick\s*\()\b", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-VM-002", "MAJOR", "08_ViewModel", ln,
                    "MVVM ViewModel polls via Tick/FTickableGameObject instead of event-driven FieldNotify broadcasts",
                    raw_lines[ln - 1],
                )
                break
            # UE-VM-003: ViewModel binding delegates without RemoveAll/RemoveDynamic cleanup
            if is_cpp and re.search(r"\.(?:AddUObject|AddDynamic|AddWeakLambda)\s*\(", clean):
                if not re.search(r"\.(?:RemoveAll|RemoveDynamic|Remove)\s*\(", clean):
                    m = re.search(r"\.(?:AddUObject|AddDynamic|AddWeakLambda)\s*\(", clean)
                    ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                    emit(
                        "UE-VM-003", "MAJOR", "08_ViewModel", ln,
                        "ViewModel binds delegate(s) with no paired RemoveAll(this)/RemoveDynamic cleanup on Deinitialize",
                        raw_lines[ln - 1],
                    )

        # =====================================================================
        # CATEGORY 09: Widgets & CommonUI
        # =====================================================================
        if slot == "SLOT-09:UIWidget":
            # ARCH-BOUNDARY-008: Business UI Widget directly coupling ASC / GameState / PlayerState
            for m in re.finditer(r"\b(?:UAbilitySystemComponent|GetAbilitySystemComponent|GetGameState\s*<|AGameStateBase)\b", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "ARCH-BOUNDARY-008", "MAJOR", "09_WidgetCommonUI", ln,
                    f"Business UI Widget directly accesses {m.group(0)} instead of MVVM ViewModel + FieldNotify",
                    raw_lines[ln - 1],
                    slot_found="SLOT-09:UIWidget",
                    canonical_owner="SLOT-08:ViewModel",
                )
                break
            if is_cpp:
                # UE-LYRA-007: CommonUI input mode & button governance
                for m in re.finditer(r"\b(?:SetInputMode|SetShowMouseCursor)\s*\(", clean):
                    ln = clean.count("\n", 0, m.start()) + 1
                    emit(
                        "UE-LYRA-007", "MAJOR", "09_WidgetCommonUI", ln,
                        "Business Widget calls SetInputMode/SetShowMouseCursor directly (route via UCommonActivatableWidget::GetDesiredInputConfig)",
                        raw_lines[ln - 1],
                        slot_found="SLOT-09:UIWidget",
                        canonical_owner="SLOT-09:CommonUI(GetDesiredInputConfig)",
                    )
                for m in re.finditer(r"\b(?:NewObject|CreateWidget|ConstructWidget)\s*<\s*UButton\s*>", clean):
                    ln = clean.count("\n", 0, m.start()) + 1
                    emit(
                        "UE-LYRA-007", "MAJOR", "09_WidgetCommonUI", ln,
                        "Business Widget constructs raw UButton instead of UCommonButtonBase",
                        raw_lines[ln - 1],
                        slot_found="SLOT-09:UIWidget",
                        canonical_owner="SLOT-09:CommonUI(UCommonButtonBase)",
                    )
                # UE-UI-001: Business Widget polling gameplay state inside NativeTick
                for fn in funcs:
                    if fn["is_native_tick"]:
                        body = "\n".join(clean_lines[fn["start_line"] - 1 : fn["end_line"]])
                        if re.search(r"\b(?:GetOwningPlayerPawn|GetPlayerState|GetGameState|GetAbilitySystemComponent|GetWorld)\s*\(", body):
                            emit(
                                "UE-UI-001", "MAJOR", "09_WidgetCommonUI", fn["start_line"],
                                "Business Widget polls world/gameplay state inside NativeTick (push updates via ViewModel FieldNotify)",
                                fn["sig"],
                            )

        # =====================================================================
        # CATEGORY 10: GameMode, Net Security, Timers & Dedicated Server
        # =====================================================================
        # UE-LYRA-003: Server RPC missing WithValidation & Reliable NetMulticast
        for m in re.finditer(r"UFUNCTION\s*\(([^)]*\bServer\b[^)]*)\)", clean):
            ln = clean.count("\n", 0, m.start()) + 1
            args = m.group(1)
            metrics["server_rpc_total"] += 1
            if "WithValidation" not in args:
                sig = raw_lines[ln].strip() if ln < nlines else ""
                emit(
                    "UE-LYRA-003", "BLOCKER", "10_GameModeSecurity", ln,
                    "Server RPC missing WithValidation (violates Fail-Closed protocol boundary)", sig,
                )
        for m in re.finditer(r"UFUNCTION\s*\(([^)]*\bNetMulticast\b[^)]*)\)", clean):
            ln = clean.count("\n", 0, m.start()) + 1
            args = m.group(1)
            metrics["net_multicast_total"] += 1
            if re.search(r"\bReliable\b", args):
                sig = raw_lines[ln].strip() if ln < nlines else ""
                emit(
                    "UE-LYRA-003", "BLOCKER", "10_GameModeSecurity", ln,
                    "Reliable NetMulticast RPC risks saturating reliable bunch buffer / client disconnect", sig,
                )

        # UE-LYRA-006: Anonymous SetTimer without ClearTimer
        if is_cpp and "SetTimer(" in clean:
            if "ClearTimer(" not in clean and "ClearAllTimersForObject(" not in clean:
                m = re.search(r"\bSetTimer\s*\(", clean)
                ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                window = "\n".join(clean_lines[max(0, ln - 8) : min(nlines, ln + 10)])
                uses_weak_lambda = "CreateLambda" in window and "TWeakObjectPtr" in window
                emit(
                    "UE-LYRA-006", "MINOR" if uses_weak_lambda else "MAJOR", "10_GameModeSecurity", ln,
                    (
                        "One-shot TWeakObjectPtr lambda SetTimer() has no ClearTimer() (safe from UAF, verify round/reset cancellation)"
                        if uses_weak_lambda
                        else "SetTimer() used without any ClearTimer()/ClearAllTimersForObject() cleanup in file"
                    ),
                    raw_lines[ln - 1],
                )

        # UE-LYRA-009: Non-UI, non-GameplayCueNotify runtime file creating Niagara/MID without DS guard
        is_gcn_file = ("gameplaycuenotify" in rel_low) or bool(re.search(r"\b[UA]GameplayCueNotify_", clean))
        if is_cpp and not is_ui_file(rel) and not is_gcn_file:
            has_ds_guard = bool(re.search(r"\b(?:NM_DedicatedServer|IsRunningDedicatedServer|IsNetMode)\b", clean))
            if not has_ds_guard:
                for m in re.finditer(r"\b(?:UMaterialInstanceDynamic::Create|UNiagaraFunctionLibrary::SpawnSystem)\w*\s*\(", clean):
                    ln = clean.count("\n", 0, m.start()) + 1
                    emit(
                        "UE-LYRA-009", "MAJOR", "10_GameModeSecurity", ln,
                        "Creates MID or Niagara VFX in non-UI/non-GCN runtime file with no NM_DedicatedServer guard",
                        raw_lines[ln - 1],
                    )
                    break

        # UE-GM-001: GameMode::PreLogin fail-open on uninitialized/None flow mode
        if slot == "SLOT-11:GameMode" and is_cpp:
            for fn in funcs:
                if fn["is_pre_login"]:
                    body = "\n".join(clean_lines[fn["start_line"] - 1 : fn["end_line"]])
                    if re.search(r"FlowMode\s*==\s*[\w:]*None[\s\S]{0,120}\breturn\s*;", body) and "ErrorMessage" not in body:
                        emit(
                            "UE-GM-001", "CRITICAL", "10_GameModeSecurity", fn["start_line"],
                            "GameMode::PreLogin fails OPEN (returns without setting ErrorMessage when FlowMode is None/uninitialized)",
                            fn["sig"],
                        )
                    elif "ErrorMessage" not in body and "Super::PreLogin" not in body:
                        emit(
                            "UE-GM-001", "CRITICAL", "10_GameModeSecurity", fn["start_line"],
                            "GameMode::PreLogin override neither checks/assigns ErrorMessage nor delegates to Super::PreLogin (Fail-Open)",
                            fn["sig"],
                        )

        # =====================================================================
        # CATEGORY 11: GAS / GA / GE / GC Ownership
        # =====================================================================
        # UE-LYRA-004: Replicated ExecuteGameplayCue, deprecated ReplicatedLooseTag, irreversible ASC teardown
        for m in re.finditer(r"(?:->|\.)ExecuteGameplayCue\s*\(", clean):
            ln = clean.count("\n", 0, m.start()) + 1
            emit(
                "UE-LYRA-004", "CRITICAL", "11_GAS_GA_GE_GC", ln,
                "Replicated ExecuteGameplayCue() wastes bandwidth & strips RawMagnitude in Mixed mode (use ExecuteGameplayCueLocally)",
                raw_lines[ln - 1],
            )
        for m in re.finditer(r"\b(?:Add|Remove)ReplicatedLooseGameplayTag(?:s)?\s*\(", clean):
            ln = clean.count("\n", 0, m.start()) + 1
            if is_in_legacy_engine_else_branch(raw_lines, ln):
                continue
            emit(
                "UE-LYRA-004", "CRITICAL", "11_GAS_GA_GE_GC", ln,
                "Deprecated UE 5.7 ReplicatedLooseGameplayTag API (use Add/RemoveLooseGameplayTags with EGameplayTagReplicationState)",
                raw_lines[ln - 1],
            )
        is_self_guarded_asc_file = "abilitysystemcomponent" in rel_low and "IsPersistentPlayerStateOwner" in clean
        for m in re.finditer(r"\b(?:ResetAbilitySystemComponent|DestroyActiveState)\s*\(", clean):
            ln = clean.count("\n", 0, m.start()) + 1
            c_ln = clean_lines[ln - 1]
            if re.search(r"\bvirtual\s+void\s+(?:ResetAbilitySystemComponent|DestroyActiveState)\s*\(", c_ln):
                continue
            if re.search(r"(?:Super|\w+AbilitySystemComponent)::(?:ResetAbilitySystemComponent|DestroyActiveState)\s*\(", c_ln):
                continue
            if is_self_guarded_asc_file and not re.search(r"(?:->|\.)\s*(?:ResetAbilitySystemComponent|DestroyActiveState)\s*\(", c_ln):
                continue
            prev_ctx = "\n".join(clean_lines[max(0, ln - 10) : ln])
            if "GetOwnerActor() == GetOwner()" in prev_ctx:
                continue
            if re.search(r"(?:InOwnerActor|OwnerActor)\s*!=\s*(?:InAvatarActor|AvatarActor)", prev_ctx) and "else" in prev_ctx:
                continue
            emit(
                "UE-LYRA-004", "CRITICAL", "11_GAS_GA_GE_GC", ln,
                "Irreversible ASC teardown risks permanently poisoning persistent PlayerState ASC",
                raw_lines[ln - 1],
            )

        # UE-MAPLE-004: Shadow Montage outside Abilities / Tasks / ASC (incl. split ASC TUs) / Animation / UI Preview
        in_allowed_montage_zone = (
            "/abilities/" in rel_low
            or "/tasks/" in rel_low
            or "abilitysystemcomponent" in rel_low
            or ("abilitysystem" in rel_low and "montage" in rel_low)
            or bool(re.search(r"\bU[A-Za-z_]\w*AbilitySystemComponent::", clean))
            or "/animation/" in rel_low
            or "/preview/" in rel_low
            or "animinstance" in rel_low
        )
        if is_cpp and not in_allowed_montage_zone:
            for m in re.finditer(r"(?:->|\.)(?:PlayAnimMontage|Montage_Play|CurrentMontageStop)\s*\(|\bMulticast\w*Montage\w*\s*\(", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-MAPLE-004", "CRITICAL", "11_GAS_GA_GE_GC", ln,
                    "Shadow montage call outside GameplayAbility/ASC/Preview violates single-responsibility GAS animation ownership",
                    raw_lines[ln - 1],
                    slot_found=slot or "NonAbilityRuntime",
                    canonical_owner="SLOT-06:GameplayAbility / SLOT-04:ASC",
                )

        # ARCH-BOUNDARY-006: GameplayAbility calling raw SetActorRotation / SetControlRotation
        if slot == "SLOT-06:GameplayAbility" and is_cpp:
            for m in re.finditer(r"\b(?:SetActorRotation|SetControlRotation)\s*\(", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "ARCH-BOUNDARY-006", "CRITICAL", "11_GAS_GA_GE_GC", ln,
                    "GameplayAbility mutates Actor/Control rotation directly (bypasses CMC prediction authority)",
                    raw_lines[ln - 1],
                    slot_found="SLOT-06:GameplayAbility",
                    canonical_owner="SLOT-05:HumanoidCMC",
                )

        # UE-GAS-001: External non-GA component/subsystem applying Infinite lock GE with manual FTimer removal
        if is_cpp and slot != "SLOT-06:GameplayAbility" and "/abilities/" not in rel_low:
            if "EGameplayEffectDurationType::Infinite" in clean and "DynamicGrantedTags" in clean and "SetTimer" in clean:
                m = re.search(r"EGameplayEffectDurationType::Infinite", clean)
                ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                emit(
                    "UE-GAS-001", "CRITICAL", "11_GAS_GA_GE_GC", ln,
                    "Non-GA component applies Infinite DynamicGrantedTags GE paired with manual FTimer removal (use GA ActivationOwnedTags or HasDuration GE)",
                    raw_lines[ln - 1],
                )

        # =====================================================================
        # CATEGORY 12 (Runtime): Actor Pool & Event Bus
        # =====================================================================
        # UE-MAPLE-002: Unpooled SpawnActor<*Projectile*> in Combat/Ability hot paths
        if is_cpp and ("pool" not in rel_low) and any(d in rel_low for d in ("/combat/", "/abilitysystem/")):
            for m in re.finditer(r"\bSpawnActor(?:Deferred)?\s*<\s*[A-Za-z_]\w*Projectile\w*\s*>", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-MAPLE-002", "MAJOR", "12_PoolNotifyTests", ln,
                    "Direct SpawnActor<*Projectile*> in combat path bypasses UMapleCombatActorPoolComponent",
                    raw_lines[ln - 1],
                    slot_found=slot or "CombatPath",
                    canonical_owner="SLOT-08:ActorPool(UMapleCombatActorPoolComponent)",
                )

        # UE-POOL-001: Non-GA component/ASC subscribing GenericGameplayEventCallbacks (hijacking AnimNotify bus)
        if is_cpp and slot != "SLOT-06:GameplayAbility" and "/abilities/" not in rel_low and "/tasks/" not in rel_low:
            for m in re.finditer(r"\bGenericGameplayEventCallbacks\s*\.\s*FindOrAdd\s*\([^)]*\)\s*\.\s*Add\w*\s*\(|\bAddGameplayEventTagContainerDelegate\s*\(", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-POOL-001", "CRITICAL", "12_PoolNotifyTests", ln,
                    "Non-GA component/ASC subscribes GenericGameplayEventCallbacks directly (active GA must consume AnimNotify events and issue narrow commands)",
                    raw_lines[ln - 1],
                )

        # =====================================================================
        # CATEGORY 13: AnimInstance & Linked Anim Layer C++ Hygiene
        # =====================================================================
        if slot == "SLOT-12:AnimInstance" and is_cpp:
            for fn in funcs:
                body = "\n".join(clean_lines[fn["start_line"] - 1 : fn["end_line"]])
                # UE-ANIM-001: Game-thread-only world/actor/ASC mutations inside NativeThreadSafeUpdateAnimation
                if fn["is_thread_safe_anim"]:
                    m_unsafe = re.search(
                        r"\b(?:GetWorld\s*\(|FindComponentByClass\s*<|GetAbilitySystemComponent\s*\(|"
                        r"SetActorLocation|SetActorRotation|AddLooseGameplayTag|PlayAnimMontage|SpawnActor)\b",
                        body,
                    )
                    if m_unsafe:
                        ln = fn["start_line"] + body.count("\n", 0, m_unsafe.start())
                        emit(
                            "UE-ANIM-001", "CRITICAL", "13_AnimInstanceAndLayers", ln,
                            f"NativeThreadSafeUpdateAnimation calls game-thread-only API `{m_unsafe.group(0)}` (worker thread race/crash)",
                            raw_lines[ln - 1],
                        )
                # UE-ANIM-002: Per-frame HasMatchingGameplayTag / GetTagCount polling in anim update
                if fn["is_any_anim_update"]:
                    m_poll = re.search(r"\b(?:HasMatchingGameplayTag|HasAnyMatchingGameplayTags|GetTagCount)\s*\(", body)
                    if m_poll:
                        ln = fn["start_line"] + body.count("\n", 0, m_poll.start())
                        emit(
                            "UE-ANIM-002", "MAJOR", "13_AnimInstanceAndLayers", ln,
                            f"AnimInstance polls `{m_poll.group(0)}` every frame in animation update (bind FGameplayTagBlueprintPropertyMap or RegisterGameplayTagEvent)",
                            raw_lines[ln - 1],
                        )
            # UE-ANIM-003: AnimInstance registering tag/ASC delegate without NativeUninitializeAnimation cleanup
            if re.search(r"\b(?:RegisterGameplayTagEvent|OnAbilitySystemReady)\b", clean):
                if "NativeUninitializeAnimation" not in clean or not re.search(r"\.RemoveAll\s*\(\s*this\s*\)|UnregisterGameplayTagEvent", clean):
                    m = re.search(r"\b(?:RegisterGameplayTagEvent|OnAbilitySystemReady)\b", clean)
                    ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                    emit(
                        "UE-ANIM-003", "CRITICAL", "13_AnimInstanceAndLayers", ln,
                        "AnimInstance binds ASC/GameplayTag delegate without paired NativeUninitializeAnimation + RemoveAll(this) cleanup",
                        raw_lines[ln - 1],
                    )

        # =====================================================================
        # CATEGORY 15: MapleInput (Thin Stateless Handlers & IMC Lifecycle)
        # =====================================================================
        if slot == "SLOT-13:InputHandler":
            # UE-INPUT-001: Stateless UMapleInputHandler must not mutate combat/GAS/physics state directly
            if is_cpp:
                for m in re.finditer(
                    r"\b(?:ApplyGameplayEffectToSelf|ApplyGameplayEffectToTarget|ApplyGameplayEffectSpecToSelf|"
                    r"ApplyGameplayEffectSpecToTarget|LaunchCharacter|PlayAnimMontage|Montage_Play|SpawnActor|SetMaxWalkSpeed)\b",
                    clean,
                ):
                    ln = clean.count("\n", 0, m.start()) + 1
                    emit(
                        "UE-INPUT-001", "CRITICAL", "15_MapleInput", ln,
                        f"UMapleInputHandler mutates gameplay/combat state directly via `{m.group(0)}` (emit intent GameplayEvent to GA instead)",
                        raw_lines[ln - 1],
                        slot_found="SLOT-13:InputHandler",
                        canonical_owner="SLOT-06:GameplayAbility",
                    )
            # UE-INPUT-002: InputHandler must not host Server RPCs or decentralized security allowlists
            for m in re.finditer(
                r"UFUNCTION\s*\([^)]*\bServer\b|\b(?:IsServerGameplayEventAllowed|AllowedServerEventTags|AllowedEventTags)\b",
                clean,
            ):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-INPUT-002", "MAJOR", "15_MapleInput", ln,
                    "Security allowlist or Server RPC placed inside UMapleInputHandler (centralize in UMapleInputManagerComponent)",
                    raw_lines[ln - 1],
                    slot_found="SLOT-13:InputHandler",
                    canonical_owner="SLOT-14:InputManager(UMapleInputManagerComponent)",
                )

        # UE-INPUT-003: Unpaired EnhancedInput AddMappingContext without RemoveMappingContext outside InputManager/PC
        if is_cpp and slot not in ("SLOT-14:InputManager", "SLOT-02:PlayerController"):
            if re.search(r"\bAddMappingContext\s*\(", clean) and not re.search(r"\bRemoveMappingContext\s*\(", clean):
                m = re.search(r"\bAddMappingContext\s*\(", clean)
                ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                emit(
                    "UE-INPUT-003", "MAJOR", "15_MapleInput", ln,
                    "AddMappingContext called outside InputManager/PC without paired RemoveMappingContext (leaks IMC across Possess/Vehicle swaps)",
                    raw_lines[ln - 1],
                )

        # =====================================================================
        # CATEGORY 16: MapleInventory (OwnerOnly Replication, Fragment Purity & Interface)
        # =====================================================================
        # UE-INV-001: Player/Character/PlayerState inventory must use OwnerOnly (not Everyone)
        m_inv_everyone = re.search(
            r"(?:SetInventoryReplicationMode\s*\(\s*EInventoryReplicationMode::Everyone\s*\)|"
            r"\bReplicationMode\s*=\s*EInventoryReplicationMode::Everyone\b)",
            clean,
        )
        if m_inv_everyone:
            is_world_container = any(
                tok in stem for tok in ("chest", "loot", "container", "crate", "vendor", "pickup", "stash", "shared")
            )
            if not is_world_container:
                ln = clean.count("\n", 0, m_inv_everyone.start()) + 1
                emit(
                    "UE-INV-001", "CRITICAL", "16_MapleInventory", ln,
                    "Player/Character inventory sets EInventoryReplicationMode::Everyone (leaks private items & wastes net bandwidth; use OwnerOnly)",
                    raw_lines[ln - 1],
                )

        # UE-INV-002: MapleInventoryItemFragment must remain pure data/GAS metadata (no SpawnActor/Timer/concrete PlayerCharacter cast)
        if is_cpp and "fragment" in stem and ("inventory" in rel_low or "itemfragment" in stem or "accessoryfragment" in stem):
            for m in re.finditer(
                r"\b(?:SpawnActor|PlayAnimMontage|Montage_Play)\b|\bGetTimerManager\s*\(\s*\)\s*\.\s*SetTimer\b|"
                r"\bCast\s*<\s*A(?!Character\b|Pawn\b|Actor\b)[A-Za-z_]\w*PlayerCharacter\s*>",
                clean,
            ):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-INV-002", "MAJOR", "16_MapleInventory", ln,
                    f"Inventory ItemFragment performs impure runtime side effect / concrete cast `{m.group(0)}` (keep Fragments immutable data-driven)",
                    raw_lines[ln - 1],
                )

        # UE-INV-003: Actor/PlayerState implementing IInventorySystemInterface must implement GetInventoryManager_Implementation
        if is_h and re.search(r"public\s+IInventorySystemInterface\b", clean) and "class MAPLEINVENTORY_API IInventorySystemInterface" not in clean:
            if "GetInventoryManager_Implementation" not in clean:
                m = re.search(r"public\s+IInventorySystemInterface\b", clean)
                ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                emit(
                    "UE-INV-003", "CRITICAL", "16_MapleInventory", ln,
                    "Class implements IInventorySystemInterface without GetInventoryManager_Implementation override",
                    raw_lines[ln - 1],
                )

        # =====================================================================
        # CATEGORY 17: MapleBot / AI & StateTree Architecture
        # =====================================================================
        # UE-AI-001: AIController must not run combat/targeting scans inside Tick (delegate to MapleBotStateTreeComponent / BT + GA)
        if slot == "SLOT-15:AIController" and is_cpp:
            for fn in funcs:
                if fn["is_hot"]:
                    body = "\n".join(clean_lines[fn["start_line"] - 1 : fn["end_line"]])
                    m_ai = re.search(
                        r"\b(?:GetAllActorsOfClass|TActorIterator|PlayAnimMontage|ApplyGameplayEffectToSelf|ApplyGameplayEffectToTarget)\b",
                        body,
                    )
                    if m_ai:
                        ln = fn["start_line"] + body.count("\n", 0, m_ai.start())
                        emit(
                            "UE-AI-001", "CRITICAL", "17_MapleBotAI", ln,
                            f"AIController executes `{m_ai.group(0)}` inside hot Tick (delegate AI decisions to MapleBotStateTreeComponent/BT + GA)",
                            raw_lines[ln - 1],
                            slot_found="SLOT-15:AIController",
                            canonical_owner="SLOT-16:StateTree/BehaviorTree+GA",
                        )

        # UE-AI-002: AI/Bot Pawn local ASC must use EGameplayEffectReplicationMode::Minimal (not Full/Mixed)
        if is_cpp and (
            slot == "SLOT-15:AIController"
            or any(tok in stem for tok in ("aicharacter", "botcharacter", "aipawn", "botpawn"))
        ):
            for m in re.finditer(r"SetReplicationMode\s*\(\s*EGameplayEffectReplicationMode::(Full|Mixed)\s*\)", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-AI-002", "CRITICAL", "17_MapleBotAI", ln,
                    f"AI/Bot local ASC sets EGameplayEffectReplicationMode::{m.group(1)} (Lyra requires Minimal for AI bandwidth efficiency)",
                    raw_lines[ln - 1],
                )

        # UE-AI-003: StateTree / BT Tasks & Evaluators must not hard-cast concrete PlayerCharacter or bypass CMC movement adapters
        if slot == "SLOT-16:AITaskOrEval" and is_cpp:
            for m in re.finditer(
                r"\bCast\s*<\s*A(?!Character\b|Pawn\b|Actor\b)[A-Za-z_]\w*(?:PlayerCharacter|HeroCharacter)\s*>|"
                r"\b(?:SetMaxWalkSpeed|AddActorWorldOffset)\s*\(",
                clean,
            ):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-AI-003", "MAJOR", "17_MapleBotAI", ln,
                    f"AI StateTree/BT node invokes `{m.group(0)}` directly (collaborate via narrow interfaces & UMapleBotMovementAdapter)",
                    raw_lines[ln - 1],
                )

        # =====================================================================
        # CATEGORY 18: MapleInteraction & Paired Interaction Leases
        # =====================================================================
        # UE-INTERACT-001: IInteractionTargetInterface contract & Fail-Closed server authority on ExecuteInteraction
        if is_h and re.search(r"public\s+IInteractionTargetInterface\b", clean):
            if "GetInteractionTargetComponent_Implementation" not in clean:
                m = re.search(r"public\s+IInteractionTargetInterface\b", clean)
                ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                emit(
                    "UE-INTERACT-001", "CRITICAL", "18_MapleInteraction", ln,
                    "Actor implements IInteractionTargetInterface without GetInteractionTargetComponent_Implementation",
                    raw_lines[ln - 1],
                )
        if is_cpp and ("interaction" in rel_low or "interactable" in rel_low):
            for fn in funcs:
                if "ExecuteInteraction_Implementation" in fn["sig"]:
                    body = "\n".join(clean_lines[fn["start_line"] - 1 : fn["end_line"]])
                    if re.search(r"\b(?:MountPilot|AddItem|Destroy|ApplyGameplayEffect|Possess|SetActorLocation)\s*\(", body) and "HasAuthority" not in body:
                        emit(
                            "UE-INTERACT-001", "CRITICAL", "18_MapleInteraction", fn["start_line"],
                            "ExecuteInteraction_Implementation mutates gameplay state without HasAuthority() Fail-Closed guard",
                            raw_lines[fn["start_line"] - 1],
                        )

        # UE-INTERACT-002: Paired interaction / grab / mount must not globally disable ECC_Pawn collision (use peer IgnoreActorWhenMoving)
        if is_cpp and any(tok in rel_low for tok in ("interaction", "paired", "grab", "vehicle")):
            for m in re.finditer(r"SetCollisionResponseToChannel\s*\(\s*ECC_Pawn\s*,\s*ECR_Ignore\s*\)", clean):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-INTERACT-002", "CRITICAL", "18_MapleInteraction", ln,
                    "Global ECC_Pawn ECR_Ignore breaks third-party solid body collision (use symmetric IgnoreActorWhenMoving peer lease)",
                    raw_lines[ln - 1],
                )

        # UE-INTERACT-003: Paired interaction IgnoreActorWhenMoving(..., true) must have symmetric release in same TU
        if is_cpp and any(tok in rel_low for tok in ("interaction", "paired")):
            if re.search(r"IgnoreActorWhenMoving\s*\([^)]*,\s*true\s*\)", clean):
                if not re.search(r"IgnoreActorWhenMoving\s*\([^)]*,\s*false\s*\)|\bClearMoveIgnoreActors\s*\(", clean):
                    m = re.search(r"IgnoreActorWhenMoving\s*\([^)]*,\s*true\s*\)", clean)
                    ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                    emit(
                        "UE-INTERACT-003", "MAJOR", "18_MapleInteraction", ln,
                        "IgnoreActorWhenMoving(..., true) acquired without paired release (false / ClearMoveIgnoreActors) across 4-path exit",
                        raw_lines[ln - 1],
                    )

        # =====================================================================
        # CATEGORY 19: MapleFactions & Attitude Governance
        # =====================================================================
        # UE-FACTION-001: IFactionMemberInterface contract & authority-only faction mutation
        if is_h and re.search(r"public\s+IFactionMemberInterface\b", clean):
            if "GetFactionComponent_Implementation" not in clean:
                m = re.search(r"public\s+IFactionMemberInterface\b", clean)
                ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                emit(
                    "UE-FACTION-001", "CRITICAL", "19_MapleFactions", ln,
                    "Actor implements IFactionMemberInterface without GetFactionComponent_Implementation",
                    raw_lines[ln - 1],
                )
        if is_cpp:
            for fn in funcs:
                if "::OnRep_" in fn["sig"] or "::BeginPlay" in fn["sig"]:
                    body = "\n".join(clean_lines[fn["start_line"] - 1 : fn["end_line"]])
                    m_fac = re.search(r"\b(?:AddFaction|RemoveFaction|AddReputation)\s*\(", body)
                    if m_fac and "HasAuthority" not in body:
                        ln = fn["start_line"] + body.count("\n", 0, m_fac.start())
                        emit(
                            "UE-FACTION-001", "CRITICAL", "19_MapleFactions", ln,
                            f"Faction mutation `{m_fac.group(0)}` in lifecycle callback lacks HasAuthority() guard",
                            raw_lines[ln - 1],
                        )

        # UE-FACTION-002: Combat/GAS must not hardcode player-vs-AI friendliness checks (use MapleFactions / IGenericTeamAgentInterface)
        if is_cpp and any(d in rel_low for d in ("/combat/", "/abilitysystem/")) and not any(tok in rel_low for tok in ("faction", "team", "rule", "match")):
            for m in re.finditer(
                r"IsPlayerControlled\s*\(\s*\)\s*(?:==|!=)\s*[A-Za-z0-9_>\-\.]*IsPlayerControlled\s*\(\s*\)|"
                r"Cast\s*<\s*A\w*PlayerCharacter\s*>\s*\([^)]+\)\s*&&\s*Cast\s*<\s*A\w*PlayerCharacter\s*>\s*\(",
                clean,
            ):
                ln = clean.count("\n", 0, m.start()) + 1
                emit(
                    "UE-FACTION-002", "MAJOR", "19_MapleFactions", ln,
                    "Hardcoded player-vs-AI friendliness check in combat (route via UMapleFactionFunctionLibrary::IsFriendly / IGenericTeamAgentInterface)",
                    raw_lines[ln - 1],
                )

        # UE-FACTION-003: Header implementing IGenericTeamAgentInterface must override GetGenericTeamId
        if is_h and re.search(r"public\s+IGenericTeamAgentInterface\b", clean):
            if "GetGenericTeamId" not in clean:
                m = re.search(r"public\s+IGenericTeamAgentInterface\b", clean)
                ln = clean.count("\n", 0, m.start()) + 1 if m else 1
                emit(
                    "UE-FACTION-003", "MAJOR", "19_MapleFactions", ln,
                    "Class implements IGenericTeamAgentInterface without overriding GetGenericTeamId()",
                    raw_lines[ln - 1],
                )

        # Auxiliary metrics
        if is_cpp and scope == "project":
            metrics["actor_scans_non_hot_runtime"] += len(re.findall(r"\b(?:TActorIterator|GetAllActorsOfClass)\b", clean))
            metrics["always_relevant_runtime"] += len(re.findall(r"\bbAlwaysRelevant\s*=\s*true\b", clean))
            metrics["can_ever_tick_runtime"] += len(re.findall(r"\bbCanEverTick\s*=\s*true\b", clean))
            nc = len(re.findall(r"\bCast<", clean))
            if nc:
                metrics["cast_total_runtime"] += nc
                cast_counts.append((nc, rel))
            nfc = len(re.findall(r"\bFindComponentByClass<", clean))
            if nfc:
                metrics["find_component_total_runtime"] += nfc
                fc_counts.append((nfc, rel))

    # Optional line-level diff filtering so incremental PR CI flags ONLY introduced/modified lines
    if changed_map is not None and diff_scope == "lines":
        filtered: List[Dict[str, Any]] = []
        for f in findings:
            allowed_lines = changed_map.get(f["file"])
            if allowed_lines is None:
                continue
            if -1 in allowed_lines or f["line"] in allowed_lines:
                filtered.append(f)
        findings = filtered

    metrics["exempted_count"] = len(exempted)
    metrics["top_cast_files"] = [{"count": n, "file": p} for n, p in sorted(cast_counts, reverse=True)[:12]]
    metrics["top_find_component_files"] = [{"count": n, "file": p} for n, p in sorted(fc_counts, reverse=True)[:12]]

    findings.sort(key=lambda f: (SEVERITY_ORDER.get(f["severity"], 9), f["category"], f["rule_id"], f["file"], f["line"]))
    qg_all = collections.Counter(f["severity"] for f in findings)
    qg_proj = collections.Counter(f["severity"] for f in findings if f["scope"] == "project")
    by_rule = collections.Counter(f["rule_id"] for f in findings)
    by_cat = collections.Counter(f["category"] for f in findings)
    by_scope = collections.Counter(f["scope"] for f in findings)

    boundary_hits = [f for f in findings if f.get("contract_type") == "BOUNDARY_VIOLATION"]
    slot_violations: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
    owners_to_verify_missing: Set[str] = set()
    for bh in boundary_hits:
        slot_violations[bh["slot_found"]].append(
            {"rule_id": bh["rule_id"], "file": bh["file"], "line": bh["line"], "canonical_owner": bh["canonical_owner"]}
        )
        owners_to_verify_missing.add(bh["canonical_owner"])

    mode_str = "staged" if staged else (f"incremental({diff_base}:{diff_scope})" if diff_base else "full")
    return {
        "schema_version": "6.1.0",
        "repo": str(repo),
        "mode": mode_str,
        "include_plugins": include_plugins,
        "files_scanned": dict(files_scanned),
        "scopes_scanned": dict(scopes_scanned),
        "arch_slots_detected": dict(sorted(slot_counts.items())),
        "cook_config": cook_info,
        "quality_gate": {sev: qg_all.get(sev, 0) for sev in ("BLOCKER", "CRITICAL", "MAJOR", "MINOR")},
        "quality_gate_project_only": {sev: qg_proj.get(sev, 0) for sev in ("BLOCKER", "CRITICAL", "MAJOR", "MINOR")},
        "by_category": dict(sorted(by_cat.items())),
        "by_scope": dict(sorted(by_scope.items())),
        "by_rule": dict(sorted(by_rule.items())),
        "architecture_contract_matrix": {
            "boundary_violation_count": len(boundary_hits),
            "violated_slots": {k: len(v) for k, v in sorted(slot_violations.items())},
            "canonical_owners_check_missing_contract": sorted(owners_to_verify_missing),
        },
        "runtime_cpp_game_refs": runtime_cpp_game_refs,
        "metrics": metrics,
        "findings": findings,
    }


def run_self_test(samples_dir: Optional[pathlib.Path] = None) -> int:
    """Verify all 13 C++ category materialized Compliant / NonCompliant / Exempt fixtures in manifest.json."""
    base_dir = samples_dir or (pathlib.Path(__file__).resolve().parent / "samples")
    manifest_path = base_dir / "manifest.json"
    if not manifest_path.is_file():
        print(f"ERROR: Missing Sonar sample manifest: {manifest_path}", file=sys.stderr)
        return 1

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    code_cases = manifest.get("code_cases", [])
    if not code_cases:
        print("ERROR: No code_cases defined in manifest.json", file=sys.stderr)
        return 1

    probes: List[Tuple[str, bool, str]] = []
    for case in code_cases:
        name = case["name"]
        kind = case["kind"]
        include_plugins = bool(case.get("include_plugins", False))
        with tempfile.TemporaryDirectory(prefix="ue_sonar_v6_") as td:
            root = pathlib.Path(td)
            # Optional Config INI setup
            if case.get("config_ini"):
                cfg_dir = root / "Config"
                cfg_dir.mkdir(parents=True, exist_ok=True)
                (cfg_dir / "DefaultGame.ini").write_text(case["config_ini"], encoding="utf-8")
            # Copy sample files into their simulated UE virtual paths
            for fspec in case["files"]:
                src_p = base_dir / fspec["src"]
                dst_p = root / fspec["virtual_path"]
                dst_p.parent.mkdir(parents=True, exist_ok=True)
                dst_p.write_text(src_p.read_text(encoding="utf-8"), encoding="utf-8")
            rep = scan_repo(root, include_plugins=include_plugins)
            actual_by_rule = rep["by_rule"]
            if kind in ("compliant", "exempt"):
                ok = len(rep["findings"]) == 0
                detail = f"0 findings (exempted={rep['metrics']['exempted_count']})" if ok else f"UNEXPECTED: {rep['findings']}"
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
    print(f"UE_CODE_SONAR_V6_SELFTEST={'PASS' if passed == len(probes) else 'FAIL'} ({passed}/{len(probes)})")
    return 0 if passed == len(probes) else 1


def print_summary(rep: Dict[str, Any]) -> None:
    qg = rep["quality_gate"]
    qgp = rep["quality_gate_project_only"]
    print(f"=== UE5 SONAR C++ x LYRA x MAPLE STATIC SCAN v{rep['schema_version']} ({rep['mode']}, plugins={rep['include_plugins']}) ===")
    print(f"Files scanned : {rep['files_scanned']} | Scopes: {rep['scopes_scanned']} | Exempted: {rep['metrics']['exempted_count']}")
    print(f"Quality Gate (All)    : BLOCKER={qg['BLOCKER']}  CRITICAL={qg['CRITICAL']}  MAJOR={qg['MAJOR']}  MINOR={qg['MINOR']}  (Total={sum(qg.values())})")
    if rep["include_plugins"]:
        print(f"Quality Gate (Project): BLOCKER={qgp['BLOCKER']}  CRITICAL={qgp['CRITICAL']}  MAJOR={qgp['MAJOR']}  MINOR={qgp['MINOR']}  (Total={sum(qgp.values())})")
        print(f"Findings by Scope     : {rep['by_scope']}")

    if rep["by_category"]:
        print("\n[Findings by Category]")
        for cat, cnt in rep["by_category"].items():
            print(f"  {cat:<26s} : {cnt:4d}")

    if rep["by_rule"]:
        print("\n[Findings by Rule ID]")
        for rid, cnt in rep["by_rule"].items():
            sevs = collections.Counter(f["severity"] for f in rep["findings"] if f["rule_id"] == rid)
            sev_str = ",".join(f"{k}:{v}" for k, v in sevs.items())
            print(f"  {rid:<20s} : {cnt:4d}  ({sev_str})")

    top_sev = [f for f in rep["findings"] if f["severity"] in ("BLOCKER", "CRITICAL")]
    if top_sev:
        print(f"\n[Top BLOCKER/CRITICAL Findings] ({len(top_sev)})")
        for f in top_sev[:25]:
            print(f"  [{f['severity']}][{f['rule_id']}] {f['file']}:{f['line']} — {f['message']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="UE5 + Sonar C++ x Lyra x Maple Static Code Engine (v6.0)")
    parser.add_argument("--repo", default=".", help="UE5 project root directory")
    parser.add_argument("--include-plugins", action="store_true", help="Also scan Plugins/*/Source (bucketed separately)")
    parser.add_argument("--diff-base", default=None, help="Git ref for incremental scan (e.g. origin/main)")
    parser.add_argument("--staged", action="store_true", help="Scan only git-staged added/modified lines (for pre-commit)")
    parser.add_argument("--diff-scope", choices=("lines", "files"), default="lines", help="Incremental diff granularity")
    parser.add_argument("--fail-on", default="", help="Comma-separated severities that fail exit code (e.g. BLOCKER,CRITICAL)")
    parser.add_argument("--out-json", default=None, help="Optional JSON report output path")
    parser.add_argument("--samples-dir", default=None, help="Override path to Sonar samples directory")
    parser.add_argument("--self-test", action="store_true", help="Run materialized 13-category sample suite")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test(pathlib.Path(args.samples_dir) if args.samples_dir else None)

    repo = pathlib.Path(args.repo).resolve()
    rep = scan_repo(
        repo,
        diff_base=args.diff_base,
        staged=args.staged,
        include_plugins=args.include_plugins,
        diff_scope=args.diff_scope,
    )
    print_summary(rep)
    if args.out_json:
        out_p = pathlib.Path(args.out_json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nJSON report written to: {out_p}")

    if args.fail_on:
        fail_sevs = {s.strip().upper() for s in args.fail_on.split(",") if s.strip()}
        failing = [f for f in rep["findings"] if f["severity"] in fail_sevs]
        if failing:
            print(f"\nUE_CODE_SONAR_V6_GATE=FAIL ({len(failing)} finding(s) in {sorted(fail_sevs)})", file=sys.stderr)
            return 1
        print(f"\nUE_CODE_SONAR_V6_GATE=PASS (0 findings in {sorted(fail_sevs)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
