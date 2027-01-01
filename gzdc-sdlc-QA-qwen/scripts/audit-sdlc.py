#!/usr/bin/env python3
"""Zero-dependency <50ms deterministic SDLC compliance, pre-release, and post-archive gatekeeper.

Replaces routine LLM subagent cold-starts (`gzdc-deliverable-auditor` / `gzdc-release-gatekeeper`)
with instant deterministic checks across:
  1. `_sdlc/manifest.json` schema & `render-sdlc-readme.py --check` parity
  2. `agent-hub` `.role.*.md` `configRevision == hubConfigRevision` & `local` env exclusion
  3. Residual temporary lock files (`.init-lock`, `.archive-lock`, `.parallel-lock`, `.prd-deploy-lock`) & linked worktrees
  4. `git diff` / status immutability on `frozenPaths` & `_sdlc/deploy/db/**/full/` baselines + flat `deploy/infra/`
  5. DB `delta/{x.y.z}/` SQL naming, non-empty SQL files, and `post-archive` `full/` merge completeness
  6. Scrum unified 8-column (and legacy 9-column) table integrity, zero blank-line split, and 15-state lifecycle rules (local or `--scrum-text-file`)
  7. HTML prototype `file://` compatibility (no `<script type="module">`, dual `data-prototype-only="true"` + `PROTOTYPE-ONLY` markers, and unbroken relative `.css`/`.js`/`.html` links)

Usage:
  python3 audit-sdlc.py --mode deliverable [--root <dir>] [--scrum-text-file <file>] [--json]
  python3 audit-sdlc.py --mode pre-release [--root <dir>] [--scrum-text-file <file>] [--json]
  python3 audit-sdlc.py --mode post-archive [--root <dir>] [--archived-version 1.2.0] [--scrum-text-file <file>] [--json]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
import time

if False:  # pragma: no cover
    from typing import Any, Optional

if __file__ and os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _sdlc_utils import (
    ALT_PRD_DEPLOY_LOCK_REL,
    ARCHIVE_LOCK_REL,
    INIT_LOCK_REL,
    PARALLEL_LOCK_REL,
    PRD_DEPLOY_LOCK_REL,
    VALID_BOOTSTRAP_FULL_SQL_RE,
    _run_git,
    begin_turn_caches,
    detect_hub_config_drift,
    detect_hub_role_anchor,
    end_turn_caches,
    get_configured_worktree_roots,
    get_frozen_patterns,
    get_protected_full_patterns,
    load_manifest,
    matches_sdlc_pattern,
    parse_scrum_outline_ref,
    read_git_head_branch,
    resolve_policy_root,
    resolve_role,
    split_worktree_path,
    strip_leading_dot_slash,
    walk_up_for_sdlc,
)

PURE_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
VALID_SPRINT_FILE_RE = re.compile(r"^sprint(\d+\.\d+\.\d+)\.md$")
UNESCAPED_PIPE_RE = re.compile(r"(?<!\\)\|")
VALID_TASK_TYPES = frozenset({"✨ 需求", "🐛 缺陷", "🔧 优化", "🛡️ 安全"})
EXACT_SPRINT_STATES = frozenset(
    {
        "📝 待TL设计",
        "👀 待PO确认",
        "⚪ 待Dev开发",
        "🟡 Dev开发中",
        "🔧 待Dev修复",
        "⚠️ 待TL裁决",
        "⚠️ 待PO裁决",
        "🚀 待Ops部署",
        "⏳ 待PO批准上线",
        "🟢 已上线",
        "🚫 已取消",
    }
)
ENV_SPRINT_STATE_RE = re.compile(r"^(🔵 待QA验收|❌ QA未通过|✅ QA通过|✅ 已验证)\(([A-Za-z0-9_-]+)\)$")
UNDECIDED_DETAIL_RE = re.compile(r"\[(?:方案)?待\s*(?:PO|TL)\s*(?:确认|细化|设计)\]", re.IGNORECASE)

SCRIPT_MODULE_RE = re.compile(
    r"<script\b[^>]*\btype\s*=\s*['\"]?\s*module\b",
    re.IGNORECASE,
)
LOCAL_FETCH_RE = re.compile(
    r"\bfetch\s*\(\s*['\"`](\.{1,2}/[^'\"`]+)['\"`]",
)
HTML_ASSET_LINK_RE = re.compile(
    r"<(?:link\b[^>]*\bhref|script\b[^>]*\bsrc|a\b[^>]*\bhref|img\b[^>]*\bsrc)\s*=\s*['\"]([^'\"]+)['\"]",
    re.IGNORECASE,
)
_MD_CELL_UNESCAPE_RE = re.compile(r"\\([-\[\]_*`~<>()#+.!])")
_LEGACY_README_SECRET_SUFFIX = "严禁写入任何明文密码、私钥或真实 API Key。"
_LEGACY_README_WORKTREE_RE = re.compile(r"；Worktree 根目录：`[^`]*`")


def _normalize_legacy_readme_text(text: str) -> str:
    return _LEGACY_README_WORKTREE_RE.sub("", text.replace(_LEGACY_README_SECRET_SUFFIX, ""))

_RENDERER_MOD: Any = None


def _get_readme_renderer() -> Any:
    global _RENDERER_MOD
    if _RENDERER_MOD is not None:
        return _RENDERER_MOD
    renderer_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "render-sdlc-readme.py")
    spec = importlib.util.spec_from_file_location("_render_sdlc_readme_mod", renderer_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {renderer_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _RENDERER_MOD = mod
    return mod


def _resolve_common_git_dir(root: str) -> str:
    dot_git = os.path.join(root, ".git")
    if os.path.isdir(dot_git):
        return dot_git
    if os.path.isfile(dot_git):
        try:
            with open(dot_git, "r", encoding="utf-8") as gf:
                first = gf.readline().strip()
            if first.lower().startswith("gitdir:"):
                raw_gd = first.split(":", 1)[1].strip()
                abs_gd = (
                    os.path.abspath(raw_gd)
                    if os.path.isabs(raw_gd)
                    else os.path.abspath(os.path.join(root, raw_gd))
                )
                commondir_file = os.path.join(abs_gd, "commondir")
                if os.path.isfile(commondir_file):
                    with open(commondir_file, "r", encoding="utf-8") as cf:
                        rel_common = cf.readline().strip()
                    if rel_common:
                        return os.path.abspath(os.path.join(abs_gd, rel_common))
                return abs_gd
        except Exception:
            return ""
    return ""


def _read_git_ref_sha(common_git_dir: str, ref_rel: str) -> str:
    if not common_git_dir:
        return ""
    loose = os.path.join(common_git_dir, *ref_rel.split("/"))
    if os.path.isfile(loose):
        try:
            with open(loose, "r", encoding="utf-8") as rf:
                return rf.readline().strip()
        except Exception:
            return ""
    packed = os.path.join(common_git_dir, "packed-refs")
    if os.path.isfile(packed):
        try:
            with open(packed, "r", encoding="utf-8", errors="ignore") as pf:
                target_suffix = f" {ref_rel}"
                for line in pf:
                    clean = line.strip()
                    if clean and not clean.startswith(("#", "^")) and clean.endswith(target_suffix):
                        return clean.split(" ", 1)[0].strip()
        except Exception:
            pass
    return ""


def _git_ref_exists(common_git_dir: str, ref_rel: str) -> bool:
    return bool(_read_git_ref_sha(common_git_dir, ref_rel))


def _has_any_semver_release_tag(common_git_dir: str) -> bool:
    if not common_git_dir:
        return False
    tags_dir = os.path.join(common_git_dir, "refs", "tags")
    if os.path.isdir(tags_dir):
        try:
            for fn in os.listdir(tags_dir):
                cand = fn[1:] if fn.startswith("v") else fn
                if PURE_SEMVER_RE.match(cand):
                    return True
        except Exception:
            pass
    packed = os.path.join(common_git_dir, "packed-refs")
    if os.path.isfile(packed):
        try:
            with open(packed, "r", encoding="utf-8", errors="ignore") as pf:
                for line in pf:
                    clean = line.strip()
                    if not clean or clean.startswith(("#", "^")):
                        continue
                    parts = clean.split(" ", 1)
                    if len(parts) == 2 and parts[1].startswith("refs/tags/"):
                        tname = parts[1][len("refs/tags/") :].strip()
                        cand = tname[1:] if tname.startswith("v") else tname
                        if PURE_SEMVER_RE.match(cand):
                            return True
        except Exception:
            pass
    return False


def _resolve_git_base_ref(root: str, common_git_dir: str, dev_branch: str, cur_branch: str) -> str:
    if not (common_git_dir and dev_branch and cur_branch != dev_branch):
        return ""
    cur_sha = _read_git_ref_sha(common_git_dir, f"refs/heads/{cur_branch}") if cur_branch else ""
    local_sha = _read_git_ref_sha(common_git_dir, f"refs/heads/{dev_branch}")
    remote_sha = _read_git_ref_sha(common_git_dir, f"refs/remotes/origin/{dev_branch}")
    chosen_ref = ""
    chosen_sha = ""
    if local_sha and remote_sha and local_sha != remote_sha:
        # Under zero-checkout `git fetch`, local `<devBranch>` may lag behind `origin/<devBranch>`.
        local_behind_remote, _ = _run_git(root, ["merge-base", "--is-ancestor", local_sha, remote_sha])
        if local_behind_remote:
            chosen_ref, chosen_sha = f"origin/{dev_branch}", remote_sha
        else:
            remote_behind_local, _ = _run_git(root, ["merge-base", "--is-ancestor", remote_sha, local_sha])
            if remote_behind_local:
                chosen_ref, chosen_sha = dev_branch, local_sha
            else:
                remote_anc_head, _ = _run_git(root, ["merge-base", "--is-ancestor", remote_sha, "HEAD"])
                if remote_anc_head:
                    chosen_ref, chosen_sha = f"origin/{dev_branch}", remote_sha
                else:
                    chosen_ref, chosen_sha = dev_branch, local_sha
    elif local_sha:
        chosen_ref, chosen_sha = dev_branch, local_sha
    elif remote_sha:
        chosen_ref, chosen_sha = f"origin/{dev_branch}", remote_sha
    if chosen_ref and chosen_sha and (not cur_sha or cur_sha != chosen_sha):
        return chosen_ref
    return ""


def _collect_git_changed_files(root: str, common_git_dir: str, dev_branch: str, cur_branch: str) -> tuple[list[str], str]:
    if not common_git_dir:
        return [], ""
    import subprocess

    changed: list[str] = []
    base_ref = _resolve_git_base_ref(root, common_git_dir, dev_branch, cur_branch)

    # Run status and branch diff concurrently when both are needed (~18ms total instead of ~38ms sequential)
    try:
        p_st = subprocess.Popen(
            ["git", "status", "--porcelain", "-uall", "-z"],
            cwd=root,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        p_df = (
            subprocess.Popen(
                ["git", "diff", "--name-only", "-z", f"{base_ref}...HEAD"],
                cwd=root,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            if base_ref
            else None
        )
        out_st, _ = p_st.communicate(timeout=2.0)
        ok_st = p_st.returncode == 0
        if p_df is not None:
            out_df, _ = p_df.communicate(timeout=2.0)
            ok_df = p_df.returncode == 0
        else:
            ok_df, out_df = False, ""
    except Exception:
        ok_st, out_st, ok_df, out_df = False, "", False, ""

    if ok_st and out_st:
        entries = out_st.split("\0")
        i = 0
        while i < len(entries):
            rec = entries[i]
            if len(rec) >= 4:
                xy = rec[:2]
                path_val = rec[3:]
                if path_val:
                    changed.append(strip_leading_dot_slash(path_val))
                if ("R" in xy or "C" in xy) and i + 1 < len(entries):
                    i += 1
                    orig_val = entries[i]
                    if orig_val:
                        changed.append(strip_leading_dot_slash(orig_val))
            i += 1

    if ok_df and out_df:
        for p in out_df.split("\0"):
            cp = strip_leading_dot_slash(p)
            if cp:
                changed.append(cp)

    return list(dict.fromkeys(changed)), base_ref


def _check_residual_worktrees(root: str, common_git_dir: str, manifest: dict[str, Any]) -> list[str]:
    blockers: list[str] = []
    if not common_git_dir:
        return blockers
    wt_admin_root = os.path.join(common_git_dir, "worktrees")
    if not os.path.isdir(wt_admin_root):
        return blockers

    wt_roots = get_configured_worktree_roots([root], {root: manifest})
    norm_self = os.path.abspath(root).replace("\\", "/").rstrip("/")

    try:
        entries = sorted(os.listdir(wt_admin_root))
    except Exception:
        return blockers

    for entry in entries:
        entry_dir = os.path.join(wt_admin_root, entry)
        gitdir_file = os.path.join(entry_dir, "gitdir")
        if not os.path.isfile(gitdir_file):
            continue
        try:
            with open(gitdir_file, "r", encoding="utf-8") as gf:
                raw_wt_git = gf.readline().strip()
        except Exception:
            continue
        if not raw_wt_git:
            continue
        abs_wt_git = (
            os.path.abspath(raw_wt_git)
            if os.path.isabs(raw_wt_git)
            else os.path.abspath(os.path.join(entry_dir, raw_wt_git))
        )
        wt_dir = os.path.dirname(abs_wt_git) if os.path.basename(abs_wt_git) == ".git" else abs_wt_git
        if not os.path.exists(wt_dir):
            continue
        wt_posix = wt_dir.replace("\\", "/").rstrip("/")
        if wt_posix == norm_self:
            continue

        head_ref = ""
        head_file = os.path.join(entry_dir, "HEAD")
        if os.path.isfile(head_file):
            try:
                with open(head_file, "r", encoding="utf-8") as hf:
                    head_ref = hf.readline().strip()
            except Exception:
                head_ref = ""

        is_task_wt = (
            split_worktree_path(wt_posix, wt_roots) is not None
            or head_ref.startswith("ref: refs/heads/task/")
        )
        if is_task_wt:
            blockers.append(f"检测到残留未合并/未清理的 Task Worktree: `{wt_dir}`")

    return blockers


def _unescape_md_cell(val: str) -> str:
    return _MD_CELL_UNESCAPE_RE.sub(r"\1", val).strip()


def _is_markdown_separator_cells(cells: list[str]) -> bool:
    if not cells:
        return False
    compact = [c.replace(" ", "") for c in cells]
    return all(bool(c) and bool(re.match(r"^:?-+:?$", c)) for c in compact)


def validate_scrum_table(
    text: str,
    *,
    label: str,
    mode: str,
    is_hub_managed: bool,
    registered_envs: set[str],
    is_archived_doc: bool = False,
) -> tuple[list[str], list[str], int]:
    """Validate 8/9-column Scrum Markdown table formatting and 15-state lifecycle rules."""
    blockers: list[str] = []
    warnings: list[str] = []
    task_count = 0

    lines = text.splitlines()
    in_table = False
    saw_table = False
    table_ended_with_blank = False
    expected_pipes = 0
    col_count = 0

    for lineno, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if not stripped:
            if in_table:
                in_table = False
                table_ended_with_blank = True
            continue

        if stripped.startswith("|"):
            pipes = len(UNESCAPED_PIPE_RE.findall(stripped))
            raw_cells = [c.strip() for c in UNESCAPED_PIPE_RE.split(stripped)[1:-1]]
            cells = [_unescape_md_cell(c) for c in raw_cells]

            # Table header detection
            if cells and cells[0].replace("*", "").strip() == "任务ID":
                saw_table = True
                in_table = True
                table_ended_with_blank = False
                col_count = len(cells)
                if col_count not in (8, 9):
                    blockers.append(
                        f"{label}:L{lineno} 表头列数非法（期望统一标准 8 列或兼容存量 9 列，实际 {col_count} 列）"
                    )
                expected_pipes = col_count + 1
                continue

            if not in_table:
                if table_ended_with_blank and saw_table:
                    # Distinguish a separate secondary non-task Markdown table (header + separator) from an `append` detached row
                    next_nonempty = ""
                    if lineno < len(lines):
                        next_nonempty = lines[lineno].strip()
                    next_cells = (
                        [c.strip() for c in UNESCAPED_PIPE_RE.split(next_nonempty)[1:-1]]
                        if next_nonempty.startswith("|")
                        else []
                    )
                    if _is_markdown_separator_cells(next_cells):
                        table_ended_with_blank = False
                        continue
                    blockers.append(
                        f"{label}:L{lineno} 检测到空行断表/脱表行（严禁用 append 或在表格行间留空行）：`{stripped[:60]}`"
                    )
                continue

            # Separator row
            if _is_markdown_separator_cells(raw_cells):
                if pipes != expected_pipes:
                    blockers.append(
                        f"{label}:L{lineno} 分隔行 `|` 数量不匹配（期望 {expected_pipes} 个 `|`，实际 {pipes} 个）"
                    )
                continue

            if pipes != expected_pipes:
                blockers.append(
                    f"{label}:L{lineno} 任务行未转义 `|` 数量异常（期望 {expected_pipes} 个 `|`，实际 {pipes} 个；请检查换行或裸 `|`）：`{stripped[:60]}`"
                )
                continue

            if not any(c.strip() for c in cells):
                blockers.append(f"{label}:L{lineno} 检测到全空单元格表格行：`{stripped[:60]}`")
                continue

            task_id = cells[0].strip("`").strip()
            if not task_id or task_id in ("-", "<任务ID>") or task_id.startswith("{"):
                continue

            task_count += 1
            item_type = cells[1]
            status = cells[6]
            detail = cells[8] if col_count == 9 else cells[7]

            if item_type not in VALID_TASK_TYPES:
                blockers.append(f"{label}:L{lineno} (`{task_id}`) 非法任务类型 `{item_type}`")

            env_m = ENV_SPRINT_STATE_RE.match(status)
            if status == "📥 待排期":
                blockers.append(f"{label}:L{lineno} (`{task_id}`) Sprint 表内严禁使用 Backlog 专属状态 `📥 待排期`")
            elif env_m:
                state_prefix = env_m.group(1)
                env_name = env_m.group(2).strip().lower()
                if is_hub_managed and state_prefix == "✅ 已验证":
                    blockers.append(
                        f"{label}:L{lineno} (`{task_id}`) `agent-hub` 托管模式下请使用标准 15 态 `✅ QA通过({env_name})`（当前：`{status}`）"
                    )
                elif is_hub_managed and env_name == "local":
                    blockers.append(
                        f"{label}:L{lineno} (`{task_id}`) `agent-hub` 托管模式下严禁出现 `(local)` 状态 `{status}`"
                    )
                elif registered_envs and env_name not in registered_envs and not (not is_hub_managed and env_name == "local"):
                    warnings.append(
                        f"{label}:L{lineno} (`{task_id}`) 状态环境 `{env_name}` 未在 `manifest.json` 的 `environments` 中登记"
                    )
            elif status not in EXACT_SPRINT_STATES:
                blockers.append(f"{label}:L{lineno} (`{task_id}`) 非法 15 态状态值 `{status}`")

            if UNDECIDED_DETAIL_RE.search(detail):
                blockers.append(
                    f"{label}:L{lineno} (`{task_id}`) 严禁将待确认状态标签混写进 `实施详情` 列"
                )

            if status not in ("📝 待TL设计", "👀 待PO确认", "🚫 已取消") and (
                not detail or detail in ("-", "TBD", "待定", "待补充")
            ):
                blockers.append(
                    f"{label}:L{lineno} (`{task_id}`) 已进入 `{status}` 但 `实施详情` 列为空或未锁定"
                )

            if mode == "pre-release" and not is_archived_doc:
                is_verified_pass = status.startswith("✅ QA通过(") or (
                    not is_hub_managed and status.startswith("✅ 已验证(")
                )
                if (
                    status != "🚫 已取消"
                    and status not in ("⏳ 待PO批准上线", "🔵 待QA验收(prd)", "🟢 已上线")
                    and not is_verified_pass
                ):
                    blockers.append(
                        f"{label}:L{lineno} (`{task_id}`) `pre-release` 阻断：任务尚未达成非生产 `✅ QA通过({{env}})`（当前：`{status}`）"
                    )

            if is_archived_doc:
                if status not in ("🟢 已上线", "🚫 已取消"):
                    blockers.append(
                        f"{label}:L{lineno} (`{task_id}`) 归档迭代内残留未收口状态 `{status}`（仅允许 `🟢 已上线` 或 `🚫 已取消`）"
                    )
        else:
            in_table = False
            table_ended_with_blank = False

    if not saw_table:
        blockers.append(f"{label} 未检测到包含 `任务ID` 表头的标准 Scrum 任务表")

    if task_count > 15 and not is_archived_doc:
        warnings.append(
            f"{label} 当前活跃迭代已累计 {task_count} 单（> 15 单建议阈值），建议适时向 PO 温和提示封版归档并开启下一迭代。"
        )

    return blockers, warnings, task_count


def _audit_html_prototypes(root: str, renderer_mod: Any, manifest: dict[str, Any]) -> tuple[list[str], list[str]]:
    blockers: list[str] = []
    warnings: list[str] = []

    design_root = os.path.join(root, "_sdlc", "design")
    if not os.path.isdir(design_root) or os.path.isfile(os.path.join(design_root, "_ref.md")):
        return blockers, warnings

    abs_design_root = os.path.abspath(design_root)
    asset_stat_cache: dict[str, int] = {}

    def _file_size_or_missing(abs_p: str) -> int:
        cached_sz = asset_stat_cache.get(abs_p)
        if cached_sz is not None:
            return cached_sz
        try:
            st = os.stat(abs_p)
            import stat as _stat_mod

            sz = st.st_size if _stat_mod.S_ISREG(st.st_mode) else -1
        except OSError:
            sz = -1
        asset_stat_cache[abs_p] = sz
        return sz

    subs = renderer_mod._normalize_subprojects(manifest)
    ui_sub_ids = {s["id"] for s in subs if s.get("status") == "active" and s.get("has_ui")}
    for entry in sorted(os.listdir(design_root)):
        if not entry.startswith(".") and os.path.isdir(os.path.join(design_root, entry)):
            ui_sub_ids.add(entry)

    for sub_id in sorted(ui_sub_ids):
        sub_dir = os.path.join(design_root, sub_id)
        if not os.path.isdir(sub_dir) or os.path.isfile(os.path.join(sub_dir, "_ref.md")):
            continue
        index_html = os.path.join(sub_dir, "index.html")
        if not os.path.isfile(index_html):
            continue

        for walk_root, dirs, files in os.walk(sub_dir):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for fname in sorted(files):
                low_fn = fname.lower()
                if not low_fn.endswith((".html", ".js")):
                    continue
                fpath = os.path.join(walk_root, fname)
                rel_file = os.path.relpath(fpath, root).replace("\\", "/")
                try:
                    with open(fpath, "r", encoding="utf-8") as hf:
                        file_text = hf.read()
                except Exception as exc:
                    blockers.append(f"无法读取原型文件 `{rel_file}`: {exc}")
                    continue

                m_fetch = LOCAL_FETCH_RE.search(file_text)
                if m_fetch:
                    blockers.append(
                        f"原型 `{rel_file}` 调用了本地 `fetch(\"{m_fetch.group(1)}\")`（在 `file://` 离线直开下触发 CORS 报错，请改用经典 `<script src=\"./...\">`）"
                    )

                if not low_fn.endswith(".html"):
                    continue

                html_text = file_text
                rel_html = rel_file
                if SCRIPT_MODULE_RE.search(html_text):
                    blockers.append(
                        f"原型 `{rel_html}` 使用了 `<script type=\"module\">`（在 `file://` 离线直开下触发 CORS 报错，请改用经典 `<script src=\"./...\">`）"
                    )

                if fname == "index.html" and walk_root == sub_dir:
                    has_proto_attr = 'data-prototype-only="true"' in html_text or "data-prototype-only='true'" in html_text
                    has_proto_comment = "PROTOTYPE-ONLY" in html_text
                    if ("sdlc-proto-toolbar" in html_text or "原型演示专用" in html_text or has_proto_attr or has_proto_comment) and not (
                        has_proto_attr and has_proto_comment
                    ):
                        blockers.append(
                            f"原型 `{rel_html}` 顶部原型辅助栏缺少双重硬标注（须同时具备 `data-prototype-only=\"true\"` 属性与 `PROTOTYPE-ONLY` 注释边界）"
                        )

                for m in HTML_ASSET_LINK_RE.finditer(html_text):
                    raw_ref = m.group(1).strip()
                    if not raw_ref or raw_ref.startswith(("#", "http://", "https://", "//", "data:", "blob:", "mailto:", "javascript:")):
                        continue
                    clean_ref = raw_ref.split("#", 1)[0].split("?", 1)[0].strip()
                    if not clean_ref:
                        continue
                    if clean_ref.startswith("/"):
                        blockers.append(
                            f"原型 `{rel_html}` 包含破坏 `file://` 离线直开的根绝对路径引用 `{raw_ref}`（请改为 `./` 相对路径）"
                        )
                        continue
                    resolved = os.path.abspath(os.path.join(walk_root, clean_ref))
                    if not (resolved == abs_design_root or resolved.startswith(abs_design_root + os.sep)):
                        blockers.append(
                            f"原型 `{rel_html}` 引用越出 `_sdlc/design/` 目录：`{raw_ref}`"
                        )
                        continue
                    sz = _file_size_or_missing(resolved)
                    if sz < 0:
                        blockers.append(
                            f"原型 `{rel_html}` 本地引用文件缺失（断链）：`{raw_ref}`"
                        )
                    elif sz == 0:
                        blockers.append(
                            f"原型 `{rel_html}` 引用的资源文件为空（0 字节）：`{raw_ref}`"
                        )

    return blockers, warnings


def _has_substantive_sql(abs_path: str) -> bool:
    if not os.path.isfile(abs_path):
        return False
    try:
        with open(abs_path, "r", encoding="utf-8", errors="ignore") as f:
            for raw in f:
                s = raw.strip()
                if not s or s.startswith(("--", "/*", "*", "*/", "#")):
                    continue
                return True
    except Exception:
        return False
    return False


def _infer_archived_version(root: str, common_git_dir: str, cur_ver: str, dbs: list[str]) -> str:
    if not PURE_SEMVER_RE.match(cur_ver):
        return ""
    cur_tuple = tuple(int(x) for x in cur_ver.split("."))

    def _lt_cur(v: str) -> Optional[tuple[int, int, int]]:
        if not PURE_SEMVER_RE.match(v):
            return None
        vt = tuple(int(x) for x in v.split("."))
        return vt if vt < cur_tuple else None

    if common_git_dir:
        ok_p, raw_p = _run_git(root, ["show", "HEAD^1:_sdlc/manifest.json"])
        if ok_p and raw_p:
            try:
                prev_v = str(json.loads(raw_p).get("currentVersion") or "").strip()
                if _lt_cur(prev_v) is not None:
                    return prev_v
            except Exception:
                pass

    candidates: list[tuple[tuple[int, int, int], str]] = []
    comp_dir = os.path.join(root, "_sdlc", "scrum", "completed")
    if os.path.isdir(comp_dir):
        for fn in os.listdir(comp_dir):
            m = VALID_SPRINT_FILE_RE.match(fn)
            if m:
                vt = _lt_cur(m.group(1))
                if vt is not None:
                    candidates.append((vt, m.group(1)))

    for db_id in dbs:
        delta_root = os.path.join(root, "_sdlc", "deploy", "db", db_id, "delta")
        if os.path.isdir(delta_root):
            for dn in os.listdir(delta_root):
                if os.path.isdir(os.path.join(delta_root, dn)):
                    vt = _lt_cur(dn)
                    if vt is not None:
                        candidates.append((vt, dn))

    if candidates:
        return max(candidates, key=lambda item: item[0])[1]

    if common_git_dir:
        ok_log, shas_out = _run_git(root, ["log", "-n", "6", "--format=%H", "--", "_sdlc/manifest.json"])
        if ok_log and shas_out:
            for sha in shas_out.splitlines()[1:]:
                ok_m, raw_m = _run_git(root, ["show", f"{sha.strip()}:_sdlc/manifest.json"])
                if ok_m and raw_m:
                    try:
                        cand_v = str(json.loads(raw_m).get("currentVersion") or "").strip()
                        if _lt_cur(cand_v) is not None:
                            return cand_v
                    except Exception:
                        continue

    return ""


def _is_full_sql_merged(
    root: str,
    common_git_dir: str,
    rel_delta: str,
    candidate_full_rels: list[str],
    changed_set: set[str],
    last_sha_cache: dict[str, str],
) -> bool:
    valid_fulls = [
        rf for rf in candidate_full_rels if _has_substantive_sql(os.path.join(root, *rf.split("/")))
    ]
    if not valid_fulls:
        return False
    if not common_git_dir:
        return True

    def _last_sha(rel_p: str) -> str:
        if rel_p in last_sha_cache:
            return last_sha_cache[rel_p]
        ok, sha = _run_git(root, ["log", "-n", "1", "--format=%H", "--", rel_p])
        val = sha.strip() if ok else ""
        last_sha_cache[rel_p] = val
        return val

    sha_delta = _last_sha(rel_delta)
    if not sha_delta:
        return True

    for rel_full in valid_fulls:
        if rel_full in changed_set:
            return True
        sha_full = _last_sha(rel_full)
        if not sha_full or sha_full == sha_delta:
            return True
        is_stale, _ = _run_git(root, ["merge-base", "--is-ancestor", sha_full, sha_delta])
        if not is_stale:
            return True
    return False


def run_audit(
    root: str,
    mode: str = "deliverable",
    *,
    role: str = "solo",
    scrum_text: Optional[str] = None,
    archived_version: str = "",
) -> dict[str, Any]:
    begin_turn_caches()
    try:
        return _run_audit_inner(
            root,
            mode=mode,
            role=role,
            scrum_text=scrum_text,
            archived_version=archived_version,
        )
    finally:
        end_turn_caches()


def _run_audit_inner(
    root: str,
    mode: str = "deliverable",
    *,
    role: str = "solo",
    scrum_text: Optional[str] = None,
    archived_version: str = "",
) -> dict[str, Any]:
    t0 = time.perf_counter()
    norm_mode = "post-archive" if mode == "post-release" else mode
    blockers: list[str] = []
    warnings: list[str] = []
    checked: list[str] = []

    sdlc_dir = os.path.join(root, "_sdlc")
    manifest_path = os.path.join(sdlc_dir, "manifest.json")
    readme_path = os.path.join(sdlc_dir, "README.md")

    if not os.path.isdir(sdlc_dir) or not os.path.isfile(manifest_path):
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        return {
            "ok": False,
            "mode": norm_mode,
            "verdict": "SKIPPED",
            "elapsedMs": elapsed_ms,
            "blockers": [f"未找到 `{manifest_path}`（工作区尚未初始化 `_sdlc/`）"],
            "warnings": [],
            "checked": [],
        }

    try:
        with open(manifest_path, "r", encoding="utf-8") as mf:
            manifest = json.load(mf)
        if not isinstance(manifest, dict):
            raise ValueError("manifest.json 根节点必须为 JSON Object")
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        return {
            "ok": False,
            "mode": norm_mode,
            "verdict": "BLOCKED",
            "elapsedMs": elapsed_ms,
            "blockers": [f"`_sdlc/manifest.json` 解析失败: {exc}"],
            "warnings": [],
            "checked": [],
        }

    cur_ver = str(manifest.get("currentVersion") or "").strip()
    if not PURE_SEMVER_RE.match(cur_ver):
        blockers.append(f"`manifest.json` 的 `currentVersion` (`{cur_ver}`) 不符合纯数字 `{{x.y.z}}` 规范")

    # 1. Golden Source manifest.json <-> _sdlc/README.md parity
    renderer = _get_readme_renderer()
    manifest_copy = dict(manifest)
    derived_changed = renderer.sync_derived_manifest_fields(manifest_copy)
    if derived_changed:
        blockers.append("`manifest.json` 的 `activeSubprojects` / `frozenPaths` 与 `subprojects` 派生不一致（请运行 `render-sdlc-readme.py`）")
    custom_notes = renderer._extract_existing_custom_notes(readme_path)
    expected_readme = renderer.render_readme_markdown(root, manifest_copy, custom_notes=custom_notes)
    if not os.path.isfile(readme_path):
        blockers.append("缺少 `_sdlc/README.md`（请运行 `render-sdlc-readme.py` 自动生成）")
    else:
        with open(readme_path, "r", encoding="utf-8") as rf:
            actual_readme = rf.read()
        if (
            actual_readme != expected_readme
            and _normalize_legacy_readme_text(actual_readme) != expected_readme
        ):
            msg = "`_sdlc/README.md` 与唯一事实源 `_sdlc/manifest.json` 不同步（请运行 `render-sdlc-readme.py` 重绘）"
            if norm_mode == "deliverable" and role == "developer":
                warnings.append(f"{msg}［@Developer 无权改 README.md，提醒 @Tech-Lead 同步］")
            else:
                blockers.append(msg)
        else:
            checked.append("manifest.json <-> README.md 100% 同步")

    # 2. Managed workspace `.role.*.md` configRevision parity & `local` env exclusion
    scrum_dir = os.path.join(sdlc_dir, "scrum")
    scrum_ref_path = os.path.join(scrum_dir, "_ref.md")
    outline_info = parse_scrum_outline_ref(scrum_ref_path)
    has_scrum_ref = bool(outline_info.get("exists"))
    is_outline_scrum = bool(outline_info.get("is_outline"))
    is_hub_managed = bool(detect_hub_role_anchor(root))

    drift = detect_hub_config_drift(root, manifest, is_outline_scrum=is_outline_scrum)
    if drift.get("has_drift"):
        for r in drift.get("reasons") or []:
            blockers.append(f"平台配置漂移 (`{drift.get('anchorFile')}`): {r}")
    elif drift.get("anchorFile"):
        checked.append(f"平台锚点 `{drift['anchorFile']}` configRevision={drift.get('anchorRevision')} 已对齐")

    # 3. Residual locks & linked `.WorkTree` check
    policy_root = resolve_policy_root(root)
    for chk_root in dict.fromkeys((root, policy_root)):
        for lock_rel in (
            INIT_LOCK_REL,
            ARCHIVE_LOCK_REL,
            PARALLEL_LOCK_REL,
            PRD_DEPLOY_LOCK_REL,
            ALT_PRD_DEPLOY_LOCK_REL,
        ):
            lp = os.path.join(chk_root, *lock_rel.split("/"))
            if os.path.exists(lp):
                blockers.append(f"检测到未清理的临时锁文件 `{lock_rel}`")

    git_cfg = manifest.get("git") if isinstance(manifest.get("git"), dict) else {}
    git_enabled = bool(git_cfg.get("enabled", False))
    dev_branch = str(git_cfg.get("devBranch") or "").strip()
    common_git_dir = _resolve_common_git_dir(root) if git_enabled else ""
    cur_branch = read_git_head_branch(root) if common_git_dir else ""

    if common_git_dir:
        wt_blockers = _check_residual_worktrees(root, common_git_dir, manifest)
        blockers.extend(wt_blockers)
        if not wt_blockers:
            checked.append("零残留 Task Worktree 与临时锁")

    # 4. Frozen paths & protected DB `full/` baseline immutability + flat `deploy/infra/`
    changed_files, base_ref = (
        _collect_git_changed_files(root, common_git_dir, dev_branch, cur_branch) if common_git_dir else ([], "")
    )
    frozen_patterns = get_frozen_patterns(manifest)
    protected_full = get_protected_full_patterns(manifest)

    has_prior_manifest_commit = True
    has_release_tag = False
    if common_git_dir and norm_mode in ("deliverable", "pre-release"):
        # Only query git log / tags if a protected full/ path actually appears in changed_files
        if any(any(matches_sdlc_pattern(cf, pat) for pat in protected_full) for cf in changed_files):
            ok_log, sha = _run_git(root, ["log", "-n", "1", "--format=%H", "--", "_sdlc/manifest.json"])
            has_prior_manifest_commit = bool(ok_log and sha.strip())
            has_release_tag = _has_any_semver_release_tag(common_git_dir)

    for cf in changed_files:
        if cf.startswith("_sdlc/_archived/"):
            continue
        for fp in frozen_patterns:
            if matches_sdlc_pattern(cf, fp):
                blockers.append(f"变更触碰已冻结（`inactive`）子项目路径 `{cf}`（匹配 `{fp}`）")
        if norm_mode in ("deliverable", "pre-release") and has_prior_manifest_commit:
            for pat in protected_full:
                if matches_sdlc_pattern(cf, pat):
                    m_full = VALID_BOOTSTRAP_FULL_SQL_RE.match(cf)
                    abs_cf = os.path.join(root, *cf.split("/"))
                    if m_full and os.path.isfile(abs_cf):
                        check_ref = base_ref or "HEAD"
                        existed_in_base, _ = _run_git(root, ["cat-file", "-e", f"{check_ref}:{cf}"])
                        if not existed_in_base:
                            try:
                                with open(abs_cf, "r", encoding="utf-8", errors="ignore") as f_sql:
                                    if not f_sql.read().strip():
                                        blockers.append(f"严禁提交空 SQL 基线脚本：`{cf}`")
                            except Exception:
                                blockers.append(f"无法读取 SQL 基线脚本：`{cf}`")
                            break
                        env_tag = (m_full.group(1) or "").lower()
                        if env_tag and env_tag != "prd" and not has_release_tag:
                            warnings.append(
                                f"项目首次发版打 Tag 前调整了非生产环境初始种子 `{cf}`（首个版本正式上线打 Tag 后将锁定只读，后续变更请统一走 `delta/`）"
                            )
                            break
                    blockers.append(f"研发/预发布期严禁修改生产全量基线 `{cf}`（`full/` 仅在上线后 `gzdc-sdlc-archive` 合流）")
                    break

    infra_root = os.path.join(sdlc_dir, "deploy", "infra")
    if os.path.isdir(infra_root) and not os.path.isfile(os.path.join(infra_root, "_ref.md")):
        for wroot, dirs, _ in os.walk(infra_root):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for dname in dirs:
                if dname in ("full", "delta"):
                    rel_bad = os.path.relpath(os.path.join(wroot, dname), root).replace("\\", "/")
                    blockers.append(f"`_sdlc/deploy/infra/` 必须保持扁平化，严禁建立 `{rel_bad}/` 双轨目录")
        if norm_mode == "pre-release":
            envs_map = manifest.get("environments") if isinstance(manifest.get("environments"), dict) else {}
            if "prd" in envs_map and not os.path.isdir(os.path.join(infra_root, "prd")):
                blockers.append("`pre-release` 阻断：缺少 `_sdlc/deploy/infra/prd/` 生产环境部署编排目录")

    # 5. DB `delta/{x.y.z}/` SQL naming, non-empty check & `post-archive` `full/` merge check
    dbs = renderer._resolve_databases(root, manifest)
    envs_cfg = manifest.get("environments") if isinstance(manifest.get("environments"), dict) else {}
    registered_envs = {str(k).strip().lower() for k in envs_cfg.keys() if str(k).strip()}

    eff_archived_ver = archived_version.strip()
    if norm_mode == "post-archive" and not eff_archived_ver:
        eff_archived_ver = _infer_archived_version(root, common_git_dir, cur_ver, dbs)

    if norm_mode == "post-archive" and common_git_dir and dev_branch and cur_branch and cur_branch != dev_branch:
        blockers.append(
            f"`post-archive` 阻断：当前仍位于分支 `{cur_branch}`，尚未切换并合并回开发基准分支 `{dev_branch}`"
        )

    changed_set = set(changed_files)
    last_sha_cache: dict[str, str] = {}
    for db_id in dbs:
        db_dir = os.path.join(sdlc_dir, "deploy", "db", db_id)
        if not os.path.isdir(db_dir) or os.path.isfile(os.path.join(db_dir, "_ref.md")):
            continue
        delta_ver_dir = os.path.join(db_dir, "delta", cur_ver) if PURE_SEMVER_RE.match(cur_ver) else ""
        if norm_mode == "post-archive" and delta_ver_dir and not os.path.isdir(delta_ver_dir):
            blockers.append(f"`post-archive` 阻断：尚未创建下一版本空增量目录 `_sdlc/deploy/db/{db_id}/delta/{cur_ver}/`")

        if delta_ver_dir and os.path.isdir(delta_ver_dir):
            sql_re = re.compile(
                rf"^{re.escape(cur_ver)}_(?:01_DDL|02_Seed(?:_([A-Za-z0-9_-]+))?|03_Data(?:_([A-Za-z0-9_-]+))?)\.sql$"
            )
            for fname in sorted(os.listdir(delta_ver_dir)):
                if fname.startswith("."):
                    continue
                fpath = os.path.join(delta_ver_dir, fname)
                rel_sql = f"_sdlc/deploy/db/{db_id}/delta/{cur_ver}/{fname}"
                if not os.path.isfile(fpath):
                    continue
                m_sql = sql_re.match(fname)
                if not m_sql:
                    blockers.append(
                        f"DB 增量脚本命名不合规：`{rel_sql}`（期望 `{cur_ver}_01_DDL.sql` / `02_Seed[_{{env}}].sql` / `03_Data[_{{env}}].sql`）"
                    )
                else:
                    env_suf = (m_sql.group(1) or m_sql.group(2) or "").lower()
                    if env_suf and registered_envs and env_suf not in registered_envs and not (not is_hub_managed and env_suf == "local"):
                        warnings.append(f"DB 脚本 `{rel_sql}` 的环境后缀 `{env_suf}` 未在 `manifest.json` 登记")
                try:
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as sf:
                        if not sf.read().strip():
                            blockers.append(f"严禁提交空 SQL 脚本：`{rel_sql}`")
                except Exception:
                    blockers.append(f"无法读取 SQL 脚本：`{rel_sql}`")

        if norm_mode == "post-archive":
            full_dir = os.path.join(db_dir, "full")
            if os.path.isdir(full_dir):
                for ffn in sorted(os.listdir(full_dir)):
                    if "03_data" in ffn.lower():
                        blockers.append(
                            f"`post-archive` 阻断：`03_Data` 存量迁移脚本严禁合流进 `full/`（发现 `_sdlc/deploy/db/{db_id}/full/{ffn}`）"
                        )
            if eff_archived_ver:
                arch_delta = os.path.join(db_dir, "delta", eff_archived_ver)
                if os.path.isdir(arch_delta):
                    ddl_name = f"{eff_archived_ver}_01_DDL.sql"
                    if os.path.isfile(os.path.join(arch_delta, ddl_name)):
                        rel_delta_ddl = f"_sdlc/deploy/db/{db_id}/delta/{eff_archived_ver}/{ddl_name}"
                        rel_full_ddl = f"_sdlc/deploy/db/{db_id}/full/full_01_DDL.sql"
                        if not _is_full_sql_merged(root, common_git_dir, rel_delta_ddl, [rel_full_ddl], changed_set, last_sha_cache):
                            blockers.append(f"`post-archive` 阻断：`{ddl_name}` 尚未合流更新至 `full/full_01_DDL.sql`")

                    seed_name = f"{eff_archived_ver}_02_Seed.sql"
                    if os.path.isfile(os.path.join(arch_delta, seed_name)):
                        rel_delta_seed = f"_sdlc/deploy/db/{db_id}/delta/{eff_archived_ver}/{seed_name}"
                        cand_full_seeds = [f"_sdlc/deploy/db/{db_id}/full/full_02_Seed.sql"]
                        if os.path.isdir(full_dir):
                            cand_full_seeds.extend(
                                f"_sdlc/deploy/db/{db_id}/full/{fn}"
                                for fn in sorted(os.listdir(full_dir))
                                if fn.startswith("full_02_Seed_") and fn.endswith(".sql")
                            )
                        if not _is_full_sql_merged(root, common_git_dir, rel_delta_seed, cand_full_seeds, changed_set, last_sha_cache):
                            blockers.append(f"`post-archive` 阻断：`{seed_name}` 尚未合流更新至 `full/full_02_Seed*.sql`")

                    env_seed_re = re.compile(rf"^{re.escape(eff_archived_ver)}_02_Seed_([A-Za-z0-9_-]+)\.sql$")
                    for fn in sorted(os.listdir(arch_delta)):
                        em = env_seed_re.match(fn)
                        if em and os.path.isfile(os.path.join(arch_delta, fn)):
                            env_tag = em.group(1)
                            rel_delta_es = f"_sdlc/deploy/db/{db_id}/delta/{eff_archived_ver}/{fn}"
                            rel_full_es = f"_sdlc/deploy/db/{db_id}/full/full_02_Seed_{env_tag}.sql"
                            if not _is_full_sql_merged(root, common_git_dir, rel_delta_es, [rel_full_es], changed_set, last_sha_cache):
                                blockers.append(
                                    f"`post-archive` 阻断：`{fn}` 尚未合流更新至 `full/full_02_Seed_{env_tag}.sql`"
                                )

    if dbs:
        checked.append(f"DB 双轨检查覆盖实例: {', '.join(dbs)}")

    # 6. Scrum hosting, split-brain & table validation
    if has_scrum_ref:
        extra_scrum = [
            fn for fn in (os.listdir(scrum_dir) if os.path.isdir(scrum_dir) else [])
            if not fn.startswith(".") and fn != "_ref.md"
        ]
        if extra_scrum:
            blockers.append(
                f"`_sdlc/scrum/_ref.md` 外部引用模式下存在双写残留文件：{', '.join(sorted(extra_scrum))}"
            )
        try:
            with open(scrum_ref_path, "r", encoding="utf-8") as rf:
                ref_txt = rf.read()
            if re.search(r"\bBearer\s+[A-Za-z0-9._-]{16,}\b", ref_txt) or "ol_api_" in ref_txt:
                blockers.append("`_sdlc/scrum/_ref.md` 严禁写入明文 API Token")
        except Exception:
            pass
        if is_outline_scrum and PURE_SEMVER_RE.match(cur_ver):
            expected_sp = f"sprint{cur_ver}"
            if outline_info.get("active_sprint_title") and outline_info["active_sprint_title"] != expected_sp:
                ref_drift_msg = (
                    f"`_sdlc/scrum/_ref.md` 当前活跃迭代仍为 `{outline_info['active_sprint_title']}`，与 `manifest.json` 版本 `{expected_sp}` 不一致"
                )
                if norm_mode == "deliverable" and role == "developer":
                    warnings.append(f"{ref_drift_msg}［提醒 @Tech-Lead 同步 _ref.md］")
                else:
                    blockers.append(
                        f"`post-archive` 阻断：{ref_drift_msg}" if norm_mode == "post-archive" else ref_drift_msg
                    )
        if scrum_text is not None:
            is_arch_scrum = norm_mode == "post-archive" and not (
                PURE_SEMVER_RE.match(cur_ver)
                and (f"sprint{cur_ver}".lower() in scrum_text.lower() or f"-S{cur_ver}-" in scrum_text)
            )
            tb_b, tb_w, t_cnt = validate_scrum_table(
                scrum_text,
                label="scrum-text-file",
                mode=norm_mode,
                is_hub_managed=is_hub_managed,
                registered_envs=registered_envs,
                is_archived_doc=is_arch_scrum,
            )
            blockers.extend(tb_b)
            warnings.extend(tb_w)
            checked.append(f"Outline Sprint 表格校验完成 ({t_cnt} 条任务)")
    else:
        if not os.path.isdir(scrum_dir):
            blockers.append("缺少 `_sdlc/scrum/` 目录")
        else:
            for fn in sorted(os.listdir(scrum_dir)):
                if fn.startswith("sprint") and fn.endswith(".md") and not VALID_SPRINT_FILE_RE.match(fn):
                    blockers.append(f"迭代文件命名不符合纯数字 `sprint{{x.y.z}}.md` 规范：`{fn}`")
            active_sp = os.path.join(scrum_dir, f"sprint{cur_ver}.md")
            if not os.path.isfile(active_sp):
                blockers.append(f"缺少当前版本活跃迭代文件 `_sdlc/scrum/sprint{cur_ver}.md`")
            else:
                with open(active_sp, "r", encoding="utf-8") as spf:
                    sp_txt = spf.read()
                tb_b, tb_w, t_cnt = validate_scrum_table(
                    sp_txt,
                    label=f"_sdlc/scrum/sprint{cur_ver}.md",
                    mode=norm_mode,
                    is_hub_managed=is_hub_managed,
                    registered_envs=registered_envs,
                    is_archived_doc=False,
                )
                blockers.extend(tb_b)
                warnings.extend(tb_w)
                checked.append(f"本地 sprint{cur_ver}.md 校验完成 ({t_cnt} 条任务)")

            if norm_mode == "post-archive" and eff_archived_ver:
                comp_sp = os.path.join(scrum_dir, "completed", f"sprint{eff_archived_ver}.md")
                if not os.path.isfile(comp_sp):
                    blockers.append(f"`post-archive` 阻断：未找到已归档迭代 `_sdlc/scrum/completed/sprint{eff_archived_ver}.md`")
                else:
                    with open(comp_sp, "r", encoding="utf-8") as cspf:
                        comp_txt = cspf.read()
                    cb, cw, _ = validate_scrum_table(
                        comp_txt,
                        label=f"_sdlc/scrum/completed/sprint{eff_archived_ver}.md",
                        mode=norm_mode,
                        is_hub_managed=is_hub_managed,
                        registered_envs=registered_envs,
                        is_archived_doc=True,
                    )
                    blockers.extend(cb)
                    warnings.extend(cw)

    # Post-archive Git tag & branch cleanup verification
    if norm_mode == "post-archive" and common_git_dir and eff_archived_ver:
        if not _git_ref_exists(common_git_dir, f"refs/tags/{eff_archived_ver}"):
            blockers.append(f"`post-archive` 阻断：缺少版本 Git Tag `{eff_archived_ver}`")
        if _git_ref_exists(common_git_dir, f"refs/heads/{eff_archived_ver}"):
            blockers.append(f"`post-archive` 阻断：本地临时版本分支 `{eff_archived_ver}` 尚未清理")

    # 7. HTML prototype fidelity & modular local asset link integrity
    # In `deliverable` mode on an active Sprint branch (`base_ref` resolved), skip re-scanning unchanged prototypes
    # when zero `_sdlc/design/**` files were touched in the Sprint or working tree (`pre-release` & `post-archive` always scan).
    skip_proto_scan = (
        norm_mode == "deliverable"
        and bool(common_git_dir)
        and bool(base_ref)
        and not any(cf == "_sdlc/design" or cf.startswith("_sdlc/design/") for cf in changed_files)
    )
    if skip_proto_scan:
        proto_b, proto_w = [], []
        checked.append("HTML 原型本迭代无变更（跳过重复扫描）")
    else:
        proto_b, proto_w = _audit_html_prototypes(root, renderer, manifest)
        blockers.extend(proto_b)
        warnings.extend(proto_w)
        if not proto_b:
            checked.append("HTML 原型离线直开与本地相对引用完整性通过")

    ok = len(blockers) == 0
    if norm_mode == "pre-release":
        verdict = "GO" if ok else "NO-GO"
    elif norm_mode == "post-archive":
        verdict = "ARCHIVE PASS" if ok else "INCOMPLETE"
    else:
        verdict = "PASS" if ok else "BLOCKED"

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "ok": ok,
        "mode": norm_mode,
        "role": role,
        "version": cur_ver,
        "verdict": verdict,
        "elapsedMs": elapsed_ms,
        "blockers": blockers,
        "warnings": warnings,
        "checked": checked,
    }


def main(argv: Optional[list[str]] = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description="Fast deterministic SDLC compliance & release gatekeeper (<50ms).")
    parser.add_argument("project_root", nargs="?", default="", help="Optional project root path")
    parser.add_argument(
        "--mode",
        choices=("deliverable", "pre-release", "post-archive", "post-release"),
        default="deliverable",
        help="Gate mode: deliverable | pre-release | post-archive",
    )
    parser.add_argument("--root", default="", help="Project root containing _sdlc/")
    parser.add_argument("--role", default="", help="Optional SDLC role override")
    parser.add_argument("--scrum-text-file", default="", help="Optional file containing fetched Outline Sprint markdown")
    parser.add_argument("--scrum-stdin", action="store_true", help="Read fetched Outline Sprint markdown directly from stdin")
    parser.add_argument("--archived-version", default="", help="Optional just-archived {x.y.z} version for post-archive check")
    parser.add_argument("--json", action="store_true", help="Emit JSON result only")
    args = parser.parse_args(raw_argv)

    start_dir = os.path.abspath(os.path.expanduser(args.root or args.project_root or os.getcwd()))
    root = walk_up_for_sdlc(start_dir) or start_dir
    role = resolve_role(["audit-sdlc.py", *raw_argv], root)

    scrum_text: Optional[str] = None
    if args.scrum_stdin:
        scrum_text = sys.stdin.read()
    elif args.scrum_text_file:
        try:
            with open(os.path.expanduser(args.scrum_text_file), "r", encoding="utf-8") as sf:
                scrum_text = sf.read()
        except Exception as exc:
            print(f"[audit-sdlc] Failed to read --scrum-text-file {args.scrum_text_file}: {exc}", file=sys.stderr)
            return 2

    res = run_audit(
        root,
        args.mode,
        role=role,
        scrum_text=scrum_text,
        archived_version=args.archived_version.strip(),
    )

    if args.json:
        print(json.dumps(res, ensure_ascii=False))
    else:
        print(f"[audit-sdlc] mode={res['mode']} role={role} version={res.get('version', '-')} verdict={res['verdict']} ({res['elapsedMs']}ms)")
        for b in res["blockers"]:
            print(f"  [BLOCKER] {b}")
        for w in res["warnings"]:
            print(f"  [WARNING] {w}")
        if res["ok"] and res["checked"]:
            print(f"  [OK] {'；'.join(res['checked'])}")

    if res["verdict"] == "SKIPPED":
        return 2
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
