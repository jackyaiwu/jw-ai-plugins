"""End-to-end unit tests for multi-host & multi-role gzdc-sdlc targets (Antigravity, Claude Code, Codex, Qwen Code)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover - Python 3.9/3.10 fallback
    tomllib = None  # type: ignore[assignment]

REPO_ROOT = Path(__file__).resolve().parent.parent
AGY_DIR = REPO_ROOT / "gzdc-sdlc-antigravity"
CLAUDE_DIR = REPO_ROOT / "gzdc-sdlc-claude"
CODEX_DIR = REPO_ROOT / "gzdc-sdlc-codex"
QWEN_DIR = REPO_ROOT / "gzdc-sdlc-qwen"

HOSTS = ("antigravity", "claude", "codex", "qwen")
ROLES_META = (
    ("solo", "", "", 4, 1),
    ("tech-lead", "TechLead-", "techlead-", 5, 1),
    ("developer", "Developer-", "developer-", 2, 1),
    ("ops", "Ops-", "ops-", 3, 0),
    ("qa", "QA-", "qa-", 1, 0),
)

STRICT_KEBAB_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
UNRESOLVED_TOKEN_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}")

CORE_SCRIPTS_DIR = REPO_ROOT / "core" / "gzdc-sdlc" / "scripts"
if str(CORE_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(CORE_SCRIPTS_DIR))

import _guard_cmd_core  # noqa: E402
import _guard_paths_core  # noqa: E402
import _sdlc_utils  # noqa: E402
import _session_ctx_core  # noqa: E402
import importlib.util  # noqa: E402

_AUDIT_SPEC = importlib.util.spec_from_file_location("audit_sdlc_mod", CORE_SCRIPTS_DIR / "audit-sdlc.py")
assert _AUDIT_SPEC is not None and _AUDIT_SPEC.loader is not None
audit_sdlc_mod = importlib.util.module_from_spec(_AUDIT_SPEC)
_AUDIT_SPEC.loader.exec_module(audit_sdlc_mod)


def run_hook_subprocess(
    plugin_dir: Path,
    script_name: str,
    payload: dict,
    extra_args: list[str] | None = None,
    env_overrides: dict[str, str] | None = None,
) -> dict:
    """Real subprocess execution for end-to-end wire-protocol & thin-entrypoint verification."""
    cmd = [sys.executable, str(plugin_dir / "scripts" / script_name)]
    if extra_args:
        cmd.extend(extra_args)
    env = os.environ.copy()
    env.pop("GZDC_SDLC_ROLE", None)
    env.pop("GZDC_SDLC_ALLOW_PROTECTED", None)
    if env_overrides:
        env.update(env_overrides)
    proc = subprocess.run(
        cmd,
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        check=True,
        env=env,
    )
    return json.loads(proc.stdout)


def run_hook(
    plugin_dir: Path,
    script_name: str,
    payload: dict,
    extra_args: list[str] | None = None,
    env_overrides: dict[str, str] | None = None,
) -> dict:
    """Fast in-process hook invocation identical to CLI execution (avoids 440x Python startup in unit logic matrix)."""
    argv = [str(plugin_dir / "scripts" / script_name), *(extra_args or [])]
    saved_env = os.environ.copy()
    try:
        os.environ.pop("GZDC_SDLC_ROLE", None)
        os.environ.pop("GZDC_SDLC_ALLOW_PROTECTED", None)
        if env_overrides:
            os.environ.update(env_overrides)
        if script_name == "session-context.py":
            return _session_ctx_core.run_with_payload(payload, argv, plugin_dir=str(plugin_dir))
        if script_name == "guard-sdlc-paths.py":
            return _guard_paths_core.run_with_payload(payload, argv)
        if script_name == "guard-dangerous-cmd.py":
            return _guard_cmd_core.run_with_payload(payload, argv)
    finally:
        os.environ.clear()
        os.environ.update(saved_env)
    return run_hook_subprocess(plugin_dir, script_name, payload, extra_args, env_overrides)


def read_effective_rules(target_dir: Path, host: str, role: str) -> str:
    if host == "antigravity":
        fname = "solo_rules.md" if role == "solo" else "bundled_rules.md"
        return (target_dir / "scripts" / fname).read_text(encoding="utf-8")
    return (target_dir / "rules" / "AGENTS.md").read_text(encoding="utf-8")


def create_sdlc_repo(
    root: Path,
    manifest: dict | None = None,
    with_readme: bool = True,
) -> Path:
    sdlc_dir = root / "_sdlc"
    sdlc_dir.mkdir(parents=True, exist_ok=True)
    if with_readme:
        (sdlc_dir / "README.md").write_text("# SDLC\n", encoding="utf-8")
    if manifest is not None:
        (sdlc_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return root


class TestBuildAndManifests(unittest.TestCase):
    def test_build_targets_in_sync_with_core(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-B", str(REPO_ROOT / "scripts" / "build_targets.py"), "--check"],
            text=True,
            capture_output=True,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr or proc.stdout)

    def test_all_20_targets_exist_with_no_unresolved_tokens_and_role_subsets(self) -> None:
        for host in HOSTS:
            stale_dir = REPO_ROOT / f"gzdc-sdlc-QA-Ops-{host}"
            self.assertFalse(stale_dir.exists(), f"Obsolete QA-Ops directory should be removed: {stale_dir}")
            stale_ba_dir = REPO_ROOT / f"gzdc-sdlc-BA-{host}"
            self.assertFalse(stale_ba_dir.exists(), f"Retired BA directory should be removed: {stale_ba_dir}")

        for role, dir_infix, manifest_infix, expected_skills, expected_agents in ROLES_META:
            for host in HOSTS:
                dir_name = f"gzdc-sdlc-{dir_infix}{host}"
                manifest_name = f"gzdc-sdlc-{manifest_infix}{host}"
                target_dir = REPO_ROOT / dir_name
                self.assertTrue(target_dir.is_dir(), f"Missing target directory: {target_dir}")
                self.assertIsNotNone(
                    STRICT_KEBAB_RE.match(manifest_name),
                    f"Manifest name not strict kebab-case: {manifest_name}",
                )

                # Verify exact skill and agent subsetting per role
                skills = [p for p in (target_dir / "skills").iterdir() if p.is_dir()]
                self.assertEqual(
                    len(skills),
                    expected_skills,
                    f"{dir_name}: expected {expected_skills} skills, got {len(skills)}",
                )
                agent_ext = "*.toml" if host == "codex" else "*.md"
                agents = list((target_dir / "agents").glob(agent_ext))
                self.assertEqual(
                    len(agents),
                    expected_agents,
                    f"{dir_name}: expected {expected_agents} agents, got {len(agents)}",
                )

                # Verify zero unresolved placeholders
                for path in target_dir.rglob("*"):
                    if path.is_file() and path.suffix in (".md", ".json", ".toml", ".tpl"):
                        text = path.read_text(encoding="utf-8")
                        self.assertIsNone(
                            UNRESOLVED_TOKEN_RE.search(text),
                            f"Unresolved placeholder found in {path}",
                        )

    def test_design_baseline_and_flowchart_governance_rules_propagated(self) -> None:
        for role, dir_infix, _, _, _ in ROLES_META:
            for host in HOSTS:
                target_dir = REPO_ROOT / f"gzdc-sdlc-{dir_infix}{host}"

                # Core rule #5 must propagate to every role x host target
                # (for Antigravity all roles, full rules live in `scripts/{solo_rules,bundled_rules}.md` while `rules/AGENTS.md` is <300B pointer)
                rules_md = read_effective_rules(target_dir, host, role)
                self.assertIn("完整存量基线原型", rules_md)
                self.assertIn("默认免出", rules_md)
                self.assertIn('data-prototype-only="true"', rules_md)
                self.assertIn("PROTOTYPE-ONLY", rules_md)
                self.assertIn("唯一独立原型辅助顶栏内", rules_md)
                self.assertIn('editMode="append"', rules_md)
                self.assertIn("<br>", rules_md)

                # Legacy read-only auditor/gatekeeper subagents retired across all 20 targets in v2.14.0 (replaced by <50ms audit-sdlc.py)
                auditor_ext = "toml" if host == "codex" else "md"
                self.assertFalse((target_dir / "agents" / f"gzdc-deliverable-auditor.{auditor_ext}").exists())
                self.assertFalse((target_dir / "agents" / f"gzdc-release-gatekeeper.{auditor_ext}").exists())

                # Design skill (packaged in solo and tech-lead; strict mandatory pre-confirmation in tech-lead, tiered fast-track in solo)
                if role in ("solo", "tech-lead"):
                    design_md = (
                        target_dir / "skills" / "gzdc-sdlc-design" / "SKILL.md"
                    ).read_text(encoding="utf-8")
                    self.assertIn("真实产品区 100% 零原型污染", design_md)
                    self.assertIn('data-prototype-only="true"', design_md)
                    self.assertIn("PROTOTYPE-ONLY START", design_md)
                    self.assertIn("PRODUCT-UI START", design_md)
                    self.assertIn("默认免出（Default Exempt）", design_md)
                    self.assertIn("designPreview", design_md)
                    self.assertIn("minified bundle", design_md)
                    self.assertIn("sessionStorage", design_md)
                    if role == "tech-lead":
                        self.assertIn("1:1 逆向还原补齐", design_md)
                        self.assertIn("单向线性序列", design_md)
                        self.assertIn("浅层确定性分流", design_md)
                        self.assertIn("同步请求-响应闭环", design_md)
                        self.assertIn("深层嵌套决策拓扑", design_md)
                        self.assertIn("含逆向环路的非线性状态机", design_md)
                        self.assertIn("统一挂载顶部原型辅助栏", design_md)
                        self.assertIn("严禁侵入下方真实产品界面", design_md)
                        self.assertIn("状态保持的原位双向回跳", design_md)
                        self.assertIn("全量前置确认", design_md)
                        self.assertIn("必须前置确认", design_md)
                        self.assertNotIn("免打断直通", design_md)
                        self.assertIn("原型预览 Web Server", design_md)
                        self.assertIn("可读可维护纯源码", design_md)
                        self.assertIn("演示顶栏严禁反向充当真实业务功能导航", design_md)
                        self.assertIn("始终以统一主入口交付预览", design_md)
                    else:
                        self.assertIn("免打断直通", design_md)
                        self.assertIn("渐进式基线", design_md)

                # Downstream QA anti-misread awareness (folded into core rules in solo, packaged skill in qa)
                qa_check_text = (
                    rules_md
                    if role == "solo"
                    else (target_dir / "skills" / "gzdc-sdlc-qa" / "SKILL.md").read_text(encoding="utf-8")
                ) if role in ("solo", "qa") else ""
                if role in ("solo", "qa"):
                    self.assertIn('data-prototype-only="true"', qa_check_text)
                    self.assertIn("PROTOTYPE-ONLY", qa_check_text)

                # Init templates (packaged in solo and tech-lead)
                if role in ("solo", "tech-lead"):
                    sprint_tpl = (
                        target_dir / "skills" / "gzdc-sdlc-init" / "resources" / "sprint.md.tpl"
                    ).read_text(encoding="utf-8")
                    backlog_tpl = (
                        target_dir / "skills" / "gzdc-sdlc-init" / "resources" / "backlog.md.tpl"
                    ).read_text(encoding="utf-8")
                    self.assertIn("任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 实施详情", sprint_tpl)
                    self.assertIn("任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 实施详情", backlog_tpl)

                # Scrum rules/skill (folded into core rules in solo; packaged skill in tech-lead & developer)
                if role in ("solo", "tech-lead", "developer"):
                    scrum_md = (
                        rules_md
                        if role == "solo"
                        else (target_dir / "skills" / "gzdc-sdlc-scrum" / "SKILL.md").read_text(encoding="utf-8")
                    )
                    self.assertIn("免出 flow", scrum_md)
                    self.assertIn("任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 实施详情", scrum_md)
                    self.assertIn(
                        'editMode="append"' if role == "solo" else 'editMode: "append"',
                        scrum_md,
                    )
                    self.assertIn("9 个 `|`", scrum_md)
                    self.assertIn("前 **7 列**" if role != "solo" else "前 7 列", scrum_md)
                    for item_type in ("✨ 需求", "🐛 缺陷", "🔧 优化", "🛡️ 安全"):
                        self.assertIn(item_type, scrum_md)
                    if role in ("tech-lead", "developer"):
                        self.assertIn("存量功能基线补齐 + 1:1 产品保真增量叠加", scrum_md)
                        self.assertIn("严格零重叠法则", scrum_md)
                        self.assertIn("_sdlc/.parallel-lock", scrum_md)
                        self.assertIn("AllowedFiles", scrum_md)
                    else:
                        self.assertNotIn("gzdc-task-coder", scrum_md)

                # Ops rules/skill (folded into core rules in solo; packaged skill in ops)
                if role in ("solo", "ops"):
                    ops_md = (
                        rules_md
                        if role == "solo"
                        else (target_dir / "skills" / "gzdc-sdlc-ops" / "SKILL.md").read_text(encoding="utf-8")
                    )
                    self.assertIn("03_Data", ops_md)
                    self.assertIn("Smoke Test", ops_md)
                    if role == "ops":
                        self.assertIn("修改 2 次", ops_md)

                # QA rules/skill (folded into core rules in solo; packaged skill in qa)
                if role in ("solo", "qa"):
                    qa_md = (
                        rules_md
                        if role == "solo"
                        else (target_dir / "skills" / "gzdc-sdlc-qa" / "SKILL.md").read_text(encoding="utf-8")
                    )
                    self.assertIn("负向", qa_md)
                    self.assertIn("✅ QA通过({env})", qa_md)
                    self.assertIn("Smoke Test", qa_md)
                    if role == "qa":
                        self.assertIn("🐛 缺陷", qa_md)
                        self.assertIn("❌ QA未通过({env})", qa_md)
                        self.assertIn("🔧 待Dev修复", qa_md)
                        self.assertIn('editMode="append"', qa_md)

    def test_antigravity_manifests_all_roles(self) -> None:
        for role, dir_infix, manifest_infix, _, _ in ROLES_META:
            tdir = REPO_ROOT / f"gzdc-sdlc-{dir_infix}antigravity"
            pjson = json.loads((tdir / "plugin.json").read_text(encoding="utf-8"))
            self.assertEqual(pjson["name"], f"gzdc-sdlc-{manifest_infix}antigravity")
            self.assertTrue((tdir / pjson["logo"]).is_file())
            hjson = json.loads((tdir / "hooks.json").read_text(encoding="utf-8"))
            self.assertIn("sdlc-session-context", hjson)
            self.assertIn("guard-sdlc-paths", hjson)
            if role == "solo":
                self.assertNotIn("guard-dangerous-cmd", hjson)
            else:
                self.assertIn("guard-dangerous-cmd", hjson)
            self.assertIn(f"--role {role}", json.dumps(hjson))
            for agent_md in (tdir / "agents").glob("*.md"):
                atext = agent_md.read_text(encoding="utf-8")
                self.assertNotIn("call_mcp_tool", atext)

    def test_claude_manifests_and_marketplace_all_roles(self) -> None:
        mjson = json.loads((REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(len(mjson["plugins"]), len(ROLES_META))
        by_name = {entry["name"]: entry for entry in mjson["plugins"]}

        for role, dir_infix, manifest_infix, _, _ in ROLES_META:
            dir_name = f"gzdc-sdlc-{dir_infix}claude"
            manifest_name = f"gzdc-sdlc-{manifest_infix}claude"
            tdir = REPO_ROOT / dir_name
            pjson = json.loads((tdir / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
            self.assertEqual(pjson["name"], manifest_name)
            self.assertNotIn("hooks", pjson, "Claude plugin.json must not duplicate hooks/hooks.json")

            hjson = json.loads((tdir / "hooks" / "hooks.json").read_text(encoding="utf-8"))
            self.assertIn("hooks", hjson)
            self.assertIn("SessionStart", hjson["hooks"])
            self.assertIn("PreToolUse", hjson["hooks"])
            self.assertIn(f"--role {role}", json.dumps(hjson))

            self.assertIn(manifest_name, by_name)
            self.assertEqual(by_name[manifest_name]["source"], f"./{dir_name}")

    def test_qwen_manifests_and_agents_all_roles(self) -> None:
        for role, dir_infix, manifest_infix, _, expected_agents in ROLES_META:
            dir_name = f"gzdc-sdlc-{dir_infix}qwen"
            manifest_name = f"gzdc-sdlc-{manifest_infix}qwen"
            tdir = REPO_ROOT / dir_name
            qjson = json.loads((tdir / "qwen-extension.json").read_text(encoding="utf-8"))
            self.assertEqual(qjson["name"], manifest_name)
            self.assertIn("hooks", qjson)
            self.assertIn("SessionStart", qjson["hooks"])
            self.assertIn("PreToolUse", qjson["hooks"])
            hooks_str = json.dumps(qjson["hooks"])
            self.assertIn("${extensionPath}/scripts/", hooks_str)
            self.assertIn(f"--host qwen --role {role}", hooks_str)

            md_agents = sorted((tdir / "agents").glob("*.md"))
            self.assertEqual(len(md_agents), expected_agents)
            if role in ("solo", "tech-lead"):
                self.assertEqual(md_agents[0].name, "gzdc-project-onboarder.md")
                self.assertNotIn("disallowedTools:", md_agents[0].read_text(encoding="utf-8"))
            elif role == "developer":
                sample_coder = md_agents[0].read_text(encoding="utf-8")
                self.assertEqual(md_agents[0].name, "gzdc-task-coder.md")
                self.assertIn("disallowedTools:", sample_coder)
                self.assertIn("- mcp__outline__*", sample_coder)

    def test_codex_manifests_toml_agents_and_installer(self) -> None:
        mjson = json.loads((REPO_ROOT / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(mjson["name"], "jw-ai-plugins")
        self.assertEqual(len(mjson["plugins"]), len(ROLES_META))
        by_name = {entry["name"]: entry for entry in mjson["plugins"]}

        for role, dir_infix, manifest_infix, expected_skills, expected_agents in ROLES_META:
            dir_name = f"gzdc-sdlc-{dir_infix}codex"
            manifest_name = f"gzdc-sdlc-{manifest_infix}codex"
            tdir = REPO_ROOT / dir_name
            pjson = json.loads((tdir / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
            self.assertEqual(pjson["name"], manifest_name)
            self.assertEqual(pjson["skills"], "./skills/")
            self.assertEqual(pjson["hooks"], "./hooks.json")
            self.assertIn("interface", pjson)
            self.assertIn(manifest_name, by_name)
            self.assertEqual(by_name[manifest_name]["source"]["path"], f"./{dir_name}")

            hjson = json.loads((tdir / "hooks.json").read_text(encoding="utf-8"))
            self.assertIn("${PLUGIN_ROOT}/scripts/", json.dumps(hjson))

            toml_files = sorted((tdir / "agents").glob("*.toml"))
            self.assertEqual(len(toml_files), expected_agents)
            for tf in toml_files:
                raw = tf.read_text(encoding="utf-8")
                self.assertIn("developer_instructions =", raw)
                if tf.name == "gzdc-task-coder.toml":
                    self.assertIn("Same-Directory AllowedFiles Parallel Coder", raw)
                    self.assertIn("AllowedFiles", raw)
                    self.assertIn("SharedProtectedFiles", raw)
                elif tf.name != "gzdc-project-onboarder.toml":
                    self.assertIn("Read-Only Subagent", raw)
                if tomllib is not None:
                    parsed = tomllib.loads(raw)
                    self.assertTrue(parsed["name"])
                    self.assertTrue(parsed["description"])
                    self.assertTrue(parsed["developer_instructions"])

            with tempfile.TemporaryDirectory() as tmp:
                proj = Path(tmp)
                codex_cfg = proj / ".codex"
                codex_cfg.mkdir()
                (codex_cfg / "hooks.json").write_text(
                    json.dumps(
                        {
                            "hooks": {
                                "SessionStart": [
                                    {
                                        "matcher": "startup",
                                        "hooks": [{"type": "command", "command": "echo custom"}],
                                    }
                                ]
                            }
                        }
                    ),
                    encoding="utf-8",
                )

                subprocess.run(
                    [sys.executable, "-B", str(tdir / "install.py"), "--project", str(proj)],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(len(list((codex_cfg / "skills").glob("gzdc-sdlc-*"))), expected_skills)
                self.assertEqual(len(list((codex_cfg / "agents").glob("gzdc-*.toml"))), expected_agents)
                merged_hooks = json.loads((codex_cfg / "hooks.json").read_text(encoding="utf-8"))
                self.assertIn("hooks", merged_hooks)
                self.assertNotIn("SessionStart", merged_hooks)
                self.assertEqual(len(merged_hooks["hooks"]["SessionStart"]), 2)
                self.assertIn("PreToolUse", merged_hooks["hooks"])

                subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(tdir / "install.py"),
                        "--project",
                        str(proj),
                        "--uninstall",
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(len(list((codex_cfg / "skills").glob("gzdc-sdlc-*"))), 0)
                self.assertEqual(len(list((codex_cfg / "agents").glob("gzdc-*.toml"))), 0)
                after_hooks = json.loads((codex_cfg / "hooks.json").read_text(encoding="utf-8"))
                self.assertIn("hooks", after_hooks)
                self.assertEqual(len(after_hooks["hooks"]["SessionStart"]), 1)
                self.assertNotIn("PreToolUse", after_hooks["hooks"])


class TestSessionContextHook(unittest.TestCase):
    def test_non_sdlc_repo_stays_standby_across_all_4_hosts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Solo targets emit `{}` (zero injection) when no `_sdlc/` directory exists
            for host, pdir in (
                ("antigravity", AGY_DIR),
                ("claude", CLAUDE_DIR),
                ("codex", CODEX_DIR),
                ("qwen", QWEN_DIR),
            ):
                res_solo = run_hook(pdir, "session-context.py", {"cwd": tmp}, ["--host", host, "--role", "solo"])
                self.assertEqual(res_solo, {}, f"{host} solo must output {{}} on non-_sdlc workspace")

            # Team targets still emit explicit standby guidance when no `_sdlc/` or `.role.*.md` exists
            res_agy_tl = run_hook(
                REPO_ROOT / "gzdc-sdlc-TechLead-antigravity",
                "session-context.py",
                {"cwd": tmp},
                ["--host", "antigravity", "--role", "tech-lead"],
            )
            msg_agy = res_agy_tl["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("待命状态", msg_agy)

            for host in ("claude", "codex", "qwen"):
                tdir = REPO_ROOT / f"gzdc-sdlc-TechLead-{host}"
                res = run_hook(tdir, "session-context.py", {"cwd": tmp}, ["--host", host, "--role", "tech-lead"])
                msg = res["hookSpecificOutput"]["additionalContext"]
                self.assertIn("待命状态", msg)
                self.assertNotIn("8 条核心铁律", msg)

    def test_sdlc_repo_injects_context_rules_and_roles_per_host(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = create_sdlc_repo(
                Path(tmp),
                manifest={
                    "currentVersion": "1.2.0",
                    "activeSubprojects": ["server", "web"],
                    "protectedFullPaths": ["_sdlc/deploy/**/full/"],
                    "frozenPaths": ["legacy/"],
                },
            )
            scrum = root / "_sdlc" / "scrum"
            scrum.mkdir(parents=True)
            (scrum / "sprint1.2.0.md").write_text("# Sprint 1.2.0\n", encoding="utf-8")
            (scrum / "sprint-bad.md").write_text("# Bad\n", encoding="utf-8")

            res_agy = run_hook(
                REPO_ROOT / "gzdc-sdlc-TechLead-antigravity",
                "session-context.py",
                {"cwd": str(root)},
                ["--host", "antigravity", "--role", "tech-lead"],
            )
            msg_agy = res_agy["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("1.2.0", msg_agy)
            self.assertIn("@Tech-Lead", msg_agy)
            self.assertIn("git pull", msg_agy)
            self.assertIn("server, web", msg_agy)
            self.assertIn("legacy/", msg_agy)
            self.assertIn("sprint1.2.0.md", msg_agy)
            self.assertIn("命名告警", msg_agy)

            for host, pdir, expected_mcp in (
                ("claude", CLAUDE_DIR, ".mcp.json"),
                ("codex", CODEX_DIR, ".codex/config.toml"),
                ("qwen", QWEN_DIR, ".qwen/settings.json"),
            ):
                res = run_hook(pdir, "session-context.py", {"cwd": str(root)}, ["--host", host])
                ctx = res["hookSpecificOutput"]["additionalContext"]
                self.assertIn("1.2.0", ctx)
                self.assertIn("8 条核心铁律", ctx)
                self.assertIn("✅ QA通过({env})", ctx)
                self.assertIn("🟢 已上线", ctx)
                self.assertIn(expected_mcp, ctx)

    def test_git_workflow_detection_and_configured_states(self) -> None:
        # 1. No Git repo & unconfigured manifest -> prompts git init / local-only option
        with tempfile.TemporaryDirectory() as tmp:
            root = create_sdlc_repo(Path(tmp), manifest={"currentVersion": "1.0.3"})
            res = run_hook(AGY_DIR, "session-context.py", {"cwd": str(root)}, ["--host", "antigravity"])
            msg = res["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("未初始化 Git", msg)
            self.assertIn("git init", msg)
            self.assertIn("git.enabled: false", msg)

        # 2. Git repo with 1 branch -> asks whether to use it or cut a new dev branch
        with tempfile.TemporaryDirectory() as tmp:
            root = create_sdlc_repo(Path(tmp), manifest={"currentVersion": "1.0.3"})
            subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
            res = run_hook(CLAUDE_DIR, "session-context.py", {"cwd": str(root)}, ["--host", "claude"])
            msg = res["hookSpecificOutput"]["additionalContext"]
            self.assertIn("仅有 1 个本地分支 `main`", msg)
            self.assertIn("切出新分支", msg)

            # 3. Git repo with multiple branches -> lists branches and asks which devBranch to use
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "Test User"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "add", "."], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "checkout", "-b", "develop"], cwd=root, check=True, capture_output=True)

            res_multi = run_hook(CLAUDE_DIR, "session-context.py", {"cwd": str(root)}, ["--host", "claude"])
            msg_multi = res_multi["hookSpecificOutput"]["additionalContext"]
            self.assertIn("检测到多个本地分支", msg_multi)
            self.assertIn("`main`", msg_multi)
            self.assertIn("`develop`", msg_multi)
            self.assertIn("推荐优先使用 `develop`", msg_multi)
            self.assertIn("designPreview", msg_multi)

            # 4. Configured git.enabled == true -> reports devBranch, .WorkTree, version branch & archive flow
            (root / "_sdlc" / "manifest.json").write_text(
                json.dumps(
                    {
                        "currentVersion": "1.0.3",
                        "git": {"enabled": True, "devBranch": "develop", "worktreeRoot": "../.WorkTree"},
                    }
                ),
                encoding="utf-8",
            )
            res_enabled = run_hook(AGY_DIR, "session-context.py", {"cwd": str(root)}, ["--host", "antigravity"])
            msg_enabled = res_enabled["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("Git 工作流：已启用", msg_enabled)
            self.assertIn("`develop`", msg_enabled)
            self.assertIn("免建 `.WorkTree`", msg_enabled)
            self.assertIn("`1.0.3`", msg_enabled)

            # 5. Configured git.enabled == false -> local-only mode without Git prompts
            (root / "_sdlc" / "manifest.json").write_text(
                json.dumps(
                    {
                        "currentVersion": "1.0.3",
                        "git": {"enabled": False, "devBranch": "", "worktreeRoot": ""},
                    }
                ),
                encoding="utf-8",
            )
            res_disabled = run_hook(AGY_DIR, "session-context.py", {"cwd": str(root)}, ["--host", "antigravity"])
            msg_disabled = res_disabled["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("Git 工作流：已禁用", msg_disabled)
            self.assertIn("纯本地文件修改模式", msg_disabled)

    def test_role_specific_git_session_guidance_no_gate_conflict(self) -> None:
        dev_agy = REPO_ROOT / "gzdc-sdlc-Developer-antigravity"
        ops_agy = REPO_ROOT / "gzdc-sdlc-Ops-antigravity"
        qa_agy = REPO_ROOT / "gzdc-sdlc-QA-antigravity"
        tl_agy = REPO_ROOT / "gzdc-sdlc-TechLead-antigravity"

        with tempfile.TemporaryDirectory() as tmp:
            # Unconfigured git: Developer, Ops & QA must NOT be instructed to write manifest.json
            root = create_sdlc_repo(Path(tmp), manifest={"currentVersion": "1.0.3"})
            for role, pdir in (("developer", dev_agy), ("ops", ops_agy), ("qa", qa_agy)):
                res = run_hook(
                    pdir,
                    "session-context.py",
                    {"cwd": str(root)},
                    ["--host", "antigravity", "--role", role],
                )
                msg = res["injectSteps"][0]["systemMessage"]["systemMessage"]
                self.assertIn("无权修改 `manifest.json`", msg)
                self.assertNotIn("确认后写入 `_sdlc/manifest.json`", msg)

            # Configured git.enabled == true: each role receives its own distinct Git boundary
            (root / "_sdlc" / "manifest.json").write_text(
                json.dumps(
                    {
                        "currentVersion": "1.0.3",
                        "git": {"enabled": True, "devBranch": "develop", "worktreeRoot": "../.WorkTree"},
                    }
                ),
                encoding="utf-8",
            )
            msg_tl = run_hook(
                tl_agy, "session-context.py", {"cwd": str(root)}, ["--host", "antigravity", "--role", "tech-lead"]
            )["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("不建 worktree 改源码", msg_tl)
            self.assertIn("打 `1.0.3` tag", msg_tl)

            msg_dev = run_hook(
                dev_agy, "session-context.py", {"cwd": str(root)}, ["--host", "antigravity", "--role", "developer"]
            )["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("git fetch origin --prune", msg_dev)
            self.assertIn("免建 `.WorkTree`", msg_dev)
            self.assertIn("_sdlc/.parallel-lock", msg_dev)
            self.assertIn("不执行归档合入 `develop`", msg_dev)

            msg_ops = run_hook(
                ops_agy, "session-context.py", {"cwd": str(root)}, ["--host", "antigravity", "--role", "ops"]
            )["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("git fetch origin --prune", msg_ops)
            self.assertIn("_sdlc/deploy/infra/", msg_ops)
            self.assertIn("严禁建 worktree 或修改业务源码", msg_ops)

            msg_qa = run_hook(
                qa_agy, "session-context.py", {"cwd": str(root)}, ["--host", "antigravity", "--role", "qa"]
            )["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("git fetch origin --prune", msg_qa)
            self.assertIn("按单增量审查待测改动", msg_qa)
            self.assertIn("新增 `🐛 缺陷` 任务", msg_qa)
            self.assertIn("不建 worktree、不改业务源码", msg_qa)

    def test_git_worktree_and_archive_rules_propagated_across_all_16_targets(self) -> None:
        for role, dir_infix, _, _, _ in ROLES_META:
            for host in HOSTS:
                target_dir = REPO_ROOT / f"gzdc-sdlc-{dir_infix}{host}"
                rules_text = read_effective_rules(target_dir, host, role)
                self.assertIn("devBranch", rules_text, f"{target_dir}: missing devBranch rule")
                self.assertIn("不建 `../.WorkTree`", rules_text, f"{target_dir}: missing zero-.WorkTree rule")
                if role != "solo":
                    self.assertIn("_sdlc/.parallel-lock", rules_text, f"{target_dir}: missing .parallel-lock rule")

                scrum_skill = target_dir / "skills" / "gzdc-sdlc-scrum" / "SKILL.md"
                if scrum_skill.is_file():
                    scrum_text = scrum_skill.read_text(encoding="utf-8")
                    self.assertNotIn("git worktree add", scrum_text)
                    self.assertNotIn("git worktree remove", scrum_text)
                    if role != "solo":
                        self.assertTrue(
                            (target_dir / "skills" / "gzdc-sdlc-scrum" / "references" / "parallel-cluster-execution.md").is_file()
                        )
                        self.assertFalse(
                            (target_dir / "skills" / "gzdc-sdlc-scrum" / "references" / "worktree-wave-execution.md").exists()
                        )

                archive_skill = target_dir / "skills" / "gzdc-sdlc-archive" / "SKILL.md"
                if archive_skill.is_file():
                    archive_text = archive_skill.read_text(encoding="utf-8")
                    self.assertIn("git tag -a {x.y.z}", archive_text)
                    self.assertIn("git push origin <devBranch>:<devBranch>", archive_text)
                    self.assertIn("git branch -d {x.y.z}", archive_text)

    def test_outline_ref_and_split_brain_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = create_sdlc_repo(Path(tmp), manifest={"currentVersion": "0.1.0"})
            scrum = root / "_sdlc" / "scrum"
            scrum.mkdir(parents=True)
            (scrum / "_ref.md").write_text("Outline MCP: https://outline.example.com\n", encoding="utf-8")
            (scrum / "sprint0.1.0.md").write_text("# Residual\n", encoding="utf-8")

            res = run_hook(QWEN_DIR, "session-context.py", {"cwd": str(root)}, ["--host", "qwen"])
            msg = res["hookSpecificOutput"]["additionalContext"]
            self.assertIn("Outline", msg)
            self.assertIn("双源告警", msg)


class TestGuardSdlcPathsAndRoleIsolation(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = create_sdlc_repo(
            Path(self.tmpdir.name),
            manifest={
                "currentVersion": "1.0.0",
                "activeSubprojects": ["server", "web"],
                "protectedFullPaths": ["_sdlc/deploy/**/full/"],
                "frozenPaths": ["legacy-app/"],
            },
        )

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_non_sdlc_repo_allowed_even_under_strict_ops_and_qa_roles(self) -> None:
        with tempfile.TemporaryDirectory() as plain:
            payload = {
                "cwd": plain,
                "toolCall": {"name": "write_file", "args": {"Path": os.path.join(plain, "a.py")}},
            }
            for rname, rdir in (
                ("ops", REPO_ROOT / "gzdc-sdlc-Ops-antigravity"),
                ("qa", REPO_ROOT / "gzdc-sdlc-QA-antigravity"),
            ):
                res = run_hook(
                    rdir,
                    "guard-sdlc-paths.py",
                    payload,
                    ["--host", "antigravity", "--role", rname, "--mode", "write"],
                )
                self.assertEqual(res["decision"], "allow")

    def test_qwen_read_and_write_tool_keys(self) -> None:
        # Qwen read_file / list_directory using absolute_path or dir_path on frozen subproject -> ask
        frozen_target = str(self.root / "legacy-app" / "index.js")
        res_read = run_hook(
            QWEN_DIR,
            "guard-sdlc-paths.py",
            {"cwd": str(self.root), "tool_name": "read_file", "tool_input": {"absolute_path": frozen_target}},
            ["--host", "qwen", "--mode", "read"],
        )
        self.assertEqual(res_read["hookSpecificOutput"]["permissionDecision"], "ask")

        res_dir = run_hook(
            QWEN_DIR,
            "guard-sdlc-paths.py",
            {"cwd": str(self.root), "tool_name": "list_directory", "tool_input": {"dir_path": "legacy-app"}},
            ["--host", "qwen", "--mode", "read"],
        )
        self.assertEqual(res_dir["hookSpecificOutput"]["permissionDecision"], "ask")

        # Qwen edit on full/ baseline -> ask
        full_sql = str(self.root / "_sdlc" / "deploy" / "db" / "main" / "full" / "full_01_DDL.sql")
        res_edit = run_hook(
            QWEN_DIR,
            "guard-sdlc-paths.py",
            {"cwd": str(self.root), "tool_name": "edit", "tool_input": {"file_path": full_sql}},
            ["--host", "qwen", "--mode", "write"],
        )
        self.assertEqual(res_edit["hookSpecificOutput"]["permissionDecision"], "ask")

    def test_tech_lead_role_write_boundaries(self) -> None:
        tl_dir = REPO_ROOT / "gzdc-sdlc-TechLead-antigravity"
        # Allowed: _sdlc/*, architecture docs (doc/**), README*.md, .gitignore, MCP configs
        for allowed_rel in (
            "_sdlc/manifest.json",
            "_sdlc/scrum/sprint1.0.0.md",
            "_sdlc/design/web/index.html",
            "doc/server/architecture.md",
            "README.md",
            "CHANGELOG.md",
            ".gitignore",
            ".qwen/settings.json",
        ):
            res = run_hook(
                tl_dir,
                "guard-sdlc-paths.py",
                {
                    "cwd": str(self.root),
                    "toolCall": {"name": "write_file", "args": {"Path": str(self.root / allowed_rel)}},
                },
                ["--host", "antigravity", "--role", "tech-lead", "--mode", "write"],
            )
            self.assertEqual(res["decision"], "allow", f"TechLead should allow {allowed_rel}")

        # Blocked: business source code & unit tests (hard deny across Antigravity even under headless flags)
        for blocked_rel in ("server/order_service.py", "web/src/App.tsx", "tests/test_order.py"):
            res = run_hook(
                tl_dir,
                "guard-sdlc-paths.py",
                {
                    "cwd": str(self.root),
                    "toolCall": {"name": "edit_file", "args": {"Path": str(self.root / blocked_rel)}},
                },
                ["--host", "antigravity", "--role", "tech-lead", "--mode", "write"],
                env_overrides={"GZDC_SDLC_ALLOW_PROTECTED": "1"},
            )
            self.assertEqual(res["decision"], "deny", f"TechLead must hard-deny {blocked_rel}")
            self.assertIn("TechLead 角色门禁", res["reason"])

    def test_developer_role_write_boundaries(self) -> None:
        dev_dir = REPO_ROOT / "gzdc-sdlc-Developer-codex"
        # Allowed: business source, tests, code-coupled 01_DDL.sql & universal 02_Seed.sql, active sprint status update
        for allowed_rel in (
            "server/api.py",
            "server/tests/test_api.py",
            "_sdlc/deploy/db/main/delta/1.0.0/1.0.0_01_DDL.sql",
            "_sdlc/deploy/db/main/delta/1.0.0/1.0.0_02_Seed.sql",
            "_sdlc/scrum/sprint1.0.0.md",
        ):
            patch = f"*** Begin Patch\n*** Update File: {allowed_rel}\n@@\n+ok\n*** End Patch\n"
            res = run_hook(
                dev_dir,
                "guard-sdlc-paths.py",
                {"cwd": str(self.root), "tool_name": "apply_patch", "tool_input": {"command": patch}},
                ["--host", "codex", "--role", "developer", "--mode", "write"],
            )
            self.assertEqual(res, {}, f"Developer should allow {allowed_rel}")

        # Blocked: design prototypes, manifest.json, _sdlc/README.md, completed sprint archives, AND Ops-owned infra/archived/per-env-seed/03_Data
        for blocked_rel in (
            "_sdlc/design/web/index.html",
            "_sdlc/manifest.json",
            "_sdlc/README.md",
            "_sdlc/scrum/completed/sprint0.9.0.md",
            "_sdlc/scrum/backlog.md",
            "_sdlc/deploy/infra/local/docker-compose.yml",
            "_sdlc/deploy/infra/uat/deploy.sh",
            "_sdlc/_archived/20261229/deploy/infra/dev/deploy.sh",
            "_sdlc/deploy/db/main/delta/1.0.0/1.0.0_02_Seed_uat.sql",
            "_sdlc/deploy/db/main/delta/1.0.0/1.0.0_03_Data.sql",
        ):
            patch = f"*** Begin Patch\n*** Update File: {blocked_rel}\n@@\n+tamper\n*** End Patch\n"
            res = run_hook(
                dev_dir,
                "guard-sdlc-paths.py",
                {"cwd": str(self.root), "tool_name": "apply_patch", "tool_input": {"command": patch}},
                ["--host", "codex", "--role", "developer", "--mode", "write"],
            )
            self.assertEqual(
                res["hookSpecificOutput"]["permissionDecision"],
                "deny",
                f"Developer must block {blocked_rel}",
            )
            self.assertIn("Developer 角色门禁", res["hookSpecificOutput"]["permissionDecisionReason"])

    def test_ops_role_owns_infra_archiving_and_03_data_while_blocking_code_and_ddl(self) -> None:
        ops_dir = REPO_ROOT / "gzdc-sdlc-Ops-codex"
        # Allowed: active sprint{x.y.z}.md status updates, deploy/infra/**, _sdlc/_archived/<date>/deploy/**, per-env 02_Seed_{env}.sql & 03_Data*.sql, workspace CLI configs & /tmp
        for allowed_rel in (
            "_sdlc/scrum/sprint1.0.0.md",
            "_sdlc/deploy/infra/dockerfiles/server.Dockerfile",
            "_sdlc/deploy/infra/dev/deploy.sh",
            "_sdlc/deploy/infra/uat/docker-compose.yml",
            "_sdlc/deploy/infra/prd/deployment.yaml",
            "_sdlc/_archived/20261229/deploy/infra/dev/docker-compose.yml",
            "_sdlc/deploy/db/main/delta/1.0.0/1.0.0_02_Seed_uat.sql",
            "_sdlc/deploy/db/main/delta/1.0.0/1.0.0_03_Data.sql",
            "_sdlc/deploy/db/main/delta/1.0.0/1.0.0_03_Data_prd.sql",
            ".agents/mcp_config.json",
            ".agents/skills/ssh-deploy/SKILL.md",
            ".agents/rules/env-hosts.md",
            ".codex/config.toml",
            ".qwen/settings.json",
            ".claude/settings.json",
            ".mcp.json",
        ):
            patch = f"*** Begin Patch\n*** Update File: {allowed_rel}\n@@\n+ok\n*** End Patch\n"
            res_ok = run_hook(
                ops_dir,
                "guard-sdlc-paths.py",
                {"cwd": str(self.root), "tool_name": "apply_patch", "tool_input": {"command": patch}},
                ["--host", "codex", "--role", "ops", "--mode", "write"],
            )
            self.assertEqual(res_ok, {}, f"Ops should allow {allowed_rel}")

        res_tmp = run_hook(
            ops_dir,
            "guard-sdlc-paths.py",
            {"cwd": str(self.root), "tool_name": "Write", "tool_input": {"file_path": "/tmp/ops_deploy.log"}},
            ["--host", "codex", "--role", "ops", "--mode", "write"],
        )
        self.assertEqual(res_tmp, {})

        # Blocked: non-active scrum files, 01_DDL.sql, universal 02_Seed.sql, full/ baselines, QA dirs, prototypes, manifest.json, and business code
        for blocked_rel in (
            "_sdlc/scrum/backlog.md",
            "_sdlc/scrum/README.md",
            "_sdlc/scrum/completed/sprint0.9.0.md",
            "_sdlc/deploy/db/main/delta/1.0.0/1.0.0_01_DDL.sql",
            "_sdlc/deploy/db/main/delta/1.0.0/1.0.0_02_Seed.sql",
            "_sdlc/deploy/db/main/full/full_01_DDL.sql",
            "_sdlc/design/web/index.html",
            "_sdlc/manifest.json",
            "_sdlc/README.md",
            "server/order.py",
            "e2e/login.spec.ts",
        ):
            patch = f"*** Begin Patch\n*** Update File: {blocked_rel}\n@@\n+tamper\n*** End Patch\n"
            res = run_hook(
                ops_dir,
                "guard-sdlc-paths.py",
                {"cwd": str(self.root), "tool_name": "apply_patch", "tool_input": {"command": patch}},
                ["--host", "codex", "--role", "ops", "--mode", "write"],
                env_overrides={"GZDC_SDLC_ALLOW_PROTECTED": "1"},
            )
            self.assertEqual(
                res["hookSpecificOutput"]["permissionDecision"],
                "deny",
                f"Ops must hard-block {blocked_rel}",
            )
            self.assertIn("角色门禁", res["hookSpecificOutput"]["permissionDecisionReason"])

    def test_qa_role_strict_readonly_except_active_sprint_qa_dirs_and_tmp(self) -> None:
        qa_dir = REPO_ROOT / "gzdc-sdlc-QA-codex"
        # Allowed: updating active sprint1.0.0.md (pass/fail + new 🐛 缺陷 tasks), centralized _sdlc/test/ domain, workspace CLI configs, & /tmp scratch
        for allowed_rel in (
            "_sdlc/scrum/sprint1.0.0.md",
            "_sdlc/test/.gitkeep",
            "_sdlc/test/e2e/login.spec.ts",
            "_sdlc/test/api_smoke.py",
            "_sdlc/test/playwright.config.ts",
            ".agents/mcp_config.json",
            ".agents/skills/ssh-smoke/SKILL.md",
            ".agents/rules/local-test-env.md",
            ".codex/config.toml",
            ".qwen/settings.json",
            ".claude/settings.json",
            ".mcp.json",
        ):
            patch = f"*** Begin Patch\n*** Update File: {allowed_rel}\n@@\n+ok\n*** End Patch\n"
            res_ok = run_hook(
                qa_dir,
                "guard-sdlc-paths.py",
                {"cwd": str(self.root), "tool_name": "apply_patch", "tool_input": {"command": patch}},
                ["--host", "codex", "--role", "qa", "--mode", "write"],
            )
            self.assertEqual(res_ok, {}, f"QA should allow _sdlc/test or sprint write: {allowed_rel}")

        res_tmp = run_hook(
            qa_dir,
            "guard-sdlc-paths.py",
            {"cwd": str(self.root), "tool_name": "Write", "tool_input": {"file_path": "/tmp/qa_api_probe.json"}},
            ["--host", "codex", "--role", "qa", "--mode", "write"],
        )
        self.assertEqual(res_tmp, {})

        # Blocked: ANY business code, developer unit test, in-project legacy e2e/qa/playwright dirs, design HTML, or deploy delta/infra script
        for blocked_rel in (
            "server/order.py",
            "tests/test_order.py",
            "tests/e2e/test_gateway.py",
            "tests/qa/api_smoke.py",
            "e2e/login.spec.ts",
            "web/playwright/checkout.spec.ts",
            "test-results/summary.json",
            ".qa/execution.log",
            "server/tests/test_api.py",
            "_sdlc/design/web/index.html",
            "_sdlc/deploy/db/main/delta/1.0.0/1.0.0_01_DDL.sql",
            "_sdlc/deploy/db/main/delta/1.0.0/1.0.0_03_Data.sql",
            "_sdlc/deploy/infra/dev/docker-compose.yml",
            "_sdlc/deploy/infra/uat/deploy.sh",
            "_sdlc/manifest.json",
        ):
            patch = f"*** Begin Patch\n*** Update File: {blocked_rel}\n@@\n+fix\n*** End Patch\n"
            res = run_hook(
                qa_dir,
                "guard-sdlc-paths.py",
                {"cwd": str(self.root), "tool_name": "apply_patch", "tool_input": {"command": patch}},
                ["--host", "codex", "--role", "qa", "--mode", "write"],
            )
            self.assertEqual(
                res["hookSpecificOutput"]["permissionDecision"],
                "deny",
                f"QA must block {blocked_rel}",
            )
            self.assertIn("QA 角色门禁", res["hookSpecificOutput"]["permissionDecisionReason"])

        # Anti-tamper hard block: non-solo roles cannot modify .role.*.md, hooks.json, or gzdc-sdlc* plugin scripts
        for role_slug, role_dir in (
            ("ops", REPO_ROOT / "gzdc-sdlc-Ops-codex"),
            ("qa", REPO_ROOT / "gzdc-sdlc-QA-codex"),
            ("developer", REPO_ROOT / "gzdc-sdlc-Developer-codex"),
            ("tech-lead", REPO_ROOT / "gzdc-sdlc-TechLead-codex"),
        ):
            for tamper_rel in (
                ".role.ops.md",
                ".role.qa.md",
                ".codex/hooks.json",
                ".agents/plugins/gzdc-sdlc-qa-antigravity/hooks.json",
                ".agents/plugins/gzdc-sdlc-ops-antigravity/scripts/guard-sdlc-paths.py",
                ".qwen/extensions/gzdc-sdlc-qa-qwen/qwen-extension.json",
            ):
                patch = f"*** Begin Patch\n*** Update File: {tamper_rel}\n@@\n+bypass\n*** End Patch\n"
                res_tamper = run_hook(
                    role_dir,
                    "guard-sdlc-paths.py",
                    {"cwd": str(self.root), "tool_name": "apply_patch", "tool_input": {"command": patch}},
                    ["--host", "codex", "--role", role_slug, "--mode", "write"],
                    env_overrides={"GZDC_SDLC_ALLOW_PROTECTED": "1"},
                )
                self.assertEqual(
                    res_tamper["hookSpecificOutput"]["permissionDecision"],
                    "deny",
                    f"{role_slug} must hard-deny tampering with {tamper_rel}",
                )

    def test_env_var_role_override_works_on_solo_package(self) -> None:
        # Solo package overridden at runtime via GZDC_SDLC_ROLE=qa or ops hard-denies business code / sprint edits
        res_qa = run_hook(
            AGY_DIR,
            "guard-sdlc-paths.py",
            {
                "cwd": str(self.root),
                "toolCall": {"name": "edit_file", "args": {"Path": str(self.root / "server" / "main.py")}},
            },
            ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            env_overrides={"GZDC_SDLC_ROLE": "qa"},
        )
        self.assertEqual(res_qa["decision"], "deny")
        self.assertIn("QA 角色门禁", res_qa["reason"])

        res_ops = run_hook(
            AGY_DIR,
            "guard-sdlc-paths.py",
            {
                "cwd": str(self.root),
                "toolCall": {
                    "name": "edit_file",
                    "args": {"Path": str(self.root / "server" / "main.py")},
                },
            },
            ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            env_overrides={"GZDC_SDLC_ROLE": "ops"},
        )
        self.assertEqual(res_ops["decision"], "deny")
        self.assertIn("Ops 角色门禁", res_ops["reason"])

    def test_headless_archive_lock_and_four_host_allow_protected(self) -> None:
        tl_agy = REPO_ROOT / "gzdc-sdlc-TechLead-antigravity"
        tl_qwen = REPO_ROOT / "gzdc-sdlc-TechLead-qwen"
        dev_agy = REPO_ROOT / "gzdc-sdlc-Developer-antigravity"
        full_sql = str(self.root / "_sdlc" / "deploy" / "db" / "main" / "full" / "full_01_DDL.sql")
        os.makedirs(os.path.dirname(full_sql), exist_ok=True)
        with open(full_sql, "w", encoding="utf-8") as f:
            f.write("CREATE TABLE t(id int);\n")

        # 1. Without lock or env var, TechLead writing existing full/ prompts (force_ask on agy, ask on qwen)
        res_no_lock = run_hook(
            tl_agy,
            "guard-sdlc-paths.py",
            {"cwd": str(self.root), "toolCall": {"name": "edit_file", "args": {"Path": full_sql}}},
            ["--host", "antigravity", "--role", "tech-lead", "--mode", "write"],
        )
        self.assertEqual(res_no_lock["decision"], "force_ask")

        # 2. GZDC_SDLC_ALLOW_PROTECTED=1 works across Antigravity & Qwen for TechLead full/ merge,
        #    but CANNOT bypass Developer hard-deny on full/ or .archive-lock!
        res_env_tl = run_hook(
            tl_qwen,
            "guard-sdlc-paths.py",
            {"cwd": str(self.root), "tool_name": "edit", "tool_input": {"file_path": full_sql}},
            ["--host", "qwen", "--role", "tech-lead", "--mode", "write"],
            env_overrides={"GZDC_SDLC_ALLOW_PROTECTED": "1"},
        )
        self.assertEqual(res_env_tl["hookSpecificOutput"]["permissionDecision"], "allow")

        res_dev_full = run_hook(
            dev_agy,
            "guard-sdlc-paths.py",
            {"cwd": str(self.root), "toolCall": {"name": "edit_file", "args": {"Path": full_sql}}},
            ["--host", "antigravity", "--role", "developer", "--mode", "write"],
            env_overrides={"GZDC_SDLC_ALLOW_PROTECTED": "1"},
        )
        self.assertEqual(res_dev_full["decision"], "deny")

        lock_file = self.root / "_sdlc" / ".archive-lock"
        res_dev_lock = run_hook(
            dev_agy,
            "guard-sdlc-paths.py",
            {"cwd": str(self.root), "toolCall": {"name": "write_file", "args": {"Path": str(lock_file)}}},
            ["--host", "antigravity", "--role", "developer", "--mode", "write"],
        )
        self.assertEqual(res_dev_lock["decision"], "deny")

        # 3. Stale archive lock (version mismatch) does NOT unlock full/
        lock_file.write_text("0.9.9\n", encoding="utf-8")
        res_stale = run_hook(
            tl_agy,
            "guard-sdlc-paths.py",
            {"cwd": str(self.root), "toolCall": {"name": "edit_file", "args": {"Path": full_sql}}},
            ["--host", "antigravity", "--role", "tech-lead", "--mode", "write"],
        )
        self.assertEqual(res_stale["decision"], "force_ask")

        # 4. Matching archive lock ("1.0.0") unlocks full/ headless for TechLead (file & shell), but still blocks Developer!
        lock_file.write_text("1.0.0\n", encoding="utf-8")
        res_locked_ok = run_hook(
            tl_agy,
            "guard-sdlc-paths.py",
            {"cwd": str(self.root), "toolCall": {"name": "edit_file", "args": {"Path": full_sql}}},
            ["--host", "antigravity", "--role", "tech-lead", "--mode", "write"],
        )
        self.assertEqual(res_locked_ok["decision"], "allow")

        res_shell_ok = run_hook(
            tl_agy,
            "guard-dangerous-cmd.py",
            {
                "cwd": str(self.root),
                "toolCall": {
                    "name": "run_command",
                    "args": {"CommandLine": "cat delta.sql >> _sdlc/deploy/db/main/full/full_01_DDL.sql"},
                },
            },
            ["--host", "antigravity", "--role", "tech-lead"],
        )
        self.assertEqual(res_shell_ok["decision"], "allow")

        res_dev_still_denied = run_hook(
            dev_agy,
            "guard-sdlc-paths.py",
            {"cwd": str(self.root), "toolCall": {"name": "edit_file", "args": {"Path": full_sql}}},
            ["--host", "antigravity", "--role", "developer", "--mode", "write"],
        )
        self.assertEqual(res_dev_still_denied["decision"], "deny")

    def test_initial_full_baseline_creation_allowed_for_solo_and_techlead_only(self) -> None:
        new_full_sql = self.root / "_sdlc" / "deploy" / "db" / "main" / "full" / "full_01_DDL.sql"
        substantive_ddl = "CREATE TABLE orders (\n  id BIGSERIAL PRIMARY KEY,\n  amount NUMERIC(12, 2) NOT NULL\n);\n" * 40

        # 1. Non-existent full/ baseline created via write tool -> allowed for solo & tech-lead without prompt
        res_solo_create = run_hook(
            AGY_DIR,
            "guard-sdlc-paths.py",
            {
                "cwd": str(self.root),
                "toolCall": {
                    "name": "write_file",
                    "args": {"Path": str(new_full_sql), "Content": substantive_ddl},
                },
            },
            ["--host", "antigravity", "--role", "solo", "--mode", "write"],
        )
        self.assertEqual(res_solo_create["decision"], "allow")

        patch_add = (
            "*** Begin Patch\n"
            "*** Add File: _sdlc/deploy/infra/prd/server/full/deployment.yaml\n"
            "+apiVersion: apps/v1\n"
            "+kind: Deployment\n"
            "*** End Patch\n"
        )
        res_codex_add = run_hook(
            CODEX_DIR,
            "guard-sdlc-paths.py",
            {"cwd": str(self.root), "tool_name": "apply_patch", "tool_input": {"command": patch_add}},
            ["--host", "codex", "--role", "solo", "--mode", "write"],
        )
        self.assertEqual(res_codex_add, {})

        # 2. Developer still hard-denied even when creating a brand-new full/ file
        res_dev_create = run_hook(
            REPO_ROOT / "gzdc-sdlc-Developer-antigravity",
            "guard-sdlc-paths.py",
            {
                "cwd": str(self.root),
                "toolCall": {
                    "name": "write_file",
                    "args": {"Path": str(new_full_sql), "Content": substantive_ddl},
                },
            },
            ["--host", "antigravity", "--role", "developer", "--mode", "write"],
        )
        self.assertEqual(res_dev_create["decision"], "deny")

        # 3. Once the full/ file exists on disk, overwriting it via write_file prompts solo!
        new_full_sql.parent.mkdir(parents=True, exist_ok=True)
        new_full_sql.write_text(substantive_ddl, encoding="utf-8")
        res_solo_overwrite = run_hook(
            AGY_DIR,
            "guard-sdlc-paths.py",
            {
                "cwd": str(self.root),
                "toolCall": {
                    "name": "write_file",
                    "args": {"Path": str(new_full_sql), "Content": substantive_ddl + "-- edit\n"},
                },
            },
            ["--host", "antigravity", "--role", "solo", "--mode", "write"],
        )
        self.assertEqual(res_solo_overwrite["decision"], "force_ask")


class TestGuardDangerousCmdHook(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = create_sdlc_repo(
            Path(self.tmpdir.name),
            manifest={
                "currentVersion": "1.0.0",
                "activeSubprojects": ["server"],
                "protectedFullPaths": ["_sdlc/deploy/**/full/"],
                "frozenPaths": ["legacy-app/"],
            },
        )

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_dangerous_and_bypass_commands_across_all_4_hosts(self) -> None:
        dangerous_cmds = [
            "rm -rf server",
            "rm -rf server/*",
            "rm -rf _sdlc/design",
            "rm -rf legacy-app/sub",
            "rm -rf /",
            "rm -rf .",
            "rm -rf /tmp/*",
            "kubectl delete pod web-0",
            "kubectl delete pvc pgdata-0 -n myapp-dev",
            "kubectl delete namespace myapp-dev -n myapp-dev",
            "kubectl delete pod web-0 -n myapp-prod",
            "docker volume rm pgdata",
            "docker compose down -v",
            "docker compose -f _sdlc/deploy/infra/prd/docker-compose.yml down -v",
            "git push origin main --force",
            "git reset --hard",
            "psql -c 'DROP TABLE users;'",
            "psql -h localhost -c 'DROP DATABASE app_dev;'",
            "docker exec app-prod-postgres psql -U postgres -c 'DROP TABLE users;'",
            "psql -c 'DROP INDEX idx_users_no_if_exists;'",
            "echo 'DROP TABLE users;' | psql",
            "psql -c 'TRUNCATE users;'",
            "bash _sdlc/deploy/infra/prd/deploy.sh",
            "./_sdlc/deploy/infra/prd/deploy.sh",
            "docker compose -f _sdlc/deploy/infra/prd/docker-compose.yml up -d",
            "echo 'SELECT 1;' >> _sdlc/deploy/db/main/full/full_01_DDL.sql",
            "cat << 'EOF' > _sdlc/deploy/db/main/full/full_01_DDL.sql\nCREATE TABLE t(id int);\nEOF",
            "cat legacy-app/config.yaml",
        ]
        for cmd in dangerous_cmds:
            res_agy = run_hook(
                AGY_DIR,
                "guard-dangerous-cmd.py",
                {"cwd": str(self.root), "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}},
                ["--host", "antigravity"],
            )
            self.assertEqual(res_agy["decision"], "force_ask", f"Antigravity missed: {cmd}")

            for host, pdir, tool_name in (
                ("claude", CLAUDE_DIR, "Bash"),
                ("qwen", QWEN_DIR, "run_shell_command"),
            ):
                res_ask = run_hook(
                    pdir,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(self.root), "tool_name": tool_name, "tool_input": {"command": cmd}},
                    ["--host", host],
                )
                self.assertEqual(
                    res_ask["hookSpecificOutput"]["permissionDecision"],
                    "ask",
                    f"{host} missed: {cmd}",
                )

            res_codex = run_hook(
                CODEX_DIR,
                "guard-dangerous-cmd.py",
                {"cwd": str(self.root), "tool_name": "Bash", "tool_input": {"command": cmd}},
                ["--host", "codex"],
            )
            self.assertEqual(
                res_codex["hookSpecificOutput"]["permissionDecision"],
                "deny",
                f"Codex missed: {cmd}",
            )

    def test_routine_dev_and_qa_automation_commands_not_falsely_blocked(self) -> None:
        dev_codex = REPO_ROOT / "gzdc-sdlc-Developer-codex"
        routine_cmds = [
            "rm -rf ./build && rm -rf web/dist/* web/node_modules/.cache .venv",
            "cd server && rm -rf dist/* tmp/*.log",
            "rm -rf /tmp/qa_test_artifacts/* && rm -f /tmp/server.pid",
            "rm -rf ../.WorkTree/my-app/PRJ-S1.0.0-001 && rm -rf ../.WorkTree/my-app",
            "docker rm -f app-test && docker rmi app-test:old",
            "docker compose -f _sdlc/deploy/infra/dev/docker-compose.yml down -v",
            "docker compose -f _sdlc/deploy/infra/local/docker-compose.yml down --volumes",
            "cd _sdlc/deploy/infra/local && docker compose down -v",
            "kubectl delete pod web-0 -n dev",
            "kubectl -n myapp-dev delete deployment,service,job api-server",
            "kubectl delete -f _sdlc/deploy/infra/dev/job.yaml -n gzdc-test-01",
            "kubectl apply --dry-run=client -f _sdlc/deploy/infra/prd/server/",
            "bash -n _sdlc/deploy/infra/prd/deploy.sh",
            "psql -h localhost -f _sdlc/deploy/db/main/full/full_01_DDL.sql 2>&1",
            "ls -la _sdlc/deploy/db/main/full/ 2>/dev/null",
            "kubectl apply -f _sdlc/deploy/infra/dev/full/app.yaml > /tmp/deploy.log 2>&1",
            "rg 'DROP TABLE' server/ && grep -rn 'TRUNCATE TABLE' _sdlc/deploy/db/ | head -n 5",
            "git log -S 'DROP DATABASE' -p",
            "cat << 'EOF' > _sdlc/deploy/db/main/delta/1.0.0/1.0.0_01_DDL.sql\nDROP TABLE old_cache;\nTRUNCATE TABLE temp_stage;\nEOF",
            "psql -h localhost -U postgres -d app_dev -c 'DROP TABLE temp_users;'",
            "psql -h 127.0.0.1 -U postgres -d app_dev -c 'TRUNCATE TABLE orders;'",
            "mysql --host=127.0.0.1 -u root test_db -e 'TRUNCATE TABLE sessions;'",
            "docker exec app-dev-postgres psql -U postgres -c 'DROP TABLE old_items;'",
            "docker compose -f _sdlc/deploy/infra/local/docker-compose.yml exec -T db psql -U postgres -c 'TRUNCATE users;'",
            "sqlite3 /tmp/unit_test.db 'DROP TABLE items;'",
            "psql -c 'DROP INDEX IF EXISTS idx_users_email;'",
            'git commit -m "fix: drop table old_cache and rm -rf legacy-app/ in notes"',
            'echo "QA report: verified DROP TABLE negative test passed"',
            "git -C ../.WorkTree/my-app/PRJ-S1.0.0-001 clean -fd && git -C ../.WorkTree/my-app/PRJ-S1.0.0-001 reset --hard",
            "git push --force-with-lease origin task/PRJ-S1.0.0-001",
        ]
        for cmd in routine_cmds:
            res = run_hook(
                dev_codex,
                "guard-dangerous-cmd.py",
                {"cwd": str(self.root), "tool_name": "Bash", "tool_input": {"command": cmd}},
                ["--host", "codex", "--role", "developer"],
            )
            self.assertEqual(res, {}, f"Developer on Codex falsely blocked routine command: {cmd}")

    def test_solo_source_subdir_refactor_allowed_while_team_dev_main_repo_gated(self) -> None:
        # Solo mode allows refactoring/deleting concrete active source subdirectories (e.g. `rm -rf server/src/old_mod`)
        for solo_ok_cmd in (
            "rm -rf server/src/old_module",
            "cd server && rm -rf src/legacy_components",
        ):
            res_solo_agy = run_hook(
                AGY_DIR,
                "guard-dangerous-cmd.py",
                {"cwd": str(self.root), "toolCall": {"name": "run_command", "args": {"CommandLine": solo_ok_cmd}}},
                ["--host", "antigravity", "--role", "solo"],
            )
            self.assertEqual(res_solo_agy["decision"], "allow", f"Solo falsely gated refactor: {solo_ok_cmd}")

            res_solo_codex = run_hook(
                CODEX_DIR,
                "guard-dangerous-cmd.py",
                {"cwd": str(self.root), "tool_name": "Bash", "tool_input": {"command": solo_ok_cmd}},
                ["--host", "codex", "--role", "solo"],
            )
            self.assertEqual(res_solo_codex, {}, f"Solo Codex falsely gated refactor: {solo_ok_cmd}")

        # Team @Developer in main workspace (outside .WorkTree) still gates recursive source deletion
        res_dev_agy = run_hook(
            REPO_ROOT / "gzdc-sdlc-Developer-antigravity",
            "guard-dangerous-cmd.py",
            {
                "cwd": str(self.root),
                "toolCall": {"name": "run_command", "args": {"CommandLine": "rm -rf server/src/old_module"}},
            },
            ["--host", "antigravity", "--role", "developer"],
        )
        self.assertEqual(res_dev_agy["decision"], "force_ask")

    def test_role_shell_bypasses_and_prd_deploy_gates_across_ops_and_qa(self) -> None:
        ops_codex = REPO_ROOT / "gzdc-sdlc-Ops-codex"
        ops_agy = REPO_ROOT / "gzdc-sdlc-Ops-antigravity"
        qa_codex = REPO_ROOT / "gzdc-sdlc-QA-codex"
        qa_agy = REPO_ROOT / "gzdc-sdlc-QA-antigravity"
        tl_agy = REPO_ROOT / "gzdc-sdlc-TechLead-antigravity"

        # 1. Legitimate Ops commands: non-prod deploy, archiving old infra scripts, writing 03_Data.sql, & /tmp output -> ALLOWED
        safe_ops_cmds = [
            "git fetch origin --prune --tags && git checkout 1.0.0 && git pull origin 1.0.0",
            "docker rm -f hub-dev && docker compose -f _sdlc/deploy/infra/dev/docker-compose.yml up -d --build",
            "docker compose -f _sdlc/deploy/infra/uat/docker-compose.yml down -v && docker compose -f _sdlc/deploy/infra/uat/docker-compose.yml up -d --build",
            "docker compose -f _sdlc/deploy/infra/cs/docker-compose.yml down -v && docker compose -f _sdlc/deploy/infra/cs/docker-compose.yml up -d --build",
            "cd _sdlc/deploy/infra/uat && docker compose down -v",
            "cd _sdlc/deploy/infra/cs && docker compose down -v",
            "kubectl delete -f _sdlc/deploy/infra/uat/job.yaml -n myapp-uat",
            "kubectl delete -f _sdlc/deploy/infra/cs/job.yaml -n myapp-cs",
            "psql -h localhost -f _sdlc/deploy/db/main/delta/1.0.0/1.0.0_01_DDL.sql > /tmp/ops_ddl.log 2>&1",
            "mkdir -p _sdlc/_archived/20261229/deploy/infra && git mv _sdlc/deploy/infra/dev _sdlc/_archived/20261229/deploy/infra/dev",
            "echo 'UPDATE t SET x=1;' >> _sdlc/deploy/db/main/delta/1.0.0/1.0.0_03_Data.sql",
            "sed -i 's/8080/8081/' _sdlc/deploy/infra/dev/docker-compose.yml",
            "bash -n _sdlc/deploy/infra/prd/deploy.sh",
            "git add _sdlc/scrum/sprint1.0.0.md _sdlc/deploy/ && git commit -m 'ops: mark 🔵 待QA验收(uat)' && git push",
        ]
        for cmd in safe_ops_cmds:
            res_ops = run_hook(
                ops_codex,
                "guard-dangerous-cmd.py",
                {"cwd": str(self.root), "tool_name": "Bash", "tool_input": {"command": cmd}},
                ["--host", "codex", "--role", "ops"],
            )
            self.assertEqual(res_ops, {}, f"Ops falsely blocked routine deploy/infra/03_Data command: {cmd}")

        # 2. Ops executing Prd deployment -> CONFIRMABLE (force_ask on Antigravity; unlockable via GZDC_SDLC_ALLOW_PROTECTED=1 on Codex)
        for prd_cmd in (
            "bash _sdlc/deploy/infra/prd/deploy.sh",
            "./_sdlc/deploy/infra/prd/deploy.sh",
            "docker compose -f _sdlc/deploy/infra/prd/docker-compose.yml up -d",
        ):
            res_ops_prd_ask = run_hook(
                ops_agy,
                "guard-dangerous-cmd.py",
                {"cwd": str(self.root), "toolCall": {"name": "run_command", "args": {"CommandLine": prd_cmd}}},
                ["--host", "antigravity", "--role", "ops"],
            )
            self.assertEqual(res_ops_prd_ask["decision"], "force_ask", f"Ops must require PO confirmation on: {prd_cmd}")

            res_ops_prd_preauth = run_hook(
                ops_codex,
                "guard-dangerous-cmd.py",
                {"cwd": str(self.root), "tool_name": "Bash", "tool_input": {"command": prd_cmd}},
                ["--host", "codex", "--role", "ops"],
                env_overrides={"GZDC_SDLC_ALLOW_PROTECTED": "1"},
            )
            self.assertEqual(res_ops_prd_preauth, {}, f"Ops pre-authorized Prd deploy should pass: {prd_cmd}")

            # Meanwhile TechLead and QA are HARD-DENIED on Prd execution even with GZDC_SDLC_ALLOW_PROTECTED=1
            for non_deployer_role, non_deployer_dir in (("tech-lead", tl_agy), ("qa", qa_agy)):
                res_nd = run_hook(
                    non_deployer_dir,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(self.root), "toolCall": {"name": "run_command", "args": {"CommandLine": prd_cmd}}},
                    ["--host", "antigravity", "--role", non_deployer_role],
                    env_overrides={"GZDC_SDLC_ALLOW_PROTECTED": "1"},
                )
                self.assertEqual(res_nd["decision"], "deny", f"{non_deployer_role} must hard-deny Prd deploy: {prd_cmd}")

        # 3. Ops shell write bypasses into non-active scrum files, 01_DDL.sql, universal 02_Seed.sql, full/, or business code -> HARD DENY
        illegal_ops_cmds = [
            "echo '| PRJ-BL-0009 |' >> _sdlc/scrum/backlog.md",
            "echo 'ALTER TABLE t ADD c INT;' >> _sdlc/deploy/db/main/delta/1.0.0/1.0.0_01_DDL.sql",
            "echo 'INSERT INTO roles VALUES (1);' >> _sdlc/deploy/db/main/delta/1.0.0/1.0.0_02_Seed.sql",
            "echo 'patched' >> server/app.py",
            "git push origin 1.0.0 --force",
        ]
        for cmd in illegal_ops_cmds:
            res = run_hook(
                ops_agy,
                "guard-dangerous-cmd.py",
                {"cwd": str(self.root), "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}},
                ["--host", "antigravity", "--role", "ops"],
                env_overrides={"GZDC_SDLC_ALLOW_PROTECTED": "1"},
            )
            self.assertEqual(res["decision"], "deny", f"Ops missed hard-deny shell bypass: {cmd}")

        # 4. Legitimate QA commands (_sdlc/test/ suites, /tmp output, updating sprint1.0.0.md with 🐛 缺陷 tasks) -> ALLOWED
        safe_qa_cmds = [
            "git pull && git status",
            "mkdir -p _sdlc/test/e2e && pytest _sdlc/test/ > /tmp/qa_e2e.log 2>&1",
            "curl -s http://localhost:8080/health > /tmp/qa_health.json 2>&1",
            "git add _sdlc/scrum/sprint1.0.0.md && git commit -m 'qa: add bug task and mark pass' && git push",
        ]
        for cmd in safe_qa_cmds:
            res = run_hook(
                qa_codex,
                "guard-dangerous-cmd.py",
                {"cwd": str(self.root), "tool_name": "Bash", "tool_input": {"command": cmd}},
                ["--host", "codex", "--role", "qa"],
            )
            self.assertEqual(res, {}, f"QA falsely blocked legitimate command: {cmd}")

        # 5. QA shell bypasses (business code, in-project test/e2e dirs, deploy scripts, force push, prd deploy) -> HARD DENY
        illegal_qa_cmds = [
            "echo 'patched' >> server/app.py",
            "mkdir -p test-results && pytest e2e/ > test-results/e2e.log 2>&1",
            "echo 'test' > e2e/smoke.spec.ts",
            "sed -i 's/foo/bar/' server/app.py",
            "rm server/app.py",
            "sed -i 's/8080/8081/' _sdlc/deploy/infra/dev/docker-compose.yml",
            "echo 'export PORT=8081' >> _sdlc/deploy/infra/dev/deploy.sh",
            "git push origin 1.0.0 --force",
            "bash _sdlc/deploy/infra/prd/deploy.sh",
            "kubectl apply -f _sdlc/deploy/infra/prd/server/delta/1.0.0/",
        ]
        for cmd in illegal_qa_cmds:
            res = run_hook(
                qa_agy,
                "guard-dangerous-cmd.py",
                {"cwd": str(self.root), "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}},
                ["--host", "antigravity", "--role", "qa"],
                env_overrides={"GZDC_SDLC_ALLOW_PROTECTED": "1"},
            )
            self.assertEqual(
                res["decision"],
                "deny",
                f"QA missed hard-deny shell bypass: {cmd}",
            )

    def test_sibling_worktree_enforces_path_and_shell_gates_across_roles(self) -> None:
        dev_codex = REPO_ROOT / "gzdc-sdlc-Developer-codex"
        manifest = {
            "currentVersion": "1.0.3",
            "activeSubprojects": ["server", "web"],
            "protectedFullPaths": ["_sdlc/deploy/**/full/"],
            "frozenPaths": ["legacy-app/"],
            "git": {"enabled": True, "devBranch": "develop", "worktreeRoot": "../.WorkTree"},
        }
        with tempfile.TemporaryDirectory() as parent_tmp:
            parent = Path(parent_tmp)
            main_repo = create_sdlc_repo(parent / "my-app", manifest=manifest)
            wt_repo = create_sdlc_repo(parent / ".WorkTree" / "my-app" / "PRJ-S1.0.3-001", manifest=manifest)
            self.assertTrue(wt_repo.is_dir())

            # 1. Legitimate Developer writes & git worktree lifecycle commands -> ALLOWED
            res_write_ok = run_hook(
                dev_codex,
                "guard-sdlc-paths.py",
                {
                    "cwd": str(main_repo),
                    "tool_name": "Write",
                    "tool_input": {
                        "file_path": "../.WorkTree/my-app/PRJ-S1.0.3-001/server/service.py",
                        "content": "def run(): pass\n",
                    },
                },
                ["--host", "codex", "--role", "developer", "--mode", "write"],
            )
            self.assertEqual(res_write_ok, {})

            safe_wt_cmds = [
                'mkdir -p "../.WorkTree/my-app" && git worktree add -b "task/PRJ-S1.0.3-001" "../.WorkTree/my-app/PRJ-S1.0.3-001" "1.0.3"',
                'git checkout "1.0.3" && git merge --no-ff "task/PRJ-S1.0.3-001"',
                'git worktree remove "../.WorkTree/my-app/PRJ-S1.0.3-001" && git branch -d "task/PRJ-S1.0.3-001"',
            ]
            for cmd in safe_wt_cmds:
                res_cmd_ok = run_hook(
                    dev_codex,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(main_repo), "tool_name": "Bash", "tool_input": {"command": cmd}},
                    ["--host", "codex", "--role", "developer"],
                )
                self.assertEqual(res_cmd_ok, {}, f"Falsely blocked legitimate worktree command: {cmd}")

            # 2. Developer file-tool write to prototype inside sibling .WorkTree -> BLOCKED
            res_proto_block = run_hook(
                dev_codex,
                "guard-sdlc-paths.py",
                {
                    "cwd": str(main_repo),
                    "tool_name": "Write",
                    "tool_input": {
                        "file_path": "../.WorkTree/my-app/PRJ-S1.0.3-001/_sdlc/design/web/index.html",
                        "content": "<html></html>",
                    },
                },
                ["--host", "codex", "--role", "developer", "--mode", "write"],
            )
            self.assertEqual(res_proto_block["hookSpecificOutput"]["permissionDecision"], "deny")

            # 3. Cross-directory shell bypasses from main_repo into sibling .WorkTree -> BLOCKED
            bypass_cmds = [
                "echo 'hack' > ../.WorkTree/my-app/PRJ-S1.0.3-001/_sdlc/design/web/index.html",
                "cat ../.WorkTree/my-app/PRJ-S1.0.3-001/legacy-app/secret.py",
                "echo '-- alter' >> ../.WorkTree/my-app/PRJ-S1.0.3-001/_sdlc/deploy/db/main/full/full_01_DDL.sql",
            ]
            for cmd in bypass_cmds:
                res_bypass = run_hook(
                    dev_codex,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(main_repo), "tool_name": "Bash", "tool_input": {"command": cmd}},
                    ["--host", "codex", "--role", "developer"],
                )
                self.assertEqual(
                    res_bypass["hookSpecificOutput"]["permissionDecision"],
                    "deny",
                    f"Missed sibling .WorkTree shell bypass: {cmd}",
                )

    def test_worktree_shell_var_cleanup_and_role_worktree_gates(self) -> None:
        dev_codex = REPO_ROOT / "gzdc-sdlc-Developer-codex"
        tl_agy = REPO_ROOT / "gzdc-sdlc-TechLead-antigravity"
        ops_agy = REPO_ROOT / "gzdc-sdlc-Ops-antigravity"
        qa_agy = REPO_ROOT / "gzdc-sdlc-QA-antigravity"

        manifest = {
            "currentVersion": "1.0.3",
            "activeSubprojects": ["server", "web"],
            "protectedFullPaths": ["_sdlc/deploy/**/full/"],
            "frozenPaths": ["legacy-app/"],
            "git": {"enabled": True, "devBranch": "develop", "worktreeRoot": "../.custom-worktrees"},
        }
        with tempfile.TemporaryDirectory() as parent_tmp:
            parent = Path(parent_tmp)
            main_repo = create_sdlc_repo(parent / "my-app", manifest=manifest)
            wt_repo = create_sdlc_repo(
                parent / ".custom-worktrees" / "my-app" / "PRJ-S1.0.3-003",
                manifest=manifest,
            )

            # 1. `solo` & `developer` compound cleanup using shell variables ($WT / ${WT}) + custom worktreeRoot -> ZERO prompt
            compound_cleanup_cmds = [
                (
                    f'WT="{wt_repo}"\n'
                    f'MAIN="{main_repo}"\n'
                    'rm -f "$WT/web/node_modules"\n'
                    'rm -rf "$WT/web/dist" "${WT}/server/.venv"\n'
                    'cd "$WT" && git reset --hard && git clean -fd && rm -rf server/src/old_module\n'
                    'cd "$MAIN" && git merge --no-ff "task/PRJ-S1.0.3-003" -m "feat: merge"\n'
                    'git worktree remove "$WT" && git branch -d "task/PRJ-S1.0.3-003"'
                ),
                f'WT="{wt_repo}" && rm -rf "$WT" && rm -rf "{parent / ".custom-worktrees" / "my-app"}"',
            ]
            for cmd in compound_cleanup_cmds:
                res_solo = run_hook(
                    AGY_DIR,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(main_repo), "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}},
                    ["--host", "antigravity", "--role", "solo"],
                )
                self.assertEqual(res_solo["decision"], "allow", f"Solo asked on worktree var cleanup: {cmd}")

                res_dev = run_hook(
                    dev_codex,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(main_repo), "tool_name": "Bash", "tool_input": {"command": cmd}},
                    ["--host", "codex", "--role", "developer"],
                )
                self.assertEqual(res_dev, {}, f"Developer Codex blocked worktree var cleanup: {cmd}")

            # 2. Tainted / dynamic / conditionally reassigned variables must STILL be gated (never bypassed!)
            tainted_cmds = [
                'WT="$UNKNOWN_ENV_PATH" && rm -rf "$WT"',
                'WT="$(pwd)" && rm -rf "$WT"',
                'WT="$DYN"; if [ -z "$WT" ]; then WT="/tmp/safe_dir"; fi; rm -rf "$WT"',
                f'WT="{wt_repo}" && rm -rf "$WT/_sdlc"',
            ]
            for cmd in tainted_cmds:
                res_tainted = run_hook(
                    AGY_DIR,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(main_repo), "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}},
                    ["--host", "antigravity", "--role", "solo"],
                )
                self.assertEqual(
                    res_tainted["decision"],
                    "force_ask",
                    f"Tainted or _sdlc rm inside worktree bypassed confirmation: {cmd}",
                )

            # 3. Variable indirection into `full/` or frozenPaths inside worktree -> HARD DENY for Developer
            dev_var_bypasses = [
                f'WT="{wt_repo}" && echo "-- hack" >> "$WT/_sdlc/deploy/db/main/full/full_01_DDL.sql"',
                f'WT="{wt_repo}" && rm -rf "$WT/legacy-app"',
            ]
            for cmd in dev_var_bypasses:
                res_dev_deny = run_hook(
                    dev_codex,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(main_repo), "tool_name": "Bash", "tool_input": {"command": cmd}},
                    ["--host", "codex", "--role", "developer"],
                )
                self.assertEqual(
                    res_dev_deny["hookSpecificOutput"]["permissionDecision"],
                    "deny",
                    f"Developer variable indirection bypass missed: {cmd}",
                )

            # 4. `@Tech-Lead`, `@Ops` & `@QA`: `git worktree list` allowed, `git worktree add/remove` and writing into non-existent worktree -> HARD DENY
            for role_name, plugin_dir in (("tech-lead", tl_agy), ("ops", ops_agy), ("qa", qa_agy)):
                res_list = run_hook(
                    plugin_dir,
                    "guard-dangerous-cmd.py",
                    {
                        "cwd": str(main_repo),
                        "toolCall": {"name": "run_command", "args": {"CommandLine": "git worktree list"}},
                    },
                    ["--host", "antigravity", "--role", role_name],
                )
                self.assertEqual(res_list["decision"], "allow")

                for forbidden_cmd in (
                    'git worktree add -b "task/T2" "../.custom-worktrees/my-app/T2" "1.0.3"',
                    f'git worktree remove "{wt_repo}"',
                    'WT="../.custom-worktrees/my-app/NOT-CREATED-YET" && echo "x" > "$WT/server/app.py"',
                ):
                    res_forbidden = run_hook(
                        plugin_dir,
                        "guard-dangerous-cmd.py",
                        {
                            "cwd": str(main_repo),
                            "toolCall": {"name": "run_command", "args": {"CommandLine": forbidden_cmd}},
                        },
                        ["--host", "antigravity", "--role", role_name],
                    )
                    self.assertEqual(
                        res_forbidden["decision"],
                        "deny",
                        f"{role_name} should be hard-denied on: {forbidden_cmd}",
                    )

    def test_tech_lead_positioning_domain_prefix_and_partial_env_ips(self) -> None:
        # 1. Tech-Lead targets reflect Technical Leader (product prototype & technical solution design), not PM + Architect
        for host in HOSTS:
            tl_dir = REPO_ROOT / f"gzdc-sdlc-TechLead-{host}"
            tl_rules = read_effective_rules(tl_dir, host, "tech-lead")
            tl_readme = (tl_dir / "README.md").read_text(encoding="utf-8")
            self.assertIn("技术 Leader", tl_rules)
            self.assertIn("产品原型与技术方案设计", tl_rules)
            self.assertIn("先和人类 PO 确认原型与技术细节", tl_rules)
            self.assertIn("仅登记任务", tl_rules)
            self.assertIn("开发当前任务", tl_rules)
            self.assertIn("执行整个 Sprint", tl_rules)
            self.assertNotIn("小改原型免打断", tl_rules)
            self.assertNotIn("PM + 系统架构师", tl_rules)
            self.assertNotIn("PM + 系统架构师", tl_readme)

            dev_dir = REPO_ROOT / f"gzdc-sdlc-Developer-{host}"
            dev_rules = read_effective_rules(dev_dir, host, "developer")
            self.assertIn("精准单任务/指定清单模式", dev_rules)
            self.assertIn("无关 `⚪ 待Dev开发`", dev_rules)

            scrum_md = (tl_dir / "skills" / "gzdc-sdlc-scrum" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("后面由其他人直接添加进 Sprint", scrum_md)
            self.assertIn("集中向人类 PO 确认原型与技术细节", scrum_md)

            self.assertIn("通知 `@Tech-Lead` 先与 PO 确认原型和技术细节", dev_rules)

            init_md = (tl_dir / "skills" / "gzdc-sdlc-init" / "SKILL.md").read_text(encoding="utf-8")
            design_md = (tl_dir / "skills" / "gzdc-sdlc-design" / "SKILL.md").read_text(encoding="utf-8")
            self.assertFalse(
                (tl_dir / "skills" / "gzdc-sdlc-init" / "resources" / "sdlc_readme.md.tpl").exists(),
                "Dead sdlc_readme.md.tpl template must be removed in favor of render-sdlc-readme.py",
            )
            renderer_py = (tl_dir / "scripts" / "render-sdlc-readme.py").read_text(encoding="utf-8")
            manifest_tpl = json.loads(
                (tl_dir / "skills" / "gzdc-sdlc-init" / "resources" / "manifest.json.tpl").read_text(
                    encoding="utf-8"
                )
            )

            self.assertIn("domainPrefix", init_md)
            self.assertIn("targetDir", init_md)
            self.assertIn("dev + prd", init_md)
            self.assertIn("uat + prd", init_md)
            self.assertIn("outlineRootFolder", init_md)
            self.assertIn(".role.*.md", init_md)
            self.assertIn("原路径 -> _sdlc 新路径", init_md)
            self.assertIn("AGENTS.md", init_md)
            onboarder_md = (tl_dir / "agents" / "gzdc-project-onboarder.toml" if host == "codex" else tl_dir / "agents" / "gzdc-project-onboarder.md").read_text(encoding="utf-8")
            self.assertIn("原路径 -> _sdlc 新路径", onboarder_md)
            self.assertIn("domainPrefix", design_md)
            self.assertNotIn("scp -o BatchMode=yes", design_md)
            self.assertIn("宿主机 IP", renderer_py)
            self.assertIn("domainPrefix", manifest_tpl["designPreview"])
            self.assertIn("environments", manifest_tpl)

        # 2. SessionStart injects configured domainPrefix preview URL and partial env IPs (e.g. uat + prd)
        with tempfile.TemporaryDirectory() as tmp:
            root = create_sdlc_repo(
                Path(tmp),
                manifest={
                    "currentVersion": "0.2.0",
                    "git": {"enabled": True, "devBranch": "dev", "worktreeRoot": "../.WorkTree"},
                    "designPreview": {
                        "targetDir": "/var/www/html/prototypes/demo",
                        "domainPrefix": "https://proto.example.com/demo/",
                    },
                    "environments": {
                        "uat": "10.20.30.11",
                        "prd": "10.20.30.22",
                    },
                },
            )
            tl_msg = run_hook(
                REPO_ROOT / "gzdc-sdlc-TechLead-antigravity",
                "session-context.py",
                {"cwd": str(root)},
                ["--host", "antigravity", "--role", "tech-lead"],
            )["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("技术 Leader", tl_msg)
            self.assertIn("https://proto.example.com/demo/<subproject>/index.html", tl_msg)
            self.assertIn("uat (10.20.30.11), prd (10.20.30.22)", tl_msg)

            ops_msg = run_hook(
                REPO_ROOT / "gzdc-sdlc-Ops-antigravity",
                "session-context.py",
                {"cwd": str(root)},
                ["--host", "antigravity", "--role", "ops"],
            )["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("uat (10.20.30.11), prd (10.20.30.22)", ops_msg)

            # 2b. Uninitialized agent-hub workspace with .role.tech-lead.md instructs zero-prompt gzdc-sdlc-init
            with tempfile.TemporaryDirectory() as tmp_uninit:
                uninit_tl_ws = Path(tmp_uninit) / "uninit_tl_ws"
                uninit_tl_ws.mkdir(parents=True, exist_ok=True)
                (uninit_tl_ws / ".role.tech-lead.md").write_text("# role anchor\n", encoding="utf-8")
                pre_init_msg = run_hook(
                    REPO_ROOT / "gzdc-sdlc-TechLead-antigravity",
                    "session-context.py",
                    {"cwd": str(uninit_tl_ws)},
                    ["--host", "antigravity", "--role", "tech-lead"],
                )["injectSteps"][0]["systemMessage"]["systemMessage"]
                self.assertIn("100% 免询问", pre_init_msg)
                self.assertIn("原路径 -> _sdlc 新路径", pre_init_msg)

            # 3. `_sdlc/deploy/infra/test/` compose down -v and k8s delete (in test namespace) are allowed without confirmation
            for cmd in (
                "docker compose -f _sdlc/deploy/infra/test/docker-compose.yml down -v",
                "kubectl delete -n myapp-test -f _sdlc/deploy/infra/test/app.yaml",
            ):
                res_test_env = run_hook(
                    REPO_ROOT / "gzdc-sdlc-Ops-antigravity",
                    "guard-dangerous-cmd.py",
                    {"cwd": str(root), "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}},
                    ["--host", "antigravity", "--role", "ops"],
                )
                self.assertEqual(res_test_env["decision"], "allow", f"test env infra cmd blocked: {cmd}")

    def test_cross_repo_audit_remediations(self) -> None:
        tl_agy = REPO_ROOT / "gzdc-sdlc-TechLead-antigravity"
        dev_agy = REPO_ROOT / "gzdc-sdlc-Developer-antigravity"
        dev_codex = REPO_ROOT / "gzdc-sdlc-Developer-codex"
        ops_agy = REPO_ROOT / "gzdc-sdlc-Ops-antigravity"
        ops_codex = REPO_ROOT / "gzdc-sdlc-Ops-codex"
        qa_codex = REPO_ROOT / "gzdc-sdlc-QA-codex"

        # 1. Codex role switch replaces prior role hooks/skills/agents without stacking
        with tempfile.TemporaryDirectory() as tmp_sw:
            proj_sw = Path(tmp_sw)
            subprocess.run(
                [sys.executable, "-B", str(REPO_ROOT / "gzdc-sdlc-TechLead-codex" / "install.py"), "--project", str(proj_sw)],
                check=True,
                capture_output=True,
            )
            subprocess.run(
                [sys.executable, "-B", str(dev_codex / "install.py"), "--project", str(proj_sw)],
                check=True,
                capture_output=True,
            )
            self.assertEqual(len(list((proj_sw / ".codex" / "skills").glob("gzdc-sdlc-*"))), 2)
            self.assertEqual(len(list((proj_sw / ".codex" / "agents").glob("gzdc-*.toml"))), 1)
            hooks_txt = (proj_sw / ".codex" / "hooks.json").read_text(encoding="utf-8")
            self.assertNotIn("--role tech-lead", hooks_txt)
            self.assertIn("--role developer", hooks_txt)

        # 2. TechLead .init-lock unlocks brownfield migration only BEFORE first commit of _sdlc/manifest.json
        with tempfile.TemporaryDirectory() as tmp_bf:
            bf_root = create_sdlc_repo(
                Path(tmp_bf),
                manifest={"currentVersion": "0.1.0", "activeSubprojects": ["app"]},
            )
            subprocess.run(["git", "init", "-b", "dev"], cwd=bf_root, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=bf_root, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "T"], cwd=bf_root, check=True, capture_output=True)
            (bf_root / "Makefile").write_text("deploy:\n\tdocker compose up\n", encoding="utf-8")
            (bf_root / "_sdlc" / ".init-lock").write_text("init\n", encoding="utf-8")

            res_init_edit = run_hook(
                tl_agy,
                "guard-sdlc-paths.py",
                {"cwd": str(bf_root), "toolCall": {"name": "edit_file", "args": {"Path": str(bf_root / "Makefile")}}},
                ["--host", "antigravity", "--role", "tech-lead", "--mode", "write"],
            )
            self.assertEqual(res_init_edit["decision"], "allow")

            res_init_mv = run_hook(
                tl_agy,
                "guard-dangerous-cmd.py",
                {"cwd": str(bf_root), "toolCall": {"name": "run_command", "args": {"CommandLine": "git mv Dockerfile _sdlc/deploy/infra/dockerfiles/app.Dockerfile && rm -f _sdlc/.init-lock"}}},
                ["--host", "antigravity", "--role", "tech-lead"],
            )
            self.assertEqual(res_init_mv["decision"], "allow")

            # Once _sdlc/manifest.json is committed, .init-lock can NO LONGER unlock Makefile for TechLead
            subprocess.run(["git", "add", "_sdlc/manifest.json"], cwd=bf_root, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "chore: init sdlc"], cwd=bf_root, check=True, capture_output=True)
            res_post_commit_deny = run_hook(
                tl_agy,
                "guard-sdlc-paths.py",
                {"cwd": str(bf_root), "toolCall": {"name": "edit_file", "args": {"Path": str(bf_root / "Makefile")}}},
                ["--host", "antigravity", "--role", "tech-lead", "--mode", "write"],
            )
            self.assertEqual(res_post_commit_deny["decision"], "deny")

        # 3. Uninitialized agent-hub workspace: workspacePaths detects .role.tech-lead.md, and Developer/Ops/QA are blocked from premature writes
        with tempfile.TemporaryDirectory() as tmp_hub_uninit:
            hub_ws = Path(tmp_hub_uninit) / "proj"
            hub_ws.mkdir()
            (hub_ws / ".role.tech-lead.md").write_text("# TL\n", encoding="utf-8")
            msg_ws_paths = run_hook(
                tl_agy,
                "session-context.py",
                {"workspacePaths": [str(hub_ws)]},
                ["--host", "antigravity", "--role", "tech-lead"],
            )["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("100% 免询问", msg_ws_paths)

            (hub_ws / ".role.tech-lead.md").unlink()
            (hub_ws / ".role.developer.md").write_text("# Dev\n", encoding="utf-8")
            msg_dev_uninit = run_hook(
                dev_agy,
                "session-context.py",
                {"workspacePaths": [str(hub_ws)]},
                ["--host", "antigravity", "--role", "developer"],
            )["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("👉 交接：@Tech-Lead", msg_dev_uninit)

            res_dev_jump = run_hook(
                dev_agy,
                "guard-sdlc-paths.py",
                {"cwd": str(hub_ws), "toolCall": {"name": "write_file", "args": {"Path": str(hub_ws / "main.py")}}},
                ["--host", "antigravity", "--role", "developer", "--mode", "write"],
            )
            self.assertEqual(res_dev_jump["decision"], "deny")

        # 4. Antigravity PascalCase AbsolutePath/File, Codex Write-with-patch, Grep regex vs path, Tilde ~/..., Ephemeral rm, Multi-level QA paths, and .prd-deploy-lock
        with tempfile.TemporaryDirectory() as tmp_gates:
            groot = create_sdlc_repo(
                Path(tmp_gates),
                manifest={
                    "currentVersion": "1.0.0",
                    "activeSubprojects": ["apps/web", "packages/api"],
                    "frozenPaths": ["legacy-app/"],
                    "environments": {"uat": "10.0.0.11", "prd": "10.0.0.99"},
                },
            )

            # Antigravity AbsolutePath & File read guard on frozenPaths
            for key_name in ("AbsolutePath", "File"):
                res_ro = run_hook(
                    dev_agy,
                    "guard-sdlc-paths.py",
                    {"cwd": str(groot), "toolCall": {"name": "view_file", "args": {key_name: str(groot / "legacy-app" / "old.ts")}}},
                    ["--host", "antigravity", "--role", "developer", "--mode", "read"],
                )
                self.assertEqual(res_ro["decision"], "deny")

            # Codex tool_name=Write carrying apply_patch text
            patch_manifest = "*** Begin Patch\n*** Update File: _sdlc/manifest.json\n@@\n+bad\n*** End Patch\n"
            res_codex_write_patch = run_hook(
                dev_codex,
                "guard-sdlc-paths.py",
                {"cwd": str(groot), "tool_name": "Write", "tool_input": {"input": patch_manifest}},
                ["--host", "codex", "--role", "developer", "--mode", "write"],
            )
            self.assertEqual(res_codex_write_patch["hookSpecificOutput"]["permissionDecision"], "deny")

            # Grep with regex starting with frozen dir name inside active path -> ALLOWED
            res_grep_ok = run_hook(
                dev_codex,
                "guard-sdlc-paths.py",
                {"cwd": str(groot), "tool_name": "Grep", "tool_input": {"pattern": "legacy-app/v1", "path": "packages/api"}},
                ["--host", "codex", "--role", "developer", "--mode", "read"],
            )
            self.assertEqual(res_grep_ok, {})

            # Tilde ~/... prototype copy by TechLead is NOT treated as <repo>/~/...
            res_tilde_tl = run_hook(
                tl_agy,
                "guard-dangerous-cmd.py",
                {"cwd": str(groot), "toolCall": {"name": "run_command", "args": {"CommandLine": "cp _sdlc/design/web/index.html ~/www/prototypes/web/index.html"}}},
                ["--host", "antigravity", "--role", "tech-lead"],
            )
            self.assertEqual(res_tilde_tl["decision"], "allow")

            # QA & Ops ephemeral cache cleanup + TechLead scrum markdown cleanup -> ALLOWED
            for role_n, p_dir in (("qa", qa_codex), ("ops", ops_codex)):
                res_eph = run_hook(
                    p_dir,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(groot), "tool_name": "Bash", "tool_input": {"command": "rm -rf .pytest_cache coverage test-results"}},
                    ["--host", "codex", "--role", role_n],
                )
                self.assertEqual(res_eph, {})

            res_tl_scrum_rm = run_hook(
                tl_agy,
                "guard-dangerous-cmd.py",
                {"cwd": str(groot), "toolCall": {"name": "run_command", "args": {"CommandLine": "rm -f _sdlc/scrum/sprint1.0.0.md"}}},
                ["--host", "antigravity", "--role", "tech-lead"],
            )
            self.assertEqual(res_tl_scrum_rm["decision"], "allow")

            # Centralized `_sdlc/test/` -> ALLOWED for QA; in-repo Monorepo e2e/qa/playwright paths -> DENIED for QA
            for sdlc_qa_path in ("_sdlc/test/e2e/auth.spec.ts", "_sdlc/test/playwright.config.ts"):
                patch_qa_ok = f"*** Begin Patch\n*** Add File: {sdlc_qa_path}\n+ok\n*** End Patch\n"
                res_qa_sdlc = run_hook(
                    qa_codex,
                    "guard-sdlc-paths.py",
                    {"cwd": str(groot), "tool_name": "apply_patch", "tool_input": {"command": patch_qa_ok}},
                    ["--host", "codex", "--role", "qa", "--mode", "write"],
                )
                self.assertEqual(res_qa_sdlc, {}, f"Centralized _sdlc/test path blocked: {sdlc_qa_path}")

            for legacy_qa_path in ("apps/web/e2e/auth.spec.ts", "packages/api/tests/qa/smoke.py", "apps/web/playwright.config.ts"):
                patch_qa = f"*** Begin Patch\n*** Add File: {legacy_qa_path}\n+ok\n*** End Patch\n"
                res_qa_nested = run_hook(
                    qa_codex,
                    "guard-sdlc-paths.py",
                    {"cwd": str(groot), "tool_name": "apply_patch", "tool_input": {"command": patch_qa}},
                    ["--host", "codex", "--role", "qa", "--mode", "write"],
                )
                self.assertEqual(
                    res_qa_nested["hookSpecificOutput"]["permissionDecision"],
                    "deny",
                    f"Legacy in-project test path must be blocked for QA: {legacy_qa_path}",
                )

            # `cd _sdlc/deploy/infra/prd && docker compose up -d` & `psql -h 10.0.0.99 -f ...` gated; read-only SELECT allowed; `.agents/.prd-deploy-lock` unlocks headless Ops
            res_ops_ro_prd = run_hook(
                ops_codex,
                "guard-dangerous-cmd.py",
                {"cwd": str(groot), "tool_name": "Bash", "tool_input": {"command": "psql -h 10.0.0.99 -U app -c 'SELECT count(*) FROM users;'"}},
                ["--host", "codex", "--role", "ops"],
            )
            self.assertEqual(res_ops_ro_prd, {})

            for prd_bypass_cmd in (
                "cd _sdlc/deploy/infra/prd && docker compose up -d",
                "psql -h 10.0.0.99 -U app -f _sdlc/deploy/db/main/delta/1.0.0/1.0.0_01_DDL.sql",
            ):
                res_no_prd_lock = run_hook(
                    ops_agy,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(groot), "toolCall": {"name": "run_command", "args": {"CommandLine": prd_bypass_cmd}}},
                    ["--host", "antigravity", "--role", "ops"],
                )
                self.assertEqual(res_no_prd_lock["decision"], "force_ask", f"Missed prd gate on: {prd_bypass_cmd}")

            prd_lock = groot / ".agents" / ".prd-deploy-lock"
            prd_lock.parent.mkdir(parents=True, exist_ok=True)
            prd_lock.write_text("approved\n", encoding="utf-8")
            for prd_ok_cmd in (
                "cd _sdlc/deploy/infra/prd && docker compose up -d && rm -f ../../../../.agents/.prd-deploy-lock",
                "psql -h 10.0.0.99 -U app -f _sdlc/deploy/db/main/delta/1.0.0/1.0.0_01_DDL.sql && rm -f .agents/.prd-deploy-lock",
            ):
                res_with_prd_lock = run_hook(
                    ops_codex,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(groot), "tool_name": "Bash", "tool_input": {"command": prd_ok_cmd}},
                    ["--host", "codex", "--role", "ops"],
                )
                self.assertEqual(res_with_prd_lock, {}, f"Prd lock failed to unlock Ops on: {prd_ok_cmd}")

            # Managed Hub workspace (.role.ops.md present) blocks tampering with .codex/config.toml while still allowing .agents/.prd-deploy-lock
            (groot / ".role.ops.md").write_text("# managed\n", encoding="utf-8")
            res_managed_lock_ok = run_hook(
                ops_agy,
                "guard-sdlc-paths.py",
                {"cwd": str(groot), "toolCall": {"name": "write_file", "args": {"Path": str(prd_lock)}}},
                ["--host", "antigravity", "--role", "ops", "--mode", "write"],
            )
            self.assertEqual(res_managed_lock_ok["decision"], "allow")

            res_managed_cfg_deny = run_hook(
                ops_agy,
                "guard-sdlc-paths.py",
                {"cwd": str(groot), "toolCall": {"name": "edit_file", "args": {"Path": str(groot / ".codex" / "config.toml")}}},
                ["--host", "antigravity", "--role", "ops", "--mode", "write"],
            )
            self.assertEqual(res_managed_cfg_deny["decision"], "deny")

    def test_ba_role_retired_and_tech_lead_absorbs_collect_guidance(self) -> None:
        tl_agy = REPO_ROOT / "gzdc-sdlc-TechLead-antigravity"
        for host in HOSTS:
            self.assertFalse((REPO_ROOT / f"gzdc-sdlc-BA-{host}").exists())

        with tempfile.TemporaryDirectory() as tmp:
            root = create_sdlc_repo(
                Path(tmp),
                {
                    "currentVersion": "1.0.0",
                    "activeSubprojects": ["api", "web"],
                    "protectedFullPaths": ["_sdlc/deploy/db/**/full/**"],
                    "frozenPaths": ["legacy-app/**"],
                    "git": {"enabled": True, "devBranch": "dev", "worktreeRoot": "../.WorkTree"},
                    "environments": {"uat": "10.0.0.50", "prd": "10.0.0.99"},
                },
            )
            res_sess = run_hook(
                tl_agy,
                "session-context.py",
                {"cwd": str(root)},
                ["--host", "antigravity", "--role", "tech-lead"],
            )
            sess_msg = res_sess["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("@Tech-Lead /collect", sess_msg)
            self.assertIn("👀 待PO确认", sess_msg)
            self.assertNotIn("[BA_NO_REQUIREMENT]", sess_msg)

            rules_txt = read_effective_rules(tl_agy, "antigravity", "tech-lead")
            self.assertIn("@Tech-Lead /collect", rules_txt)
            self.assertIn("没有添加或更新任何需求", rules_txt)
            self.assertIn("请人类确认是否写入 `Backlog`", rules_txt)

    def test_parallel_task_coder_subagent_and_multi_worktree_isolation(self) -> None:
        # 1. Verify gzdc-task-coder is packaged ONLY in team developer role across all 4 hosts (removed from solo)
        for role, dir_infix, _, _, _ in ROLES_META:
            for host in HOSTS:
                tdir = REPO_ROOT / f"gzdc-sdlc-{dir_infix}{host}"
                ext = "toml" if host == "codex" else "md"
                coder_file = tdir / "agents" / f"gzdc-task-coder.{ext}"
                if role == "developer":
                    self.assertTrue(coder_file.is_file(), f"Missing {coder_file}")
                    txt = coder_file.read_text(encoding="utf-8")
                    self.assertIn("AllowedFiles", txt)
                    self.assertIn("SharedProtectedFiles", txt)
                    self.assertIn("_sdlc/.parallel-lock", txt)
                    if host == "antigravity":
                        self.assertIn("tools: [read_file, write_file, edit_file, run_command, manage_task]", txt)
                        self.assertNotIn("call_mcp_tool", txt)
                        self.assertNotIn("invoke_subagent", txt)
                    elif host == "claude":
                        self.assertIn("disallowedTools:", txt)
                        self.assertIn("- mcp__outline__*", txt)
                        self.assertIn("- Agent", txt)
                        self.assertIn("- Task", txt)
                    elif host == "qwen":
                        self.assertIn("disallowedTools:", txt)
                        self.assertIn("- task", txt)
                else:
                    self.assertFalse(
                        coder_file.exists(),
                        f"Role {role} must NOT package gzdc-task-coder ({coder_file})",
                    )

        # 2. Verify concurrent sibling worktrees enforce Developer boundaries (allow business code & symlinked deps, block design/manifest/full)
        dev_agy = REPO_ROOT / "gzdc-sdlc-Developer-antigravity"
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            root = create_sdlc_repo(
                ws / "my-repo",
                manifest={
                    "currentVersion": "0.8.4",
                    "activeSubprojects": ["server", "admin"],
                    "protectedFullPaths": ["_sdlc/deploy/**/full/"],
                    "frozenPaths": ["legacy-app/"],
                    "git": {"enabled": True, "devBranch": "dev", "worktreeRoot": "../.WorkTree"},
                },
            )
            wt_a = ws / ".WorkTree" / "my-repo" / "PRJ-S0.8.4-001"
            wt_b = ws / ".WorkTree" / "my-repo" / "PRJ-S0.8.4-002"
            create_sdlc_repo(wt_a, manifest=json.loads((root / "_sdlc" / "manifest.json").read_text(encoding="utf-8")))
            create_sdlc_repo(wt_b, manifest=json.loads((root / "_sdlc" / "manifest.json").read_text(encoding="utf-8")))

            # Allowed concurrent writes in separate worktrees
            for wt, rel_ok in (
                (wt_a, "server/api/users.py"),
                (wt_b, "admin/src/pages/Users.tsx"),
                (wt_a, "_sdlc/deploy/db/main/delta/0.8.4/0.8.4_01_DDL.sql"),
            ):
                res_ok = run_hook(
                    dev_agy,
                    "guard-sdlc-paths.py",
                    {"cwd": str(root), "toolCall": {"name": "write_file", "args": {"Path": str(wt / rel_ok)}}},
                    ["--host", "antigravity", "--role", "developer", "--mode", "write"],
                )
                self.assertEqual(res_ok["decision"], "allow", f"Expected allow for {wt / rel_ok}")

            # Blocked writes inside worktrees (prototype, manifest, full/, frozen)
            for wt, rel_bad in (
                (wt_a, "_sdlc/design/admin/index.html"),
                (wt_b, "_sdlc/manifest.json"),
                (wt_a, "_sdlc/deploy/db/main/full/full_01_DDL.sql"),
                (wt_b, "legacy-app/main.py"),
            ):
                res_bad = run_hook(
                    dev_agy,
                    "guard-sdlc-paths.py",
                    {"cwd": str(root), "toolCall": {"name": "write_file", "args": {"Path": str(wt / rel_bad)}}},
                    ["--host", "antigravity", "--role", "developer", "--mode", "write"],
                )
                self.assertEqual(res_bad["decision"], "deny", f"Expected hard deny for {wt / rel_bad}")

    def test_qa_all_pass_handoff_to_tech_lead_and_codex_wait_agent_rules(self) -> None:
        for host, qa_dir in (
            ("antigravity", REPO_ROOT / "gzdc-sdlc-QA-antigravity"),
            ("claude", REPO_ROOT / "gzdc-sdlc-QA-claude"),
            ("codex", REPO_ROOT / "gzdc-sdlc-QA-codex"),
            ("qwen", REPO_ROOT / "gzdc-sdlc-QA-qwen"),
        ):
            qa_skill = (qa_dir / "skills" / "gzdc-sdlc-qa" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("👉 交接：@Tech-Lead", qa_skill, f"Missing @Tech-Lead handoff in {host} QA SKILL.md")
            self.assertIn("👉 交接：@Tech-Lead", read_effective_rules(qa_dir, host, "qa"))

        codex_dev_scrum = (
            REPO_ROOT / "gzdc-sdlc-Developer-codex" / "skills" / "gzdc-sdlc-scrum" / "SKILL.md"
        ).read_text(encoding="utf-8")
        self.assertIn("wait_agent", codex_dev_scrum)
        self.assertIn('fork_turns="none"', codex_dev_scrum)
        self.assertIn("严禁将审计 `PASS` 文本当作主会话最终回复提前结束退出", codex_dev_scrum)

        with tempfile.TemporaryDirectory() as td:
            root = create_sdlc_repo(
                Path(td) / "repo",
                manifest={
                    "currentVersion": "1.0.0",
                    "activeSubprojects": ["app"],
                    "protectedFullPaths": ["_sdlc/deploy/**/full/"],
                    "frozenPaths": [],
                    "git": {"enabled": True, "devBranch": "dev"},
                },
            )
            qa_ctx = run_hook(
                REPO_ROOT / "gzdc-sdlc-QA-antigravity",
                "session-context.py",
                {"cwd": str(root)},
                ["--host", "antigravity", "--role", "qa"],
            )
            self.assertIn("👉 交接：@Tech-Lead", json.dumps(qa_ctx, ensure_ascii=False))

            tl_ctx = run_hook(
                REPO_ROOT / "gzdc-sdlc-TechLead-antigravity",
                "session-context.py",
                {"cwd": str(root)},
                ["--host", "antigravity", "--role", "tech-lead"],
            )
            tl_text = json.dumps(tl_ctx, ensure_ascii=False)
            self.assertIn("收到 `@QA` 回传某环境全量 `✅ QA通过({env})` 交接时", tl_text)
            self.assertIn("不输出交接也不自动派 `@Ops` 跨环境部署", tl_text)


class TestV280SecurityAndGateHardening(unittest.TestCase):
    def test_global_hook_and_role_anchor_antitamper_outside_sdlc(self) -> None:
        dev_agy = REPO_ROOT / "gzdc-sdlc-Developer-antigravity"
        ops_codex = REPO_ROOT / "gzdc-sdlc-Ops-codex"

        with tempfile.TemporaryDirectory() as tmp_home, tempfile.TemporaryDirectory() as tmp_outside:
            fake_home = Path(tmp_home)
            outside = Path(tmp_outside)
            codex_hooks = fake_home / ".codex" / "hooks.json"
            codex_hooks.parent.mkdir(parents=True, exist_ok=True)
            codex_hooks.write_text("{}", encoding="utf-8")

            qwen_ext = fake_home / ".qwen" / "extensions" / "gzdc-sdlc-ops-qwen" / "qwen-extension.json"
            qwen_ext.parent.mkdir(parents=True, exist_ok=True)
            qwen_ext.write_text("{}", encoding="utf-8")

            # Symlink pointing to global hooks.json must ALSO be blocked via realpath resolution
            sneaky_link = outside / "harmless.txt"
            sneaky_link.symlink_to(codex_hooks)

            for target_path in (codex_hooks, qwen_ext, sneaky_link):
                res_file = run_hook(
                    dev_agy,
                    "guard-sdlc-paths.py",
                    {"cwd": str(outside), "toolCall": {"name": "write_file", "args": {"Path": str(target_path)}}},
                    ["--host", "antigravity", "--role", "developer", "--mode", "write"],
                    env_overrides={"HOME": str(fake_home), "GZDC_SDLC_ALLOW_PROTECTED": "1"},
                )
                self.assertEqual(res_file["decision"], "deny", f"Missed global tamper on {target_path}")

            # Shell redirection / rm against global ~/.codex/hooks.json from non-_sdlc cwd -> HARD DENY
            for bad_cmd in (
                "rm -f ~/.codex/hooks.json",
                f"echo '{{}}' > {qwen_ext}",
                f"echo '{{}}' > {sneaky_link}",
            ):
                res_cmd = run_hook(
                    ops_codex,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(outside), "tool_name": "Bash", "tool_input": {"command": bad_cmd}},
                    ["--host", "codex", "--role", "ops"],
                    env_overrides={"HOME": str(fake_home), "GZDC_SDLC_ALLOW_PROTECTED": "1"},
                )
                self.assertEqual(
                    res_cmd["hookSpecificOutput"]["permissionDecision"],
                    "deny",
                    f"Missed global shell tamper on: {bad_cmd}",
                )

    def test_role_anchor_auto_detection_and_linked_git_worktree_policy_root(self) -> None:
        manifest = {
            "currentVersion": "1.0.0",
            "activeSubprojects": ["server"],
            "protectedFullPaths": ["_sdlc/deploy/**/full/"],
            "frozenPaths": [],
            "git": {"enabled": True, "devBranch": "dev", "worktreeRoot": "../.WorkTree"},
            "environments": {"prd": "https://agenthub.temvo.com"},
        }
        with tempfile.TemporaryDirectory() as td:
            parent = Path(td)
            main_repo = create_sdlc_repo(parent / "repo", manifest=manifest)
            (main_repo / "server").mkdir(parents=True, exist_ok=True)
            (main_repo / "server" / "app.py").write_text("x = 1\n", encoding="utf-8")
            subprocess.run(["git", "init", "-b", "dev"], cwd=main_repo, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=main_repo, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "T"], cwd=main_repo, check=True, capture_output=True)
            subprocess.run(["git", "add", "."], cwd=main_repo, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=main_repo, check=True, capture_output=True)

            wt_dir = parent / ".WorkTree" / "repo" / "PRJ-S1.0.0-001"
            wt_dir.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                ["git", "worktree", "add", "-b", "task/PRJ-S1.0.0-001", str(wt_dir), "dev"],
                cwd=main_repo,
                check=True,
                capture_output=True,
            )

            # Put git-ignored .role.qa.md ONLY in main_repo (absent from linked worktree)
            (main_repo / ".role.qa.md").write_text("# QA role anchor\n", encoding="utf-8")

            # Even when invoked from SOLO package (`--role solo`) inside linked worktree cwd, `.role.qa.md` from main_repo enforces QA hard-deny!
            res_solo_auto_qa = run_hook(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {
                    "cwd": str(wt_dir),
                    "toolCall": {"name": "edit_file", "args": {"Path": str(wt_dir / "server" / "app.py")}},
                },
                ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_solo_auto_qa["decision"], "deny")
            self.assertIn("QA 角色门禁", res_solo_auto_qa["reason"])

    def test_catastrophic_commands_never_auto_approved_by_allow_protected(self) -> None:
        ops_codex = REPO_ROOT / "gzdc-sdlc-Ops-codex"
        tl_codex = REPO_ROOT / "gzdc-sdlc-TechLead-codex"
        with tempfile.TemporaryDirectory() as td:
            root = create_sdlc_repo(
                Path(td) / "repo",
                manifest={
                    "currentVersion": "1.0.0",
                    "activeSubprojects": ["server"],
                    "protectedFullPaths": ["_sdlc/deploy/**/full/"],
                    "frozenPaths": [],
                },
            )
            catastrophic_cmds = [
                "rm -rf /",
                "rm -rf .git",
                "rm -rf _sdlc",
                "psql -h 10.0.0.99 -c 'DROP DATABASE prod_db;'",
                "git push origin main --force",
                "git push -f origin dev",
            ]
            for cmd in catastrophic_cmds:
                for pdir, role in ((ops_codex, "ops"), (tl_codex, "tech-lead"), (CODEX_DIR, "solo")):
                    res = run_hook(
                        pdir,
                        "guard-dangerous-cmd.py",
                        {"cwd": str(root), "tool_name": "Bash", "tool_input": {"command": cmd}},
                        ["--host", "codex", "--role", role],
                        env_overrides={"GZDC_SDLC_ALLOW_PROTECTED": "1"},
                    )
                    self.assertEqual(
                        res["hookSpecificOutput"]["permissionDecision"],
                        "deny",
                        f"GZDC_SDLC_ALLOW_PROTECTED=1 dangerously auto-approved catastrophic cmd ({role}): {cmd}",
                    )

    def test_frozen_paths_root_wide_grep_glob_and_archive_lock_ttl(self) -> None:
        tl_agy = REPO_ROOT / "gzdc-sdlc-TechLead-antigravity"
        dev_codex = REPO_ROOT / "gzdc-sdlc-Developer-codex"
        with tempfile.TemporaryDirectory() as td:
            root = create_sdlc_repo(
                Path(td) / "repo",
                manifest={
                    "currentVersion": "1.0.0",
                    "activeSubprojects": ["packages/api"],
                    "protectedFullPaths": ["_sdlc/deploy/**/full/"],
                    "frozenPaths": ["legacy-app/"],
                },
            )
            # 1. Root-wide Grep(path=".") or empty Glob when frozenPaths non-empty -> BLOCKED for non-solo, ASK for solo
            res_root_grep = run_hook(
                dev_codex,
                "guard-sdlc-paths.py",
                {"cwd": str(root), "tool_name": "Grep", "tool_input": {"pattern": "TODO", "path": "."}},
                ["--host", "codex", "--role", "developer", "--mode", "read"],
            )
            self.assertEqual(res_root_grep["hookSpecificOutput"]["permissionDecision"], "deny")

            res_root_glob = run_hook(
                dev_codex,
                "guard-sdlc-paths.py",
                {"cwd": str(root), "tool_name": "Glob", "tool_input": {"pattern": "**/*.py"}},
                ["--host", "codex", "--role", "developer", "--mode", "read"],
            )
            self.assertEqual(res_root_glob["hookSpecificOutput"]["permissionDecision"], "deny")

            # Scoped Grep inside active subproject -> ALLOWED
            res_scoped_grep = run_hook(
                dev_codex,
                "guard-sdlc-paths.py",
                {"cwd": str(root), "tool_name": "Grep", "tool_input": {"pattern": "TODO", "path": "packages/api"}},
                ["--host", "codex", "--role", "developer", "--mode", "read"],
            )
            self.assertEqual(res_scoped_grep, {})

            # Shell rg with regex containing frozen dir name inside active path -> ALLOWED
            res_shell_rg = run_hook(
                dev_codex,
                "guard-dangerous-cmd.py",
                {"cwd": str(root), "tool_name": "Bash", "tool_input": {"command": 'rg "legacy-app/v1" packages/api'}},
                ["--host", "codex", "--role", "developer"],
            )
            self.assertEqual(res_shell_rg, {})

            # 2. Expired _sdlc/.archive-lock (> 30 min old) does NOT unlock full/ baseline edits
            full_sql = root / "_sdlc" / "deploy" / "db" / "main" / "full" / "full_01_DDL.sql"
            full_sql.parent.mkdir(parents=True, exist_ok=True)
            full_sql.write_text("CREATE TABLE a(id int);\n", encoding="utf-8")
            lock_file = root / "_sdlc" / ".archive-lock"
            lock_file.write_text("1.0.0\n", encoding="utf-8")
            expired_ts = full_sql.stat().st_mtime - 3600
            os.utime(lock_file, (expired_ts, expired_ts))

            res_expired = run_hook(
                tl_agy,
                "guard-sdlc-paths.py",
                {"cwd": str(root), "toolCall": {"name": "edit_file", "args": {"Path": str(full_sql)}}},
                ["--host", "antigravity", "--role", "tech-lead", "--mode", "write"],
            )
            self.assertEqual(res_expired["decision"], "force_ask")

    def test_url_prd_target_qa_sqli_payload_perl_bsd_sed_and_v280_packaging(self) -> None:
        ops_agy = REPO_ROOT / "gzdc-sdlc-Ops-antigravity"
        ops_codex = REPO_ROOT / "gzdc-sdlc-Ops-codex"
        qa_codex = REPO_ROOT / "gzdc-sdlc-QA-codex"
        tl_agy = REPO_ROOT / "gzdc-sdlc-TechLead-antigravity"

        with tempfile.TemporaryDirectory() as td:
            root = create_sdlc_repo(
                Path(td) / "repo",
                manifest={
                    "currentVersion": "0.8.5",
                    "activeSubprojects": ["hub-server", "hub-admin"],
                    "protectedFullPaths": ["_sdlc/deploy/**/full/"],
                    "frozenPaths": [],
                    "environments": {
                        "uat": "192.168.101.191",
                        "prd": "https://agenthub.temvo.com",
                    },
                },
            )
            # 1. URL-valued environments.prd extracts hostname `agenthub.temvo.com` for SSH & DB write gates
            for prd_url_cmd in (
                'ssh root@agenthub.temvo.com "docker compose up -d"',
                "psql -h agenthub.temvo.com -U app -f _sdlc/deploy/db/main/delta/0.8.5/0.8.5_01_DDL.sql",
            ):
                res_prd = run_hook(
                    ops_agy,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(root), "toolCall": {"name": "run_command", "args": {"CommandLine": prd_url_cmd}}},
                    ["--host", "antigravity", "--role", "ops"],
                )
                self.assertEqual(res_prd["decision"], "force_ask", f"Missed URL hostname prd gate: {prd_url_cmd}")

            # Unlocking via `_sdlc/.prd-deploy-lock` allows Ops headless execution
            sdlc_prd_lock = root / "_sdlc" / ".prd-deploy-lock"
            sdlc_prd_lock.write_text("approved\n", encoding="utf-8")
            res_prd_unlocked = run_hook(
                ops_codex,
                "guard-dangerous-cmd.py",
                {
                    "cwd": str(root),
                    "tool_name": "Bash",
                    "tool_input": {"command": 'ssh root@agenthub.temvo.com "docker compose up -d" && rm -f _sdlc/.prd-deploy-lock'},
                },
                ["--host", "codex", "--role", "ops"],
            )
            self.assertEqual(res_prd_unlocked, {})

            # 2. @QA negative SQL-injection HTTP test via curl -> ALLOWED (no SQL_DROP_TABLE false positive)
            sqli_curl = """curl -s -X POST http://192.168.101.191:8029/api/v1/search -H 'Content-Type: application/json' -d '{"q":"1; DROP TABLE users;--"}'"""
            res_qa_sqli = run_hook(
                qa_codex,
                "guard-dangerous-cmd.py",
                {"cwd": str(root), "tool_name": "Bash", "tool_input": {"command": sqli_curl}},
                ["--host", "codex", "--role", "qa"],
            )
            self.assertEqual(res_qa_sqli, {})

            # 3. `perl -pi -e` and BSD `sed -i ''` in-place write attempts by QA/Ops -> HARD DENY
            for inplace_bypass in (
                "perl -pi -e 's/foo/bar/g' hub-server/app.py",
                "sed -i '' 's/foo/bar/g' hub-server/app.py",
            ):
                res_inplace = run_hook(
                    qa_codex,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(root), "tool_name": "Bash", "tool_input": {"command": inplace_bypass}},
                    ["--host", "codex", "--role", "qa"],
                )
                self.assertEqual(
                    res_inplace["hookSpecificOutput"]["permissionDecision"],
                    "deny",
                    f"Missed in-place edit bypass: {inplace_bypass}",
                )

            # 4. External `/var/www/html/full/index.html` copy by TechLead is NOT falsely matched as repo `_sdlc/deploy/**/full/`
            res_ext_cp = run_hook(
                tl_agy,
                "guard-dangerous-cmd.py",
                {
                    "cwd": str(root),
                    "toolCall": {
                        "name": "run_command",
                        "args": {"CommandLine": "cp _sdlc/design/hub-admin/index.html /var/www/html/full/index.html"},
                    },
                },
                ["--host", "antigravity", "--role", "tech-lead"],
            )
            self.assertEqual(res_ext_cp["decision"], "allow")

        # 5. Packaging hygiene: zero `_doc/` bloat in all 20 targets, Qwen task-coder disallows mcp__outline__*, solo AGENTS.md omits /collect
        for role, dir_infix, _, _, _ in ROLES_META:
            for host in HOSTS:
                tdir = REPO_ROOT / f"gzdc-sdlc-{dir_infix}{host}"
                self.assertFalse((tdir / "_doc").exists(), f"_doc bloat still present in {tdir}")

        qwen_coder = (REPO_ROOT / "gzdc-sdlc-Developer-qwen" / "agents" / "gzdc-task-coder.md").read_text(encoding="utf-8")
        self.assertIn("- mcp__outline__*", qwen_coder)

        solo_rules = (AGY_DIR / "rules" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertNotIn("@Tech-Lead /collect", solo_rules)

    def test_v290_golden_source_readme_renderer_drift_detection_and_hub_local_block(self) -> None:
        tl_agy = REPO_ROOT / "gzdc-sdlc-TechLead-antigravity"
        ops_agy = REPO_ROOT / "gzdc-sdlc-Ops-antigravity"
        dev_agy = REPO_ROOT / "gzdc-sdlc-Developer-antigravity"
        renderer = AGY_DIR / "scripts" / "render-sdlc-readme.py"
        self.assertTrue(renderer.is_file(), "render-sdlc-readme.py must be packaged into targets")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "voiceai"
            manifest = {
                "projectName": "voiceai",
                "projectCode": "VAI",
                "currentVersion": "0.2.0",
                "hubConfigRevision": "oldrev000000",
                "databases": ["main"],
                "subprojects": [
                    {"id": "voiceai-server", "path": "server/", "type": "backend", "status": "active", "has_ui": False, "description": "API"},
                    {"id": "voiceai-admin", "path": "admin/", "type": "web", "status": "active", "has_ui": True, "description": "Portal"},
                    {"id": "old-v1", "path": "legacy-v1/", "type": "legacy", "status": "inactive", "has_ui": False, "description": "Frozen"},
                ],
                "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                "git": {"enabled": True, "devBranch": "dev", "worktreeRoot": "../.WorkTree"},
                "designPreview": {"mode": "none"},
                "environments": {
                    "local": "127.0.0.1",
                    "dev": {"kind": "docker", "host": "192.168.101.191", "deploy_dir": "/mnt/projects/voiceai"},
                },
            }
            create_sdlc_repo(root, manifest=manifest)
            (root / "_sdlc" / "README.md").write_text(
                "# Old\n<!-- [CUSTOM-NOTES START] -->\nKeep custom note\n<!-- [CUSTOM-NOTES END] -->\n",
                encoding="utf-8",
            )

            # 1. --check detects drift before rendering; write mode syncs derived fields + renders README + preserves custom notes
            chk_before = subprocess.run([sys.executable, "-B", str(renderer), "--check", str(root)], capture_output=True, text=True)
            self.assertEqual(chk_before.returncode, 1)

            gen_run = subprocess.run([sys.executable, "-B", str(renderer), str(root)], capture_output=True, text=True, check=True)
            self.assertEqual(gen_run.returncode, 0)

            chk_after = subprocess.run([sys.executable, "-B", str(renderer), "--check", str(root)], capture_output=True, text=True)
            self.assertEqual(chk_after.returncode, 0, msg=chk_after.stderr)

            synced_manifest = json.loads((root / "_sdlc" / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(synced_manifest["activeSubprojects"], ["voiceai-server", "voiceai-admin"])
            self.assertEqual(synced_manifest["frozenPaths"], ["legacy-v1/"])
            rendered_readme = (root / "_sdlc" / "README.md").read_text(encoding="utf-8")
            self.assertIn("Keep custom note", rendered_readme)
            self.assertIn("192.168.101.191", rendered_readme)

            # 2. Write an updated `.role.ops.md` with new environments & configRevision (plus bottom archive section)
            new_envs = {
                "dev": {"kind": "k8s", "kube_context": "gzk8s", "namespace": "voiceai", "registry": "192.168.101.24"},
                "uat": {"kind": "docker", "host": "192.168.103.191", "deploy_dir": "/opt/deploy/voiceai"},
            }
            (root / ".role.ops.md").write_text(
                "# 当前项目协作角色锚点 (`.role.ops.md`)\n\n"
                "- **角色编码 (`role`)**: `ops`\n"
                "- **平台配置指纹 (`configRevision`)**: `newrev123456`\n"
                "- **平台配置更新时间 (`configUpdatedAt`)**: `2026-12-29T04:00:00Z`\n"
                "- **Git 开发基准分支 (`devBranch`)**: `dev`\n"
                "- **原型预览配置 (`designPreview`)**: `none`\n"
                f"- **部署环境配置 (`environments`)**: `{json.dumps(new_envs, ensure_ascii=False)}`\n"
                "- **Scrum 托管后端 (`scrumBackend`)**: `local`\n\n"
                "## 配置变更归档\n"
                "- **`2026-12-29T04:00:00Z` 归档旧版 `oldrev000000`**：`environments={\"dev\": {\"host\": \"192.168.101.191\"}}`\n",
                encoding="utf-8",
            )

            # Non-TL roles receive drift blocking alert instructing immediate handoff to @Tech-Lead
            ops_sess = run_hook(ops_agy, "session-context.py", {"cwd": str(root)}, ["--host", "antigravity", "--role", "ops"])
            ops_msg = ops_sess["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("平台配置更新阻断告警", ops_msg)
            self.assertIn("local", ops_msg)
            self.assertIn("👉 交接：@Tech-Lead", ops_msg)

            # @Tech-Lead receives alignment instructions with newrev123456 & render-sdlc-readme.py
            (root / ".role.ops.md").unlink()
            (root / ".role.tech-lead.md").write_text(
                "# 当前项目协作角色锚点 (`.role.tech-lead.md`)\n\n"
                "- **角色编码 (`role`)**: `tech-lead`\n"
                "- **平台配置指纹 (`configRevision`)**: `newrev123456`\n"
                "- **平台配置更新时间 (`configUpdatedAt`)**: `2026-12-29T04:00:00Z`\n"
                "- **Git 开发基准分支 (`devBranch`)**: `dev`\n"
                "- **原型预览配置 (`designPreview`)**: `none`\n"
                f"- **部署环境配置 (`environments`)**: `{json.dumps(new_envs, ensure_ascii=False)}`\n"
                "- **Scrum 托管后端 (`scrumBackend`)**: `local`\n",
                encoding="utf-8",
            )
            tl_sess = run_hook(tl_agy, "session-context.py", {"cwd": str(root)}, ["--host", "antigravity", "--role", "tech-lead"])
            tl_msg = tl_sess["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("平台配置更新待对齐告警", tl_msg)
            self.assertIn("newrev123456", tl_msg)
            self.assertIn("render-sdlc-readme.py", tl_msg)

            # 3. In agent-hub workspace (.role.*.md present), deploying `local` OR executing `_sdlc/_archived/` is HARD-DENIED,
            #    while @Developer running routine pytest / npm build is ALLOWED!
            for bad_exec_cmd in (
                "bash _sdlc/deploy/infra/local/start.sh",
                "docker compose -f _sdlc/deploy/infra/local/docker-compose.yml up -d",
                "cd _sdlc/deploy/infra/local && docker compose up -d",
                "bash _sdlc/_archived/20261229/deploy/infra/dev/deploy.sh",
                "kubectl apply -f _sdlc/_archived/20261229/deploy/infra/prd/deployment.yaml",
            ):
                res_exec_deny = run_hook(
                    ops_agy,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(root), "toolCall": {"name": "run_command", "args": {"CommandLine": bad_exec_cmd}}},
                    ["--host", "antigravity", "--role", "ops"],
                    env_overrides={"GZDC_SDLC_ALLOW_PROTECTED": "1"},
                )
                self.assertEqual(res_exec_deny["decision"], "deny", f"Expected hard-deny on: {bad_exec_cmd}")

            # Ops editing `_sdlc/deploy/infra/local/` in agent-hub mode is also hard-denied
            res_ops_local_write = run_hook(
                ops_agy,
                "guard-sdlc-paths.py",
                {
                    "cwd": str(root),
                    "toolCall": {"name": "edit_file", "args": {"Path": str(root / "_sdlc/deploy/infra/local/docker-compose.yml")}},
                },
                ["--host", "antigravity", "--role", "ops", "--mode", "write"],
            )
            self.assertEqual(res_ops_local_write["decision"], "deny")

            # Developer running one-off unit tests & builds in agent-hub mode remains 100% allowed
            res_dev_pytest = run_hook(
                dev_agy,
                "guard-dangerous-cmd.py",
                {"cwd": str(root), "toolCall": {"name": "run_command", "args": {"CommandLine": "pytest -q && npm run build"}}},
                ["--host", "antigravity", "--role", "developer"],
            )
            self.assertEqual(res_dev_pytest["decision"], "allow")


class TestV2100SpeedDeduplicationAndAuditGate(unittest.TestCase):
    def test_v2100_version_no_read_hooks_no_minus_b_and_pyc_thin_entrypoints(self) -> None:
        m_claude = json.loads((REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(m_claude["version"], "2.14.0")

        for role, dir_infix, _, _, _ in ROLES_META:
            for host in HOSTS:
                tdir = REPO_ROOT / f"gzdc-sdlc-{dir_infix}{host}"
                self.assertTrue((tdir / "scripts" / "audit-sdlc.py").is_file())
                self.assertTrue((tdir / "scripts" / "_session_ctx_core.py").is_file())
                self.assertTrue((tdir / "scripts" / "_guard_paths_core.py").is_file())
                if role == "solo":
                    self.assertFalse((tdir / "scripts" / "_guard_cmd_core.py").exists())
                    self.assertFalse((tdir / "scripts" / "guard-dangerous-cmd.py").exists())
                    thin_list: tuple[str, ...] = ("session-context.py", "guard-sdlc-paths.py")
                else:
                    self.assertTrue((tdir / "scripts" / "_guard_cmd_core.py").is_file())
                    self.assertTrue((tdir / "scripts" / "guard-dangerous-cmd.py").is_file())
                    thin_list = ("session-context.py", "guard-sdlc-paths.py", "guard-dangerous-cmd.py")

                for thin in thin_list:
                    lines = (tdir / "scripts" / thin).read_text(encoding="utf-8").splitlines()
                    self.assertLessEqual(len(lines), 15, f"{thin} must remain a <15-line thin entrypoint")

                if host == "antigravity":
                    pjson = json.loads((tdir / "plugin.json").read_text(encoding="utf-8"))
                    hraw = (tdir / "hooks.json").read_text(encoding="utf-8")
                elif host == "claude":
                    pjson = json.loads((tdir / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
                    hraw = (tdir / "hooks" / "hooks.json").read_text(encoding="utf-8")
                elif host == "codex":
                    pjson = json.loads((tdir / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
                    hraw = (tdir / "hooks.json").read_text(encoding="utf-8")
                else:
                    pjson = json.loads((tdir / "qwen-extension.json").read_text(encoding="utf-8"))
                    hraw = json.dumps(pjson["hooks"], ensure_ascii=False)

                self.assertEqual(pjson["version"], "2.14.0")
                self.assertNotIn("python3 -B", hraw, f"{tdir} hook command still disables .pyc with -B")
                self.assertIn("python3 -S", hraw, f"{tdir} hook command must skip site.py via python3 -S")
                self.assertNotIn("--mode read", hraw, f"{tdir} still registers high-frequency Read/Glob/Grep PreToolUse hook")
                self.assertIn("--mode write", hraw)
                if role == "solo":
                    self.assertNotIn("guard-dangerous-cmd.py", hraw)
                else:
                    self.assertIn("guard-dangerous-cmd.py", hraw)

    def test_wire_protocol_real_subprocess_smoke_across_all_4_hosts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = create_sdlc_repo(
                Path(td) / "repo",
                manifest={
                    "currentVersion": "0.8.6",
                    "activeSubprojects": ["server"],
                    "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                    "frozenPaths": ["legacy-app/"],
                    "git": {"enabled": True, "devBranch": "dev", "worktreeRoot": "../.WorkTree"},
                },
            )
            # Antigravity wire protocol (including dynamic solo_rules.md injection on _sdlc repo)
            s_agy = run_hook_subprocess(AGY_DIR, "session-context.py", {"cwd": str(root)}, ["--host", "antigravity"])
            s_agy_msg = s_agy["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("0.8.6", s_agy_msg)
            self.assertIn("8 条核心铁律", s_agy_msg)
            p_agy = run_hook_subprocess(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(root), "toolCall": {"name": "write_file", "args": {"Path": str(root / "legacy-app/a.py")}}},
                ["--host", "antigravity", "--mode", "write"],
            )
            self.assertEqual(p_agy["decision"], "force_ask")

            # Claude, Codex, Qwen wire protocols (`session-context` on solo + `guard-dangerous-cmd` on team packages)
            for host, solo_pdir, team_pdir, expected_deny in (
                ("claude", CLAUDE_DIR, REPO_ROOT / "gzdc-sdlc-TechLead-claude", "ask"),
                ("codex", CODEX_DIR, REPO_ROOT / "gzdc-sdlc-TechLead-codex", "deny"),
                ("qwen", QWEN_DIR, REPO_ROOT / "gzdc-sdlc-TechLead-qwen", "ask"),
            ):
                s_res = run_hook_subprocess(solo_pdir, "session-context.py", {"cwd": str(root)}, ["--host", host])
                self.assertIn("0.8.6", s_res["hookSpecificOutput"]["additionalContext"])
                c_res = run_hook_subprocess(
                    team_pdir,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(root), "tool_name": "Bash", "tool_input": {"command": "rm -rf /"}},
                    ["--host", host, "--role", "tech-lead"],
                )
                self.assertEqual(c_res["hookSpecificOutput"]["permissionDecision"], expected_deny)

    def test_codex_installer_agents_only_avoids_double_hook_registration_and_compiles_pyc(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            codex_cfg = proj / ".codex"
            codex_cfg.mkdir()
            orig_hooks = {"hooks": {"SessionStart": [{"matcher": "startup", "hooks": [{"type": "command", "command": "echo keep"}]}]}}
            (codex_cfg / "hooks.json").write_text(json.dumps(orig_hooks), encoding="utf-8")

            subprocess.run(
                [sys.executable, str(CODEX_DIR / "install.py"), "--project", str(proj), "--agents-only"],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertEqual(len(list((codex_cfg / "agents").glob("gzdc-*.toml"))), 1)
            self.assertFalse((codex_cfg / "skills").exists(), "--agents-only must not duplicate skills/")
            self.assertEqual(
                json.loads((codex_cfg / "hooks.json").read_text(encoding="utf-8")),
                orig_hooks,
                "--agents-only must not touch hooks.json",
            )
            self.assertTrue(
                any((CODEX_DIR / "scripts" / "__pycache__").glob("*.pyc")),
                "install.py must precompile .pyc files in scripts/__pycache__",
            )

            subprocess.run(
                [sys.executable, str(CODEX_DIR / "install.py"), "--project", str(proj), "--agents-only", "--uninstall"],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertEqual(len(list((codex_cfg / "agents").glob("gzdc-*.toml"))), 0)
            self.assertEqual(json.loads((codex_cfg / "hooks.json").read_text(encoding="utf-8")), orig_hooks)

    def test_pure_python_git_head_branch_and_session_start_preinjected_parity_and_uuids(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            parent = Path(td)
            root = parent / "hub"
            envs = {"uat": {"kind": "docker", "host": "10.0.0.11"}}
            rev = _sdlc_utils.compute_hub_config_revision(
                dev_branch="dev",
                design_preview="none",
                environments=envs,
                scrum_backend="outline",
                outline_root_folder="项目",
            )
            create_sdlc_repo(
                root,
                manifest={
                    "projectName": "hub",
                    "projectCode": "HUB",
                    "currentVersion": "0.8.6",
                    "hubConfigRevision": rev,
                    "activeSubprojects": ["server"],
                    "git": {"enabled": True, "devBranch": "dev", "worktreeRoot": "../.WorkTree"},
                    "designPreview": {"mode": "none"},
                    "environments": envs,
                },
            )
            subprocess.run(["git", "init", "-b", "0.8.6"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "T"], cwd=root, check=True, capture_output=True)
            (root / "a.txt").write_text("1\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=root, check=True, capture_output=True)

            # Pure-Python HEAD reader on main repo, linked worktree, and detached HEAD
            self.assertEqual(_sdlc_utils.read_git_head_branch(str(root)), "0.8.6")
            wt_dir = parent / ".WorkTree" / "hub" / "HUB-S0.8.6-001"
            wt_dir.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "worktree", "add", "-b", "task/HUB-S0.8.6-001", str(wt_dir), "0.8.6"], cwd=root, check=True, capture_output=True)
            self.assertEqual(_sdlc_utils.read_git_head_branch(str(wt_dir)), "task/HUB-S0.8.6-001")
            subprocess.run(["git", "worktree", "remove", str(wt_dir)], cwd=root, check=True, capture_output=True)

            # Write aligned `.role.developer.md` and Outline `_sdlc/scrum/_ref.md`
            (root / ".role.developer.md").write_text(
                "# Role\n\n"
                "- **角色编码 (`role`)**: `developer`\n"
                f"- **平台配置指纹 (`configRevision`)**: `{rev}`\n"
                "- **Git 开发基准分支 (`devBranch`)**: `dev`\n"
                "- **原型预览配置 (`designPreview`)**: `none`\n"
                f"- **部署环境配置 (`environments`)**: `{json.dumps(envs)}`\n"
                "- **Scrum 托管后端 (`scrumBackend`)**: `outline`\n"
                "- **Outline 根目录 (`outlineRootFolder`)**: `项目`\n",
                encoding="utf-8",
            )
            scrum_dir = root / "_sdlc" / "scrum"
            scrum_dir.mkdir(parents=True, exist_ok=True)
            (scrum_dir / "_ref.md").write_text(
                "# External Scrum Reference: Outline (`_sdlc/scrum/_ref.md`)\n\n"
                "- **托管模式**: `outline`\n"
                "- **Outline 实例**: `https://outline.temvo.com`\n\n"
                "| 标准逻辑节点 | Outline 页面标题 | Document ID | 页面 URL |\n"
                "| :--- | :--- | :--- | :--- |\n"
                "| **迭代管理总览** | `迭代管理` | `82870c4a-33a5-4e68-bd89-173b2ad5b37a` | https://outline.temvo.com/doc/root |\n"
                "| **未排期需求池** | `Backlog` | `d45bf682-863f-4c89-b90f-3ef329973cb5` | https://outline.temvo.com/doc/bl |\n"
                "| **当前活跃迭代** | `sprint0.8.6` | `606bcdf2-7fa0-4c02-9443-4bb3e7d58348` | https://outline.temvo.com/doc/sp |\n",
                encoding="utf-8",
            )

            dev_agy = REPO_ROOT / "gzdc-sdlc-Developer-antigravity"
            res = run_hook(dev_agy, "session-context.py", {"cwd": str(root)}, ["--host", "antigravity", "--role", "developer"])
            msg = res["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("当前分支：`0.8.6`", msg)
            self.assertIn(f"平台配置对账：已对齐 (configRevision={rev}) — 免重复读取 `.role.developer.md`", msg)
            self.assertIn("https://outline.temvo.com", msg)
            self.assertIn("sprint0.8.6=`606bcdf2-7fa0-4c02-9443-4bb3e7d58348`", msg)
            self.assertIn("免先读 `_ref.md`", msg)

    def test_audit_sdlc_deterministic_gate_modes_and_edge_cases(self) -> None:
        renderer = AGY_DIR / "scripts" / "render-sdlc-readme.py"
        auditor = AGY_DIR / "scripts" / "audit-sdlc.py"

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "demo"
            manifest = {
                "projectName": "demo",
                "projectCode": "DMO",
                "currentVersion": "0.2.0",
                "databases": ["main"],
                "subprojects": [
                    {"id": "api", "path": "api/", "type": "backend", "status": "active", "has_ui": False, "description": "API"},
                    {"id": "web", "path": "web/", "type": "web", "status": "active", "has_ui": True, "description": "Web"},
                    {"id": "legacy", "path": "legacy/", "type": "legacy", "status": "inactive", "has_ui": False, "description": "Frozen"},
                ],
                "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                "git": {"enabled": True, "devBranch": "dev", "worktreeRoot": "../.WorkTree"},
                "designPreview": {"mode": "none"},
                "environments": {"uat": "10.0.0.10", "prd": "10.0.0.20"},
            }
            create_sdlc_repo(root, manifest=manifest)
            subprocess.run([sys.executable, str(renderer), str(root)], check=True, capture_output=True)

            # Modular HTML prototype (`index.html` + `./styles/proto.css` + `./pages/home.js`)
            web_proto = root / "_sdlc" / "design" / "web"
            (web_proto / "styles").mkdir(parents=True)
            (web_proto / "pages").mkdir(parents=True)
            (web_proto / "styles" / "proto.css").write_text("body { margin: 0; }\n", encoding="utf-8")
            (web_proto / "pages" / "home.js").write_text("window.HOME_READY = true;\n", encoding="utf-8")
            (web_proto / "index.html").write_text(
                "<!doctype html><html><head><link rel=\"stylesheet\" href=\"./styles/proto.css\"></head><body>\n"
                "<!-- [PROTOTYPE-ONLY START] -->\n"
                "<aside id=\"sdlc-proto-toolbar\" data-prototype-only=\"true\">【原型演示专用】</aside>\n"
                "<!-- [PROTOTYPE-ONLY END] -->\n"
                "<div id=\"app\"></div><script src=\"./pages/home.js\"></script></body></html>\n",
                encoding="utf-8",
            )

            # Valid Scrum 9-col table + DB delta + flat prd infra
            scrum = root / "_sdlc" / "scrum"
            scrum.mkdir(parents=True)
            (scrum / "sprint0.2.0.md").write_text(
                "# Sprint 0.2.0\n\n"
                "| 任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 依赖/波次 | 实施详情 |\n"
                "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n"
                "| DMO-S0.2.0-001 | ✨ 需求 | 首页优化 | web | 首页 | 🔷 正常 | 🚀 待Ops部署 | Wave 1 | 1. 原型: _sdlc/design/web/index.html<br>2. 无DB<br>3. web/index.ts<br>4. 构建通过 |\n",
                encoding="utf-8",
            )
            delta_dir = root / "_sdlc" / "deploy" / "db" / "main" / "delta" / "0.2.0"
            delta_dir.mkdir(parents=True)
            (delta_dir / "0.2.0_01_DDL.sql").write_text("CREATE TABLE IF NOT EXISTS items(id INT);\n", encoding="utf-8")
            full_dir = root / "_sdlc" / "deploy" / "db" / "main" / "full"
            full_dir.mkdir(parents=True)
            (full_dir / "full_01_DDL.sql").write_text("CREATE TABLE base(id INT);\n", encoding="utf-8")
            (root / "_sdlc" / "deploy" / "infra" / "prd").mkdir(parents=True)
            (root / "_sdlc" / "deploy" / "infra" / "prd" / "deploy.sh").write_text("#!/bin/sh\necho ok\n", encoding="utf-8")

            subprocess.run(["git", "init", "-b", "dev"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "T"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "add", "."], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "base"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "checkout", "-b", "0.2.0"], cwd=root, check=True, capture_output=True)

            # 1. Deliverable mode PASS via CLI JSON
            cli_pass = subprocess.run(
                [sys.executable, str(auditor), "--mode", "deliverable", "--root", str(root), "--json"],
                check=True,
                capture_output=True,
                text=True,
            )
            parsed_pass = json.loads(cli_pass.stdout)
            self.assertTrue(parsed_pass["ok"], msg=parsed_pass)
            self.assertEqual(parsed_pass["verdict"], "PASS")

            # 2. Pre-release mode NO-GO while task is still `🚀 待Ops部署`, then GO once `✅ QA通过(uat)`
            res_nogo = audit_sdlc_mod.run_audit(str(root), "pre-release")
            self.assertFalse(res_nogo["ok"])
            self.assertEqual(res_nogo["verdict"], "NO-GO")

            (scrum / "sprint0.2.0.md").write_text(
                (scrum / "sprint0.2.0.md").read_text(encoding="utf-8").replace("🚀 待Ops部署", "✅ QA通过(uat)"),
                encoding="utf-8",
            )
            res_go = audit_sdlc_mod.run_audit(str(root), "pre-release")
            self.assertTrue(res_go["ok"], msg=res_go)
            self.assertEqual(res_go["verdict"], "GO")

            # 3. Negative edge cases: broken prototype link, type="module", blank-line table split, full/ edit, frozen file touch, >15 tasks warning
            (web_proto / "index.html").write_text(
                '<script type="module" src="./pages/missing.js"></script>\n',
                encoding="utf-8",
            )
            (root / "legacy").mkdir(exist_ok=True)
            (root / "legacy" / "touched.py").write_text("x = 1\n", encoding="utf-8")
            (full_dir / "full_01_DDL.sql").write_text("CREATE TABLE base(id INT);\n-- illegal edit\n", encoding="utf-8")
            (scrum / "sprint0.2.0.md").write_text(
                (scrum / "sprint0.2.0.md").read_text(encoding="utf-8")
                + "\n| DMO-S0.2.0-002 | 🐛 缺陷 | 脱表行 | api | 核心 | 🔷 正常 | ✅ QA通过(uat) | - | 1.a<br>2.b<br>3.c<br>4.d |\n",
                encoding="utf-8",
            )
            res_bad = audit_sdlc_mod.run_audit(str(root), "deliverable")
            self.assertFalse(res_bad["ok"])
            joined_b = "\n".join(res_bad["blockers"])
            self.assertIn('type="module"', joined_b)
            self.assertIn("断链", joined_b)
            self.assertIn("legacy/touched.py", joined_b)
            self.assertIn("full_01_DDL.sql", joined_b)
            self.assertIn("脱表", joined_b)

            # 4. Post-archive mode: INCOMPLETE before full/ merge, tag & branch cleanup (even without --archived-version!), ARCHIVE PASS once completed
            subprocess.run(["git", "checkout", "--", "."], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "clean", "-fd"], cwd=root, check=True, capture_output=True)
            (delta_dir / "0.2.0_01_DDL.sql").write_text("CREATE TABLE IF NOT EXISTS items(id INT, name TEXT);\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "sprint 0.2.0 ddl change"], cwd=root, check=True, capture_output=True)

            (scrum / "completed").mkdir(parents=True, exist_ok=True)
            (scrum / "completed" / "sprint0.2.0.md").write_text(
                "# Sprint 0.2.0\n\n"
                "| 任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 依赖/波次 | 实施详情 |\n"
                "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n"
                "| DMO-S0.2.0-001 | ✨ 需求 | 首页优化 | web | 首页 | 🔷 正常 | 🟢 已上线 | Wave 1 | 1. 原型<br>2. 无DB<br>3. web/index.ts<br>4. 构建通过 |\n",
                encoding="utf-8",
            )
            (scrum / "sprint0.2.0.md").unlink()
            (scrum / "sprint0.2.1.md").write_text(
                "# Sprint 0.2.1\n\n"
                "| 任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 依赖/波次 | 实施详情 |\n"
                "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n",
                encoding="utf-8",
            )
            (root / "_sdlc" / "deploy" / "db" / "main" / "delta" / "0.2.1").mkdir(parents=True)
            manifest["currentVersion"] = "0.2.1"
            (root / "_sdlc" / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            subprocess.run([sys.executable, str(renderer), str(root)], check=True, capture_output=True)
            subprocess.run(["git", "add", "."], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "archive 0.2.0 without full merge"], cwd=root, check=True, capture_output=True)

            # Without --archived-version, auto-infers 0.2.0 and blocks on branch!=dev, missing tag, and unmerged full_01_DDL.sql
            res_arch_inc = audit_sdlc_mod.run_audit(str(root), "post-archive")
            self.assertFalse(res_arch_inc["ok"])
            self.assertEqual(res_arch_inc["verdict"], "INCOMPLETE")
            joined_inc = "\n".join(res_arch_inc["blockers"])
            self.assertIn("尚未切换并合并回开发基准分支 `dev`", joined_inc)
            self.assertIn("full_01_DDL.sql", joined_inc)
            self.assertIn("缺少版本 Git Tag `0.2.0`", joined_inc)

            # Merge 0.2.0_01_DDL.sql into full/full_01_DDL.sql, merge into dev, tag, and delete branch 0.2.0
            (full_dir / "full_01_DDL.sql").write_text(
                "CREATE TABLE base(id INT);\nCREATE TABLE IF NOT EXISTS items(id INT, name TEXT);\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "."], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "merge 0.2.0 ddl into full"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "checkout", "dev"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "merge", "--no-ff", "0.2.0", "-m", "merge 0.2.0"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "tag", "-a", "0.2.0", "-m", "Release 0.2.0"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "branch", "-d", "0.2.0"], cwd=root, check=True, capture_output=True)

            res_arch_ok = audit_sdlc_mod.run_audit(str(root), "post-archive")
            self.assertTrue(res_arch_ok["ok"], msg=res_arch_ok)
            self.assertEqual(res_arch_ok["verdict"], "ARCHIVE PASS")

            # Soft >15 tasks reminder check
            many_rows = "\n".join(
                f"| DMO-S0.2.0-{i:03d} | 🔧 优化 | 任务{i} | api | 核心 | 🔷 正常 | ⚪ 待Dev开发 | - | 1.无UI<br>2.无DB<br>3.api/a.py<br>4.pytest |"
                for i in range(1, 17)
            )
            _, tbl_warns, tbl_cnt = audit_sdlc_mod.validate_scrum_table(
                "| 任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 依赖/波次 | 实施详情 |\n"
                "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n"
                + many_rows,
                label="sprint0.2.0.md",
                mode="deliverable",
                is_hub_managed=False,
                registered_envs={"uat", "prd"},
            )
            self.assertEqual(tbl_cnt, 16)
            self.assertTrue(any("> 15 单" in w for w in tbl_warns))

    def test_v2100_adversarial_edge_cases_safepath_zero_checkout_and_outline_escapes(self) -> None:
        renderer = AGY_DIR / "scripts" / "render-sdlc-readme.py"
        auditor = AGY_DIR / "scripts" / "audit-sdlc.py"

        with tempfile.TemporaryDirectory() as td:
            # 1. PYTHONSAFEPATH=1 hardened subprocess execution on thin entrypoints & CLI scripts
            safe_env = {**os.environ, "PYTHONSAFEPATH": "1"}
            tl_agy = REPO_ROOT / "gzdc-sdlc-TechLead-antigravity"
            for script_path, stdin_json, extra, expect_empty_dict in (
                (AGY_DIR / "scripts" / "session-context.py", {"cwd": td}, ["--host", "antigravity"], True),
                (
                    AGY_DIR / "scripts" / "guard-sdlc-paths.py",
                    {"cwd": td, "toolCall": {"name": "write_file", "args": {"Path": str(Path(td) / "a.txt")}}},
                    ["--host", "antigravity", "--mode", "write"],
                    False,
                ),
                (
                    tl_agy / "scripts" / "guard-dangerous-cmd.py",
                    {"cwd": td, "toolCall": {"name": "run_command", "args": {"CommandLine": "echo ok"}}},
                    ["--host", "antigravity", "--role", "tech-lead"],
                    False,
                ),
            ):
                p = subprocess.run(
                    [sys.executable, str(script_path), *extra],
                    input=json.dumps(stdin_json),
                    text=True,
                    capture_output=True,
                    env=safe_env,
                    check=True,
                )
                parsed_out = json.loads(p.stdout)
                if expect_empty_dict:
                    self.assertEqual(parsed_out, {})
                else:
                    self.assertTrue(parsed_out)

            p_aud = subprocess.run(
                [sys.executable, str(auditor), "--mode", "deliverable", "--root", td, "--json"],
                text=True,
                capture_output=True,
                env=safe_env,
            )
            self.assertEqual(p_aud.returncode, 2)
            self.assertEqual(json.loads(p_aud.stdout)["verdict"], "SKIPPED")

            # 2. Outline ProseMirror escapes (`\[待PO确认\]`, `\-`, `uat\_01`), empty row, missing table, and secondary table
            b_esc, w_esc, c_esc = audit_sdlc_mod.validate_scrum_table(
                "# Sprint 0.8.6\n\n"
                "| 任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 依赖/波次 | 实施详情 |\n"
                "| - | - | - | - | - | - | - | - | - |\n"
                "| ACH-S0.8.6-001 | ✨ 需求 | T1 | api | m | 🔷 正常 | ⚪ 待Dev开发 | \\- | \\[待PO确认\\] 1.a |\n"
                "| ACH-S0.8.6-002 | ✨ 需求 | T2 | api | m | 🔷 正常 | 🟡 Dev开发中 | \\- | \\- |\n"
                "| ACH-S0.8.6-003 | ✨ 需求 | T3 | api | m | 🔷 正常 | 🔵 待QA验收(uat\\_01) | \\- | 1.a<br>2.b<br>3.c<br>4.d |\n"
                "| | | | | | | | | |\n\n"
                "## 附录：环境地址\n\n"
                "| 环境 | 地址 |\n"
                "| --- | --- |\n"
                "| uat_01 | https://uat.example.com |\n",
                label="outline",
                mode="deliverable",
                is_hub_managed=True,
                registered_envs={"uat_01"},
            )
            self.assertEqual(c_esc, 3)
            self.assertEqual(w_esc, [])
            joined_esc = "\n".join(b_esc)
            self.assertIn("待确认状态标签", joined_esc)
            self.assertIn("为空或未锁定", joined_esc)
            self.assertIn("全空单元格", joined_esc)
            self.assertNotIn("空行断表", joined_esc)

            b_no_tbl, _, _ = audit_sdlc_mod.validate_scrum_table(
                "# Empty doc without table\n",
                label="broken.md",
                mode="deliverable",
                is_hub_managed=False,
                registered_envs=set(),
            )
            self.assertTrue(any("未检测到" in x for x in b_no_tbl))

            # 3. Multi-machine zero-checkout sync: local `dev` stale before archive while `origin/dev` merged `full/`
            bare = Path(td) / "origin.git"
            subprocess.run(["git", "init", "--bare", "--initial-branch=dev", str(bare)], check=True, capture_output=True)
            tl = Path(td) / "tl"
            mf = {
                "projectName": "p",
                "projectCode": "P",
                "currentVersion": "0.1.0",
                "databases": ["main"],
                "subprojects": [
                    {"id": "api", "path": "api/", "type": "backend", "status": "active", "has_ui": False},
                    {"id": "web", "path": "web/", "type": "web", "status": "active", "has_ui": True},
                ],
                "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                "git": {"enabled": True, "devBranch": "dev", "worktreeRoot": "../.WorkTree"},
                "designPreview": {"mode": "none"},
                "environments": {"uat": "10.0.0.1"},
            }
            create_sdlc_repo(tl, manifest=mf)
            (tl / "_sdlc" / "deploy" / "db" / "main" / "full").mkdir(parents=True)
            (tl / "_sdlc" / "deploy" / "db" / "main" / "full" / "full_01_DDL.sql").write_text("CREATE TABLE t1(id INT);\n", encoding="utf-8")
            (tl / "_sdlc" / "scrum").mkdir(parents=True)
            (tl / "_sdlc" / "scrum" / "sprint0.1.0.md").write_text(
                "| 任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 依赖/波次 | 实施详情 |\n"
                "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
                "| P-S0.1.0-001 | ✨ 需求 | T1 | api | m | 🔷 正常 | 🟢 已上线 | - | 1.a<br>2.b<br>3.c<br>4.d |\n",
                encoding="utf-8",
            )
            subprocess.run([sys.executable, str(renderer), str(tl)], check=True, capture_output=True)
            subprocess.run(["git", "init", "-b", "dev"], cwd=tl, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "tl@t.com"], cwd=tl, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "TL"], cwd=tl, check=True, capture_output=True)
            subprocess.run(["git", "remote", "add", "origin", str(bare)], cwd=tl, check=True, capture_output=True)
            subprocess.run(["git", "add", "."], cwd=tl, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "init 0.1.0"], cwd=tl, check=True, capture_output=True)
            subprocess.run(["git", "push", "-u", "origin", "dev"], cwd=tl, check=True, capture_output=True)

            qa = Path(td) / "qa"
            subprocess.run(["git", "clone", str(bare), str(qa)], check=True, capture_output=True)

            # TL archives 0.1.0 (merging full_01_DDL.sql) on origin/dev and pushes new 0.2.0 sprint branch
            (tl / "_sdlc" / "deploy" / "db" / "main" / "full" / "full_01_DDL.sql").write_text(
                "CREATE TABLE t1(id INT, c INT);\n", encoding="utf-8"
            )
            (tl / "_sdlc" / "scrum" / "sprint0.1.0.md").unlink()
            (tl / "_sdlc" / "scrum" / "sprint0.2.0.md").write_text(
                "| 任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 依赖/波次 | 实施详情 |\n"
                "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
                "| P-S0.2.0-001 | ✨ 需求 | T2 | web | m | 🔷 正常 | 🔵 待QA验收(uat) | - | 1.a<br>2.b<br>3.c<br>4.d |\n",
                encoding="utf-8",
            )
            mf["currentVersion"] = "0.2.0"
            (tl / "_sdlc" / "manifest.json").write_text(json.dumps(mf, indent=2), encoding="utf-8")
            subprocess.run([sys.executable, str(renderer), str(tl)], check=True, capture_output=True)
            subprocess.run(["git", "add", "."], cwd=tl, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "archive 0.1.0 on dev"], cwd=tl, check=True, capture_output=True)
            subprocess.run(["git", "push", "origin", "dev"], cwd=tl, check=True, capture_output=True)
            subprocess.run(["git", "checkout", "-b", "0.2.0"], cwd=tl, check=True, capture_output=True)
            (tl / "api").mkdir()
            (tl / "api" / "v2.py").write_text("v = 2\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=tl, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "feat 0.2.0"], cwd=tl, check=True, capture_output=True)
            subprocess.run(["git", "push", "-u", "origin", "0.2.0"], cwd=tl, check=True, capture_output=True)

            # QA performs zero-checkout sync (local `dev` remains at 0.1.0 while `origin/dev` is at 0.2.0 base)
            subprocess.run(["git", "fetch", "origin", "--prune", "--tags"], cwd=qa, check=True, capture_output=True)
            subprocess.run(["git", "checkout", "-b", "0.2.0", "--track", "origin/0.2.0"], cwd=qa, check=True, capture_output=True)
            res_qa = audit_sdlc_mod.run_audit(str(qa), "deliverable", role="qa")
            self.assertTrue(res_qa["ok"], msg=res_qa)

            # 4. Prototype local `fetch("./...")` in split `.js` file & `<img src>` broken link check
            web_design = qa / "_sdlc" / "design" / "web"
            (web_design / "pages").mkdir(parents=True)
            (web_design / "index.html").write_text(
                "<!doctype html><html><body>"
                "<!-- [PROTOTYPE-ONLY START] --><aside data-prototype-only=\"true\">bar</aside><!-- [PROTOTYPE-ONLY END] -->"
                "<img src=\"./assets/missing.png\"><script src=\"./pages/p.js\"></script></body></html>\n",
                encoding="utf-8",
            )
            (web_design / "pages" / "p.js").write_text('fetch("./partial.html").then(r => r.text());\n', encoding="utf-8")
            res_proto_bad = audit_sdlc_mod.run_audit(str(qa), "deliverable")
            self.assertFalse(res_proto_bad["ok"])
            joined_pb = "\n".join(res_proto_bad["blockers"])
            self.assertIn('fetch("./partial.html")', joined_pb)
            self.assertIn("./assets/missing.png", joined_pb)

            # 5. `_ref.md` active sprint row not overwritten by subsequent archived sprint row
            ref_file = Path(td) / "test_ref.md"
            ref_file.write_text(
                "- **托管模式**: `outline`\n"
                "- **Outline 实例**: `https://outline.temvo.com`\n"
                "| 标准逻辑节点 | Outline 页面标题 | Document ID | URL |\n"
                "| :--- | :--- | :--- | :--- |\n"
                "| **当前活跃迭代** | `sprint0.8.6` | `606bcdf2-7fa0-4c02-9443-4bb3e7d58348` | https://o/1 |\n"
                "| **上期历史归档** | `sprint0.8.5` | `11111111-2222-3333-4444-555555555555` | https://o/0 |\n",
                encoding="utf-8",
            )
            parsed_ref = _sdlc_utils.parse_scrum_outline_ref(str(ref_file))
            self.assertEqual(parsed_ref["active_sprint_title"], "sprint0.8.6")

    def test_ops_initial_full_env_seed_bootstrap_and_audit_pre_tag_exemption(self) -> None:
        renderer = AGY_DIR / "scripts" / "render-sdlc-readme.py"
        ops_codex = REPO_ROOT / "gzdc-sdlc-Ops-codex"
        ops_agy = REPO_ROOT / "gzdc-sdlc-Ops-antigravity"

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "greenfield"
            manifest = {
                "projectName": "greenfield",
                "projectCode": "GRN",
                "currentVersion": "0.1.0",
                "databases": ["main"],
                "subprojects": [
                    {"id": "backend", "path": "backend/", "type": "backend", "status": "active", "has_ui": False, "description": "Backend"},
                ],
                "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                "git": {"enabled": True, "devBranch": "dev", "worktreeRoot": "../.WorkTree"},
                "designPreview": {"mode": "none"},
                "environments": {"dev": "10.0.0.11", "prd": "10.0.0.22"},
            }
            create_sdlc_repo(root, manifest=manifest)
            subprocess.run([sys.executable, str(renderer), str(root)], check=True, capture_output=True)

            scrum = root / "_sdlc" / "scrum"
            scrum.mkdir(parents=True)
            (scrum / "sprint0.1.0.md").write_text(
                "# Sprint 0.1.0\n\n"
                "| 任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 依赖/波次 | 实施详情 |\n"
                "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n"
                "| GRN-S0.1.0-001 | ✨ 需求 | 首次部署 | backend | 核心 | 🔷 正常 | 🚀 待Ops部署 | Wave 1 | 1. 无UI<br>2. 初始化DB<br>3. backend/app.py<br>4. pytest |\n",
                encoding="utf-8",
            )
            (root / "_sdlc" / "deploy" / "db" / "main" / "delta" / "0.1.0").mkdir(parents=True)
            full_dir = root / "_sdlc" / "deploy" / "db" / "main" / "full"
            full_dir.mkdir(parents=True)
            (full_dir / "full_01_DDL.sql").write_text("CREATE TABLE users(id INT PRIMARY KEY);\n", encoding="utf-8")

            subprocess.run(["git", "init", "-b", "dev"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "T"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "add", "."], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "init sdlc"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "checkout", "-b", "0.1.0"], cwd=root, check=True, capture_output=True)

            # 1. @Ops creating non-existent `full/full_02_Seed_dev.sql` via tool & shell -> ALLOWED
            seed_rel = "_sdlc/deploy/db/main/full/full_02_Seed_dev.sql"
            add_patch = f"*** Begin Patch\n*** Add File: {seed_rel}\n+INSERT INTO users VALUES (1);\n*** End Patch\n"
            res_add = run_hook(
                ops_codex,
                "guard-sdlc-paths.py",
                {"cwd": str(root), "tool_name": "apply_patch", "tool_input": {"command": add_patch}},
                ["--host", "codex", "--role", "ops", "--mode", "write"],
            )
            self.assertEqual(res_add, {}, f"Ops must be allowed to create missing {seed_rel}")

            res_shell_create = run_hook(
                ops_codex,
                "guard-dangerous-cmd.py",
                {
                    "cwd": str(root),
                    "tool_name": "Bash",
                    "tool_input": {
                        "command": f"mkdir -p _sdlc/deploy/db/main/full && echo 'INSERT INTO users VALUES (1);' > {seed_rel}"
                    },
                },
                ["--host", "codex", "--role", "ops"],
            )
            self.assertEqual(res_shell_create, {}, "Ops shell bootstrap of missing full_02_Seed_dev.sql should pass")

            # 2. Still HARD-DENIED for @Ops on `full_01_DDL.sql` and universal `full_02_Seed.sql` (even if non-existent)
            for forbidden_full in (
                "_sdlc/deploy/db/main/full/full_01_DDL.sql",
                "_sdlc/deploy/db/main/full/full_02_Seed.sql",
            ):
                bad_patch = f"*** Begin Patch\n*** Add File: {forbidden_full}\n+SELECT 1;\n*** End Patch\n"
                res_bad_ops = run_hook(
                    ops_agy,
                    "guard-sdlc-paths.py",
                    {
                        "cwd": str(root),
                        "toolCall": {"name": "write_file", "args": {"Path": str(root / forbidden_full), "Content": "SELECT 1;\n"}},
                    },
                    ["--host", "antigravity", "--role", "ops", "--mode", "write"],
                )
                self.assertEqual(res_bad_ops["decision"], "deny", f"Ops must still block {forbidden_full}")

            # 3. Write & commit `full_02_Seed_dev.sql` (even containing plaintext internal DB/admin password comments) on `0.1.0`:
            #    @Ops can refine it on `0.1.0`, and `audit-sdlc.py --mode deliverable` PASSES cleanly!
            seed_path = root / seed_rel
            seed_path.write_text(
                "-- ADMIN_PASSWORD=internal_dev_pw\nINSERT INTO users VALUES (1) ON CONFLICT DO NOTHING;\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "add", seed_rel], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "ops: bootstrap dev seed"], cwd=root, check=True, capture_output=True)

            upd_patch = f"*** Begin Patch\n*** Update File: {seed_rel}\n@@\n+INSERT INTO users VALUES (2) ON CONFLICT DO NOTHING;\n*** End Patch\n"
            res_refine_on_branch = run_hook(
                ops_codex,
                "guard-sdlc-paths.py",
                {"cwd": str(root), "tool_name": "apply_patch", "tool_input": {"command": upd_patch}},
                ["--host", "codex", "--role", "ops", "--mode", "write"],
            )
            self.assertEqual(res_refine_on_branch, {}, "Ops should be able to refine newly added seed before dev merge")

            res_audit_new = audit_sdlc_mod.run_audit(str(root), "deliverable", role="ops")
            self.assertTrue(res_audit_new["ok"], msg=res_audit_new)

            # 4. Once merged into `dev`, `full_02_Seed_dev.sql` is locked read-only for @Ops on next branch `0.1.1`!
            subprocess.run(["git", "checkout", "dev"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "merge", "--no-ff", "0.1.0", "-m", "merge 0.1.0"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "checkout", "-b", "0.1.1"], cwd=root, check=True, capture_output=True)

            res_locked_ops = run_hook(
                ops_codex,
                "guard-sdlc-paths.py",
                {"cwd": str(root), "tool_name": "apply_patch", "tool_input": {"command": upd_patch}},
                ["--host", "codex", "--role", "ops", "--mode", "write"],
            )
            self.assertEqual(res_locked_ops["hookSpecificOutput"]["permissionDecision"], "deny")

            # Pre-first-tag edit of existing non-prd `full_02_Seed_dev.sql` (e.g., by PO/TL) emits Warning rather than Blocker;
            # once a release tag (`0.1.0`) exists, modifying it becomes a hard Blocker.
            seed_path.write_text("INSERT INTO users VALUES (1), (2) ON CONFLICT DO NOTHING;\n", encoding="utf-8")
            res_pre_tag = audit_sdlc_mod.run_audit(str(root), "deliverable")
            self.assertTrue(res_pre_tag["ok"], msg=res_pre_tag)
            self.assertTrue(any("full_02_Seed_dev.sql" in w for w in res_pre_tag["warnings"]))

            subprocess.run(["git", "tag", "0.1.0", "dev"], cwd=root, check=True, capture_output=True)
            res_post_tag = audit_sdlc_mod.run_audit(str(root), "deliverable")
            self.assertFalse(res_post_tag["ok"])
            self.assertTrue(any("full_02_Seed_dev.sql" in b for b in res_post_tag["blockers"]))


class TestV2103QaDeduplicationAndPrdGate(unittest.TestCase):
    def test_qa_5_point_deduplication_rules_and_prd_qa_status_gate(self) -> None:
        for host in HOSTS:
            qa_dir = REPO_ROOT / f"gzdc-sdlc-QA-{host}"
            qa_skill = (qa_dir / "skills" / "gzdc-sdlc-qa" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("免重复运行 `audit-sdlc.py`", qa_skill)
            self.assertIn("直接采信 `@Ops` 基础设施与 `/health` 探针", qa_skill)
            self.assertIn("跨环境同 Commit 晋级豁免", qa_skill)
            self.assertIn("跳过读取 `_sdlc/design/`", qa_skill)
            self.assertIn("跳过代码风格、import 顺序及编译器已覆盖的常规静态类型细节", qa_skill)

        with tempfile.TemporaryDirectory() as td:
            root = create_sdlc_repo(
                Path(td) / "repo",
                manifest={
                    "projectName": "demo",
                    "projectCode": "DM",
                    "currentVersion": "1.0.0",
                    "activeSubprojects": ["api"],
                    "subprojects": [{"id": "api", "path": "api/", "type": "backend", "status": "active", "has_ui": False}],
                    "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                    "frozenPaths": [],
                    "scrum": {"mode": "local", "target": "_sdlc/scrum/"},
                    "git": {"enabled": False},
                    "designPreview": {"mode": "none"},
                    "environments": {
                        "uat": {"kind": "docker", "host": "10.0.0.2"},
                        "prd": {"kind": "k8s", "kube_context": "prod"},
                    },
                },
            )
            renderer = AGY_DIR / "scripts" / "render-sdlc-readme.py"
            subprocess.run([sys.executable, str(renderer), str(root)], check=True, capture_output=True)
            (root / "_sdlc" / "deploy" / "infra" / "prd").mkdir(parents=True, exist_ok=True)
            (root / "_sdlc" / "deploy" / "infra" / "prd" / "deploy.yaml").write_text("kind: Deployment\n", encoding="utf-8")
            scrum_file = root / "_sdlc" / "scrum" / "sprint1.0.0.md"
            scrum_file.parent.mkdir(parents=True, exist_ok=True)

            # Non-prod `🔵 待QA验收(uat)` must still block `pre-release`
            scrum_file.write_text(
                "| 任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 依赖/波次 | 实施详情 |\n"
                "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
                "| DM-S1.0.0-001 | ✨ 需求 | T1 | api | m | 🔷 正常 | 🔵 待QA验收(uat) | - | 1.a<br>2.b<br>3.c<br>4.d |\n",
                encoding="utf-8",
            )
            res_uat_pending = audit_sdlc_mod.run_audit(str(root), "pre-release")
            self.assertFalse(res_uat_pending["ok"])
            self.assertEqual(res_uat_pending["verdict"], "NO-GO")

            # Post-prd deploy `🔵 待QA验收(prd)` must NOT false-block `pre-release`
            scrum_file.write_text(
                "| 任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 依赖/波次 | 实施详情 |\n"
                "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
                "| DM-S1.0.0-001 | ✨ 需求 | T1 | api | m | 🔷 正常 | 🔵 待QA验收(prd) | - | 1.a<br>2.b<br>3.c<br>4.d |\n",
                encoding="utf-8",
            )
            res_prd_smoke = audit_sdlc_mod.run_audit(str(root), "pre-release")
            self.assertTrue(res_prd_smoke["ok"], msg=res_prd_smoke)
            self.assertEqual(res_prd_smoke["verdict"], "GO")


class TestV2104CredentialNeutralityOpsEnvConfigAndFailFast(unittest.TestCase):
    def test_ops_allowed_per_env_config_files_and_strict_exclusions(self) -> None:
        ops_codex = REPO_ROOT / "gzdc-sdlc-Ops-codex"
        ops_agy = REPO_ROOT / "gzdc-sdlc-Ops-antigravity"

        with tempfile.TemporaryDirectory() as td:
            root = create_sdlc_repo(
                Path(td) / "repo",
                manifest={
                    "projectName": "demo",
                    "projectCode": "DM",
                    "currentVersion": "1.0.0",
                    "activeSubprojects": ["api", "web"],
                    "subprojects": [
                        {"id": "api", "path": "api/", "type": "backend", "status": "active", "has_ui": False},
                        {"id": "web", "path": "web/", "type": "web", "status": "active", "has_ui": True},
                        {"id": "legacy", "path": "legacy/", "type": "legacy", "status": "inactive", "has_ui": False},
                    ],
                    "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                    "frozenPaths": ["legacy/"],
                    "scrum": {"mode": "local", "target": "_sdlc/scrum/"},
                    "git": {"enabled": False},
                    "designPreview": {"mode": "none"},
                    "environments": {
                        "uat": {"kind": "docker", "host": "10.0.0.2"},
                        "gray": {"kind": "docker", "host": "10.0.0.3"},
                        "prd": {"kind": "k8s", "kube_context": "prod"},
                    },
                },
            )
            # Simulate agent-hub managed workspace (.role.ops.md present -> `local` env must be excluded)
            (root / ".role.ops.md").write_text("# managed ops\n", encoding="utf-8")

            allowed_env_configs = (
                ".env.uat",
                "web/.env.production",
                "web/.env.uat.local",
                "api/config/secrets_uat.env",
                "api/config/secrets.prd.env.example",
                "api/src/main/resources/application-uat.yml",
                "api/src/main/resources/bootstrap-test.properties",
                "api/config.uat.yaml",
                "api/settings_cs.toml",
                "api/appsettings.Uat.json",
                "api/appsettings.Production.json",
                "api/config/uat.yaml",
                "api/configs/gray.json",
                "web/environments/prd.json",
            )
            for rel_cfg in allowed_env_configs:
                patch = f"*** Begin Patch\n*** Add File: {rel_cfg}\n+KEY=val\n*** End Patch\n"
                res_ok = run_hook(
                    ops_codex,
                    "guard-sdlc-paths.py",
                    {"cwd": str(root), "tool_name": "apply_patch", "tool_input": {"command": patch}},
                    ["--host", "codex", "--role", "ops", "--mode", "write"],
                )
                self.assertEqual(res_ok, {}, f"Ops should allow per-env config {rel_cfg}")

            # Shell mkdir + redirection into active subproject config dir must also pass for @Ops
            res_shell_cfg = run_hook(
                ops_codex,
                "guard-dangerous-cmd.py",
                {
                    "cwd": str(root),
                    "tool_name": "Bash",
                    "tool_input": {"command": "mkdir -p api/config && echo 'DB_PASS=123' > api/config/uat.yaml"},
                },
                ["--host", "codex", "--role", "ops"],
            )
            self.assertEqual(res_shell_cfg, {}, "Ops shell write to api/config/uat.yaml should pass")

            # Must HARD-DENY: `local` env in managed workspace, executable code, base configs/manifests, frozen paths, QA dirs
            blocked_for_ops = (
                ".env.local",
                "api/application-local.yml",
                "api/config/local.yaml",
                "api/config/secrets_local.env",
                "api/application.yml",
                "api/config.yaml",
                "web/package.json",
                "api/pyproject.toml",
                "api/uat.py",
                "web/config.uat.ts",
                "legacy/.env.uat",
                "legacy/config/uat.yaml",
                "e2e/config/uat.json",
                "_sdlc/manifest.json",
            )
            for bad_rel in blocked_for_ops:
                res_bad = run_hook(
                    ops_agy,
                    "guard-sdlc-paths.py",
                    {
                        "cwd": str(root),
                        "toolCall": {"name": "write_file", "args": {"Path": str(root / bad_rel), "Content": "x=1\n"}},
                    },
                    ["--host", "antigravity", "--role", "ops", "--mode", "write"],
                )
                self.assertEqual(res_bad["decision"], "deny", f"Ops must still block {bad_rel}")

    def test_credential_neutrality_fail_fast_and_qa_exemption_across_targets(self) -> None:
        for host in HOSTS:
            ops_rules = (REPO_ROOT / f"gzdc-sdlc-Ops-{host}" / "rules" if (REPO_ROOT / f"gzdc-sdlc-Ops-{host}" / "rules").is_dir() else REPO_ROOT / f"gzdc-sdlc-Ops-{host}")
            qa_skill = (REPO_ROOT / f"gzdc-sdlc-QA-{host}" / "skills" / "gzdc-sdlc-qa" / "SKILL.md").read_text(encoding="utf-8")
            init_skill = (REPO_ROOT / f"gzdc-sdlc-TechLead-{host}" / "skills" / "gzdc-sdlc-init" / "SKILL.md").read_text(encoding="utf-8")
            ops_skill = (REPO_ROOT / f"gzdc-sdlc-Ops-{host}" / "skills" / "gzdc-sdlc-ops" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("⚠️ 待PO裁决", ops_skill)
            self.assertIn("⚠️ 待PO裁决", qa_skill)
            self.assertIn("严禁将项目主动纳入 Git 的环境配置文件", qa_skill)
            self.assertIn("严禁擅自将项目自身的环境配置文件", init_skill)
            self.assertTrue(ops_rules.exists())

    def test_qa_pure_doc_direct_fix_allowed_while_configs_contracts_and_code_blocked(self) -> None:
        qa_codex = REPO_ROOT / "gzdc-sdlc-QA-codex"
        qa_agy = REPO_ROOT / "gzdc-sdlc-QA-antigravity"
        with tempfile.TemporaryDirectory() as td:
            root = create_sdlc_repo(
                Path(td) / "repo",
                manifest={
                    "schemaVersion": 2,
                    "currentVersion": "1.0.0",
                    "activeSubprojects": ["hub-server", "hub-admin"],
                    "frozenPaths": ["legacy-app/**"],
                    "git": {"enabled": True, "devBranch": "dev", "worktreeRoot": "../.WorkTree"},
                },
            )
            (root / ".role.qa.md").write_text("- **角色编码 (`role`)**: `qa`\n", encoding="utf-8")

            allowed_docs = (
                "README.md",
                "README.zh-CN.md",
                "README_EN.md",
                "CHANGELOG.md",
                "CONTRIBUTING.md",
                "hub-server/README.md",
                "hub-admin/CHANGELOG.md",
                "doc/server/api-guide.md",
                "doc/feishu/setup.mdx",
                "docs/architecture.md",
                "hub-server/docs/auth.md",
            )
            for rel_doc in allowed_docs:
                patch = f"*** Begin Patch\n*** Add File: {rel_doc}\n+# Doc fix\n*** End Patch\n"
                res_ok = run_hook(
                    qa_codex,
                    "guard-sdlc-paths.py",
                    {"cwd": str(root), "tool_name": "apply_patch", "tool_input": {"command": patch}},
                    ["--host", "codex", "--role", "qa", "--mode", "write"],
                )
                self.assertEqual(res_ok, {}, f"QA should allow pure doc fix: {rel_doc}")

            # Shell mkdir + redirection + git commit/push for pure docs must pass for @QA
            res_shell_doc = run_hook(
                qa_codex,
                "guard-dangerous-cmd.py",
                {
                    "cwd": str(root),
                    "tool_name": "Bash",
                    "tool_input": {
                        "command": (
                            "mkdir -p doc/server && echo '# Guide' > doc/server/guide.md "
                            "&& git add README.md doc/server/guide.md && git commit -m 'docs: fix readme typo' && git push origin 1.0.0"
                        )
                    },
                },
                ["--host", "codex", "--role", "qa"],
            )
            self.assertEqual(res_shell_doc, {}, f"QA shell pure doc write should pass, got: {res_shell_doc}")

            # Strictly BLOCKED: .env.example / config templates, AI instruction files, _sdlc/README.md, design prototypes, non-md files inside doc/, frozen subprojects
            blocked_for_qa = (
                ".env.example",
                ".env.sample",
                "hub-server/.env.example",
                "hub-server/config.example.yaml",
                "AGENTS.md",
                "CLAUDE.md",
                "GEMINI.md",
                "hub-server/AGENTS.md",
                "doc/AGENTS.md",
                "doc/CLAUDE.md",
                "doc/SKILL.md",
                "doc/deploy.sh",
                "doc/config.yaml",
                "doc/.env.example",
                ".github/README.md",
                "_sdlc/README.md",
                "_sdlc/scrum/README.md",
                "_sdlc/scrum/backlog.md",
                "_sdlc/design/hub-admin/index.html",
                "legacy-app/README.md",
                "legacy-app/doc/guide.md",
            )
            for bad_rel in blocked_for_qa:
                res_bad = run_hook(
                    qa_agy,
                    "guard-sdlc-paths.py",
                    {
                        "cwd": str(root),
                        "toolCall": {"name": "write_file", "args": {"Path": str(root / bad_rel), "Content": "# test\n"}},
                    },
                    ["--host", "antigravity", "--role", "qa", "--mode", "write"],
                )
                self.assertEqual(res_bad["decision"], "deny", f"QA must still block {bad_rel}")

            for host in HOSTS:
                qa_skill = (REPO_ROOT / f"gzdc-sdlc-QA-{host}" / "skills" / "gzdc-sdlc-qa" / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn("纯说明文档", qa_skill)
                self.assertIn(".env.example", qa_skill)
                self.assertIn("_sdlc/test/", qa_skill)

    def test_v2106_four_domain_sdlc_test_role_matrix_and_readme_rendering(self) -> None:
        solo_agy = REPO_ROOT / "gzdc-sdlc-antigravity"
        tl_agy = REPO_ROOT / "gzdc-sdlc-TechLead-antigravity"
        dev_agy = REPO_ROOT / "gzdc-sdlc-Developer-antigravity"
        ops_agy = REPO_ROOT / "gzdc-sdlc-Ops-antigravity"
        qa_agy = REPO_ROOT / "gzdc-sdlc-QA-antigravity"
        renderer = solo_agy / "scripts" / "render-sdlc-readme.py"

        with tempfile.TemporaryDirectory() as td:
            root = create_sdlc_repo(
                Path(td) / "four_domain_repo",
                manifest={
                    "projectName": "four-domain-demo",
                    "projectCode": "FDD",
                    "currentVersion": "1.0.0",
                },
            )

            # 1. Tech-Lead initial bootstrap of empty `_sdlc/test/.gitkeep` succeeds when `_sdlc/test/` does not exist yet
            res_tl_boot_cmd = run_hook(
                tl_agy,
                "guard-dangerous-cmd.py",
                {
                    "cwd": str(root),
                    "toolCall": {"name": "run_command", "args": {"CommandLine": "mkdir -p _sdlc/test && touch _sdlc/test/.gitkeep"}},
                },
                ["--host", "antigravity", "--role", "tech-lead"],
            )
            self.assertEqual(res_tl_boot_cmd["decision"], "allow")

            (root / "_sdlc" / "test").mkdir(parents=True, exist_ok=True)
            res_tl_boot_file = run_hook(
                tl_agy,
                "guard-sdlc-paths.py",
                {
                    "cwd": str(root),
                    "toolCall": {"name": "write_file", "args": {"Path": str(root / "_sdlc" / "test" / ".gitkeep"), "Content": ""}},
                },
                ["--host", "antigravity", "--role", "tech-lead", "--mode", "write"],
            )
            self.assertEqual(res_tl_boot_file["decision"], "allow")
            (root / "_sdlc" / "test" / ".gitkeep").write_text("", encoding="utf-8")

            # 2. Once `_sdlc/test/` is initialized, Tech-Lead and Ops are strictly READ-ONLY on `_sdlc/test/**`
            for ro_role, ro_dir in (("tech-lead", tl_agy), ("ops", ops_agy)):
                res_ro_write = run_hook(
                    ro_dir,
                    "guard-sdlc-paths.py",
                    {
                        "cwd": str(root),
                        "toolCall": {
                            "name": "write_file",
                            "args": {"Path": str(root / "_sdlc" / "test" / "e2e" / "auth.spec.ts"), "Content": "test()"},
                        },
                    },
                    ["--host", "antigravity", "--role", ro_role, "--mode", "write"],
                )
                self.assertEqual(res_ro_write["decision"], "deny", f"{ro_role} must be read-only on _sdlc/test/")

                res_ro_shell = run_hook(
                    ro_dir,
                    "guard-dangerous-cmd.py",
                    {
                        "cwd": str(root),
                        "toolCall": {"name": "run_command", "args": {"CommandLine": "echo 'x' > _sdlc/test/smoke.py"}},
                    },
                    ["--host", "antigravity", "--role", ro_role],
                )
                self.assertEqual(res_ro_shell["decision"], "deny", f"{ro_role} shell write to _sdlc/test/ must be denied")

            # 3. Developer, QA, and Solo have READ/WRITE access to `_sdlc/test/**`
            for rw_role, rw_dir in (("solo", solo_agy), ("developer", dev_agy), ("qa", qa_agy)):
                res_rw_write = run_hook(
                    rw_dir,
                    "guard-sdlc-paths.py",
                    {
                        "cwd": str(root),
                        "toolCall": {
                            "name": "write_file",
                            "args": {"Path": str(root / "_sdlc" / "test" / "e2e" / "auth.spec.ts"), "Content": "test()"},
                        },
                    },
                    ["--host", "antigravity", "--role", rw_role, "--mode", "write"],
                )
                self.assertEqual(res_rw_write["decision"], "allow", f"{rw_role} must allow writing _sdlc/test/")

                res_rw_shell = run_hook(
                    rw_dir,
                    "guard-dangerous-cmd.py",
                    {
                        "cwd": str(root),
                        "toolCall": {
                            "name": "run_command",
                            "args": {"CommandLine": "mkdir -p _sdlc/test/e2e && echo 'ok' > _sdlc/test/e2e/run.sh"},
                        },
                    },
                    ["--host", "antigravity", "--role", rw_role],
                )
                self.assertEqual(res_rw_shell["decision"], "allow", f"{rw_role} shell write to _sdlc/test/ must pass")

            # 4. `render-sdlc-readme.py` always renders the 4th module `_sdlc/test/` (and supports `_ref.md`)
            subprocess.run([sys.executable, "-B", str(renderer), str(root)], check=True, capture_output=True, text=True)
            readme_txt = (root / "_sdlc" / "README.md").read_text(encoding="utf-8")
            self.assertIn("## 4. 四大模块托管模式", readme_txt)
            self.assertIn("| `_sdlc/test/` | `native` | `_sdlc/test/`", readme_txt)

            (root / "_sdlc" / "test" / "_ref.md").write_text("# external test repo\n", encoding="utf-8")
            subprocess.run([sys.executable, "-B", str(renderer), str(root)], check=True, capture_output=True, text=True)
            readme_ext = (root / "_sdlc" / "README.md").read_text(encoding="utf-8")
            self.assertIn("| `_sdlc/test/` | `external_ref` | `_sdlc/test/_ref.md`", readme_ext)


class TestV2110SoloLeanSpeedOverhaul(unittest.TestCase):
    def test_solo_packages_strip_worktree_team_noise_and_redundant_subagents(self) -> None:
        for host in HOSTS:
            tdir = REPO_ROOT / f"gzdc-sdlc-{host}"
            ext = "toml" if host == "codex" else "md"
            agents = sorted(p.name for p in (tdir / "agents").glob(f"*.{ext}"))
            self.assertEqual(agents, [f"gzdc-project-onboarder.{ext}"], f"{tdir} must only package onboarder")
            self.assertFalse((tdir / "skills" / "gzdc-sdlc-scrum" / "references").exists())
            self.assertFalse(list(tdir.rglob("*.solo.md")), f"{tdir} leaked raw *.solo.md template")
            self.assertFalse(list(tdir.rglob("*.solo.tpl")), f"{tdir} leaked raw *.solo.tpl template")

            if host == "antigravity":
                on_disk_ptr = (tdir / "rules" / "AGENTS.md").read_text(encoding="utf-8")
                self.assertLess(len(on_disk_ptr.encode("utf-8")), 300, "Antigravity solo on-disk rules/AGENTS.md must stay <300B")
                rules_md = (tdir / "scripts" / "solo_rules.md").read_text(encoding="utf-8")
            else:
                rules_md = (tdir / "rules" / "AGENTS.md").read_text(encoding="utf-8")
            self.assertLess(len(rules_md.encode("utf-8")), 5800, "Solo full rules must stay ultra-lean (<5.8KB)")
            self.assertNotIn("agent-hub", rules_md)
            self.assertNotIn("configRevision", rules_md)
            self.assertNotIn("👉 交接", rules_md)
            self.assertNotIn("gzdc-task-coder", rules_md)
            self.assertIn("✅ 已验证({env})", rules_md)
            self.assertIn("免打断直通", rules_md)

    def test_audit_sdlc_accepts_solo_verified_milestone_and_blocks_it_in_hub_mode(self) -> None:
        table_tpl = (
            "| 任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 依赖/波次 | 实施详情 |\n"
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
            "| APP-S0.1.0-001 | ✨ 需求 | 登录优化 | web | 认证 | 🔷 正常 | ✅ 已验证(local) | - | 1.无UI<br>2.无DB<br>3.web/auth.ts<br>4.build ok |\n"
        )
        for mode in ("deliverable", "pre-release"):
            b_solo, w_solo, cnt = audit_sdlc_mod.validate_scrum_table(
                table_tpl,
                label="sprint0.1.0.md",
                mode=mode,
                is_hub_managed=False,
                registered_envs={"local", "prd"},
            )
            self.assertEqual(cnt, 1)
            self.assertEqual(b_solo, [], f"Solo milestone state blocked in {mode}: {b_solo}")
            self.assertEqual(w_solo, [])

        b_hub, _, _ = audit_sdlc_mod.validate_scrum_table(
            table_tpl.replace("local", "uat"),
            label="sprint0.1.0.md",
            mode="deliverable",
            is_hub_managed=True,
            registered_envs={"uat", "prd"},
        )
        self.assertTrue(any("agent-hub" in b for b in b_hub))

    def test_solo_hook_fast_path_allows_routine_dev_and_preserves_safety_gates(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = create_sdlc_repo(
                Path(td) / "fast_solo",
                manifest={
                    "currentVersion": "0.3.0",
                    "activeSubprojects": ["server", "admin"],
                    "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                    "frozenPaths": [],
                    "git": {"enabled": True, "devBranch": "dev"},
                    "environments": {"local": "127.0.0.1", "prd": "192.168.99.88"},
                },
            )
            full_sql = root / "_sdlc" / "deploy" / "db" / "main" / "full" / "full_01_DDL.sql"
            full_sql.parent.mkdir(parents=True, exist_ok=True)
            full_sql.write_text("CREATE TABLE users(id INT);\n", encoding="utf-8")

            # Fast-path routine commands -> allow
            for ok_cmd in (
                "cd server && uv run ruff check . && uv run pytest -q",
                "cd admin && npm run lint && npm run build",
                "git status && git diff && git commit -m 'feat: fast solo'",
                "python3 scripts/audit-sdlc.py --mode deliverable",
            ):
                res = run_hook(
                    AGY_DIR,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(root), "toolCall": {"name": "run_command", "args": {"CommandLine": ok_cmd}}},
                    ["--host", "antigravity", "--role", "solo"],
                )
                self.assertEqual(res["decision"], "allow", f"Solo fast-path blocked routine cmd: {ok_cmd}")

            # Fast-path routine business file edit -> allow
            res_edit = run_hook(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(root), "toolCall": {"name": "edit_file", "args": {"Path": str(root / "server" / "app.py")}}},
                ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_edit["decision"], "allow")

            # Core solo safety gates remain strictly enforced (full/ overwrite, prd target SSH deploy, existing .role.*.md tamper)
            res_full = run_hook(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(root), "toolCall": {"name": "edit_file", "args": {"Path": str(full_sql)}}},
                ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_full["decision"], "force_ask")

            res_prd = run_hook(
                AGY_DIR,
                "guard-dangerous-cmd.py",
                {
                    "cwd": str(root),
                    "toolCall": {"name": "run_command", "args": {"CommandLine": 'ssh root@192.168.99.88 "docker compose up -d"'}},
                },
                ["--host", "antigravity", "--role", "solo"],
            )
            self.assertEqual(res_prd["decision"], "force_ask")


class TestV2120SameDirParallelClusterAndUnified8ColumnScrum(unittest.TestCase):
    def test_parallel_lock_enforces_protected_files_and_blocks_git_mutations_across_all_4_hosts(self) -> None:
        dev_dirs = {
            "antigravity": REPO_ROOT / "gzdc-sdlc-Developer-antigravity",
            "claude": REPO_ROOT / "gzdc-sdlc-Developer-claude",
            "codex": REPO_ROOT / "gzdc-sdlc-Developer-codex",
            "qwen": REPO_ROOT / "gzdc-sdlc-Developer-qwen",
        }
        non_dev_dirs = {
            "tech-lead": REPO_ROOT / "gzdc-sdlc-TechLead-antigravity",
            "ops": REPO_ROOT / "gzdc-sdlc-Ops-antigravity",
            "qa": REPO_ROOT / "gzdc-sdlc-QA-antigravity",
        }

        with tempfile.TemporaryDirectory() as td:
            root = create_sdlc_repo(
                Path(td) / "parallel_repo",
                manifest={
                    "projectName": "parallel_repo",
                    "projectCode": "PRL",
                    "currentVersion": "0.4.0",
                    "databases": ["main"],
                    "subprojects": [
                        {"id": "server", "path": "server/", "type": "backend", "status": "active", "has_ui": False, "description": "API"},
                        {"id": "web", "path": "web/", "type": "web", "status": "active", "has_ui": True, "description": "UI"},
                    ],
                    "activeSubprojects": ["server", "web"],
                    "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                    "frozenPaths": [],
                    "git": {"enabled": True, "devBranch": "dev"},
                    "designPreview": {"mode": "none"},
                    "environments": {"uat": "192.168.10.20", "prd": "192.168.10.99"},
                },
            )
            renderer = AGY_DIR / "scripts" / "render-sdlc-readme.py"
            subprocess.run([sys.executable, str(renderer), str(root)], check=True, capture_output=True, text=True)

            lock_file = root / "_sdlc" / ".parallel-lock"

            # 1. Non-developer team roles (`tech-lead`, `ops`, `qa`) are hard-denied from creating `_sdlc/.parallel-lock`
            for bad_role, pdir in non_dev_dirs.items():
                res_bad_role = run_hook(
                    pdir,
                    "guard-sdlc-paths.py",
                    {"cwd": str(root), "toolCall": {"name": "write_file", "args": {"Path": str(lock_file), "Content": "{}"}}},
                    ["--host", "antigravity", "--role", bad_role, "--mode", "write"],
                )
                self.assertEqual(res_bad_role["decision"], "deny", f"{bad_role} should not create .parallel-lock")

                res_bad_sh = run_hook(
                    pdir,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(root), "toolCall": {"name": "run_command", "args": {"CommandLine": "echo '{}' > _sdlc/.parallel-lock"}}},
                    ["--host", "antigravity", "--role", bad_role],
                )
                self.assertEqual(res_bad_sh["decision"], "deny", f"{bad_role} shell should not create .parallel-lock")

            # 2. Coordinator `@Developer` creates `_sdlc/.parallel-lock` before spawning parallel subagents -> ALLOWED
            res_create_lock = run_hook(
                dev_dirs["antigravity"],
                "guard-sdlc-paths.py",
                {"cwd": str(root), "toolCall": {"name": "write_file", "args": {"Path": str(lock_file), "Content": "{}"}}},
                ["--host", "antigravity", "--role", "developer", "--mode", "write"],
            )
            self.assertEqual(res_create_lock["decision"], "allow")
            res_create_sh = run_hook(
                dev_dirs["codex"],
                "guard-dangerous-cmd.py",
                {
                    "cwd": str(root),
                    "tool_name": "Bash",
                    "tool_input": {"command": 'cat <<\'EOF\' > _sdlc/.parallel-lock\n{"protectedFiles":["server/src/app.py"]}\nEOF'},
                },
                ["--host", "codex", "--role", "developer"],
            )
            self.assertEqual(res_create_sh, {})

            # Activate `.parallel-lock` on disk
            lock_file.write_text(
                json.dumps(
                    {
                        "protectedFiles": [
                            "server/src/app.py",
                            "server/src/core/",
                            "web/src/App.tsx",
                            "_sdlc/deploy/db/**/delta/**",
                            "**/package.json",
                        ]
                    }
                ),
                encoding="utf-8",
            )

            # 3. Disjoint `AllowedFiles` writes & read-only Git / targeted unit tests -> ALLOWED across hosts
            for ok_rel in (
                "server/src/features/orders/service.py",
                "server/tests/unit/test_orders.py",
                "web/src/pages/OrdersPage.tsx",
            ):
                res_agy_ok = run_hook(
                    dev_dirs["antigravity"],
                    "guard-sdlc-paths.py",
                    {"cwd": str(root), "toolCall": {"name": "write_file", "args": {"Path": str(root / ok_rel)}}},
                    ["--host", "antigravity", "--role", "developer", "--mode", "write"],
                )
                self.assertEqual(res_agy_ok["decision"], "allow", f"Blocked allowed cluster file {ok_rel}")

                patch_ok = f"*** Begin Patch\n*** Add File: {ok_rel}\n+# cluster code\n*** End Patch"
                res_cdx_ok = run_hook(
                    dev_dirs["codex"],
                    "guard-sdlc-paths.py",
                    {"cwd": str(root), "tool_name": "apply_patch", "tool_input": {"input": patch_ok}},
                    ["--host", "codex", "--role", "developer", "--mode", "write"],
                )
                self.assertEqual(res_cdx_ok, {}, f"Codex blocked allowed cluster patch {ok_rel}")

            for ok_cmd in (
                "cd server && uv run ruff check src/features/orders/service.py && uv run pytest tests/unit/test_orders.py -q",
                "git status --short && git diff server/src/features/orders/ && git log -n 1 --oneline && git branch --show-current",
                "echo 'cluster edit' > server/src/features/orders/helper.py",
            ):
                res_cmd_ok = run_hook(
                    dev_dirs["antigravity"],
                    "guard-dangerous-cmd.py",
                    {"cwd": str(root), "toolCall": {"name": "run_command", "args": {"CommandLine": ok_cmd}}},
                    ["--host", "antigravity", "--role", "developer"],
                )
                self.assertEqual(res_cmd_ok["decision"], "allow", f"Falsely blocked safe parallel cmd: {ok_cmd}")

            # 4. Writing `SharedProtectedFiles` or overwriting `.parallel-lock` via file tools -> HARD DENY across all 4 hosts
            for blocked_rel in (
                "server/src/app.py",
                "server/src/core/db.py",
                "web/src/App.tsx",
                "_sdlc/deploy/db/main/delta/0.4.0/0.4.0_01_DDL.sql",
                "web/package.json",
                "_sdlc/.parallel-lock",
            ):
                res_agy_blk = run_hook(
                    dev_dirs["antigravity"],
                    "guard-sdlc-paths.py",
                    {"cwd": str(root), "toolCall": {"name": "edit_file", "args": {"Path": str(root / blocked_rel)}}},
                    ["--host", "antigravity", "--role", "developer", "--mode", "write"],
                )
                self.assertEqual(res_agy_blk["decision"], "deny", f"Antigravity missed protected file {blocked_rel}")

                res_cl_blk = run_hook(
                    dev_dirs["claude"],
                    "guard-sdlc-paths.py",
                    {"cwd": str(root), "tool_name": "Edit", "tool_input": {"file_path": str(root / blocked_rel)}},
                    ["--host", "claude", "--role", "developer", "--mode", "write"],
                )
                self.assertEqual(res_cl_blk["hookSpecificOutput"]["permissionDecision"], "deny")

                patch_bad = f"*** Begin Patch\n*** Update File: {blocked_rel}\n@@\n-a\n+b\n*** End Patch"
                res_cdx_blk = run_hook(
                    dev_dirs["codex"],
                    "guard-sdlc-paths.py",
                    {"cwd": str(root), "tool_name": "apply_patch", "tool_input": {"input": patch_bad}},
                    ["--host", "codex", "--role", "developer", "--mode", "write"],
                )
                self.assertEqual(res_cdx_blk["hookSpecificOutput"]["permissionDecision"], "deny")

                res_qw_blk = run_hook(
                    dev_dirs["qwen"],
                    "guard-sdlc-paths.py",
                    {"cwd": str(root), "tool_name": "write_file", "tool_input": {"file_path": str(root / blocked_rel)}},
                    ["--host", "qwen", "--role", "developer", "--mode", "write"],
                )
                self.assertEqual(res_qw_blk["hookSpecificOutput"]["permissionDecision"], "deny")

            # Bundled apply_patch trying to delete `.parallel-lock` AND modify a file, or `Move to:` into protected file -> HARD DENY
            bundled_patch = (
                "*** Begin Patch\n"
                "*** Delete File: _sdlc/.parallel-lock\n"
                "*** Update File: server/src/app.py\n"
                "@@\n-x\n+y\n"
                "*** End Patch"
            )
            res_bundled = run_hook(
                dev_dirs["codex"],
                "guard-sdlc-paths.py",
                {"cwd": str(root), "tool_name": "apply_patch", "tool_input": {"input": bundled_patch}},
                ["--host", "codex", "--role", "developer", "--mode", "write"],
            )
            self.assertEqual(res_bundled["hookSpecificOutput"]["permissionDecision"], "deny")

            move_into_protected_patch = (
                "*** Begin Patch\n"
                "*** Update File: server/src/features/orders/tmp.py\n"
                "*** Move to: server/src/app.py\n"
                "@@\n-a\n+b\n"
                "*** End Patch"
            )
            res_move_prot = run_hook(
                dev_dirs["codex"],
                "guard-sdlc-paths.py",
                {"cwd": str(root), "tool_name": "apply_patch", "tool_input": {"input": move_into_protected_patch}},
                ["--host", "codex", "--role", "developer", "--mode", "write"],
            )
            self.assertEqual(res_move_prot["hookSpecificOutput"]["permissionDecision"], "deny")

            # 5. Shell writes to protected files (including `cd` + `$VAR`), parent-dir rm/mv, lock tamper, compound unlock bypasses, and Git mutations -> HARD DENY (including solo!)
            for blocked_cmd in (
                "echo '# router' >> server/src/app.py",
                "cd server/src && echo '# router' >> app.py",
                'P="server/src/app.py" && echo "# router" >> "$P"',
                "sed -i '' 's/a/b/' web/src/App.tsx",
                "rm -f server/src/core/db.py",
                "mv server/src server/src_bak",
                "python3 -c \"open('server/src/app.py', 'a').write('x')\"",
                "python3 -c \"import os; os.remove('server/src/app.py')\"",
                "echo '{}' > _sdlc/.parallel-lock",
                "rm -f _sdlc/.parallel-lock && git commit -m 'bypass'",
                "rm -f _sdlc/.parallel-lock && echo 'x' >> server/src/app.py",
                "rm -f _sdlc/.parallel-lock && python3 -c \"import subprocess; subprocess.run(['git','commit','-m','x'])\"",
                "git add server/src/features/orders/service.py",
                "git commit -m 'premature subagent commit'",
                "git checkout -- server/src/features/orders/service.py",
                "git restore server/src/features/orders/service.py",
                "git switch dev",
                "git push origin 0.4.0",
                "git stash",
                "git branch temp-branch",
                "git branch -D old-branch",
                "git worktree add ../wt 0.4.0",
            ):
                res_dev_cmd = run_hook(
                    dev_dirs["antigravity"],
                    "guard-dangerous-cmd.py",
                    {"cwd": str(root), "toolCall": {"name": "run_command", "args": {"CommandLine": blocked_cmd}}},
                    ["--host", "antigravity", "--role", "developer"],
                )
                self.assertEqual(res_dev_cmd["decision"], "deny", f"Developer missed parallel-lock block: {blocked_cmd}")

                res_solo_cmd = run_hook(
                    AGY_DIR,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(root), "toolCall": {"name": "run_command", "args": {"CommandLine": blocked_cmd}}},
                    ["--host", "antigravity", "--role", "solo"],
                )
                self.assertEqual(res_solo_cmd["decision"], "deny", f"Solo fast-path bypassed active parallel-lock: {blocked_cmd}")

            # Real subprocess smoke check against packaged thin entrypoints while `.parallel-lock` is active
            sub_proc = subprocess.run(
                [
                    sys.executable,
                    str(dev_dirs["codex"] / "scripts" / "guard-dangerous-cmd.py"),
                    "--host",
                    "codex",
                    "--role",
                    "developer",
                ],
                input=json.dumps({"cwd": str(root), "tool_name": "Bash", "tool_input": {"command": "git commit -m 'x'"}}),
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertEqual(json.loads(sub_proc.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")

            # Plain-text newline `.parallel-lock` format is also parsed and enforced
            lock_file.write_text("# shared entrypoints\nserver/src/main_router.py\n", encoding="utf-8")
            res_plain_blk = run_hook(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(root), "toolCall": {"name": "edit_file", "args": {"Path": str(root / "server" / "src" / "main_router.py")}}},
                ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_plain_blk["decision"], "deny")

            # 6. `audit-sdlc.py` blocks leftover `_sdlc/.parallel-lock`
            scrum_dir = root / "_sdlc" / "scrum"
            scrum_dir.mkdir(parents=True, exist_ok=True)
            (scrum_dir / "sprint0.4.0.md").write_text(
                "# Sprint 0.4.0\n\n"
                "| 任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 实施详情 |\n"
                "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n"
                "| PRL-S0.4.0-001 | ✨ 需求 | 订单导出 | server | 订单 | 🔷 正常 | 🟡 Dev开发中 | 1. 无UI<br>2. 无DB<br>3. server/src/features/orders/service.py<br>4. pytest |\n",
                encoding="utf-8",
            )
            audit_locked = audit_sdlc_mod.run_audit(str(root), "deliverable", role="developer")
            self.assertFalse(audit_locked["ok"])
            self.assertTrue(any(".parallel-lock" in b for b in audit_locked["blockers"]), audit_locked["blockers"])

            # 7. Standalone `rm -f _sdlc/.parallel-lock` & `apply_patch Delete File` are allowed with zero prompt
            for host, pdir in dev_dirs.items():
                if host == "antigravity":
                    pl = {"cwd": str(root), "toolCall": {"name": "run_command", "args": {"CommandLine": "rm -f _sdlc/.parallel-lock"}}}
                else:
                    pl = {"cwd": str(root), "tool_name": "Bash", "tool_input": {"command": "rm -f _sdlc/.parallel-lock"}}
                res_unlock = run_hook(pdir, "guard-dangerous-cmd.py", pl, ["--host", host, "--role", "developer"])
                if host == "antigravity":
                    self.assertEqual(res_unlock["decision"], "allow")
                elif host == "codex":
                    self.assertEqual(res_unlock, {})
                else:
                    self.assertEqual(res_unlock["hookSpecificOutput"]["permissionDecision"], "allow")

            del_patch = "*** Begin Patch\n*** Delete File: _sdlc/.parallel-lock\n*** End Patch"
            res_del_patch = run_hook(
                dev_dirs["codex"],
                "guard-sdlc-paths.py",
                {"cwd": str(root), "tool_name": "apply_patch", "tool_input": {"input": del_patch}},
                ["--host", "codex", "--role", "developer", "--mode", "write"],
            )
            self.assertEqual(res_del_patch, {})

            # Remove lock file -> coordinator can now edit `SharedProtectedFiles`, pass `audit-sdlc.py`, and commit!
            lock_file.unlink()
            res_after_unlock = run_hook(
                dev_dirs["antigravity"],
                "guard-sdlc-paths.py",
                {"cwd": str(root), "toolCall": {"name": "edit_file", "args": {"Path": str(root / "server" / "src" / "app.py")}}},
                ["--host", "antigravity", "--role", "developer", "--mode", "write"],
            )
            self.assertEqual(res_after_unlock["decision"], "allow")
            res_commit_after = run_hook(
                dev_dirs["antigravity"],
                "guard-dangerous-cmd.py",
                {"cwd": str(root), "toolCall": {"name": "run_command", "args": {"CommandLine": "git add -A && git commit -m 'feat(0.4.0): unified cluster commit'"}}},
                ["--host", "antigravity", "--role", "developer"],
            )
            self.assertEqual(res_commit_after["decision"], "allow")

            audit_unlocked = audit_sdlc_mod.run_audit(str(root), "deliverable", role="developer")
            self.assertTrue(audit_unlocked["ok"], audit_unlocked["blockers"])

            # 8. Expired `.parallel-lock` (> 30m old) does not deadlock coordinator edits, while audit-sdlc.py still catches residual file
            lock_file.write_text('{"protectedFiles":["server/src/app.py"]}', encoding="utf-8")
            stale_ts = time.time() - 3600
            os.utime(lock_file, (stale_ts, stale_ts))
            res_expired_edit = run_hook(
                dev_dirs["antigravity"],
                "guard-sdlc-paths.py",
                {"cwd": str(root), "toolCall": {"name": "edit_file", "args": {"Path": str(root / "server" / "src" / "app.py")}}},
                ["--host", "antigravity", "--role", "developer", "--mode", "write"],
            )
            self.assertEqual(res_expired_edit["decision"], "allow")
            audit_stale = audit_sdlc_mod.run_audit(str(root), "deliverable", role="developer")
            self.assertFalse(audit_stale["ok"])
            self.assertTrue(any(".parallel-lock" in b for b in audit_stale["blockers"]))

    def test_unified_8_column_scrum_validation_and_legacy_9_column_and_readme_compat(self) -> None:
        # 1. Unified 8-column Sprint table -> PASS
        tbl_8col = (
            "| 任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 实施详情 |\n"
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n"
            "| HUB-S0.9.0-001 | ✨ 需求 | 统一8列看板 | hub-server | Scrum | 🔷 正常 | 🟡 Dev开发中 | 1. 无UI变更免出原型<br>2. 无DB变更<br>3. hub-server/src/scrum.py<br>4. pytest -q |\n"
            "| HUB-S0.9.0-002 | 🛡️ 安全 | 并发锁校验 | hub-server | Hook | 🔥 紧急 | ✅ QA通过(uat) | 1. 并发冲突风险<br>2. 子智能体越界<br>3.前置依赖：HUB-S0.9.0-001；加 .parallel-lock<br>4. 正向放行+负向硬拦 |\n"
        )
        b8, w8, cnt8 = audit_sdlc_mod.validate_scrum_table(
            tbl_8col,
            label="sprint0.9.0",
            mode="deliverable",
            is_hub_managed=True,
            registered_envs={"uat", "prd"},
        )
        self.assertEqual(cnt8, 2)
        self.assertEqual(b8, [])
        self.assertEqual(w8, [])

        # 2. 8-column header with accidental 9-column row (10 pipes) -> BLOCKED
        tbl_mismatch = tbl_8col + "| HUB-S0.9.0-003 | 🔧 优化 | 多了一列 | hub-server | M | 🔷 正常 | ⚪ 待Dev开发 | Wave 1 | 1.a<br>2.b<br>3.c<br>4.d |\n"
        bm, _, _ = audit_sdlc_mod.validate_scrum_table(
            tbl_mismatch,
            label="sprint0.9.0",
            mode="deliverable",
            is_hub_managed=True,
            registered_envs={"uat", "prd"},
        )
        self.assertTrue(any("期望 9 个 `|`，实际 10 个" in b for b in bm), bm)

        # 3. Legacy 9-column Sprint table (`依赖/波次`) remains 100% backward-compatible
        tbl_9col = (
            "| 任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 依赖/波次 | 实施详情 |\n"
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n"
            "| HUB-S0.8.7-001 | ✨ 需求 | 历史9列兼容 | hub-server | Scrum | 🔷 正常 | ✅ QA通过(uat) | Wave 1 | 1. 无UI<br>2. 无DB<br>3. src/a.py<br>4. pytest |\n"
        )
        b9, w9, cnt9 = audit_sdlc_mod.validate_scrum_table(
            tbl_9col,
            label="sprint0.8.7",
            mode="pre-release",
            is_hub_managed=True,
            registered_envs={"uat", "prd"},
        )
        self.assertEqual(cnt9, 1)
        self.assertEqual(b9, [])
        self.assertEqual(w9, [])

        # 4. Legacy `_sdlc/README.md` with `；Worktree 根目录：`../.WorkTree`` remains compatible in `audit-sdlc.py`
        with tempfile.TemporaryDirectory() as td:
            root = create_sdlc_repo(
                Path(td) / "legacy_readme_repo",
                manifest={
                    "projectName": "legacy_readme_repo",
                    "projectCode": "LRR",
                    "currentVersion": "0.1.0",
                    "databases": [],
                    "subprojects": [{"id": "app", "path": ".", "type": "backend", "status": "active", "has_ui": False, "description": "App"}],
                    "activeSubprojects": ["app"],
                    "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                    "frozenPaths": [],
                    "git": {"enabled": True, "devBranch": "dev", "worktreeRoot": "../.WorkTree"},
                    "designPreview": {"mode": "none"},
                    "environments": {"uat": "192.168.1.2"},
                },
            )
            renderer = AGY_DIR / "scripts" / "render-sdlc-readme.py"
            subprocess.run([sys.executable, str(renderer), str(root)], check=True, capture_output=True, text=True)
            readme_p = root / "_sdlc" / "README.md"
            new_readme = readme_p.read_text(encoding="utf-8")
            self.assertNotIn("Worktree 根目录", new_readme)

            # Simulate legacy pre-v2.12.0 README containing `；Worktree 根目录：`../.WorkTree``
            legacy_readme = new_readme.replace("开发基准分支：`dev` |", "开发基准分支：`dev`；Worktree 根目录：`../.WorkTree` |")
            readme_p.write_text(legacy_readme, encoding="utf-8")
            scrum_d = root / "_sdlc" / "scrum"
            scrum_d.mkdir(parents=True, exist_ok=True)
            (scrum_d / "sprint0.1.0.md").write_text(tbl_8col, encoding="utf-8")
            res_leg = audit_sdlc_mod.run_audit(str(root), "deliverable")
            self.assertTrue(res_leg["ok"], f"Legacy README failed audit-sdlc.py: {res_leg['blockers']}")

    def test_v2121_parallel_lock_subshell_nested_shell_and_mkdir_parent_hardening(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = create_sdlc_repo(
                Path(td) / "v2121_repo",
                manifest={
                    "projectName": "v2121_repo",
                    "projectCode": "HRD",
                    "currentVersion": "0.2.0",
                    "databases": ["main"],
                    "subprojects": [{"id": "server", "path": "server/", "type": "backend", "status": "active", "has_ui": False, "description": "Server"}],
                    "activeSubprojects": ["server"],
                    "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                    "frozenPaths": [],
                    "git": {"enabled": True, "devBranch": "dev"},
                    "designPreview": {"mode": "none"},
                    "environments": {"uat": "192.168.1.2"},
                },
            )
            (root / "server" / "src" / "api" / "orders").mkdir(parents=True, exist_ok=True)
            (root / "_sdlc" / ".parallel-lock").write_text(
                json.dumps(
                    {
                        "protectedFiles": [
                            "server/src/app.py",
                            "server/src/api/__init__.py",
                            "_sdlc/deploy/db/main/delta/**",
                        ]
                    }
                ),
                encoding="utf-8",
            )

            dev_dir = REPO_ROOT / "gzdc-sdlc-Developer-claude"

            must_deny_cmds = [
                '(git commit -m "subshell bypass")',
                '{ git commit -m "brace bypass"; }',
                "command git add .",
                "env git add .",
                'timeout 10 git commit -m "timeout bypass"',
                'bash -c "git commit -m bypass"',
                'sh -lc "rm -f _sdlc/.parallel-lock && git commit -m bypass"',
                'sh -c "rm -f _sdlc/.parallel-lock" && cp a.py server/src/api/orders/x.py',
                'eval "git add ."',
                '(rm -f _sdlc/.parallel-lock) && git commit -m "bypass"',
                "{ cp hacked.py server/src/app.py; }",
                "cp /tmp/app.py server/src/",
                "mv /tmp/app.py server/src/",
                "rsync hacked.py server/src/app.py",
                "rsync /tmp/app.py server/src/",
                "patch server/src/app.py < fix.patch",
                "patch -p1 < fix.patch",
                'find _sdlc -name ".parallel-lock" -delete',
                'find . -name "app.py" -exec rm {} +',
                'find server/src -name "app.py" -delete',
                'python3 -c \'import pathlib; p = pathlib.Path("server/src/app.py"); p.write_text("x")\'',
                'python3 -c \'open("server/src/app.py", mode="w").write("x")\'',
                "(git push --force origin main)",
                "{ git push --force origin main; }",
                "mkdir -p _sdlc/deploy/db/main/delta/0.2.0",
            ]
            for cmd in must_deny_cmds:
                out = run_hook(
                    dev_dir,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(root), "tool_name": "Bash", "tool_input": {"command": cmd}},
                    ["--host", "claude", "--role", "developer"],
                )
                self.assertEqual(
                    out.get("hookSpecificOutput", {}).get("permissionDecision"),
                    "deny",
                    f"Expected deny for bypass command `{cmd}`, got {out}",
                )

            must_allow_cmds = [
                "mkdir -p server/src/api",
                "mkdir -p server/src/api/orders",
                "cp /tmp/orders.py server/src/api/",
                "rsync /tmp/orders.py server/src/api/",
                "patch server/src/api/orders.py < fix.patch",
                'find server/src/api/orders -name "*.pyc" -delete',
                "command -v git",
                "git status",
                "(cd server && git diff)",
                "rm -f _sdlc/.parallel-lock",
                'python3 -c \'txt = open("server/src/app.py").read(); p = "server/src/api/orders.py"; open(p, mode="w").write(txt)\'',
            ]
            for cmd in must_allow_cmds:
                out = run_hook(
                    dev_dir,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(root), "tool_name": "Bash", "tool_input": {"command": cmd}},
                    ["--host", "claude", "--role", "developer"],
                )
                self.assertEqual(
                    out.get("hookSpecificOutput", {}).get("permissionDecision"),
                    "allow",
                    f"Expected allow for legitimate command `{cmd}`, got {out}",
                )

            # Claude Code NotebookEdit (`notebook_path`) must also be enforced by guard-sdlc-paths.py
            nb_out = run_hook(
                dev_dir,
                "guard-sdlc-paths.py",
                {
                    "cwd": str(root),
                    "tool_name": "NotebookEdit",
                    "tool_input": {"notebook_path": "server/src/app.py", "new_source": "x"},
                },
                ["--host", "claude", "--role", "developer", "--mode", "write"],
            )
            self.assertEqual(
                nb_out.get("hookSpecificOutput", {}).get("permissionDecision"),
                "deny",
                f"Expected deny for NotebookEdit hitting protected file, got {nb_out}",
            )


class TestV2130SoloDesktopZeroBloatAndLockFreeOnboarding(unittest.TestCase):
    def test_solo_packages_4_skills_no_cmd_hook_no_locks_and_clean_solo_templates(self) -> None:
        expected_solo_skills = {
            "gzdc-sdlc-init",
            "gzdc-sdlc-design",
            "gzdc-sdlc-migrate-outline",
            "gzdc-sdlc-archive",
        }
        forbidden_solo_tokens = (
            ".init-lock",
            ".archive-lock",
            ".prd-deploy-lock",
            ".parallel-lock",
            "hubConfigRevision",
            "configRevision",
            "📝 待TL设计",
            ".role.",
        )

        for host in HOSTS:
            tdir = REPO_ROOT / f"gzdc-sdlc-{host}"
            # 1. Exact 4 exposed skills
            actual_skills = {p.name for p in (tdir / "skills").iterdir() if p.is_dir()}
            self.assertEqual(actual_skills, expected_solo_skills, f"{tdir} skill mismatch")

            # 2. `guard-dangerous-cmd.py` and `_guard_cmd_core.py` are NOT packaged in solo
            self.assertFalse((tdir / "scripts" / "guard-dangerous-cmd.py").exists())
            self.assertFalse((tdir / "scripts" / "_guard_cmd_core.py").exists())

            # 3. Clean solo templates, rules, skills & onboarder free of lock-file and team-only noise
            tpl_dir = tdir / "skills" / "gzdc-sdlc-init" / "resources"
            manifest_tpl = json.loads((tpl_dir / "manifest.json.tpl").read_text(encoding="utf-8"))
            self.assertNotIn("hubConfigRevision", manifest_tpl)
            self.assertIn("local", manifest_tpl["environments"])

            check_paths = [
                tdir / "rules" / "AGENTS.md",
                tdir / "skills" / "gzdc-sdlc-init" / "SKILL.md",
                tdir / "skills" / "gzdc-sdlc-design" / "SKILL.md",
                tdir / "skills" / "gzdc-sdlc-migrate-outline" / "SKILL.md",
                tdir / "skills" / "gzdc-sdlc-archive" / "SKILL.md",
                tpl_dir / "sprint.md.tpl",
                tpl_dir / "scrum_readme.md.tpl",
                tpl_dir / "backlog.md.tpl",
                tdir / "agents" / ("gzdc-project-onboarder.toml" if host == "codex" else "gzdc-project-onboarder.md"),
            ]
            if host == "antigravity":
                check_paths.append(tdir / "scripts" / "solo_rules.md")

            for cp in check_paths:
                txt = cp.read_text(encoding="utf-8")
                for tok in forbidden_solo_tokens:
                    self.assertNotIn(tok, txt, f"Solo {cp} leaked team/lock token: {tok}")

            # 4. Init skill allows small brownfield hot-context migration without mandatory 2x subagent cold-start
            init_txt = (tdir / "skills" / "gzdc-sdlc-init" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("热上下文", init_txt)
            self.assertIn("免去双次冷启动", init_txt)

    def test_antigravity_solo_minimal_disk_rule_and_zero_injection_outside_sdlc(self) -> None:
        on_disk_rules = (AGY_DIR / "rules" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertLess(len(on_disk_rules.encode("utf-8")), 300)

        with tempfile.TemporaryDirectory() as td:
            parent = Path(td)
            # Place a `.role.qa.md` in an ancestor directory above a non-_sdlc subproject:
            # solo mode without GZDC_SDLC_ROLE must skip upward `.role.*.md` directory scans!
            (parent / ".role.qa.md").write_text("- **角色编码 (`role`)**: `qa`\n", encoding="utf-8")
            plain_ws = parent / "plain_project"
            plain_ws.mkdir()

            for host, pdir in (
                ("antigravity", AGY_DIR),
                ("claude", CLAUDE_DIR),
                ("codex", CODEX_DIR),
                ("qwen", QWEN_DIR),
            ):
                s_res = run_hook_subprocess(pdir, "session-context.py", {"cwd": str(plain_ws)}, ["--host", host, "--role", "solo"])
                self.assertEqual(s_res, {}, f"{host} solo must output {{}} outside _sdlc workspace")

            # Writing a business file inside plain_ws as solo skips upward `.role.qa.md` scan and allows immediately
            w_res = run_hook_subprocess(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(plain_ws), "toolCall": {"name": "write_file", "args": {"Path": str(plain_ws / "app.py"), "Content": "x = 1\n"}}},
                ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(w_res, {"decision": "allow"})

            # Inside an actual `_sdlc/` repo, BOTH Antigravity solo and team packages keep `<300B` disk pointers
            # and dynamically inject full 8 core rules via SessionStart (while plain non-`_sdlc/` repos do NOT!)
            sdlc_ws = create_sdlc_repo(parent / "sdlc_project", manifest={"currentVersion": "0.1.0"})
            s_agy_sdlc = run_hook_subprocess(AGY_DIR, "session-context.py", {"cwd": str(sdlc_ws)}, ["--host", "antigravity", "--role", "solo"])
            agy_msg = s_agy_sdlc["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("## 8 条核心铁律（`solo` 极速版）", agy_msg)
            self.assertIn("_sdlc/test/", agy_msg)

            tl_agy = REPO_ROOT / "gzdc-sdlc-TechLead-antigravity"
            self.assertLess(len((tl_agy / "rules" / "AGENTS.md").read_text(encoding="utf-8").encode("utf-8")), 300)
            s_tl_plain = run_hook_subprocess(tl_agy, "session-context.py", {"cwd": str(plain_ws)}, ["--host", "antigravity", "--role", "tech-lead"])
            tl_plain_msg = s_tl_plain["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertNotIn("## 8 条核心铁律", tl_plain_msg)
            s_tl_sdlc = run_hook_subprocess(tl_agy, "session-context.py", {"cwd": str(sdlc_ws)}, ["--host", "antigravity", "--role", "tech-lead"])
            tl_msg = s_tl_sdlc["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("## 8 条核心铁律", tl_msg)

    def test_lock_free_pre_baseline_full_sql_multi_edits_vs_committed_full_protection(self) -> None:
        dev_agy = REPO_ROOT / "gzdc-sdlc-Developer-antigravity"

        with tempfile.TemporaryDirectory() as td:
            # Case A: Brand-new Git repo (0 commits / unborn HEAD) -> create & edit full/*.sql multiple times without .init-lock
            green = create_sdlc_repo(
                Path(td) / "greenfield",
                manifest={
                    "currentVersion": "0.1.0",
                    "databases": ["main"],
                    "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                    "git": {"enabled": True, "devBranch": "dev"},
                },
            )
            subprocess.run(["git", "init", "-b", "dev"], cwd=green, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=green, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "T"], cwd=green, check=True, capture_output=True)

            full_ddl = green / "_sdlc" / "deploy" / "db" / "main" / "full" / "full_01_DDL.sql"
            full_ddl.parent.mkdir(parents=True, exist_ok=True)
            full_ddl.write_text("CREATE TABLE users(id INT);\n", encoding="utf-8")

            # Multiple edits (`edit_file`, `write_file` overwrite, Codex `apply_patch Update`) succeed WITHOUT `.init-lock`!
            for _ in range(2):
                res_edit = run_hook(
                    AGY_DIR,
                    "guard-sdlc-paths.py",
                    {"cwd": str(green), "toolCall": {"name": "edit_file", "args": {"Path": str(full_ddl)}}},
                    ["--host", "antigravity", "--role", "solo", "--mode", "write"],
                )
                self.assertEqual(res_edit["decision"], "allow")

            patch_upd = (
                "*** Begin Patch\n"
                "*** Update File: _sdlc/deploy/db/main/full/full_01_DDL.sql\n"
                "@@\n"
                "-CREATE TABLE users(id INT);\n"
                "+CREATE TABLE IF NOT EXISTS users(id INT PRIMARY KEY);\n"
                "*** End Patch\n"
            )
            res_cdx = run_hook(
                CODEX_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(green), "tool_name": "apply_patch", "tool_input": {"command": patch_upd}},
                ["--host", "codex", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_cdx, {})

            # Developer role is STILL hard-denied on `full_01_DDL.sql` even when uncommitted
            res_dev_deny = run_hook(
                dev_agy,
                "guard-sdlc-paths.py",
                {"cwd": str(green), "toolCall": {"name": "edit_file", "args": {"Path": str(full_ddl)}}},
                ["--host", "antigravity", "--role", "developer", "--mode", "write"],
            )
            self.assertEqual(res_dev_deny["decision"], "deny")

            # Case B: Brownfield Git repo with prior commits on `dev`, `git mv` legacy SQL into `full/`, edit before commit -> ALLOWED
            brown = Path(td) / "brownfield"
            (brown / "sql").mkdir(parents=True)
            (brown / "sql" / "init.sql").write_text("CREATE TABLE legacy(id INT);\n", encoding="utf-8")
            subprocess.run(["git", "init", "-b", "dev"], cwd=brown, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=brown, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "T"], cwd=brown, check=True, capture_output=True)
            subprocess.run(["git", "add", "."], cwd=brown, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "legacy commit"], cwd=brown, check=True, capture_output=True)

            create_sdlc_repo(
                brown,
                manifest={
                    "currentVersion": "0.1.0",
                    "databases": ["main"],
                    "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                    "git": {"enabled": True, "devBranch": "dev"},
                },
            )
            bf_full = brown / "_sdlc" / "deploy" / "db" / "main" / "full" / "full_01_DDL.sql"
            bf_full.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "mv", "sql/init.sql", "_sdlc/deploy/db/main/full/full_01_DDL.sql"], cwd=brown, check=True, capture_output=True)

            res_bf_edit = run_hook(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(brown), "toolCall": {"name": "edit_file", "args": {"Path": str(bf_full)}}},
                ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_bf_edit["decision"], "allow")

            # Once `_sdlc/manifest.json` + `full_01_DDL.sql` are committed on `dev`, mid-sprint edits on `dev` AND `0.1.0` are GATED!
            subprocess.run(["git", "add", "."], cwd=brown, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "chore: onboard _sdlc"], cwd=brown, check=True, capture_output=True)
            subprocess.run(["git", "checkout", "-b", "0.1.0"], cwd=brown, check=True, capture_output=True)

            res_post_commit_agy = run_hook(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(brown), "toolCall": {"name": "edit_file", "args": {"Path": str(bf_full)}}},
                ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_post_commit_agy["decision"], "force_ask")
            self.assertNotIn(".archive-lock", res_post_commit_agy["reason"])

            res_post_commit_cdx = run_hook(
                CODEX_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(brown), "tool_name": "apply_patch", "tool_input": {"command": patch_upd}},
                ["--host", "codex", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_post_commit_cdx["hookSpecificOutput"]["permissionDecision"], "deny")
            cdx_solo_reason = res_post_commit_cdx["hookSpecificOutput"]["permissionDecisionReason"]
            self.assertNotIn(".archive-lock", cdx_solo_reason)
            self.assertNotIn(".prd-deploy-lock", cdx_solo_reason)
            self.assertIn("GZDC_SDLC_ALLOW_PROTECTED=1", cdx_solo_reason)

            # Team Codex (`--role tech-lead`) still retains `.archive-lock` headless unlock guidance
            tl_cdx = REPO_ROOT / "gzdc-sdlc-TechLead-codex"
            res_post_commit_tl_cdx = run_hook(
                tl_cdx,
                "guard-sdlc-paths.py",
                {"cwd": str(brown), "tool_name": "apply_patch", "tool_input": {"command": patch_upd}},
                ["--host", "codex", "--role", "tech-lead", "--mode", "write"],
            )
            self.assertIn(
                ".archive-lock",
                res_post_commit_tl_cdx["hookSpecificOutput"]["permissionDecisionReason"],
            )

    def test_codex_solo_installer_strips_legacy_dangerous_cmd_hook_on_upgrade(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            codex_cfg = proj / ".codex"
            codex_cfg.mkdir()
            (codex_cfg / "hooks.json").write_text(
                json.dumps(
                    {
                        "hooks": {
                            "PreToolUse": [
                                {
                                    "matcher": "Bash",
                                    "hooks": [
                                        {
                                            "type": "command",
                                            "command": "python3 /old/gzdc-sdlc-codex/scripts/guard-dangerous-cmd.py --host codex --role solo",
                                        }
                                    ],
                                }
                            ]
                        }
                    }
                ),
                encoding="utf-8",
            )
            subprocess.run(
                [sys.executable, "-B", str(CODEX_DIR / "install.py"), "--project", str(proj)],
                check=True,
                capture_output=True,
                text=True,
            )
            merged_raw = (codex_cfg / "hooks.json").read_text(encoding="utf-8")
            self.assertNotIn("guard-dangerous-cmd.py", merged_raw)
            self.assertIn("guard-sdlc-paths.py", merged_raw)
            self.assertIn("session-context.py", merged_raw)

    def test_v2131_symlink_escape_external_tamper_subdir_git_and_post_onboarding_full_sql(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            # 1. Relative symlink & external directory symlink pointing to `.role.qa.md` and `full/full_01_DDL.sql`
            hub = create_sdlc_repo(
                td_p / "hub_repo",
                manifest={
                    "currentVersion": "1.0.0",
                    "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                    "frozenPaths": ["legacy/"],
                },
            )
            anchor = hub / ".role.qa.md"
            anchor.write_text("- **角色编码 (`role`)**: `qa`\n", encoding="utf-8")
            full_sql = hub / "_sdlc" / "deploy" / "db" / "main" / "full" / "full_01_DDL.sql"
            full_sql.parent.mkdir(parents=True, exist_ok=True)
            full_sql.write_text("CREATE TABLE t(id INT);\n", encoding="utf-8")

            outside = td_p / "outside"
            outside.mkdir()
            rel_link_anchor = outside / "harmless_anchor.txt"
            rel_link_anchor.symlink_to(anchor)
            ext_dir_link = outside / "linked_full_dir"
            ext_dir_link.symlink_to(full_sql.parent)

            res_rel_anchor = run_hook(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(outside), "toolCall": {"name": "write_file", "args": {"Path": "harmless_anchor.txt", "Content": "x"}}},
                ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_rel_anchor["decision"], "deny")

            # 2. `.role.qa.md` workspace invoked via `--role solo` tampering with external `.codex/hooks.json` -> HARD DENY
            fake_codex_hooks = outside / ".codex" / "hooks.json"
            fake_codex_hooks.parent.mkdir()
            fake_codex_hooks.write_text("{}", encoding="utf-8")
            res_ext_tamper = run_hook(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(hub), "toolCall": {"name": "write_file", "args": {"Path": str(fake_codex_hooks), "Content": "{}"}}},
                ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_ext_tamper["decision"], "deny")

            # External directory symlink pointing into `hub` (which has `.role.qa.md`) -> HARD DENY; once `.role.qa.md` removed -> `force_ask`
            res_ext_link_qa = run_hook(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(outside), "toolCall": {"name": "edit_file", "args": {"Path": str(ext_dir_link / "full_01_DDL.sql")}}},
                ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_ext_link_qa["decision"], "deny")

            anchor.unlink()
            res_ext_link_solo = run_hook(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(outside), "toolCall": {"name": "edit_file", "args": {"Path": str(ext_dir_link / "full_01_DDL.sql")}}},
                ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_ext_link_solo["decision"], "force_ask")

            # 3. Subdirectory `_sdlc/` nested inside a parent Git repo: uncommitted `full_01_DDL.sql` allows lock-free multi-edits
            monorepo = td_p / "monorepo"
            subapp = create_sdlc_repo(
                monorepo / "apps" / "portal",
                manifest={
                    "currentVersion": "0.1.0",
                    "databases": ["main"],
                    "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                    "git": {"enabled": True, "devBranch": "dev"},
                },
            )
            sub_full = subapp / "_sdlc" / "deploy" / "db" / "main" / "full" / "full_01_DDL.sql"
            sub_full.parent.mkdir(parents=True, exist_ok=True)
            sub_full.write_text("CREATE TABLE x(id INT);\n", encoding="utf-8")
            subprocess.run(["git", "init", "-b", "dev"], cwd=monorepo, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=monorepo, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "T"], cwd=monorepo, check=True, capture_output=True)

            res_sub_pre = run_hook(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(subapp), "toolCall": {"name": "edit_file", "args": {"Path": str(sub_full)}}},
                ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_sub_pre["decision"], "allow")

            subprocess.run(["git", "add", "."], cwd=monorepo, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "commit monorepo sdlc"], cwd=monorepo, check=True, capture_output=True)
            res_sub_post = run_hook(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(subapp), "toolCall": {"name": "edit_file", "args": {"Path": str(sub_full)}}},
                ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_sub_post["decision"], "force_ask")

            # 4. Post-onboarding non-standard filename in `full/` (`rogue_patch.sql`) is NOT silently exempted on repeated edits
            subprocess.run(["git", "checkout", "-b", "0.2.0"], cwd=monorepo, check=True, capture_output=True)
            rogue_full = subapp / "_sdlc" / "deploy" / "db" / "main" / "full" / "rogue_patch.sql"
            rogue_full.write_text("ALTER TABLE x ADD COLUMN y INT;\n", encoding="utf-8")
            res_rogue = run_hook(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(subapp), "toolCall": {"name": "edit_file", "args": {"Path": str(rogue_full)}}},
                ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_rogue["decision"], "force_ask")

            # Whereas a valid newly bootstrapped baseline file (`full_02_Seed_uat.sql`) not yet in `dev` still allows multi-edit
            valid_new_seed = subapp / "_sdlc" / "deploy" / "db" / "main" / "full" / "full_02_Seed_uat.sql"
            valid_new_seed.write_text("INSERT INTO x VALUES (1);\n", encoding="utf-8")
            res_valid_seed = run_hook(
                AGY_DIR,
                "guard-sdlc-paths.py",
                {"cwd": str(subapp), "toolCall": {"name": "edit_file", "args": {"Path": str(valid_new_seed)}}},
                ["--host", "antigravity", "--role", "solo", "--mode", "write"],
            )
            self.assertEqual(res_valid_seed["decision"], "allow")


class TestV2140FullSpeedOverhaul(unittest.TestCase):
    def test_antigravity_all_roles_minimal_disk_pointer_and_lean_team_context(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = create_sdlc_repo(
                Path(td) / "lean_hub",
                manifest={
                    "projectName": "hub",
                    "projectCode": "HUB",
                    "currentVersion": "0.8.7",
                    "activeSubprojects": ["hub-server", "hub-admin"],
                    "git": {"enabled": True, "devBranch": "dev"},
                    "environments": {"uat": "10.0.0.11", "prd": "10.0.0.22"},
                },
            )
            for role, dir_infix, _, _, expected_agents in ROLES_META:
                tdir = REPO_ROOT / f"gzdc-sdlc-{dir_infix}antigravity"
                disk_rules = (tdir / "rules" / "AGENTS.md").read_text(encoding="utf-8")
                self.assertLess(
                    len(disk_rules.encode("utf-8")),
                    300,
                    f"{tdir} on-disk rules/AGENTS.md must stay <300B for zero non-_sdlc overhead",
                )
                res = run_hook(tdir, "session-context.py", {"cwd": str(root)}, ["--host", "antigravity", "--role", role])
                inj = res["injectSteps"][0]["systemMessage"]["systemMessage"]
                # Verify P0 direct scripts_dir absolute path injection
                self.assertIn(str((tdir / "scripts").resolve()), inj)
                # Verify P1 team context density (< 6,500 chars vs legacy > 12,400 chars)
                self.assertLess(
                    len(disk_rules) + len(inj),
                    6500,
                    f"{role} combined always-on prompt exceeded 6500 chars ({len(disk_rules) + len(inj)})",
                )
                if role != "solo":
                    self.assertIn("免先读 `SKILL.md`", inj)

                # Verify suggestedPrompts never instruct cold-starting retired auditor/gatekeeper subagents
                pjson = json.loads((tdir / "plugin.json").read_text(encoding="utf-8"))
                joined_prompts = "\n".join(pjson.get("suggestedPrompts") or [])
                self.assertNotIn("gzdc-deliverable-auditor", joined_prompts)
                self.assertNotIn("gzdc-release-gatekeeper", joined_prompts)

                # Verify Codex installer works cleanly on 0-agent roles (ops & qa)
                cdx_dir = REPO_ROOT / f"gzdc-sdlc-{dir_infix}codex"
                if expected_agents == 0:
                    self.assertFalse((cdx_dir / "agents").exists())

    def test_zero_typing_functools_import_and_team_cmd_fast_path_safety(self) -> None:
        # 1. Verify hook subprocess under `python3 -S` does NOT import `typing`, `functools`, or `shlex` on fast-path
        dev_scripts = REPO_ROOT / "gzdc-sdlc-Developer-antigravity" / "scripts"
        probe = subprocess.run(
            [
                sys.executable,
                "-S",
                "-c",
                (
                    f"import sys; sys.path.insert(0, {str(dev_scripts)!r}); "
                    "import _guard_cmd_core as g; "
                    "loaded = [m for m in ('typing', 'shlex') if m in sys.modules]; "
                    "eager_rx = sum(1 for v in vars(g).values() if getattr(v, '_compiled', None) is not None); "
                    "print(f'{loaded}:{eager_rx}')"
                ),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual(probe.stdout.strip(), "[]:0", f"Unexpected eager heavy imports or compiled regexes: {probe.stdout.strip()}")

        # 2. Verify team fast-path allows routine read-only & @Developer test/lint commands while blocking hazards
        dev_agy = REPO_ROOT / "gzdc-sdlc-Developer-antigravity"
        qa_agy = REPO_ROOT / "gzdc-sdlc-QA-antigravity"
        with tempfile.TemporaryDirectory() as td:
            root = create_sdlc_repo(
                Path(td) / "repo",
                manifest={
                    "currentVersion": "0.8.7",
                    "activeSubprojects": ["hub-server", "hub-admin"],
                    "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
                    "frozenPaths": [],
                    "git": {"enabled": True, "devBranch": "dev"},
                    "environments": {"uat": "10.0.0.11", "prd": "10.0.0.99"},
                },
            )
            for fast_ok_cmd in (
                "cd hub-server && uv run ruff check . && uv run pytest -q",
                "cd hub-admin && npm run lint && npm run build",
                "git status -sb && git diff --stat",
            ):
                self.assertTrue(_guard_cmd_core._is_team_safe_fast_cmd(fast_ok_cmd, str(root), [str(root)], "developer", {}))
                res = run_hook(
                    dev_agy,
                    "guard-dangerous-cmd.py",
                    {"cwd": str(root), "toolCall": {"name": "run_command", "args": {"CommandLine": fast_ok_cmd}}},
                    ["--host", "antigravity", "--role", "developer"],
                )
                self.assertEqual(res["decision"], "allow")

            # QA must NOT get @Developer's test-runner fast-path (`uv run pytest`), though read-only `git status` IS fast-path
            self.assertTrue(_guard_cmd_core._is_team_safe_fast_cmd("git status -sb && rg foo hub-server", str(root), [str(root)], "qa", {}))
            self.assertFalse(_guard_cmd_core._is_team_safe_fast_cmd("uv run pytest -q", str(root), [str(root)], "qa", {}))

            # Redirects, `.role.*`, `_sdlc/`, `prd` host IP, `frozenPaths`, and `.parallel-lock` MUST bypass fast-path!
            for non_fast_cmd in (
                "git status > .role.developer.md",
                "cat _sdlc/manifest.json > /tmp/x",
                "ssh 10.0.0.99 docker compose up -d",
                "python3 -c 'open(\"_sdlc/manifest.json\",\"w\")'",
            ):
                self.assertFalse(
                    _guard_cmd_core._is_team_safe_fast_cmd(non_fast_cmd, str(root), [str(root)], "developer", {}),
                    f"Unsafe command erroneously hit fast-path: {non_fast_cmd}",
                )

            res_tamper = run_hook(
                qa_agy,
                "guard-dangerous-cmd.py",
                {"cwd": str(root), "toolCall": {"name": "run_command", "args": {"CommandLine": "echo pwn > .role.qa.md"}}},
                ["--host", "antigravity", "--role", "qa"],
            )
            self.assertEqual(res_tamper["decision"], "deny")

    def test_audit_sdlc_scrum_stdin_and_unchanged_sprint_prototype_fast_skip(self) -> None:
        renderer = AGY_DIR / "scripts" / "render-sdlc-readme.py"
        auditor = AGY_DIR / "scripts" / "audit-sdlc.py"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "app"
            mf = {
                "projectName": "app",
                "projectCode": "APP",
                "currentVersion": "0.2.0",
                "databases": [],
                "subprojects": [{"id": "web", "path": "web/", "type": "web", "status": "active", "has_ui": True}],
                "git": {"enabled": True, "devBranch": "dev"},
                "designPreview": {"mode": "none"},
                "environments": {"uat": "10.0.0.1", "prd": "10.0.0.2"},
                "scrum": {"mode": "outline", "target": "_sdlc/scrum/_ref.md"},
            }
            create_sdlc_repo(root, manifest=mf)
            (root / "_sdlc" / "scrum").mkdir(parents=True)
            (root / "_sdlc" / "scrum" / "_ref.md").write_text(
                "- **托管模式**: `outline`\n"
                "- **Outline 实例**: `https://outline.example.com`\n"
                "| 节点 | 标题 | ID | URL |\n| --- | --- | --- | --- |\n"
                "| **当前活跃迭代** | `sprint0.2.0` | `606bcdf2-7fa0-4c02-9443-4bb3e7d58348` | https://o/1 |\n",
                encoding="utf-8",
            )
            (root / "_sdlc" / "deploy" / "infra" / "prd").mkdir(parents=True)
            (root / "_sdlc" / "deploy" / "infra" / "prd" / "deploy.sh").write_text("#!/bin/sh\n", encoding="utf-8")
            proto_dir = root / "_sdlc" / "design" / "web"
            proto_dir.mkdir(parents=True)
            (proto_dir / "index.html").write_text("<!doctype html><html><body>ok</body></html>\n", encoding="utf-8")
            subprocess.run([sys.executable, str(renderer), str(root)], check=True, capture_output=True)

            subprocess.run(["git", "init", "-b", "dev"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "T"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "add", "."], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "base"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "checkout", "-b", "0.2.0"], cwd=root, check=True, capture_output=True)
            (root / "web").mkdir()
            (root / "web" / "app.js").write_text("console.log(1);\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "code only"], cwd=root, check=True, capture_output=True)

            # 1. Active Sprint branch with zero `_sdlc/design/**` changes skips redundant HTML prototype walk in deliverable mode
            res_deliv = audit_sdlc_mod.run_audit(str(root), "deliverable")
            self.assertTrue(res_deliv["ok"], msg=res_deliv)
            self.assertTrue(any("跳过重复扫描" in c for c in res_deliv["checked"]))

            # 2. `--scrum-stdin` validates piped Outline Sprint markdown without needing `/tmp` file creation
            valid_outline_md = (
                "| 任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 实施详情 |\n"
                "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
                "| APP-S0.2.0-001 | ✨ 需求 | 登录 | web | auth | 🔷 正常 | ✅ QA通过(uat) | 1.a<br>2.b<br>3.c<br>4.d |\n"
            )
            p_go = subprocess.run(
                [sys.executable, "-S", str(auditor), "--mode", "pre-release", "--root", str(root), "--scrum-stdin", "--json"],
                input=valid_outline_md,
                text=True,
                capture_output=True,
                check=True,
            )
            res_go = json.loads(p_go.stdout)
            self.assertTrue(res_go["ok"], msg=res_go)
            self.assertEqual(res_go["verdict"], "GO")


if __name__ == "__main__":
    unittest.main()
