#!/usr/bin/env python3
"""PreToolUse hook: Guard frozen subprojects (read & write), _ref.md split-brain writes, role write isolation, and DB/Infra full/ baselines."""

import json
import os
import re
import sys
from typing import Optional

from _sdlc_utils import (
    check_role_write_restriction,
    emit_pre_tool_decision,
    extract_tool_invocation,
    find_all_sdlc_roots,
    find_hub_anchor_root,
    get_base_dir,
    get_frozen_patterns,
    get_protected_full_patterns,
    has_active_archive_lock,
    has_active_init_lock,
    load_manifest,
    matches_sdlc_pattern,
    resolve_host,
    resolve_role,
    resolve_target_root_and_rel,
)

WRITE_PATH_KEYS = (
    "Path",
    "AbsolutePath",
    "File",
    "TargetFile",
    "file_path",
    "absolute_path",
    "path",
    "target_file",
)
READ_PATH_KEYS = (
    "Path",
    "AbsolutePath",
    "File",
    "TargetFile",
    "SearchPath",
    "SearchDirectory",
    "DirectoryPath",
    "file_path",
    "absolute_path",
    "dir_path",
    "directory",
    "path",
    "target_file",
)
GREP_TOOL_NAMES = frozenset({"Grep", "grep_search", "grep"})
GLOB_TOOL_NAMES = frozenset({"Glob", "glob", "find_by_name"})

SUBSTANTIVE_STMT_RE = re.compile(
    r"^\s*(?:CREATE|ALTER|INSERT|UPDATE|DELETE|DROP|TRUNCATE|GRANT|REVOKE|BEGIN|COMMIT|apiVersion:|kind:)\b",
    re.IGNORECASE | re.MULTILINE,
)

PATCH_HEADER_RE = re.compile(
    r"^\*\*\*\s+(Add|Update|Delete)\s+File:\s+(.+?)\s*$|^\*\*\*\s+Move\s+to:\s+(.+?)\s*$"
)
UNIFIED_DIFF_HEADER_RE = re.compile(r"^(?:---|\+\+\+)\s+(?:[ab]/)?(.+?)(?:\t.*)?$")
GLOB_META_RE = re.compile(r"[*?\[\{]")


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

    keys = READ_PATH_KEYS if mode == "read" else WRITE_PATH_KEYS
    target_path = ""
    for key in keys:
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            target_path = val.strip()
            break

    entries: list[tuple[str, Optional[str], bool]] = []
    if target_path:
        is_create = (
            tool_name in ("write_file", "write_to_file", "Write", "")
            and args.get("Append") is not True
        )
        content = args.get("Content") or args.get("CodeContent") or args.get("content")
        entries.append((target_path, content if isinstance(content, str) else None, is_create))

    # For Glob / find_by_name tools (NOT Grep regex queries), inspect literal directory prefix in pattern
    if mode == "read" and tool_name not in GREP_TOOL_NAMES:
        raw_pat = (
            args.get("glob")
            if tool_name not in GLOB_TOOL_NAMES and args.get("glob")
            else (args.get("pattern") or args.get("Pattern") or "")
        )
        if isinstance(raw_pat, str) and raw_pat.strip():
            prefix = extract_glob_literal_prefix(raw_pat)
            if prefix:
                combined = os.path.join(target_path, prefix) if target_path else prefix
                entries.append((combined, None, False))
    elif mode == "read" and tool_name in GREP_TOOL_NAMES:
        raw_glob = args.get("glob") or args.get("include") or ""
        if isinstance(raw_glob, str) and raw_glob.strip():
            prefix = extract_glob_literal_prefix(raw_glob)
            if prefix:
                combined = os.path.join(target_path, prefix) if target_path else prefix
                entries.append((combined, None, False))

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


def main() -> None:
    mode = "read" if ("--mode" in sys.argv and "read" in sys.argv) else "write"

    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}

    host = resolve_host(sys.argv, payload if isinstance(payload, dict) else {})
    role = resolve_role(sys.argv)
    if not isinstance(payload, dict) or not payload:
        emit_pre_tool_decision(host, allow=True)
        return

    tool_name, args = extract_tool_invocation(payload)
    entries = extract_target_entries(tool_name, args, mode)
    if not entries:
        if mode == "read" and tool_name in GREP_TOOL_NAMES:
            for r in find_all_sdlc_roots(payload):
                frozen = get_frozen_patterns(load_manifest(r))
                if frozen:
                    emit_pre_tool_decision(
                        host,
                        allow=False,
                        reason=(
                            f"[gzdc-sdlc] 当前仓库包含已冻结（`inactive`）子项目 `{', '.join(frozen)}`。"
                            "调用全文搜索工具时请显式传入活跃子项目的搜索目录参数（如 `path` / `SearchPath`），避免检索冻结子项目。"
                        ),
                        hard_deny=(role in ("developer", "ops", "qa", "ba")),
                    )
                    return
        emit_pre_tool_decision(host, allow=True)
        return

    for target_path, content, is_create in entries:
        root, rel_posix, abs_target = resolve_target_root_and_rel(payload, target_path)
        if not root:
            if mode == "write" and role in ("developer", "ops", "qa", "ba"):
                anchor_root, anchor_file = find_hub_anchor_root(abs_target or get_base_dir(payload))
                if anchor_root:
                    norm_anchor = anchor_root.replace("\\", "/").rstrip("/")
                    norm_abs = (abs_target or "").replace("\\", "/")
                    if norm_abs == norm_anchor or norm_abs.startswith(norm_anchor + "/"):
                        emit_pre_tool_decision(
                            host,
                            allow=False,
                            reason=(
                                f"[gzdc-sdlc · 未初始化防抢跑门禁] 当前托管协作项目（检测到 `{anchor_file}`）尚未初始化 `_sdlc/` 目录，"
                                f"角色 `{role}` 严禁绕过 SDLC 流程直接修改工作区文件 `{rel_posix}`。"
                                "请先交由 @Tech-Lead 执行 `gzdc-sdlc-init` 完成初始化与 Sprint 锁单（👉 交接：@Tech-Lead）。"
                            ),
                            hard_deny=True,
                        )
                        return
            continue

        manifest = load_manifest(root)

        # 1. Frozen / inactive subproject protection (both read & write modes!)
        for fp in get_frozen_patterns(manifest):
            if matches_sdlc_pattern(rel_posix, fp):
                action_word = "读取或检索" if mode == "read" else "修改"
                emit_pre_tool_decision(
                    host,
                    allow=False,
                    reason=(
                        f"[gzdc-sdlc] 目标路径 `{rel_posix}` 位于已冻结（`inactive`）子项目 `{fp}` 内。"
                        f"按项目铁律严禁{action_word}冻结子项目，请确认用户是否已在本轮显式要求解冻。"
                    ),
                    hard_deny=(role in ("developer", "ops", "qa", "ba")),
                )
                return

        if mode == "read":
            continue

        # 2. Prevent split-brain writes inside _ref.md external-reference directories
        ref_hit = check_ref_split_brain(root, rel_posix)
        if ref_hit:
            emit_pre_tool_decision(
                host,
                allow=False,
                reason=(
                    f"[gzdc-sdlc] `{ref_hit}` 声明该模块为外部/云端引用（`external_ref` / `outline`）。"
                    f"严禁在 `_sdlc/` 内部双写实体文件 `{rel_posix}`（应通过 `_ref.md` 指向的原路径或对应 MCP 操作）。"
                ),
                hard_deny=True,
            )
            return

        # 3. Role-based write isolation (TechLead / Developer / Ops / QA separation of duties -> unconditional hard deny)
        role_reason = check_role_write_restriction(role, rel_posix, root=root)
        if role_reason:
            emit_pre_tool_decision(host, allow=False, reason=role_reason, hard_deny=True)
            return

        # 4. Protect DB / Infra full/ baseline directories (exempting initial creation of non-existent files for solo/tech-lead, comment stubs, active init lock, & active archive lock)
        protected_patterns = get_protected_full_patterns(manifest)
        if any(matches_sdlc_pattern(rel_posix, pat) for pat in protected_patterns):
            if is_initial_comment_stub(is_create, content, abs_target):
                continue
            if role in ("developer", "ops", "qa", "ba"):
                emit_pre_tool_decision(
                    host,
                    allow=False,
                    reason=(
                        f"[gzdc-sdlc · {role} 角色门禁] 严禁修改生产全量基线文件 `{rel_posix}`。"
                        "研发测试期仅允许维护 `delta/{x.y.z}/` 增量脚本，正式上线后的 `full/` 合流仅由 @Tech-Lead 执行。"
                    ),
                    hard_deny=True,
                )
                return
            if role in ("solo", "tech-lead") and (
                (is_create and not os.path.exists(abs_target))
                or has_active_init_lock(root)
                or has_active_archive_lock(root, manifest)
            ):
                continue
            emit_pre_tool_decision(
                host,
                allow=False,
                reason=(
                    f"[gzdc-sdlc] 即将修改生产全量基线文件 `{rel_posix}`。"
                    "研发测试期严禁修改 DB 或 Infra 的 `full/` 基线（正式上线执行 `gzdc-sdlc-archive` 时可先写入 `_sdlc/.archive-lock` 免弹窗合流）。请确认是否允许本次写入。"
                ),
                hard_deny=False,
            )
            return

    emit_pre_tool_decision(host, allow=True)


if __name__ == "__main__":
    main()
