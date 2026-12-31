#!/usr/bin/env python3
"""Deterministic renderer from Golden Source `_sdlc/manifest.json` to `_sdlc/README.md`.

Eliminates manual dual-writing between `_sdlc/manifest.json` and `_sdlc/README.md`.
Supports:
  - `python3 render-sdlc-readme.py [project_root]`          # Normalize derived fields & render `_sdlc/README.md`
  - `python3 render-sdlc-readme.py --check [project_root]`  # Verify `_sdlc/README.md` is in sync (exit 1 on drift)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any

if __file__ and os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _sdlc_utils import (
    detect_hub_role_anchor,
    strip_leading_dot_slash,
    walk_up_for_sdlc,
)

CUSTOM_NOTES_START = "<!-- [CUSTOM-NOTES START] -->"
CUSTOM_NOTES_END = "<!-- [CUSTOM-NOTES END] -->"
CUSTOM_NOTES_RE = re.compile(
    re.escape(CUSTOM_NOTES_START) + r"(.*?)" + re.escape(CUSTOM_NOTES_END),
    re.DOTALL,
)


def _extract_existing_custom_notes(readme_path: str) -> str:
    if not os.path.isfile(readme_path):
        return ""
    try:
        with open(readme_path, "r", encoding="utf-8") as rf:
            text = rf.read()
        m = CUSTOM_NOTES_RE.search(text)
        if m:
            return f"{CUSTOM_NOTES_START}{m.group(1)}{CUSTOM_NOTES_END}"
    except Exception:
        pass
    return ""


def _normalize_subprojects(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    raw_subs = manifest.get("subprojects")
    frozen_set = {
        strip_leading_dot_slash(p)
        for p in (manifest.get("frozenPaths") or [])
        if isinstance(p, str) and strip_leading_dot_slash(p)
    }
    if isinstance(raw_subs, list) and raw_subs:
        out: list[dict[str, Any]] = []
        for item in raw_subs:
            if not isinstance(item, dict):
                continue
            sid = str(item.get("id") or "").strip()
            if not sid:
                continue
            raw_path = str(item.get("path") or f"{sid}/").strip()
            status = str(item.get("status") or "active").strip().lower()
            if status not in ("active", "inactive"):
                status = "inactive" if strip_leading_dot_slash(raw_path) in frozen_set else "active"
            out.append(
                {
                    "id": sid,
                    "path": raw_path,
                    "type": str(item.get("type") or "backend").strip(),
                    "status": status,
                    "has_ui": bool(item.get("has_ui", False)),
                    "description": str(item.get("description") or "-").strip() or "-",
                }
            )
        if out:
            return out

    # Fallback synthesis for legacy manifest.json lacking structured `subprojects`
    out = []
    for sid_raw in manifest.get("activeSubprojects") or []:
        sid = str(sid_raw or "").strip()
        if not sid:
            continue
        is_ui = any(tok in sid.lower() for tok in ("web", "admin", "ui", "portal", "front", "app", "miniapp"))
        out.append(
            {
                "id": sid,
                "path": "." if sid in (".", "root") else f"{sid.rstrip('/')}/",
                "type": "web" if is_ui else "backend",
                "status": "active",
                "has_ui": is_ui,
                "description": "-",
            }
        )
    for fp_raw in manifest.get("frozenPaths") or []:
        fp = str(fp_raw or "").strip()
        clean_fp = strip_leading_dot_slash(fp)
        if not clean_fp:
            continue
        sid = os.path.basename(clean_fp) or clean_fp
        out.append(
            {
                "id": sid,
                "path": fp,
                "type": "legacy",
                "status": "inactive",
                "has_ui": False,
                "description": "已冻结（严禁读取、检索或修改）",
            }
        )
    return out


def sync_derived_manifest_fields(manifest: dict[str, Any]) -> bool:
    """Ensure `activeSubprojects` and `frozenPaths` match structured `subprojects` when `subprojects` is present."""
    raw_subs = manifest.get("subprojects")
    if not isinstance(raw_subs, list) or not raw_subs:
        return False

    subs = _normalize_subprojects(manifest)
    expected_active = [s["id"] for s in subs if s["status"] == "active"]
    expected_frozen: list[str] = []
    for s in subs:
        if s["status"] == "inactive":
            p = s["path"]
            if p and p != ".":
                norm_p = strip_leading_dot_slash(p) + "/"
                if norm_p not in expected_frozen:
                    expected_frozen.append(norm_p)

    changed = False
    if manifest.get("activeSubprojects") != expected_active:
        manifest["activeSubprojects"] = expected_active
        changed = True
    if manifest.get("frozenPaths") != expected_frozen:
        manifest["frozenPaths"] = expected_frozen
        changed = True
    return changed


def _resolve_databases(root: str, manifest: dict[str, Any]) -> list[str]:
    raw_dbs = manifest.get("databases")
    if isinstance(raw_dbs, list):
        cleaned = [str(d).strip() for d in raw_dbs if str(d).strip() and str(d).strip().lower() != "none"]
        return cleaned
    if isinstance(raw_dbs, str):
        val = raw_dbs.strip()
        return [] if (not val or val.lower() == "none") else [val]

    db_root = os.path.join(root, "_sdlc", "deploy", "db")
    if os.path.isdir(db_root):
        found = sorted(
            d
            for d in os.listdir(db_root)
            if not d.startswith(".") and d != "_ref.md" and os.path.isdir(os.path.join(db_root, d))
        )
        if found:
            return found
    return []


def _resolve_scrum_hosting(root: str, manifest: dict[str, Any]) -> tuple[str, str]:
    scrum_cfg = manifest.get("scrum")
    if isinstance(scrum_cfg, dict):
        mode = str(scrum_cfg.get("mode") or "").strip().lower()
        target = str(scrum_cfg.get("target") or scrum_cfg.get("ref") or "").strip()
        if mode in ("outline", "native", "external_ref"):
            if not target:
                target = "_sdlc/scrum/_ref.md (Outline MCP)" if mode == "outline" else "_sdlc/scrum/"
            return mode, target

    scrum_ref = os.path.join(root, "_sdlc", "scrum", "_ref.md")
    if os.path.isfile(scrum_ref):
        try:
            with open(scrum_ref, "r", encoding="utf-8") as rf:
                txt = rf.read()
            if "outline" in txt.lower():
                return "outline", "_sdlc/scrum/_ref.md -> Outline MCP 云端文档"
            return "external_ref", "_sdlc/scrum/_ref.md"
        except Exception:
            return "external_ref", "_sdlc/scrum/_ref.md"
    return "native", "_sdlc/scrum/"


def _resolve_module_hosting(root: str, rel_dir: str) -> tuple[str, str]:
    ref_path = os.path.join(root, *rel_dir.strip("/").split("/"), "_ref.md")
    clean_rel = rel_dir.strip("/") + "/"
    if os.path.isfile(ref_path):
        return "external_ref", f"_sdlc/{clean_rel.removeprefix('_sdlc/')}_ref.md"
    return "native", f"_sdlc/{clean_rel.removeprefix('_sdlc/')}"


def _format_design_preview(dp: Any) -> str:
    if isinstance(dp, dict):
        mode = str(dp.get("mode") or "").strip().lower()
        tdir = str(dp.get("targetDir") or "").strip()
        dpre = str(dp.get("domainPrefix") or dp.get("previewUrl") or "").strip().rstrip("/")
        if mode == "none" or not tdir or tdir.lower() == "none":
            return "`none`"
        if dpre:
            return f"目录：`{tdir}`；域名前缀：`{dpre}`"
        return f"目录：`{tdir}`"
    return "`none`"


def _format_env_row(env_name: str, env_val: Any) -> tuple[str, str, str, str]:
    """Return `(target_cell, domains_cell, kind_cell, entry_path)` for Section 3 table."""
    entry_path = f"`_sdlc/deploy/infra/{env_name}/`"
    if isinstance(env_val, str):
        clean = env_val.strip() or "-"
        kind = "本地直启 / Compose" if env_name == "local" else ("Kubernetes" if clean.lower().startswith("k8s:") else "Docker / VM")
        domains = f"`{clean}`" if clean.lower().startswith(("http://", "https://")) else "-"
        return f"`{clean}`", domains, kind, entry_path

    if not isinstance(env_val, dict):
        return "-", "-", "-", entry_path

    kind_raw = str(env_val.get("kind") or ("local" if env_name == "local" else "docker")).strip().lower()
    if kind_raw == "k8s":
        ctx = str(env_val.get("kube_context") or env_val.get("target") or "").strip()
        ns = str(env_val.get("namespace") or "").strip()
        reg = str(env_val.get("registry") or "").strip()
        bits = [f"context=`{ctx}`" if ctx else "k8s"]
        if ns:
            bits.append(f"ns=`{ns}`")
        if reg:
            bits.append(f"registry=`{reg}`")
        target_cell = "，".join(bits)
        kind_cell = "Kubernetes (`k8s`)"
    elif kind_raw == "local":
        host = str(env_val.get("host") or "127.0.0.1").strip()
        target_cell = f"`{host}`"
        kind_cell = "本机开发 (`local`)"
    else:
        host = str(env_val.get("host") or env_val.get("target") or "").strip()
        ddir = str(env_val.get("deploy_dir") or "").strip()
        reg = str(env_val.get("registry") or "").strip()
        bits = [f"`{host}`" if host else kind_raw]
        if ddir:
            bits.append(f"dir=`{ddir}`")
        if reg:
            bits.append(f"registry=`{reg}`")
        target_cell = "，".join(bits)
        kind_cell = "Linux VM (`vm`)" if kind_raw == "vm" else "Docker (`docker`)"

    domain_items: list[str] = []
    for map_key in ("domains", "subprojectUrls"):
        dmap = env_val.get(map_key)
        if isinstance(dmap, dict):
            for k, v in dmap.items():
                sv = str(v or "").strip()
                if sv:
                    domain_items.append(f"`{k}`: `{sv}`")
        elif isinstance(dmap, list):
            for v in dmap:
                sv = str(v or "").strip()
                if sv:
                    domain_items.append(f"`{sv}`")
    legacy_url = str(env_val.get("url") or "").strip()
    if legacy_url.lower().startswith(("http://", "https://")) and not domain_items:
        domain_items.append(f"`{legacy_url}`")

    domains_cell = "<br>".join(domain_items) if domain_items else "-"
    return target_cell, domains_cell, kind_cell, entry_path


def render_readme_markdown(root: str, manifest: dict[str, Any], custom_notes: str = "") -> str:
    proj_name = str(manifest.get("projectName") or os.path.basename(os.path.abspath(root)) or "project").strip()
    proj_code = str(manifest.get("projectCode") or "PRJ").strip().upper()
    cur_ver = str(manifest.get("currentVersion") or "0.1.0").strip()
    hub_rev = str(manifest.get("hubConfigRevision") or "").strip()
    is_hub_managed = bool(hub_rev or detect_hub_role_anchor(root))

    git_cfg = manifest.get("git") if isinstance(manifest.get("git"), dict) else {}
    git_enabled = bool(git_cfg.get("enabled", True))
    dev_branch = str(git_cfg.get("devBranch") or "dev").strip() if git_enabled else "none"
    wt_root = str(git_cfg.get("worktreeRoot") or "../.WorkTree").strip() if git_enabled else "none"

    envs_dict = manifest.get("environments") if isinstance(manifest.get("environments"), dict) else {}
    env_names = list(envs_dict.keys())
    env_list_str = ", ".join(f"`{e}`" for e in env_names) if env_names else "（未配置）"

    dbs = _resolve_databases(root, manifest)
    db_str = ", ".join(f"`{d}`" for d in dbs) if dbs else "`none`"

    dp_str = _format_design_preview(manifest.get("designPreview"))
    subs = _normalize_subprojects(manifest)

    lines: list[str] = [
        "# 项目 SDLC 总指引 (`_sdlc/README.md`)",
        "",
        "> **自动生成视图（请勿手工双写）**：项目的唯一机器事实源（Golden Source）为同目录下的 **`_sdlc/manifest.json`**。变更版本、环境、子项目或配置后，请运行插件 `scripts/render-sdlc-readme.py` 自动重绘本文件。",
        "",
        "---",
        "",
        "## 1. 项目基础画像 (Project Profile)",
        "",
        "| 配置项 | 当前值 | 说明 |",
        "| :--- | :--- | :--- |",
        f"| **项目名称 (`projectName`)** | `{proj_name}` | 项目标识 |",
        f"| **项目短码 (`projectCode`)** | `{proj_code}` | 3 字母大写短码，用于任务 ID（`{proj_code}-BL-0001` / `{proj_code}-S{cur_ver}-001`） |",
        f"| **当前基准版本 (`currentVersion`)** | `{cur_ver}` | 纯数字 `{{x.y.z}}`（十进制逢 9 进 1） |",
    ]
    if is_hub_managed:
        rev_cell = f"`{hub_rev}`" if hub_rev else "`(待对齐)`"
        lines.append(
            f"| **平台配置指纹 (`hubConfigRevision`)** | {rev_cell} | 与 `agent-hub` 下发的 `.role.*.md` (`configRevision`) 对账，剔除 `local` 环境 |"
        )
    lines.extend(
        [
            f"| **部署环境列表 (`environments`)** | {env_list_str} | 按项目实际启用环境登记（`agent-hub` 托管模式下不含 `local`） |",
            f"| **数据库实例 (`databases`)** | {db_str} | 对应 `_sdlc/deploy/db/<db_id>/`（无数据库填 `none`） |",
            f"| **Git 工作流 (`git.enabled`)** | `{'enabled' if git_enabled else 'disabled'}` | 开发基准分支：`{dev_branch}`；Worktree 根目录：`{wt_root}` |",
            f"| **原型预览 Web Server (`designPreview`)** | {dp_str} | 本机目录 + 域名前缀（未启用或纯后端为 `none`） |",
            "",
            "---",
            "",
            "## 2. 子项目注册矩阵 (Subproject Registry)",
            "",
            "> 单体项目注册 `path: \".\"` 即可。状态为 `inactive`（已冻结）的子项目全局严禁读取、检索或修改（自动同步至 `manifest.json` 的 `frozenPaths`）。",
            "",
            "| 子项目 ID (`id`) | 源码目录 (`path`) | 端类型 (`type`) | 状态 (`status`) | 需 UI 原型 (`has_ui`) | 说明 |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
    )

    if subs:
        for s in subs:
            has_ui_str = "true" if s["has_ui"] else "false"
            lines.append(
                f"| `{s['id']}` | `{s['path']}` | `{s['type']}` | `{s['status']}` | `{has_ui_str}` | {s['description']} |"
            )
    else:
        lines.append(f"| `{proj_name}` | `.` | `backend` | `active` | `false` | 默认根项目 |")

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. 环境与部署总览 (Environments)",
            "",
            "> 部署编排统一平铺于 `_sdlc/deploy/infra/<env>/`（由 `@Ops` 或 `solo` 维护；淘汰的旧环境脚本归档至 `_sdlc/_archived/<YYYYMMDD>/deploy/infra/`）。项目如需映射业务域名，在 `manifest.json` 的 `environments.<env>.domains` 与部署脚本中维护。",
            "",
            "| 环境名 | 部署目标（宿主机 IP / K8s Context） | 已映射项目域名（可选） | 部署形态 | 编排入口 |",
            "| :--- | :--- | :--- | :--- | :--- |",
        ]
    )

    if env_names:
        for ename in env_names:
            t_cell, d_cell, k_cell, e_path = _format_env_row(ename, envs_dict.get(ename))
            lines.append(f"| `{ename}` | {t_cell} | {d_cell} | {k_cell} | {e_path} |")
    else:
        lines.append("| `-` | `-` | `-` | `-` | `_sdlc/deploy/infra/` |")

    scrum_mode, scrum_target = _resolve_scrum_hosting(root, manifest)
    design_mode, design_target = _resolve_module_hosting(root, "_sdlc/design")
    infra_mode, infra_target = _resolve_module_hosting(root, "_sdlc/deploy/infra")
    test_mode, test_target = _resolve_module_hosting(root, "_sdlc/test")

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. 四大模块托管模式 (`native` / `outline` / `external_ref`)",
            "",
            "> 采用 `outline` 或 `external_ref` 的节点内**仅放唯一一个 `_ref.md` 指针文件**，严禁双写实体文件；历史淘汰脚本统一收归 `_sdlc/_archived/<YYYYMMDD>/` 并由 AI 全局忽略。",
            "",
            "| 模块路径 | 托管模式 (`native` / `outline` / `external_ref`) | 实际物理路径 / 远端入口 |",
            "| :--- | :--- | :--- |",
            f"| `_sdlc/scrum/` | `{scrum_mode}` | `{scrum_target}` |",
            f"| `_sdlc/design/` | `{design_mode}` | `{design_target}` |",
        ]
    )
    if dbs:
        for db_id in dbs:
            db_mode, db_target = _resolve_module_hosting(root, f"_sdlc/deploy/db/{db_id}")
            lines.append(
                f"| `_sdlc/deploy/db/{db_id}/` | `{db_mode}` | `{db_target}`（`full/` 受保护，`delta/{cur_ver}/` 为当前增量目录） |"
            )
    else:
        lines.append("| `_sdlc/deploy/db/` | `none` | 无数据库实例 |")
    lines.append(f"| `_sdlc/deploy/infra/` | `{infra_mode}` | `{infra_target}`（扁平化：`dockerfiles/` + 各 `<env>/`） |")
    lines.append(
        f"| `_sdlc/test/` | `{test_mode}` | `{test_target}`（验收与 E2E 测试唯一目录；为空时 `@QA` 免跑额外测试套件） |"
    )

    if custom_notes:
        lines.extend(["", "---", "", custom_notes])

    return "\n".join(lines).rstrip() + "\n"


def resolve_project_root(arg_path: str) -> str:
    cand = os.path.abspath(os.path.expanduser(arg_path or os.getcwd()))
    found = walk_up_for_sdlc(cand)
    if found:
        return found
    return cand


def main() -> int:
    parser = argparse.ArgumentParser(description="Render _sdlc/README.md deterministically from _sdlc/manifest.json.")
    parser.add_argument("project_root", nargs="?", default="", help="Path to project root containing _sdlc/manifest.json")
    parser.add_argument("--check", action="store_true", help="Check if _sdlc/README.md matches manifest.json without writing")
    args = parser.parse_args()

    root = resolve_project_root(args.project_root)
    manifest_path = os.path.join(root, "_sdlc", "manifest.json")
    readme_path = os.path.join(root, "_sdlc", "README.md")

    if not os.path.isfile(manifest_path):
        print(f"[render-sdlc-readme] Missing {manifest_path}", file=sys.stderr)
        return 2

    try:
        with open(manifest_path, "r", encoding="utf-8") as mf:
            manifest = json.load(mf)
        if not isinstance(manifest, dict):
            raise ValueError("manifest.json root must be an object")
    except Exception as exc:
        print(f"[render-sdlc-readme] Failed to parse {manifest_path}: {exc}", file=sys.stderr)
        return 2

    manifest_copy = json.loads(json.dumps(manifest))
    manifest_changed = sync_derived_manifest_fields(manifest_copy)

    custom_notes = _extract_existing_custom_notes(readme_path)
    rendered = render_readme_markdown(root, manifest_copy, custom_notes=custom_notes)

    if args.check:
        if manifest_changed:
            print(
                "[render-sdlc-readme] DRIFT: manifest.json derived activeSubprojects/frozenPaths out of sync with subprojects.",
                file=sys.stderr,
            )
            return 1
        if not os.path.isfile(readme_path):
            print("[render-sdlc-readme] DRIFT: _sdlc/README.md does not exist.", file=sys.stderr)
            return 1
        with open(readme_path, "r", encoding="utf-8") as rf:
            current_readme = rf.read()
        if current_readme != rendered:
            print(
                "[render-sdlc-readme] DRIFT: _sdlc/README.md is out of sync with Golden Source _sdlc/manifest.json. Run render-sdlc-readme.py.",
                file=sys.stderr,
            )
            return 1
        return 0

    if manifest_changed:
        with open(manifest_path, "w", encoding="utf-8") as mf:
            json.dump(manifest_copy, mf, ensure_ascii=False, indent=2)
            mf.write("\n")

    with open(readme_path, "w", encoding="utf-8") as rf:
        rf.write(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
