#!/usr/bin/env python3
"""Core implementation for guard-sdlc-paths PreToolUse hook (cached as .pyc via thin entrypoint)."""

from __future__ import annotations

import json
import os
import sys

if False:  # pragma: no cover
    from typing import Any, Optional

from _sdlc_utils import (
    PARALLEL_LOCK_REL,
    RE_IGNORECASE,
    RE_MULTILINE,
    begin_turn_caches,
    build_pre_tool_decision,
    check_global_or_anchor_tamper,
    check_role_write_restriction,
    end_turn_caches,
    extract_tool_invocation,
    find_all_sdlc_roots,
    find_hub_anchor_root,
    get_base_dir,
    get_frozen_patterns,
    get_parallel_lock_protected_patterns,
    get_protected_full_patterns,
    has_active_archive_lock,
    has_active_init_lock,
    has_active_parallel_lock,
    is_ops_initial_full_env_seed,
    is_uncommitted_or_pre_baseline_full_file,
    lazy_re,
    load_manifest,
    match_parallel_lock_protected,
    matches_sdlc_pattern,
    resolve_host,
    resolve_role,
    resolve_role_at_sdlc_root,
    resolve_target_root_and_rel,
    strip_leading_dot_slash,
    walk_up_for_sdlc,
)

WRITE_PATH_KEYS = (
    "Path",
    "AbsolutePath",
    "File",
    "TargetFile",
    "NotebookPath",
    "file_path",
    "absolute_path",
    "notebook_path",
    "path",
    "target_file",
)
READ_PATH_KEYS = (
    "Path",
    "AbsolutePath",
    "File",
    "TargetFile",
    "NotebookPath",
    "SearchPath",
    "SearchDirectory",
    "DirectoryPath",
    "file_path",
    "absolute_path",
    "notebook_path",
    "dir_path",
    "directory",
    "path",
    "target_file",
)
GREP_TOOL_NAMES = frozenset({"Grep", "grep_search", "grep"})
GLOB_TOOL_NAMES = frozenset({"Glob", "glob", "find_by_name"})
ROOT_SCAN_SENSITIVE_TOOLS = GREP_TOOL_NAMES | GLOB_TOOL_NAMES

SUBSTANTIVE_STMT_RE = lazy_re(
    r"^\s*(?:CREATE|ALTER|INSERT|UPDATE|DELETE|DROP|TRUNCATE|GRANT|REVOKE|BEGIN|COMMIT|apiVersion:|kind:)\b",
    RE_IGNORECASE | RE_MULTILINE,
)

PATCH_HEADER_RE = lazy_re(
    r"^\*\*\*\s+(Add|Update|Delete)\s+File:\s+(.+?)\s*$|^\*\*\*\s+Move\s+to:\s+(.+?)\s*$"
)
UNIFIED_DIFF_HEADER_RE = lazy_re(r"^(?:---|\+\+\+)\s+(?:[ab]/)?(.+?)(?:\t.*)?$")
GLOB_META_RE = lazy_re(r"[*?\[\{]")


def extract_glob_literal_prefix(pattern: str) -> str:
    """Extract leading literal directory prefix from a glob pattern like 'legacy-app/**/*.py'."""
    norm = pattern.strip().replace("\\", "/").lstrip("./")
    if not norm:
        return ""
    parts = norm.split("/")
    literal_parts: list[str] = []
    for part in parts:
        if not part or GLOB_META_RE.search(part):
            break
        literal_parts.append(part)
    return "/".join(literal_parts)


def parse_apply_patch_entries(patch_text: str) -> list[tuple[str, Optional[str], bool]]:
    """Parse Codex apply_patch or unified diff payload into (path, added_content_or_None, is_new_file)."""
    entries: list[tuple[str, Optional[str], bool]] = []
    current_add_path: Optional[str] = None
    current_add_lines: list[str] = []

    def flush_add() -> None:
        nonlocal current_add_path, current_add_lines
        if current_add_path:
            entries.append((current_add_path, "\n".join(current_add_lines), True))
            current_add_path = None
            current_add_lines = []

    for raw_line in patch_text.splitlines():
        m = PATCH_HEADER_RE.match(raw_line)
        if m:
            flush_add()
            action, file_path, move_path = m.group(1), m.group(2), m.group(3)
            if move_path:
                entries.append((move_path.strip(), None, False))
            elif action == "Add" and file_path:
                current_add_path = file_path.strip()
            elif file_path:
                entries.append((file_path.strip(), None, False))
            continue

        if raw_line.startswith("*** "):
            flush_add()
            continue

        if current_add_path is not None:
            if raw_line.startswith("+"):
                current_add_lines.append(raw_line[1:])
            continue

        um = UNIFIED_DIFF_HEADER_RE.match(raw_line)
        if um:
            cand = um.group(1).strip()
            if cand and cand != "/dev/null":
                entries.append((cand, None, False))

    flush_add()
    return entries


def _is_pure_apply_patch_delete(tool_name: str, args: dict) -> bool:
    """Return True if the tool call is an `apply_patch` containing ONLY `*** Delete File:` operations."""
    for patch_key in ("command", "patch", "input", "diff", "raw_input"):
        cand_patch = args.get(patch_key)
        if isinstance(cand_patch, str) and (
            tool_name == "apply_patch" or "*** Begin Patch" in cand_patch
        ):
            saw_delete = False
            for raw_line in cand_patch.splitlines():
                m = PATCH_HEADER_RE.match(raw_line)
                if m:
                    action, _, move_path = m.group(1), m.group(2), m.group(3)
                    if action == "Delete" and not move_path:
                        saw_delete = True
                        continue
                    return False
                if UNIFIED_DIFF_HEADER_RE.match(raw_line):
                    return False
            return saw_delete
    return False


def extract_target_entries(
    tool_name: str, args: dict, mode: str
) -> list[tuple[str, Optional[str], bool]]:
    """Return list of (target_path, content_if_creating, is_create_tool) to inspect."""
    if mode == "write":
        for patch_key in ("command", "patch", "input", "diff", "raw_input"):
            cand_patch = args.get(patch_key)
            if isinstance(cand_patch, str) and (
                tool_name == "apply_patch" or "*** Begin Patch" in cand_patch
            ):
                if cand_patch.strip():
                    return parse_apply_patch_entries(cand_patch)
                return []
        if tool_name == "apply_patch":
            return []

    keys = WRITE_PATH_KEYS if mode == "write" else READ_PATH_KEYS
    target_path = ""
    for key in keys:
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            target_path = val.strip()
            break

    if mode == "write":
        if not target_path:
            return []
        is_create = (
            tool_name in ("write_file", "write_to_file", "Write", "")
            and args.get("Append") is not True
        )
        content = args.get("Content") or args.get("CodeContent") or args.get("content")
        return [(target_path, content if isinstance(content, str) else None, is_create)]

    entries: list[tuple[str, Optional[str], bool]] = []
    has_narrowing_glob = False

    if tool_name not in GREP_TOOL_NAMES:
        raw_pat = (
            args.get("glob")
            if tool_name not in GLOB_TOOL_NAMES and args.get("glob")
            else (args.get("pattern") or args.get("Pattern") or "")
        )
        if isinstance(raw_pat, str) and raw_pat.strip():
            prefix = extract_glob_literal_prefix(raw_pat)
            if prefix:
                has_narrowing_glob = True
                combined = os.path.join(target_path, prefix) if target_path else prefix
                entries.append((combined, None, False))
    else:
        raw_globs: list[str] = []
        for gkey in ("glob", "include"):
            gv = args.get(gkey)
            if isinstance(gv, str) and gv.strip():
                raw_globs.append(gv.strip())
        inc_list = args.get("Includes")
        if isinstance(inc_list, list):
            raw_globs.extend(g.strip() for g in inc_list if isinstance(g, str) and g.strip())
        for gpat in raw_globs:
            prefix = extract_glob_literal_prefix(gpat)
            if prefix:
                has_narrowing_glob = True
                combined = os.path.join(target_path, prefix) if target_path else prefix
                entries.append((combined, None, False))

    if target_path and not (has_narrowing_glob and target_path in (".", "./")):
        entries.insert(0, (target_path, None, False))

    return entries


def is_initial_comment_stub(
    is_create: bool, content: Optional[str], abs_target: str
) -> bool:
    """Allow initial bootstrap creation of non-existent full/ files when content is purely header comments."""
    if os.path.exists(abs_target):
        return False
    if not is_create or not isinstance(content, str) or len(content) > 1024:
        return False
    if SUBSTANTIVE_STMT_RE.search(content):
        return False
    for line in content.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(("--", "#", "/*", "*", "*/")):
            continue
        return False
    return True


def check_ref_split_brain(root: str, rel_posix: str) -> str:
    """If writing a non-_ref.md file under _sdlc/ where a parent module directory has _ref.md, block split-brain."""
    if not root or not rel_posix.startswith("_sdlc/"):
        return ""
    if os.path.basename(rel_posix) == "_ref.md":
        return ""
    parts = rel_posix.split("/")
    for i in range(2, len(parts)):
        ref_file = os.path.join(root, *parts[:i], "_ref.md")
        if os.path.isfile(ref_file):
            return "/".join(parts[:i]) + "/_ref.md"
    return ""


def _build_frozen_root_scan_block(host: str, role: str, frozen: list[str]) -> dict[str, Any]:
    return build_pre_tool_decision(
        host,
        allow=False,
        reason=(
            f"[gzdc-sdlc] 当前仓库包含已冻结（`inactive`）子项目 `{', '.join(frozen)}`。"
            "调用搜索或文件枚举工具时请显式指定活跃子项目子目录（如 `path` / `SearchPath`），避免全仓扫描触碰冻结子项目。"
        ),
        hard_deny=(role in ("developer", "ops", "qa")),
        role=role,
    )


def run_with_payload(payload: Any, argv: list[str]) -> dict[str, Any]:
    begin_turn_caches()
    try:
        return _run_with_payload_inner(payload, argv)
    finally:
        end_turn_caches()


def _run_with_payload_inner(payload: Any, argv: list[str]) -> dict[str, Any]:
    mode = "read" if ("--mode" in argv and "read" in argv) else "write"

    if not isinstance(payload, dict) or not payload:
        return build_pre_tool_decision(resolve_host(argv, {}), allow=True)

    host = resolve_host(argv, payload)
    base_dir = get_base_dir(payload)
    # Skip `.role.*.md` upward directory walks when running as `solo` without `GZDC_SDLC_ROLE`
    role = resolve_role(argv, base_dir, skip_upward_anchor_scan=True)
    if role == "solo":
        for ws_r in find_all_sdlc_roots(payload):
            cand_role = resolve_role_at_sdlc_root(role, ws_r)
            if cand_role != "solo":
                role = cand_role
                break

    tool_name, args = extract_tool_invocation(payload)
    entries = extract_target_entries(tool_name, args, mode)
    if not entries:
        if mode == "read" and tool_name in ROOT_SCAN_SENSITIVE_TOOLS:
            for r in find_all_sdlc_roots(payload):
                eff_r_role = resolve_role_at_sdlc_root(role, r)
                frozen = get_frozen_patterns(load_manifest(r))
                if frozen:
                    return _build_frozen_root_scan_block(host, eff_r_role, frozen)
        return build_pre_tool_decision(host, allow=True, role=role)

    manifest_cache: dict[str, dict] = {}
    root_role_cache: dict[str, str] = {}

    for target_path, content, is_create in entries:
        exp_t = os.path.expanduser(target_path.strip())
        abs_target = (
            os.path.abspath(exp_t)
            if os.path.isabs(exp_t)
            else os.path.abspath(os.path.join(base_dir or "", exp_t))
        )
        real_target = os.path.realpath(abs_target)

        # 0. Global & external anti-tamper protection ALWAYS runs before `_sdlc/` root filtering
        if mode == "write":
            if role != "solo" or ".role." in abs_target or ".role." in real_target:
                tamper_err = check_global_or_anchor_tamper(role, target_path, base_dir)
                if tamper_err:
                    return build_pre_tool_decision(
                        host, allow=False, reason=tamper_err, hard_deny=True, role=role
                    )

        if role == "solo" and mode == "write":
            root = walk_up_for_sdlc(abs_target)
            if not root and real_target != abs_target:
                root = walk_up_for_sdlc(real_target)
            if not root:
                continue
            rel_posix = os.path.relpath(abs_target, root).replace("\\", "/")
            try:
                real_root = os.path.realpath(root)
                if real_target != abs_target and (
                    real_target == real_root or real_target.startswith(real_root + os.sep)
                ):
                    rel_posix = os.path.relpath(real_target, real_root).replace("\\", "/")
            except Exception:
                pass
        else:
            root, rel_posix, abs_target = resolve_target_root_and_rel(payload, target_path)
            if not root:
                if mode == "write" and role in ("developer", "ops", "qa"):
                    anchor_root, anchor_file = find_hub_anchor_root(abs_target or base_dir)
                    if anchor_root:
                        norm_anchor = anchor_root.replace("\\", "/").rstrip("/")
                        norm_abs = (abs_target or "").replace("\\", "/")
                        if norm_abs == norm_anchor or norm_abs.startswith(norm_anchor + "/"):
                            return build_pre_tool_decision(
                                host,
                                allow=False,
                                reason=(
                                    f"[gzdc-sdlc · 未初始化防抢跑门禁] 当前托管协作项目（检测到 `{anchor_file}`）尚未初始化 `_sdlc/` 目录，"
                                    f"角色 `{role}` 严禁绕过 SDLC 流程直接修改工作区文件 `{rel_posix}`。"
                                    "请先交由 @Tech-Lead 执行 `gzdc-sdlc-init` 完成初始化与 Sprint 锁单（👉 交接：@Tech-Lead）。"
                                ),
                                hard_deny=True,
                                role=role,
                            )
                continue

        eff_role = root_role_cache.get(root)
        if eff_role is None:
            eff_role = resolve_role_at_sdlc_root(role, root)
            root_role_cache[root] = eff_role
        if mode == "write" and eff_role != role:
            tamper_err = check_global_or_anchor_tamper(eff_role, target_path, base_dir)
            if tamper_err:
                return build_pre_tool_decision(
                    host, allow=False, reason=tamper_err, hard_deny=True, role=eff_role
                )

        manifest = manifest_cache.get(root)
        if manifest is None:
            manifest = load_manifest(root)
            manifest_cache[root] = manifest
        frozen_list = get_frozen_patterns(manifest)

        # 1. Block root-wide Grep/Glob searches (`path="."` or `<repo_root>`) when frozen subprojects exist
        if (
            mode == "read"
            and frozen_list
            and tool_name in ROOT_SCAN_SENSITIVE_TOOLS
            and rel_posix in ("", ".")
        ):
            return _build_frozen_root_scan_block(host, eff_role, frozen_list)

        # 2. Frozen / inactive subproject protection (both read & write modes)
        for fp in frozen_list:
            if matches_sdlc_pattern(rel_posix, fp):
                action_word = "读取或检索" if mode == "read" else "修改"
                return build_pre_tool_decision(
                    host,
                    allow=False,
                    reason=(
                        f"[gzdc-sdlc] 目标路径 `{rel_posix}` 位于已冻结（`inactive`）子项目 `{fp}` 内。"
                        f"按项目铁律严禁{action_word}冻结子项目，请确认用户是否已在本轮显式要求解冻。"
                    ),
                    hard_deny=(eff_role in ("developer", "ops", "qa")),
                    role=eff_role,
                )

        if mode == "read":
            continue

        # 2.5 Active `_sdlc/.parallel-lock` same-directory parallel coding fence (O(1) stat when absent)
        if has_active_parallel_lock(root):
            clean_rel_lock = strip_leading_dot_slash(rel_posix)
            if clean_rel_lock == PARALLEL_LOCK_REL:
                role_lock_err = check_role_write_restriction(eff_role, rel_posix, root=root)
                if role_lock_err:
                    return build_pre_tool_decision(
                        host, allow=False, reason=role_lock_err, hard_deny=True, role=eff_role
                    )
                if (
                    eff_role in ("solo", "developer")
                    and len(entries) == 1
                    and _is_pure_apply_patch_delete(tool_name, args)
                ):
                    continue
                return build_pre_tool_decision(
                    host,
                    allow=False,
                    reason=(
                        "[gzdc-sdlc · 并发锁防篡改] 检测到活跃 `_sdlc/.parallel-lock`，并发编码窗口期内严禁覆写篡改并发锁"
                        "（或在同一补丁中混入其他文件修改）；待全部并发子智能体返回后，请由主控单独移除 `_sdlc/.parallel-lock` 解除并发锁。"
                    ),
                    hard_deny=True,
                    role=eff_role,
                )
            matched_parallel_pat = match_parallel_lock_protected(
                rel_posix, get_parallel_lock_protected_patterns(root)
            )
            if matched_parallel_pat:
                return build_pre_tool_decision(
                    host,
                    allow=False,
                    reason=(
                        f"[gzdc-sdlc · 同目录并发公共文件锁] 当前处于 `_sdlc/.parallel-lock` 并发编码窗口期，"
                        f"目标 `{rel_posix}` 命中主控独占保护范围（`{matched_parallel_pat}`），已被物理硬拦截。"
                        "并发子智能体仅允许在各自分配的 `AllowedFiles` 围栏内编码（公共聚合注册项请在返回摘要标注 `NEEDS_SERIAL_FOLLOWUP` 交主控删锁后统一补齐）。"
                    ),
                    hard_deny=True,
                    role=eff_role,
                )

        # Fast-path for solo business code edits outside `_sdlc/` when no custom external protectedFullPaths exist
        if eff_role == "solo" and not rel_posix.startswith("_sdlc/") and ".role." not in rel_posix:
            extra_full = manifest.get("protectedFullPaths")
            if not isinstance(extra_full, list) or all(
                not isinstance(p, str) or p.strip().startswith("_sdlc/") for p in extra_full
            ):
                continue

        # 3. Prevent split-brain writes inside _ref.md external-reference directories
        ref_hit = check_ref_split_brain(root, rel_posix)
        if ref_hit:
            return build_pre_tool_decision(
                host,
                allow=False,
                reason=(
                    f"[gzdc-sdlc] `{ref_hit}` 声明该模块为外部/云端引用（`external_ref` / `outline`）。"
                    f"严禁在 `_sdlc/` 内部双写实体文件 `{rel_posix}`（应通过 `_ref.md` 指向的原路径或对应 MCP 操作）。"
                ),
                hard_deny=True,
                role=eff_role,
            )

        # 4. Role-based write isolation (TechLead / Developer / Ops / QA separation of duties -> unconditional hard deny)
        role_reason = check_role_write_restriction(eff_role, rel_posix, root=root)
        if role_reason:
            return build_pre_tool_decision(
                host, allow=False, reason=role_reason, hard_deny=True, role=eff_role
            )

        # 5. Protect DB / Infra full/ baseline directories
        protected_patterns = get_protected_full_patterns(manifest)
        if any(matches_sdlc_pattern(rel_posix, pat) for pat in protected_patterns):
            if is_initial_comment_stub(is_create, content, abs_target):
                continue
            if eff_role == "ops" and is_ops_initial_full_env_seed(root, rel_posix):
                continue
            if eff_role in ("developer", "ops", "qa"):
                return build_pre_tool_decision(
                    host,
                    allow=False,
                    reason=(
                        f"[gzdc-sdlc · {eff_role} 角色门禁] 严禁修改生产全量基线文件 `{rel_posix}`。"
                        "研发测试期仅允许维护 `delta/{x.y.z}/` 增量脚本，正式上线后的 `full/` 合流仅由 @Tech-Lead 执行。"
                    ),
                    hard_deny=True,
                    role=eff_role,
                )
            if eff_role in ("solo", "tech-lead") and (
                (is_create and not os.path.exists(abs_target))
                or is_uncommitted_or_pre_baseline_full_file(root, rel_posix, manifest)
                or has_active_init_lock(root)
                or has_active_archive_lock(root, manifest)
            ):
                continue
            full_hint = (
                "研发测试期严禁修改数据库 `full/` 基线（仅在正式上线执行 `gzdc-sdlc-archive` 合流时允许修改）。"
                if eff_role == "solo"
                else "研发测试期严禁修改数据库 `full/` 基线（正式上线执行 `gzdc-sdlc-archive` 时可先写入 `_sdlc/.archive-lock` 免弹窗合流）。"
            )
            return build_pre_tool_decision(
                host,
                allow=False,
                reason=f"[gzdc-sdlc] 即将修改生产全量基线文件 `{rel_posix}`。{full_hint}请确认是否允许本次写入。",
                hard_deny=False,
                role=eff_role,
            )

    return build_pre_tool_decision(host, allow=True, role=role)


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}
    print(json.dumps(run_with_payload(payload, sys.argv), ensure_ascii=False))


if __name__ == "__main__":
    main()
