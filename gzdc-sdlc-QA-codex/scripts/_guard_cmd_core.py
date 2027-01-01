#!/usr/bin/env python3
"""PreToolUse hook for shell command tools: Guard destructive CLI/SQL/Git ops, prd deploy confirmation, role boundaries, and shell bypasses into full/ or frozenPaths."""

from __future__ import annotations

import json
import os
import sys

if False:  # pragma: no cover
    from typing import Any

from _sdlc_utils import (
    OPS_ALLOWED_DB_FULL_DIR_RE,
    PARALLEL_LOCK_REL,
    PRD_DEPLOY_LOCK_REL,
    PRD_DEPLOY_LOCK_RELS,
    RE_IGNORECASE,
    _re,
    begin_turn_caches,
    build_pre_tool_decision,
    check_global_or_anchor_tamper,
    check_role_write_restriction,
    detect_hub_role_anchor,
    end_turn_caches,
    extract_tool_invocation,
    find_all_sdlc_roots,
    find_hub_anchor_root,
    get_base_dir,
    get_configured_worktree_roots,
    get_frozen_patterns,
    get_parallel_lock_protected_patterns,
    get_protected_full_patterns,
    has_active_archive_lock,
    has_active_init_lock,
    has_active_parallel_lock,
    has_active_prd_deploy_lock,
    is_ops_allowed_env_config_dir,
    is_ops_initial_full_env_seed,
    is_qa_allowed_doc_dir,
    is_techlead_initial_sdlc_test_bootstrap,
    lazy_re,
    load_manifest,
    match_parallel_lock_protected,
    matches_sdlc_pattern,
    resolve_host,
    resolve_role,
    split_worktree_path,
    strip_leading_dot_slash,
    walk_up_for_sdlc,
)


def _shlex_split(s: str) -> list[str]:
    import shlex

    return shlex.split(s, posix=True)

SAFE_EPHEMERAL_DIRS = frozenset(
    {
        "dist",
        "build",
        "out",
        "target",
        "bin",
        "obj",
        "coverage",
        ".nyc_output",
        ".next",
        ".nuxt",
        ".output",
        ".svelte-kit",
        ".astro",
        ".turbo",
        ".vite",
        ".parcel-cache",
        ".webpack",
        ".rollup.cache",
        ".docusaurus",
        "storybook-static",
        ".storybook-static",
        ".vercel",
        ".netlify",
        ".serverless",
        ".cache",
        ".eslintcache",
        ".gradle",
        ".dart_tool",
        "Pods",
        "node_modules",
        "vendor",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".tox",
        ".nox",
        "eggs",
        ".eggs",
        "htmlcov",
        "test-results",
        "playwright-report",
        "tmp",
        ".tmp",
        "temp",
        ".temp",
        "logs",
    }
)

SAFE_SYS_TMP_PREFIXES = ("/tmp/", "/private/tmp/", "/var/tmp/", "/var/folders/")

CLI_DANGEROUS_PATTERNS = [
    (r"\bhelm\s+uninstall\b", "Helm Release 卸载 (helm uninstall)"),
    (r"\baz\s+[^\n;|&]*\b(delete|purge|remove)\b", "Azure 云资源删除/清除 (az delete/purge)"),
    (
        r"\b(aws|gcloud|terraform)\s+[^\n;|&]*\b(delete|destroy|terminate|purge|rm)\b",
        "云资源销毁/删除命令",
    ),
]

SQL_DROP_DB_OR_SCHEMA_RE = lazy_re(r"\bDROP\s+(?:DATABASE|SCHEMA)\b", RE_IGNORECASE)
SQL_DROP_TABLE_RE = lazy_re(r"\bDROP\s+TABLE\b", RE_IGNORECASE)
SQL_NON_IDEMPOTENT_DROP_RE = lazy_re(
    r"\bDROP\s+(?:INDEX|VIEW|MATERIALIZED\s+VIEW|FUNCTION|PROCEDURE|TRIGGER|TYPE)\b(?!\s+IF\s+EXISTS\b)",
    RE_IGNORECASE,
)
SQL_TRUNCATE_RE = lazy_re(
    r"(?:\bTRUNCATE\s+TABLE\b|\bTRUNCATE\s+[a-zA-Z0-9_.\"]+\s*(?:;|CASCADE\b|RESTRICT\b|RESTART\s+IDENTITY\b|CONTINUE\s+IDENTITY\b))",
    RE_IGNORECASE,
)

READONLY_SEARCH_VIEW_VERBS = frozenset(
    {
        "rg",
        "ripgrep",
        "grep",
        "egrep",
        "fgrep",
        "ag",
        "ack",
        "head",
        "tail",
        "wc",
        "sort",
        "uniq",
        "cut",
        "tr",
        "less",
        "more",
        "cat",
        "nl",
        "diff",
        "col",
        "echo",
        "printf",
    }
)
READONLY_GIT_SUBCOMMANDS = frozenset(
    {"grep", "log", "diff", "show", "status", "blame", "branch", "tag", "rev-parse"}
)

DB_CLIENT_VERBS = frozenset(
    {
        "psql",
        "mysql",
        "mariadb",
        "pgcli",
        "mycli",
        "sqlcmd",
        "clickhouse-client",
        "mongosh",
        "redis-cli",
    }
)
LOCAL_LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "[::1]"})
LOCAL_SOCKET_PREFIXES = ("/tmp/", "/private/tmp/", "/var/run/", "/run/")
LOCAL_DB_URI_RE = lazy_re(
    r"^(?:postgres(?:ql)?|mysql|mariadb|mongodb|sqlserver|clickhouse|redis)://(?:[^@\s]*@)?(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?(?:/|\?|$)",
    RE_IGNORECASE,
)
PROD_TOKEN_RE = lazy_re(r"(?:^|[^a-zA-Z0-9])pr(?:o)?d(?:uction)?(?:$|[^a-zA-Z0-9])", RE_IGNORECASE)

SAFE_K8S_TEST_NAMESPACE_RE = lazy_re(
    r"(?:^|[-_])(?:dev|develop|test|testing|uat|cs|local|qa|staging|sandbox)(?:$|[-_0-9])",
    RE_IGNORECASE,
)
SAFE_K8S_TEST_RESOURCES = frozenset(
    {
        "pod",
        "pods",
        "po",
        "deployment",
        "deployments",
        "deploy",
        "service",
        "services",
        "svc",
        "job",
        "jobs",
        "cronjob",
        "cronjobs",
        "cj",
        "configmap",
        "configmaps",
        "cm",
        "statefulset",
        "statefulsets",
        "sts",
        "daemonset",
        "daemonsets",
        "ds",
        "replicaset",
        "replicasets",
        "rs",
        "ingress",
        "ingresses",
        "ing",
    }
)
KUBECTL_FLAGS_WITH_VALUE = frozenset(
    {
        "-n",
        "--namespace",
        "-f",
        "--filename",
        "-k",
        "--kustomize",
        "-l",
        "--selector",
        "--field-selector",
        "-o",
        "--output",
        "--grace-period",
        "--timeout",
        "--wait",
        "--cascade",
        "--context",
        "--cluster",
        "--user",
        "--kubeconfig",
        "-s",
        "--server",
    }
)

DOCKER_VOLUME_OR_PRUNE_RE = lazy_re(
    r"\bdocker\s+(?:volume\s+(?:rm|prune)|system\s+prune)\b",
    RE_IGNORECASE,
)
DOCKER_COMPOSE_DOWN_VOL_RE = lazy_re(
    r"\bdocker(?:\s+compose|-compose)\b[^\n;|&]*\bdown\b[^\n;|&]*(?:\s-[a-zA-Z]*v\b|\s--volumes\b)",
    RE_IGNORECASE,
)
LOCAL_DEV_COMPOSE_FILE_RE = lazy_re(
    r"(?:^|/)(?:docker-)?compose[._-](?:local|dev|develop|test|testing|qa|uat|cs|staging)\.ya?ml$",
    RE_IGNORECASE,
)
LOCAL_DEV_DIR_SEGMENTS = frozenset({"local", "dev", "develop", "test", "testing", "qa", "uat", "cs", "staging"})

MSG_FLAG_SINGLE_QUOTE_RE = lazy_re(r"((?:^|\s)(?:-m\s*|--message(?:=|\s+)))'[^']*'")
MSG_FLAG_SAFE_DOUBLE_QUOTE_RE = lazy_re(
    r'((?:^|\s)(?:-m\s*|--message(?:=|\s+)))"(?:[^"\\$`]|\\.)*"'
)
ECHO_SINGLE_QUOTE_RE = lazy_re(r"'[^']*'")
ECHO_SAFE_DOUBLE_QUOTE_RE = lazy_re(r'"(?:[^"\\$`]|\\.)*"')
HEREDOC_START_RE = lazy_re(
    r"<<(-?)\s*(?:'([A-Za-z0-9_]+)'|\"([A-Za-z0-9_]+)\"|\\([A-Za-z0-9_]+)|([A-Za-z0-9_]+))"
)

RM_PRECHECK_RE = lazy_re(r"\brm\b")
KUBECTL_DELETE_RE = lazy_re(r"\bkubectl\b[^\n;|&]*\bdelete\b", RE_IGNORECASE)

SHELL_SEGMENT_SPLIT_RE = lazy_re(r"(?:&&|\|\||[;|\n]|\$\(|`)")
PIPELINE_LIST_SPLIT_RE = lazy_re(r"(?:&&|\|\||[;\n])")

REDIRECT_TARGET_RE = lazy_re(
    r"""(?:^|[\s;|&()])(?:\d?>>?|&>>?|>\|)\s*(?!&)(?:'([^']+)'|"([^"]+)"|([^\s;|&'"`()]+))"""
)
INLINE_SCRIPT_WRITE_PATTERNS = (
    lazy_re(r"""open\s*\(\s*['"]([^'"]+)['"]\s*,\s*(?:mode\s*=\s*)?['"][^'"]*[wa+x]"""),
    lazy_re(r"""Path\s*\(\s*['"]([^'"]+)['"]\s*\)\s*\.\s*write_(?:text|bytes)\s*\("""),
    lazy_re(r"""(?:writeFileSync|appendFileSync|writeFile|appendFile)\s*\(\s*['"]([^'"]+)['"]"""),
    lazy_re(r"""(?:shutil\.(?:copy2?|copyfile|move)|os\.(?:replace|rename))\s*\(\s*['"][^'"]+['"]\s*,\s*['"]([^'"]+)['"]"""),
)
INLINE_SCRIPT_VAR_ASSIGN_PATTERNS = (
    lazy_re(r"""\b([A-Za-z_]\w*)\s*=\s*(?:[A-Za-z_][\w.]*\.)?Path\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
    lazy_re(r"""\b([A-Za-z_]\w*)\s*=\s*['"]([^'"]+)['"]"""),
)
INLINE_SCRIPT_VAR_WRITE_PATTERNS = (
    lazy_re(r"""\b([A-Za-z_]\w*)\s*\.\s*write_(?:text|bytes)\s*\("""),
    lazy_re(r"""\bopen\s*\(\s*([A-Za-z_]\w*)\s*,\s*(?:mode\s*=\s*)?['"][^'"]*[wa+x]"""),
    lazy_re(r"""(?:writeFileSync|appendFileSync|writeFile|appendFile)\s*\(\s*([A-Za-z_]\w*)\s*[,)]"""),
    lazy_re(r"""(?:shutil\.(?:copy2?|copyfile|move)|os\.(?:replace|rename))\s*\([^,]+,\s*([A-Za-z_]\w*)\s*\)"""),
)
INLINE_SCRIPT_VAR_DELETE_PATTERNS = (
    lazy_re(r"""\b([A-Za-z_]\w*)\s*\.\s*unlink\s*\("""),
    lazy_re(r"""(?:os\.(?:remove|unlink)|shutil\.rmtree|unlinkSync|rmSync)\s*\(\s*([A-Za-z_]\w*)\s*[,)]"""),
)
INLINE_SCRIPT_DELETE_PATTERNS = (
    lazy_re(r"""(?:os\.(?:remove|unlink)|shutil\.rmtree|unlinkSync|rmSync)\s*\(\s*['"]([^'"]+)['"]"""),
    lazy_re(r"""Path\s*\(\s*['"]([^'"]+)['"]\s*\)\s*\.\s*unlink\s*\("""),
)
PARALLEL_SAFE_GIT_SUBCOMMANDS = frozenset(
    {
        "status",
        "diff",
        "log",
        "show",
        "rev-parse",
        "ls-files",
        "grep",
        "blame",
        "cat-file",
        "symbolic-ref",
        "describe",
        "version",
        "help",
    }
)
PARALLEL_MUTATING_BRANCH_FLAGS = frozenset(
    {
        "-d",
        "-D",
        "--delete",
        "-m",
        "-M",
        "--move",
        "-c",
        "-C",
        "--copy",
        "-f",
        "--force",
        "-u",
        "--set-upstream-to",
        "--unset-upstream",
        "--edit-description",
    }
)
PARALLEL_QUERY_BRANCH_FLAGS = frozenset(
    {"--list", "-l", "--contains", "--no-contains", "--merged", "--no-merged", "--points-at"}
)

PRD_EXEC_RE = lazy_re(
    r"(?:"
    r"\b(?:kubectl\s+(?:apply|replace|patch|rollout)|helm\s+(?:install|upgrade)|(?:sh|bash|zsh)\s+)[^\n;|&]*_sdlc/deploy/infra/prd(?:/|\b)"
    r"|\bdocker(?:\s+compose|-compose)\b(?=[^\n;|&]*\bup\b)[^\n;|&]*_sdlc/deploy/infra/prd(?:/|\b)"
    r"|(?:^|[;&|]\s*)(?:\./)?_sdlc/deploy/infra/prd/\S+"
    r")",
    RE_IGNORECASE,
)

HUB_LOCAL_DEPLOY_EXEC_RE = lazy_re(
    r"(?:"
    r"\b(?:kubectl\s+(?:apply|replace|patch|rollout)|helm\s+(?:install|upgrade)|(?:sh|bash|zsh)\s+)[^\n;|&]*_sdlc/deploy/infra/local(?:/|\b)"
    r"|\bdocker(?:\s+compose|-compose)\b(?=[^\n;|&]*\b(?:up|start|restart|run)\b)[^\n;|&]*(?:_sdlc/deploy/infra/local(?:/|\b)|(?:docker-)?compose[._-]local\.ya?ml\b)"
    r"|(?:^|[;&|]\s*)(?:\./)?_sdlc/deploy/infra/local/\S+"
    r")",
    RE_IGNORECASE,
)

ARCHIVED_DEPLOY_EXEC_RE = lazy_re(
    r"(?:"
    r"\b(?:kubectl\s+(?:apply|replace|patch|rollout)|helm\s+(?:install|upgrade)|(?:sh|bash|zsh)\s+)[^\n;|&]*_sdlc/_archived(?:/|\b)"
    r"|\bdocker(?:\s+compose|-compose)\b(?=[^\n;|&]*\b(?:up|start|restart|run)\b)[^\n;|&]*_sdlc/_archived(?:/|\b)"
    r"|(?:^|[;&|]\s*)(?:\./)?_sdlc/_archived/\S+"
    r")",
    RE_IGNORECASE,
)


def split_pipeline_list(cmd: str) -> list[str]:
    """Split shell command on unquoted `&&`, `||`, `;`, or newline while preserving quoted strings."""
    segments: list[str] = []
    buf: list[str] = []
    in_sq = False
    in_dq = False
    i = 0
    n = len(cmd)

    while i < n:
        ch = cmd[i]
        if in_sq:
            buf.append(ch)
            if ch == "'":
                in_sq = False
            i += 1
            continue

        if ch == "\\" and i + 1 < n:
            buf.append(ch)
            buf.append(cmd[i + 1])
            i += 2
            continue

        if in_dq:
            buf.append(ch)
            if ch == '"':
                in_dq = False
            i += 1
            continue

        if ch == "'":
            in_sq = True
            buf.append(ch)
            i += 1
            continue
        if ch == '"':
            in_dq = True
            buf.append(ch)
            i += 1
            continue

        if cmd.startswith("&&", i) or cmd.startswith("||", i):
            segments.append("".join(buf))
            buf = []
            i += 2
            continue
        if ch in (";", "\n"):
            segments.append("".join(buf))
            buf = []
            i += 1
            continue

        buf.append(ch)
        i += 1

    if buf:
        segments.append("".join(buf))
    return segments


def split_pipe_stages(pipe_seg: str) -> list[str]:
    """Split a pipeline segment on unquoted single `|` while preserving quoted strings."""
    stages: list[str] = []
    buf: list[str] = []
    in_sq = False
    in_dq = False
    i = 0
    n = len(pipe_seg)

    while i < n:
        ch = pipe_seg[i]
        if in_sq:
            buf.append(ch)
            if ch == "'":
                in_sq = False
            i += 1
            continue

        if ch == "\\" and i + 1 < n:
            buf.append(ch)
            buf.append(pipe_seg[i + 1])
            i += 2
            continue

        if in_dq:
            buf.append(ch)
            if ch == '"':
                in_dq = False
            i += 1
            continue

        if ch == "'":
            in_sq = True
            buf.append(ch)
            i += 1
            continue
        if ch == '"':
            in_dq = True
            buf.append(ch)
            i += 1
            continue

        if ch == "|" and not pipe_seg.startswith("||", i):
            stages.append("".join(buf))
            buf = []
            i += 1
            continue

        buf.append(ch)
        i += 1

    if buf:
        stages.append("".join(buf))
    return stages


def split_exec_subsegments(cmd: str) -> list[str]:
    """Split on unquoted `;`, `|`, `&&`, `||`, `\n`, plus unquoted/double-quoted `$(` and backticks."""
    segments: list[str] = []
    buf: list[str] = []
    in_sq = False
    in_dq = False
    i = 0
    n = len(cmd)

    while i < n:
        ch = cmd[i]
        if in_sq:
            buf.append(ch)
            if ch == "'":
                in_sq = False
            i += 1
            continue

        if ch == "\\" and i + 1 < n:
            buf.append(ch)
            buf.append(cmd[i + 1])
            i += 2
            continue

        if cmd.startswith("$(", i):
            segments.append("".join(buf))
            buf = []
            i += 2
            continue
        if ch == "`":
            segments.append("".join(buf))
            buf = []
            i += 1
            continue

        if in_dq:
            buf.append(ch)
            if ch == '"':
                in_dq = False
            i += 1
            continue

        if ch == "'":
            in_sq = True
            buf.append(ch)
            i += 1
            continue
        if ch == '"':
            in_dq = True
            buf.append(ch)
            i += 1
            continue

        if cmd.startswith("&&", i) or cmd.startswith("||", i):
            segments.append("".join(buf))
            buf = []
            i += 2
            continue
        if ch in (";", "|", "\n"):
            segments.append("".join(buf))
            buf = []
            i += 1
            continue

        buf.append(ch)
        i += 1

    if buf:
        segments.append("".join(buf))
    return segments


def strip_non_piped_heredocs(cmd: str) -> str:
    """Strip literal heredoc bodies fed into non-piped `cat`/`tee` file writes while preserving header redirect lines."""
    if "<<" not in cmd or "\n" not in cmd:
        return cmd

    lines = cmd.splitlines(keepends=True)
    out: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        m = HEREDOC_START_RE.search(line)
        if not m:
            out.append(line)
            i += 1
            continue

        allow_tabs = m.group(1) == "-"
        quoted_marker = m.group(2) or m.group(3) or m.group(4)
        unquoted_marker = m.group(5)
        marker = quoted_marker or unquoted_marker or ""
        is_quoted = bool(quoted_marker)

        # Isolate the sub-segment containing this heredoc operator
        prefix_before_hd = line[: m.start()]
        last_sep_end = 0
        for sep_m in _re().finditer(r"(?:&&|\|\||;)", prefix_before_hd):
            last_sep_end = sep_m.end()
        seg_from_start = line[last_sep_end:]
        next_sep_m = _re().search(r"(?:&&|\|\||;)", seg_from_start)
        heredoc_seg = seg_from_start[: next_sep_m.start()] if next_sep_m else seg_from_start

        is_pure_file_writer = False
        if "|" not in heredoc_seg and "$(" not in heredoc_seg and "`" not in heredoc_seg:
            seg_before_op = heredoc_seg.split("<<", 1)[0].strip().lstrip("(").strip()
            try:
                parts = _shlex_split(seg_before_op)
            except Exception:
                parts = seg_before_op.split()
            idx = 0
            while idx < len(parts) and "=" in parts[idx]:
                idx += 1
            if idx < len(parts) and os.path.basename(parts[idx]) in ("cat", "tee"):
                is_pure_file_writer = True

        body_lines: list[str] = []
        j = i + 1
        found_end = False
        while j < n:
            cand = lines[j].rstrip("\r\n")
            if allow_tabs:
                cand = cand.lstrip("\t")
            if cand == marker:
                found_end = True
                break
            body_lines.append(lines[j])
            j += 1

        if not found_end:
            out.append(line)
            i += 1
            continue

        body_text = "".join(body_lines)
        can_strip_body = is_pure_file_writer and (
            is_quoted or ("$" not in body_text and "`" not in body_text)
        )
        out.append(line)
        if not can_strip_body:
            out.extend(body_lines)
        out.append(lines[j])
        i = j + 1

    return "".join(out)


def sanitize_cmd_for_pattern_scan(cmd: str) -> str:
    """Strip non-executable literal message strings (-m '...', standalone echo '...', non-piped cat/tee heredocs)."""
    out = strip_non_piped_heredocs(cmd)
    out = MSG_FLAG_SINGLE_QUOTE_RE.sub(r"\1''", out)
    out = MSG_FLAG_SAFE_DOUBLE_QUOTE_RE.sub(r'\1""', out)

    # Only sanitize echo/printf segments that are NOT piped into another command (so `echo 'DROP TABLE x' | psql` is still caught)
    re_mod = _re()
    rebuilt: list[str] = []
    parts = re_mod.split(r"(;|&&|\|\||\n)", out)
    for part in parts:
        if part in (";", "&&", "||", "\n") or "|" in part:
            rebuilt.append(part)
            continue
        stripped = part.lstrip()
        if re_mod.match(r"^(?:echo|printf)\b", stripped):
            cleaned_seg = ECHO_SINGLE_QUOTE_RE.sub("''", part)
            cleaned_seg = ECHO_SAFE_DOUBLE_QUOTE_RE.sub('""', cleaned_seg)
            rebuilt.append(cleaned_seg)
        else:
            rebuilt.append(part)
    return "".join(rebuilt)


_SHELL_IDENT_RE = lazy_re(r"^[A-Za-z_][A-Za-z0-9_]*$")
_BRACED_SIMPLE_VAR_RE = lazy_re(r"^\{([A-Za-z_][A-Za-z0-9_]*)\}")
_BARE_SIMPLE_VAR_RE = lazy_re(r"^([A-Za-z_][A-Za-z0-9_]*)")
_CONTROL_OPEN_WORDS = frozenset({"if", "case", "while", "until"})
_CONTROL_BRANCH_WORDS = frozenset({"then", "elif", "else", "do"})
_CONTROL_CLOSE_WORDS = frozenset({"fi", "esac", "done"})


def split_pipeline_list_with_seps(cmd: str) -> list[tuple[str, str]]:
    """Split shell command on unquoted `&&`, `||`, `;`, or newline, preserving `(segment, trailing_sep)`."""
    items: list[tuple[str, str]] = []
    buf: list[str] = []
    in_sq = False
    in_dq = False
    i = 0
    n = len(cmd)

    while i < n:
        ch = cmd[i]
        if in_sq:
            buf.append(ch)
            if ch == "'":
                in_sq = False
            i += 1
            continue

        if ch == "\\" and i + 1 < n:
            buf.append(ch)
            buf.append(cmd[i + 1])
            i += 2
            continue

        if in_dq:
            buf.append(ch)
            if ch == '"':
                in_dq = False
            i += 1
            continue

        if ch == "'":
            in_sq = True
            buf.append(ch)
            i += 1
            continue
        if ch == '"':
            in_dq = True
            buf.append(ch)
            i += 1
            continue

        if cmd.startswith("&&", i) or cmd.startswith("||", i):
            sep = cmd[i : i + 2]
            items.append(("".join(buf), sep))
            buf = []
            i += 2
            continue
        if ch in (";", "\n"):
            items.append(("".join(buf), ch))
            buf = []
            i += 1
            continue

        buf.append(ch)
        i += 1

    if buf:
        items.append(("".join(buf), ""))
    return items


def expand_vars_in_shell_text(text: str, var_map: dict[str, str]) -> str:
    """Expand known static `$VAR` / `${VAR}` outside single quotes while preserving shell quoting."""
    if not var_map or "$" not in text:
        return text

    out: list[str] = []
    in_sq = False
    in_dq = False
    i = 0
    n = len(text)

    def format_val(val: str, quoted: bool) -> str:
        if quoted:
            return (
                val.replace("\\", "\\\\")
                .replace('"', '\\"')
                .replace("$", "\\$")
                .replace("`", "\\`")
            )
        if any(c.isspace() for c in val) and not any(c in val for c in "*?["):
            escaped = (
                val.replace("\\", "\\\\")
                .replace('"', '\\"')
                .replace("$", "\\$")
                .replace("`", "\\`")
            )
            return f'"{escaped}"'
        return val

    while i < n:
        ch = text[i]
        if in_sq:
            out.append(ch)
            if ch == "'":
                in_sq = False
            i += 1
            continue

        if ch == "\\" and i + 1 < n:
            out.append(ch)
            out.append(text[i + 1])
            i += 2
            continue

        if ch == "'" and not in_dq:
            in_sq = True
            out.append(ch)
            i += 1
            continue

        if ch == '"':
            in_dq = not in_dq
            out.append(ch)
            i += 1
            continue

        if ch == "$" and i + 1 < n:
            tail = text[i + 1 :]
            bm = _BRACED_SIMPLE_VAR_RE.match(tail)
            if bm:
                vname = bm.group(1)
                if vname in var_map:
                    out.append(format_val(var_map[vname], in_dq))
                    i += 1 + len(bm.group(0))
                    continue
            sm = _BARE_SIMPLE_VAR_RE.match(tail)
            if sm:
                vname = sm.group(1)
                if vname in var_map:
                    out.append(format_val(var_map[vname], in_dq))
                    i += 1 + len(vname)
                    continue

        out.append(ch)
        i += 1

    return "".join(out)


def expand_static_shell_vars(cmd: str) -> str:
    """Resolve unambiguous top-level static variable assignments (`WT=...` -> `"$WT"` / `"${WT}"`).

    Uses strict single-assignment (SSA) tracking: any variable assigned dynamic expressions (`$(...)`,
    backticks, unknown `$VAR`), reassigned to a different value, or modified inside conditional/loop
    branches (`if`/`else`/`||`/`for`/`read`/`unset`) is permanently tainted and left unexpanded.
    """
    if "$" not in cmd or "=" not in cmd:
        return cmd

    var_map: dict[str, str] = {}
    tainted: set[str] = set()
    branch_depth = 0
    prev_sep = ""
    rebuilt: list[str] = []

    for seg, sep in split_pipeline_list_with_seps(cmd):
        expanded_seg = expand_vars_in_shell_text(seg, var_map)
        rebuilt.append(expanded_seg)
        rebuilt.append(sep)

        seg_is_conditional = prev_sep == "||"
        prev_sep = sep

        stripped = expanded_seg.strip()
        if not stripped:
            continue

        # Assignments inside pipelines run in subshells or depend on stdin; taint any LHS names
        if len(split_pipe_stages(expanded_seg)) > 1:
            for m in _re().finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)=", stripped):
                vname = m.group(1)
                tainted.add(vname)
                var_map.pop(vname, None)
            continue

        try:
            tokens = _shlex_split(stripped)
        except Exception:
            for m in _re().finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)=", stripped):
                vname = m.group(1)
                tainted.add(vname)
                var_map.pop(vname, None)
            continue

        t_idx = 0
        while t_idx < len(tokens):
            kw = tokens[t_idx]
            if kw in _CONTROL_OPEN_WORDS:
                branch_depth += 1
                seg_is_conditional = True
                t_idx += 1
                continue
            if kw in _CONTROL_BRANCH_WORDS:
                seg_is_conditional = True
                t_idx += 1
                continue
            if kw in _CONTROL_CLOSE_WORDS:
                branch_depth = max(0, branch_depth - 1)
                t_idx += 1
                continue
            if kw in ("for", "select"):
                branch_depth += 1
                seg_is_conditional = True
                if t_idx + 1 < len(tokens) and _SHELL_IDENT_RE.match(tokens[t_idx + 1]):
                    loop_var = tokens[t_idx + 1]
                    tainted.add(loop_var)
                    var_map.pop(loop_var, None)
                t_idx = len(tokens)
                break
            break

        rem = tokens[t_idx:]
        if not rem:
            continue

        first_verb = os.path.basename(rem[0])
        if first_verb in ("eval", "source", "."):
            tainted.update(var_map.keys())
            var_map.clear()
            continue

        if first_verb in ("unset", "read"):
            for arg in rem[1:]:
                if not arg.startswith("-") and _SHELL_IDENT_RE.match(arg):
                    tainted.add(arg)
                    var_map.pop(arg, None)
            continue

        assign_tokens = rem
        if first_verb in ("export", "local", "readonly"):
            non_flag_assigns = [a for a in rem[1:] if not a.startswith("-")]
            if not non_flag_assigns:
                continue
            assign_tokens = non_flag_assigns

        # Only record standalone assignment statements (`A=1 B=2` or `export A=1`), not per-command env prefixes
        if all("=" in tok and not tok.startswith("-") for tok in assign_tokens):
            parsed_pairs: list[tuple[str, str]] = []
            all_valid_idents = True
            for tok in assign_tokens:
                k, v = tok.split("=", 1)
                if not _SHELL_IDENT_RE.match(k):
                    all_valid_idents = False
                    break
                parsed_pairs.append((k, v))

            if all_valid_idents:
                for k, v in parsed_pairs:
                    is_safe_static = (
                        "$" not in v
                        and "`" not in v
                        and not any(c in v for c in ";|&<>\r\n")
                    )
                    if (
                        branch_depth > 0
                        or seg_is_conditional
                        or not is_safe_static
                        or k in tainted
                        or (k in var_map and var_map[k] != v)
                    ):
                        tainted.add(k)
                        var_map.pop(k, None)
                    else:
                        var_map[k] = v

    return "".join(rebuilt)


def resolve_cd_dir(current_cwd: str, target_dir: str) -> str:
    if not target_dir or target_dir == "-":
        return current_cwd
    if target_dir == "~":
        return os.path.expanduser("~")
    if target_dir.startswith("~/"):
        return os.path.abspath(os.path.expanduser(target_dir))
    if os.path.isabs(target_dir):
        return os.path.abspath(target_dir)
    return os.path.abspath(os.path.join(current_cwd, target_dir)) if current_cwd else ""


def _strip_subshell_and_braces(stage: str) -> str:
    cleaned = stage.strip()
    while cleaned.startswith("("):
        cleaned = cleaned[1:].lstrip()
    while cleaned.endswith(")") and not cleaned.endswith("\\)"):
        cleaned = cleaned[:-1].rstrip()
    return cleaned


def parse_stage_verb_and_parts(stage: str) -> tuple[str, list[str], int, dict[str, str]]:
    """Parse a single shell stage into (verb, parts, verb_idx, env_assignments), unwrapping subshells/braces/command prefixes."""
    cleaned = _strip_subshell_and_braces(stage)
    if not cleaned:
        return "", [], 0, {}
    try:
        parts = _shlex_split(cleaned)
    except Exception:
        return "", [], 0, {}
    if not parts:
        return "", [], 0, {}

    while parts and parts[-1] == "}":
        parts.pop()
    while parts and parts[0] == "{":
        parts = parts[1:]
    if not parts:
        return "", [], 0, {}

    env_map: dict[str, str] = {}
    idx = 0
    while idx < len(parts):
        tok = parts[idx]
        b_tok = os.path.basename(tok)
        if b_tok == "sudo":
            idx += 1
            while idx < len(parts) and parts[idx].startswith("-"):
                s_flag = parts[idx]
                if s_flag == "--":
                    idx += 1
                    break
                if s_flag in ("-u", "-g", "-C", "-D", "-R", "-T", "-p") and idx + 1 < len(parts):
                    idx += 2
                else:
                    idx += 1
            continue
        if "=" in tok and not tok.startswith("-"):
            k, v = tok.split("=", 1)
            if k.isidentifier():
                env_map[k] = v
                idx += 1
                continue
        if b_tok == "env":
            e_idx = idx + 1
            while e_idx < len(parts):
                et = parts[e_idx]
                if et == "--":
                    e_idx += 1
                    break
                if et in ("-u", "--unset", "-C", "--chdir", "-S", "--split-string") and e_idx + 1 < len(parts):
                    e_idx += 2
                    continue
                if et.startswith("-"):
                    e_idx += 1
                    continue
                if "=" in et:
                    ek, ev = et.split("=", 1)
                    if ek.isidentifier():
                        env_map[ek] = ev
                        e_idx += 1
                        continue
                break
            if e_idx < len(parts):
                idx = e_idx
                continue
            break
        if b_tok == "command":
            c_idx = idx + 1
            is_lookup = False
            while c_idx < len(parts) and parts[c_idx].startswith("-"):
                cf = parts[c_idx]
                if cf == "--":
                    c_idx += 1
                    break
                if "v" in cf[1:] or "V" in cf[1:]:
                    is_lookup = True
                    break
                c_idx += 1
            if not is_lookup and c_idx < len(parts):
                idx = c_idx
                continue
            break
        if b_tok in ("builtin", "nohup"):
            if idx + 1 < len(parts):
                idx += 1
                continue
            break
        if b_tok == "time":
            t_idx = idx + 1
            while t_idx < len(parts) and parts[t_idx] in ("-p", "--portability", "--"):
                t_idx += 1
                if parts[t_idx - 1] == "--":
                    break
            if t_idx < len(parts):
                idx = t_idx
                continue
            break
        if b_tok == "nice":
            n_idx = idx + 1
            while n_idx < len(parts) and parts[n_idx].startswith("-"):
                if parts[n_idx] in ("-n", "--adjustment") and n_idx + 1 < len(parts):
                    n_idx += 2
                else:
                    n_idx += 1
            if n_idx < len(parts):
                idx = n_idx
                continue
            break
        if b_tok == "timeout":
            to_idx = idx + 1
            while to_idx < len(parts) and parts[to_idx].startswith("-"):
                tf = parts[to_idx]
                if tf == "--":
                    to_idx += 1
                    break
                if tf in ("-k", "--kill-after", "-s", "--signal") and to_idx + 1 < len(parts):
                    to_idx += 2
                else:
                    to_idx += 1
            if to_idx + 1 < len(parts):
                idx = to_idx + 1
                continue
            break
        if b_tok == "stdbuf":
            sb_idx = idx + 1
            while sb_idx < len(parts) and parts[sb_idx].startswith("-"):
                sf = parts[sb_idx]
                if sf == "--":
                    sb_idx += 1
                    break
                if sf in ("-i", "-o", "-e") and sb_idx + 1 < len(parts):
                    sb_idx += 2
                else:
                    sb_idx += 1
            if sb_idx < len(parts):
                idx = sb_idx
                continue
            break
        break

    if idx >= len(parts):
        return "", parts, idx, env_map
    return os.path.basename(parts[idx]), parts, idx, env_map


def expand_nested_shell_commands(
    sanitized_cmd: str, base_dir: str, max_depth: int = 3
) -> list[tuple[str, str]]:
    """Return `(effective_cwd, sanitized_cmd)` plus recursively unwrapped local `sh/bash/zsh -c` and `eval` scripts."""
    out: list[tuple[str, str]] = [(base_dir, sanitized_cmd)]
    if max_depth <= 0:
        return out

    effective_cwd = base_dir
    for pipe_seg in split_pipeline_list(sanitized_cmd):
        seg_str = pipe_seg.strip()
        if not seg_str:
            continue
        stages = split_pipe_stages(seg_str)
        if len(stages) == 1:
            verb_cd, parts_cd, idx_cd, _ = parse_stage_verb_and_parts(seg_str)
            if verb_cd == "cd" and idx_cd + 1 < len(parts_cd):
                effective_cwd = resolve_cd_dir(effective_cwd, parts_cd[idx_cd + 1])
                continue

        sub_cwd = effective_cwd
        for raw_sub in split_exec_subsegments(seg_str):
            sub = raw_sub.strip()
            if not sub:
                continue
            verb, parts, idx, _ = parse_stage_verb_and_parts(sub)
            if not verb:
                continue
            if verb == "cd" and idx + 1 < len(parts):
                sub_cwd = resolve_cd_dir(sub_cwd, parts[idx + 1])
                continue
            rest = parts[idx + 1 :]
            if verb in ("sh", "bash", "zsh") and rest:
                has_c = False
                has_noexec = False
                r_i = 0
                while r_i < len(rest):
                    tok = rest[r_i]
                    if tok == "--":
                        r_i += 1
                        break
                    if tok == "--noexec":
                        has_noexec = True
                        r_i += 1
                        continue
                    if tok in ("-o", "+o") and r_i + 1 < len(rest):
                        if rest[r_i + 1] == "noexec":
                            has_noexec = (tok == "-o")
                        r_i += 2
                        continue
                    if tok.startswith("-") and not tok.startswith("--") and len(tok) > 1:
                        flags = tok[1:]
                        if "n" in flags:
                            has_noexec = True
                        if "c" in flags:
                            has_c = True
                            r_i += 1
                            break
                        r_i += 1
                        continue
                    if tok.startswith("+") and len(tok) > 1:
                        r_i += 1
                        continue
                    break
                if has_c and not has_noexec and r_i < len(rest):
                    inner_raw = rest[r_i]
                    if inner_raw.strip():
                        inner_sanitized = expand_static_shell_vars(
                            sanitize_cmd_for_pattern_scan(inner_raw)
                        )
                        out.extend(
                            expand_nested_shell_commands(
                                inner_sanitized, sub_cwd, max_depth=max_depth - 1
                            )
                        )
            elif verb == "eval" and rest:
                inner_raw = " ".join(rest).strip()
                if inner_raw:
                    inner_sanitized = expand_static_shell_vars(
                        sanitize_cmd_for_pattern_scan(inner_raw)
                    )
                    out.extend(
                        expand_nested_shell_commands(
                            inner_sanitized, sub_cwd, max_depth=max_depth - 1
                        )
                    )
    return out


def is_readonly_search_or_view_pipeline(pipe_seg: str) -> bool:
    """Return True if every stage in a pipeline is a pure read-only search/filter/git-inspect command."""
    stripped = pipe_seg.strip()
    if not stripped:
        return True
    if "$(" in stripped or "`" in stripped:
        return False

    stages = split_pipe_stages(stripped)
    saw_stage = False
    for stage in stages:
        st = stage.strip()
        if not st:
            continue
        try:
            parts = _shlex_split(st.lstrip("(").rstrip(")").strip())
        except Exception:
            return False
        if not parts:
            continue

        idx = 0
        while idx < len(parts) and "=" in parts[idx] and not parts[idx].startswith("-"):
            k = parts[idx].split("=", 1)[0]
            if not k.isidentifier():
                break
            idx += 1
        if idx >= len(parts):
            continue
        if parts[idx] == "sudo":
            return False

        verb = os.path.basename(parts[idx])
        saw_stage = True
        if verb in READONLY_SEARCH_VIEW_VERBS:
            continue

        if verb == "git":
            g_idx = idx + 1
            while g_idx < len(parts):
                gt = parts[g_idx]
                if gt in ("-C", "-c", "--git-dir", "--work-tree") and g_idx + 1 < len(parts):
                    g_idx += 2
                    continue
                if gt.startswith("-"):
                    g_idx += 1
                    continue
                break
            if g_idx < len(parts) and parts[g_idx] in READONLY_GIT_SUBCOMMANDS:
                continue
            return False

        return False

    return saw_stage


_SEARCH_PATTERN_VERBS = frozenset({"rg", "ripgrep", "grep", "egrep", "fgrep", "ag", "ack"})
_SEARCH_FLAGS_WITH_PATTERN = frozenset(
    {"-e", "--regexp", "-g", "--glob", "--include", "--exclude", "--exclude-dir", "-t", "--type", "-m", "--max-count", "-A", "-B", "-C"}
)
_HTTP_OR_TEST_PAYLOAD_VERBS = frozenset({"curl", "wget", "http", "https", "xh", "pytest"})


def _extract_stage_path_tokens(stage_str: str) -> list[str]:
    """Extract candidate path tokens from a single pipeline stage, skipping regex pattern arguments of search tools."""
    verb, parts, idx, _ = parse_stage_verb_and_parts(stage_str)
    if verb in _SEARCH_PATTERN_VERBS or (
        verb == "git" and idx + 1 < len(parts) and parts[idx + 1] in ("grep", "log")
    ):
        start_i = idx + 2 if verb == "git" else idx + 1
        out_paths: list[str] = []
        has_explicit_flag_pattern = False
        positional: list[str] = []
        after_dd = False
        i = start_i
        while i < len(parts):
            tok = parts[i]
            if after_dd:
                positional.append(tok)
                i += 1
                continue
            if tok == "--":
                after_dd = True
                i += 1
                continue
            if tok in ("-e", "--regexp", "-S", "-G") and i + 1 < len(parts):
                has_explicit_flag_pattern = True
                i += 2
                continue
            if tok.startswith(("--regexp=", "-e")) and len(tok) > 2:
                has_explicit_flag_pattern = True
                i += 1
                continue
            if tok in ("-f", "--file") and i + 1 < len(parts):
                out_paths.append(parts[i + 1])
                has_explicit_flag_pattern = True
                i += 2
                continue
            if tok in _SEARCH_FLAGS_WITH_PATTERN and i + 1 < len(parts):
                i += 2
                continue
            if tok.startswith("-"):
                i += 1
                continue
            positional.append(tok)
            i += 1
        if verb == "git" and parts[idx + 1] == "log":
            out_paths.extend(positional)
        elif has_explicit_flag_pattern:
            out_paths.extend(positional)
        elif len(positional) >= 2:
            out_paths.extend(positional[1:])
        return out_paths

    try:
        tokens = _shlex_split(stage_str)
    except Exception:
        tokens = _re().split(r"[\s'\"`|;&<>()]+", stage_str)

    extracted: list[str] = []
    for tok in tokens:
        t = tok.strip().lstrip(">").strip("'\"")
        if not t:
            continue
        if not t.startswith("-"):
            extracted.append(t)
        if "=" in t:
            _, val = t.split("=", 1)
            val = val.strip("'\"")
            if val:
                extracted.append(val)
    return extracted


def extract_candidate_tokens_with_cwd(cmd: str, base_dir: str) -> list[tuple[str, str]]:
    """Extract (effective_cwd, candidate_path_token) pairs across command segments."""
    results: list[tuple[str, str]] = []
    effective_cwd = base_dir

    for pipe_seg in split_pipeline_list(cmd):
        seg_str = pipe_seg.strip()
        if not seg_str:
            continue

        for stage in split_pipe_stages(seg_str):
            st = stage.strip()
            if not st:
                continue
            for tok in _extract_stage_path_tokens(st):
                results.append((effective_cwd, tok))

        for m in REDIRECT_TARGET_RE.finditer(seg_str):
            dest = (m.group(1) or m.group(2) or m.group(3) or "").strip()
            if dest:
                results.append((effective_cwd, dest))

        if len(split_pipe_stages(seg_str)) == 1:
            verb, parts, idx, _ = parse_stage_verb_and_parts(seg_str)
            if verb == "cd" and idx + 1 < len(parts):
                effective_cwd = resolve_cd_dir(effective_cwd, parts[idx + 1])

    return results


def _extract_inline_script_var_targets(st: str) -> list[tuple[str, str]]:
    """Resolve 1-hop variable assignments (`p = Path('...')` / `p = '...'`) used in inline script writes/deletes."""
    var_paths: dict[str, str] = {}
    for apat in INLINE_SCRIPT_VAR_ASSIGN_PATTERNS:
        for am in apat.finditer(st):
            vname, vpath = am.group(1), am.group(2).strip()
            if vname and vpath and vpath != "/dev/null":
                var_paths[vname] = vpath
    if not var_paths:
        return []
    found: list[tuple[str, str]] = []
    for wpat in INLINE_SCRIPT_VAR_WRITE_PATTERNS:
        for wm in wpat.finditer(st):
            dest = var_paths.get(wm.group(1), "")
            if dest:
                found.append((dest, "inline"))
    for dpat in INLINE_SCRIPT_VAR_DELETE_PATTERNS:
        for dm in dpat.finditer(st):
            dest = var_paths.get(dm.group(1), "")
            if dest:
                found.append((dest, "inline-delete"))
    return found


def _expand_copy_dest_targets(
    effective_cwd: str, srcs: list[str], dest: str, verb: str
) -> list[tuple[str, str, str]]:
    """Expand `cp`/`install`/`mv`/`rsync` targets, resolving `dest_dir/<basename(src)>` when copying into an existing/trailing-slash directory."""
    if not dest or dest == "/dev/null":
        return []
    exp_d = os.path.expanduser(dest)
    abs_d = (
        os.path.abspath(exp_d)
        if os.path.isabs(exp_d)
        else (os.path.abspath(os.path.join(effective_cwd, exp_d)) if effective_cwd else "")
    )
    is_dir_dest = (
        dest.endswith("/")
        or dest in (".", "..")
        or (bool(abs_d) and os.path.isdir(abs_d))
    )
    if is_dir_dest and srcs:
        out: list[tuple[str, str, str]] = []
        has_wild = False
        for s in srcs:
            s_clean = s.rstrip("/")
            bname = os.path.basename(s_clean)
            if not bname or bname in (".", "..") or any(ch in s for ch in "*?["):
                has_wild = True
                continue
            joined = os.path.join(dest.rstrip("/") or ".", bname)
            out.append((effective_cwd, joined, verb))
        if has_wild or not out:
            out.append((effective_cwd, dest, verb))
        return out
    return [(effective_cwd, dest, verb)]


def extract_explicit_shell_write_targets_with_cwd_and_verbs(
    cmd: str, base_dir: str
) -> list[tuple[str, str, str]]:
    """Extract (effective_cwd, explicit_write_destination, verb) triples without flagging 2>&1 or read-only inputs."""
    targets: list[tuple[str, str, str]] = []
    effective_cwd = base_dir

    for pipe_seg in split_pipeline_list(cmd):
        seg_str = pipe_seg.strip()
        if not seg_str:
            continue

        stages = split_pipe_stages(seg_str)
        for stage in stages:
            st = stage.strip()
            if not st:
                continue

            for m in REDIRECT_TARGET_RE.finditer(st):
                dest = (m.group(1) or m.group(2) or m.group(3) or "").strip()
                if dest and dest != "/dev/null":
                    targets.append((effective_cwd, dest, "redirect"))

            for pat in INLINE_SCRIPT_WRITE_PATTERNS:
                for im in pat.finditer(st):
                    dest = im.group(1).strip()
                    if dest and dest != "/dev/null":
                        targets.append((effective_cwd, dest, "inline"))

            for pat in INLINE_SCRIPT_DELETE_PATTERNS:
                for im in pat.finditer(st):
                    dest = im.group(1).strip()
                    if dest and dest != "/dev/null":
                        targets.append((effective_cwd, dest, "inline-delete"))

            for v_dest, v_kind in _extract_inline_script_var_targets(st):
                targets.append((effective_cwd, v_dest, v_kind))

            verb, parts, idx, _ = parse_stage_verb_and_parts(st)
            if not verb:
                continue

            raw_args = parts[idx + 1 :]
            non_flags = [p for p in raw_args if not p.startswith("-")]

            if verb == "cd" and len(stages) == 1 and idx + 1 < len(parts):
                effective_cwd = resolve_cd_dir(effective_cwd, parts[idx + 1])
                continue

            if verb == "tee":
                for p in non_flags:
                    if p != "/dev/null":
                        targets.append((effective_cwd, p, verb))
            elif verb in ("cp", "install"):
                t_dir = ""
                skip_next = False
                pos_args: list[str] = []
                for a_i, arg in enumerate(raw_args):
                    if skip_next:
                        skip_next = False
                        continue
                    if arg in ("-t", "--target-directory") and a_i + 1 < len(raw_args):
                        t_dir = raw_args[a_i + 1]
                        skip_next = True
                        continue
                    if arg.startswith("--target-directory="):
                        t_dir = arg.split("=", 1)[1]
                        continue
                    if arg.startswith("-"):
                        continue
                    pos_args.append(arg)
                if t_dir:
                    targets.extend(_expand_copy_dest_targets(effective_cwd, pos_args, t_dir, verb))
                elif len(pos_args) >= 2:
                    targets.extend(
                        _expand_copy_dest_targets(effective_cwd, pos_args[:-1], pos_args[-1], verb)
                    )
            elif verb == "mv" and len(non_flags) >= 2:
                for p in non_flags[:-1]:
                    targets.append((effective_cwd, p, "mv"))
                targets.extend(
                    _expand_copy_dest_targets(effective_cwd, non_flags[:-1], non_flags[-1], "mv")
                )
            elif verb == "rsync":
                is_dry = any(
                    a in ("--dry-run", "--list-only")
                    or (a.startswith("-") and not a.startswith("--") and "n" in a[1:])
                    for a in raw_args
                )
                if not is_dry and len(non_flags) >= 2:
                    r_dest = non_flags[-1]
                    colon_pos = r_dest.find(":")
                    slash_pos = r_dest.find("/")
                    is_remote_dest = colon_pos > 0 and (slash_pos == -1 or colon_pos < slash_pos)
                    if not is_remote_dest:
                        targets.extend(
                            _expand_copy_dest_targets(effective_cwd, non_flags[:-1], r_dest, verb)
                        )
            elif verb == "patch":
                is_dry = "--dry-run" in raw_args
                if not is_dry:
                    patch_cwd = effective_cwd
                    out_file = ""
                    rej_file = ""
                    p_pos: list[str] = []
                    p_i = 0
                    while p_i < len(raw_args):
                        pa = raw_args[p_i]
                        if pa == "--":
                            p_pos.extend(raw_args[p_i + 1 :])
                            break
                        if pa == "<" and p_i + 1 < len(raw_args):
                            p_i += 2
                            continue
                        if pa.startswith("<") or pa in (">", ">>", "2>&1"):
                            p_i += 1
                            continue
                        if pa in ("-d", "--directory") and p_i + 1 < len(raw_args):
                            patch_cwd = resolve_cd_dir(patch_cwd, raw_args[p_i + 1])
                            p_i += 2
                            continue
                        if pa.startswith("--directory="):
                            patch_cwd = resolve_cd_dir(patch_cwd, pa.split("=", 1)[1])
                            p_i += 1
                            continue
                        if pa.startswith("-d") and len(pa) > 2 and not pa.startswith("--"):
                            patch_cwd = resolve_cd_dir(patch_cwd, pa[2:])
                            p_i += 1
                            continue
                        if pa in ("-o", "--output") and p_i + 1 < len(raw_args):
                            out_file = raw_args[p_i + 1]
                            p_i += 2
                            continue
                        if pa.startswith("--output="):
                            out_file = pa.split("=", 1)[1]
                            p_i += 1
                            continue
                        if pa.startswith("-o") and len(pa) > 2 and not pa.startswith("--"):
                            out_file = pa[2:]
                            p_i += 1
                            continue
                        if pa in ("-r", "--reject-file") and p_i + 1 < len(raw_args):
                            rej_file = raw_args[p_i + 1]
                            p_i += 2
                            continue
                        if pa.startswith("--reject-file="):
                            rej_file = pa.split("=", 1)[1]
                            p_i += 1
                            continue
                        if pa.startswith("-r") and len(pa) > 2 and not pa.startswith("--"):
                            rej_file = pa[2:]
                            p_i += 1
                            continue
                        if pa in ("-i", "--input", "-p", "--strip", "-B", "--prefix", "-Y", "--basename-prefix", "-z", "--suffix", "-F", "--fuzz", "-D", "--ifdef") and p_i + 1 < len(raw_args):
                            p_i += 2
                            continue
                        if pa.startswith("-"):
                            p_i += 1
                            continue
                        p_pos.append(pa)
                        p_i += 1
                    if rej_file and rej_file != "-":
                        targets.append((patch_cwd, rej_file, "patch"))
                    if out_file and out_file != "/dev/null":
                        targets.append((patch_cwd, out_file, "patch"))
                    elif p_pos:
                        targets.append((patch_cwd, p_pos[0], "patch"))
                    else:
                        targets.append((patch_cwd, ".", "patch-multifile"))
            elif verb == "find":
                f_roots: list[str] = []
                f_i = 0
                while f_i < len(raw_args):
                    fa = raw_args[f_i]
                    if fa in ("-H", "-L", "-P", "-E", "-X", "-s", "-x") and not f_roots:
                        f_i += 1
                        continue
                    if fa == "-f" and f_i + 1 < len(raw_args):
                        f_roots.append(raw_args[f_i + 1])
                        f_i += 2
                        continue
                    if fa.startswith("-") or fa in ("(", "!"):
                        break
                    f_roots.append(fa)
                    f_i += 1
                if not f_roots:
                    f_roots = ["."]
                preds = raw_args[f_i:]
                has_mutating_find = "-delete" in preds
                exact_names: list[str] = []
                for pi, pt in enumerate(preds):
                    if pt in ("-name", "-iname") and pi + 1 < len(preds):
                        nm = preds[pi + 1]
                        if nm and not any(ch in nm for ch in "*?["):
                            exact_names.append(nm)
                    if pt in ("-exec", "-execdir", "-ok", "-okdir") and pi + 1 < len(preds):
                        eb = os.path.basename(preds[pi + 1])
                        if eb in ("rm", "unlink", "rmdir", "mv", "cp", "install", "rsync", "sed", "perl", "tee", "truncate", "dd", "patch", "sh", "bash", "zsh", "python", "python3", "node"):
                            has_mutating_find = True
                if has_mutating_find:
                    for fr in f_roots:
                        targets.append((effective_cwd, fr, "find-delete"))
                        for enm in exact_names:
                            targets.append((effective_cwd, os.path.join(fr, enm), "find-delete"))
            elif verb == "git" and non_flags:
                git_sub = non_flags[0]
                if git_sub in ("mv", "rm") and len(non_flags) >= 2:
                    for p in non_flags[1:]:
                        targets.append((effective_cwd, p, f"git-{git_sub}"))
            elif verb in ("touch", "truncate", "rm", "unlink", "mkdir", "rmdir") and non_flags:
                for p in non_flags:
                    targets.append((effective_cwd, p, verb))
            elif verb == "ln" and len(non_flags) >= 2:
                targets.append((effective_cwd, non_flags[-1], verb))
            elif verb == "dd":
                for arg in raw_args:
                    if arg.startswith("of="):
                        dest = arg[3:].strip("'\"")
                        if dest and dest != "/dev/null":
                            targets.append((effective_cwd, dest, verb))
            elif verb in ("sed", "perl") and any(
                p == "--in-place"
                or p.startswith("--in-place=")
                or (p.startswith("-") and not p.startswith("--") and "i" in p[1:])
                for p in raw_args
            ):
                file_cands: list[str] = []
                has_explicit_script = False
                a_i = 0
                while a_i < len(raw_args):
                    arg = raw_args[a_i]
                    if arg == "-i" and verb == "sed" and a_i + 1 < len(raw_args) and raw_args[a_i + 1] == "":
                        a_i += 2
                        continue
                    if arg in ("-e", "-f", "--expression", "--file") and a_i + 1 < len(raw_args):
                        has_explicit_script = True
                        a_i += 2
                        continue
                    if (
                        arg.startswith("-")
                        and not arg.startswith("--")
                        and "e" in arg[1:]
                        and arg.endswith("e")
                        and a_i + 1 < len(raw_args)
                    ):
                        has_explicit_script = True
                        a_i += 2
                        continue
                    if arg.startswith(("--expression=", "--file=")):
                        has_explicit_script = True
                        a_i += 1
                        continue
                    if arg.startswith("-"):
                        a_i += 1
                        continue
                    if arg:
                        file_cands.append(arg)
                    a_i += 1
                actual_files = file_cands if has_explicit_script else file_cands[1:]
                for p in actual_files:
                    targets.append((effective_cwd, p, verb))

    return targets


def extract_explicit_shell_write_targets_with_cwd(cmd: str, base_dir: str) -> list[tuple[str, str]]:
    return [(c, t) for c, t, _ in extract_explicit_shell_write_targets_with_cwd_and_verbs(cmd, base_dir)]


def resolve_sdlc_target(
    roots: list[str],
    base_dir: str,
    raw_path: str,
    wt_roots: list[str] | None = None,
) -> tuple[str, bool, str]:
    """Resolve raw_path to (matched_sdlc_root, is_inside_an_sdlc_root, rel_posix).

    Also detects sibling worktrees (e.g. ../.WorkTree/<repo>/<TaskID>/...) via walk_up_for_sdlc
    and configured `worktreeRoot` prefixes (even before `_sdlc/` exists on disk inside the worktree)
    so shell commands launched from the main repo cannot bypass frozenPaths, full/, or role gates.
    """
    if not raw_path or raw_path.startswith("/dev/"):
        return "", False, ""

    expanded_raw = os.path.expanduser(raw_path)
    abs_tok = (
        os.path.abspath(expanded_raw)
        if os.path.isabs(expanded_raw)
        else (os.path.abspath(os.path.join(base_dir, expanded_raw)) if base_dir else "")
    )
    abs_posix = abs_tok.replace("\\", "/") if abs_tok else ""

    if abs_posix:
        for r in roots:
            r_base = r.replace("\\", "/").rstrip("/")
            if abs_posix == r_base:
                return r, True, "."
            r_norm = r_base + "/"
            if abs_posix.startswith(r_norm):
                return r, True, abs_posix[len(r_norm) :]

        wt_root = walk_up_for_sdlc(abs_tok)
        if wt_root:
            wt_base = wt_root.replace("\\", "/").rstrip("/")
            if abs_posix == wt_base:
                return wt_root, True, "."
            wt_norm = wt_base + "/"
            if abs_posix.startswith(wt_norm):
                return wt_root, True, abs_posix[len(wt_norm) :]

        wt_info = split_worktree_path(abs_posix, wt_roots)
        if (
            roots
            and wt_info is not None
            and len(wt_info[1]) >= 2
            and not any(any(ch in seg for ch in "*?[") for seg in wt_info[1][:2])
        ):
            repo_names = {os.path.basename(r.rstrip("/\\")): r for r in roots}
            if wt_info[1][0] in repo_names and len(wt_info[1]) >= 3:
                return repo_names[wt_info[1][0]], True, "/".join(wt_info[1][2:])
            if wt_info[1][1] == "_sdlc":
                return roots[0], True, "/".join(wt_info[1][1:])
            if len(wt_info[1]) >= 3:
                return roots[0], True, "/".join(wt_info[1][2:])

    if raw_path.startswith(SAFE_SYS_TMP_PREFIXES) or abs_posix.startswith(SAFE_SYS_TMP_PREFIXES):
        return "", False, ""

    if os.path.isabs(expanded_raw):
        return "", False, ""

    fallback_root = roots[0] if roots else ""
    clean_raw = strip_leading_dot_slash(raw_path)
    if clean_raw.startswith("../"):
        return "", False, ""
    return fallback_root, False, clean_raw


def is_task_worktree_dir(abs_posix: str, wt_roots: list[str] | None = None) -> bool:
    """Return True if abs_posix points to an isolated task worktree `<worktreeRoot>/<repo>/<task>[/...]`."""
    wt_info = split_worktree_path(abs_posix, wt_roots)
    if wt_info is None:
        return False
    wt_parts = wt_info[1]
    if len(wt_parts) < 2:
        return False
    return not any(any(ch in p for ch in "*?[") for p in wt_parts[:2])


def is_worktree_cleanup_target(
    abs_posix: str,
    raw_target: str,
    has_recursive: bool,
    wt_roots: list[str] | None = None,
) -> bool:
    """Allow removing `<worktreeRoot>/<repo>/<task>` or `<worktreeRoot>/<repo>` itself without wildcards.

    Subpaths deeper inside a worktree (`len(wt_parts) >= 3`) return False here so they still pass through
    `resolve_sdlc_target` (`_sdlc/`, `.git`, `frozenPaths`, and ephemeral/refactor checks).
    """
    wt_info = split_worktree_path(abs_posix, wt_roots)
    if wt_info is None:
        return False
    wt_parts = wt_info[1]
    if len(wt_parts) not in (1, 2):
        return False
    if any(any(ch in seg for ch in "*?[") for seg in wt_parts):
        return False
    if any(ch in raw_target for ch in "*?["):
        return False
    return True


def is_local_or_dev_compose_path(path_str: str) -> bool:
    norm = path_str.strip().strip("'\"").replace("\\", "/")
    if not norm or PROD_TOKEN_RE.search(norm):
        return False
    lower = norm.lower()
    if (
        "_sdlc/deploy/infra/local/" in lower
        or "_sdlc/deploy/infra/dev/" in lower
        or "_sdlc/deploy/infra/test/" in lower
        or "_sdlc/deploy/infra/uat/" in lower
        or "_sdlc/deploy/infra/cs/" in lower
    ):
        return True
    if LOCAL_DEV_COMPOSE_FILE_RE.search(lower):
        return True
    segs = [s for s in lower.split("/") if s and s != "."]
    # Check directory segments (excluding filename)
    return any(s in LOCAL_DEV_DIR_SEGMENTS for s in segs[:-1])


def is_local_or_dev_compose_invocation(compose_tokens: list[str], effective_cwd: str) -> bool:
    """Return True if a `docker compose` / `docker-compose` invocation explicitly targets local/dev/test."""
    compose_files: list[str] = []
    i = 0
    while i < len(compose_tokens):
        tok = compose_tokens[i]
        if tok in ("-f", "--file") and i + 1 < len(compose_tokens):
            compose_files.append(compose_tokens[i + 1])
            i += 2
            continue
        if tok.startswith("--file="):
            compose_files.append(tok.split("=", 1)[1])
            i += 1
            continue
        if tok.startswith("-f") and len(tok) > 2 and not tok.startswith("--"):
            compose_files.append(tok[2:])
            i += 1
            continue
        i += 1

    if compose_files:
        return all(is_local_or_dev_compose_path(cf) for cf in compose_files)

    cwd_norm = (effective_cwd or "").replace("\\", "/")
    if not cwd_norm or PROD_TOKEN_RE.search(cwd_norm):
        return False
    cwd_lower = cwd_norm.lower().rstrip("/") + "/"
    return (
        "/_sdlc/deploy/infra/local/" in cwd_lower
        or "/_sdlc/deploy/infra/dev/" in cwd_lower
        or "/_sdlc/deploy/infra/test/" in cwd_lower
        or "/_sdlc/deploy/infra/uat/" in cwd_lower
        or "/_sdlc/deploy/infra/cs/" in cwd_lower
    )


def check_dangerous_rm(
    sanitized_cmd: str,
    roots: list[str],
    base_dir: str,
    role: str,
    manifest_cache: dict[str, dict],
    wt_roots: list[str] | None = None,
) -> tuple[bool, bool]:
    """Gate destructive `rm`, returning `(is_dangerous, is_catastrophic)`."""
    if not RM_PRECHECK_RE.search(sanitized_cmd):
        return False, False

    def get_cached_manifest(r: str) -> dict:
        if r not in manifest_cache:
            manifest_cache[r] = load_manifest(r)
        return manifest_cache[r]

    effective_cwd = base_dir
    for raw_seg in split_exec_subsegments(sanitized_cmd):
        seg = raw_seg.strip()
        if not seg:
            continue
        verb, parts, idx, _ = parse_stage_verb_and_parts(seg)
        if not verb:
            if _re().search(r"\brm\b", seg) and _re().search(
                r"(?:\s-[a-zA-Z]*[rfR]|\s--(?:recursive|force)\b)", seg
            ):
                return True, True
            continue
        if verb == "cd" and idx + 1 < len(parts):
            effective_cwd = resolve_cd_dir(effective_cwd, parts[idx + 1])
            continue
        if verb != "rm":
            continue

        has_recursive = False
        has_force = False
        targets: list[str] = []
        after_double_dash = False
        for tok in parts[idx + 1 :]:
            if after_double_dash:
                targets.append(tok)
                continue
            if tok == "--":
                after_double_dash = True
                continue
            if tok.startswith("--"):
                if tok == "--recursive":
                    has_recursive = True
                elif tok == "--force":
                    has_force = True
                continue
            if tok.startswith("-") and len(tok) > 1:
                flags = tok[1:]
                if "r" in flags or "R" in flags:
                    has_recursive = True
                if "f" in flags:
                    has_force = True
                continue
            targets.append(tok)

        if not (has_recursive or has_force) or not targets:
            continue

        for raw_t in targets:
            t = raw_t.strip()
            if not t or "$" in t or "`" in t:
                return True, True

            t_stripped = t.rstrip("/") or "/"
            if t_stripped in ("/", "~", ".", "..", "*", ".*", "_sdlc", ".git") or t.startswith(
                ("~/*", "/*", "./*", "../*")
            ):
                return True, True

            t_expanded = os.path.expanduser(t)
            abs_t = (
                os.path.abspath(t_expanded)
                if os.path.isabs(t_expanded)
                else (os.path.abspath(os.path.join(effective_cwd, t_expanded)) if effective_cwd else "")
            )
            home_abs = os.path.abspath(os.path.expanduser("~"))
            if abs_t and abs_t == home_abs:
                return True, True
            abs_posix = abs_t.replace("\\", "/") if abs_t else ""

            norm_roots = [r.replace("\\", "/").rstrip("/") for r in roots]
            overlaps_workspace = bool(
                abs_posix
                and any(
                    abs_posix == nr
                    or abs_posix.startswith(nr + "/")
                    or nr.startswith(abs_posix + "/")
                    for nr in norm_roots
                )
            )
            if (
                abs_posix
                and not overlaps_workspace
                and split_worktree_path(abs_posix, wt_roots) is None
            ):
                matched_tmp_prefix = next(
                    (p for p in SAFE_SYS_TMP_PREFIXES if abs_posix.startswith(p)),
                    "",
                )
                if matched_tmp_prefix:
                    after_tmp = abs_posix[len(matched_tmp_prefix) :].strip("/")
                    if not after_tmp:
                        return True, True
                    if has_recursive and after_tmp in ("*", ".*"):
                        return True, False
                    continue
                if not has_recursive and not any(ch in t for ch in "*?["):
                    continue

            if (
                abs_posix
                and role in ("solo", "developer")
                and is_worktree_cleanup_target(abs_posix, t, has_recursive, wt_roots)
            ):
                continue

            matched_root, is_inside, rel = resolve_sdlc_target(roots, effective_cwd, t, wt_roots)
            if not is_inside and roots and not os.path.isabs(t_expanded) and not t_expanded.startswith(".."):
                is_inside = True
                rel = strip_leading_dot_slash(t_expanded)

            if not is_inside or not rel or rel in (".", "..") or rel.startswith("../"):
                return True, True

            # Block deleting the workspace root itself
            if abs_posix and any(abs_posix == nr for nr in norm_roots):
                return True, True
            if matched_root and abs_posix == matched_root.replace("\\", "/").rstrip("/"):
                return True, True

            rel_parts = [p for p in rel.split("/") if p]
            if not rel_parts or ".git" in rel_parts:
                return True, True

            if rel in PRD_DEPLOY_LOCK_RELS and not has_recursive:
                continue

            if rel_parts[0] == "_sdlc":
                if not has_recursive and rel in (
                    "_sdlc/.archive-lock",
                    "_sdlc/.init-lock",
                    "_sdlc/.prd-deploy-lock",
                    PARALLEL_LOCK_REL,
                ):
                    continue
                if (
                    role in ("solo", "tech-lead")
                    and len(rel_parts) >= 2
                    and rel_parts[1] == "scrum"
                    and rel != "_sdlc/scrum"
                    and (
                        (not has_recursive and rel.endswith(".md") and rel != "_sdlc/scrum/_ref.md")
                        or (rel_parts[2:] == ["completed"] and not any(ch in rel for ch in "*?["))
                    )
                ):
                    continue
                return True, (rel == "_sdlc")

            manifest = get_cached_manifest(matched_root) if matched_root else {}
            rel_clean = rel.rstrip("/")
            touches_frozen = False
            for fp in get_frozen_patterns(manifest):
                fp_clean = strip_leading_dot_slash(fp)
                if matches_sdlc_pattern(rel_clean, fp) or (
                    fp_clean and fp_clean.startswith(rel_clean + "/")
                ):
                    touches_frozen = True
                    break
            if touches_frozen:
                return True, False

            # Allow recursive or force cleanup inside known ephemeral/build/cache directories (including subpath globs like `dist/*`)
            has_safe_ephemeral_ancestor = any(
                (not any(ch in seg for ch in "*?[")) and seg in SAFE_EPHEMERAL_DIRS
                for seg in rel_parts
            )
            if has_safe_ephemeral_ancestor:
                continue

            if not has_recursive:
                # Non-recursive `rm -f <file>` is safe unless using broad directory wildcards
                if rel == "*" or rel.endswith("/*"):
                    return True, False
                continue

            # Recursive `rm -r` / `rm -rf` on non-ephemeral workspace paths: always forbid wildcards
            if any(ch in rel for ch in "*?["):
                return True, False

            # In `solo` mode, `@Tech-Lead` holding active `.init-lock`, or `@Developer` working inside an isolated task `.WorkTree`, allow concrete subdirectory cleanup/refactoring
            if (
                role == "solo"
                or (role == "tech-lead" and matched_root and has_active_init_lock(matched_root))
                or (role == "developer" and abs_posix and is_task_worktree_dir(abs_posix, wt_roots))
            ):
                subproj_roots = {
                    strip_leading_dot_slash(sp)
                    for sp in (manifest.get("activeSubprojects") or [])
                    if isinstance(sp, str) and strip_leading_dot_slash(sp) not in ("", ".")
                }
                if rel_clean in subproj_roots:
                    return True, False
                continue

            return True, False

    return False, False


def check_dangerous_kubectl_delete(sanitized_cmd: str) -> bool:
    """Allow workload/resource deletes inside explicit non-prod test namespaces (or `--dry-run`); gate all other `kubectl delete`."""
    if not KUBECTL_DELETE_RE.search(sanitized_cmd):
        return False

    for pipe_seg in split_pipeline_list(sanitized_cmd):
        if not KUBECTL_DELETE_RE.search(pipe_seg):
            continue
        if is_readonly_search_or_view_pipeline(pipe_seg):
            continue

        for raw_seg in split_exec_subsegments(pipe_seg):
            seg = raw_seg.strip()
            if not seg or not KUBECTL_DELETE_RE.search(seg):
                continue

            verb, parts, idx, _ = parse_stage_verb_and_parts(seg)
            if verb != "kubectl":
                return True

            tokens = parts[idx + 1 :]
            if "delete" not in tokens:
                continue

            # Dry-run checks never mutate live cluster state
            if any(
                t == "--dry-run" or (t.startswith("--dry-run=") and t != "--dry-run=none")
                for t in tokens
            ):
                continue

            if any(t in ("-A", "--all-namespaces", "--all") for t in tokens):
                return True

            namespace = ""
            manifest_files: list[str] = []
            positional_after_delete: list[str] = []
            seen_delete = False

            t_i = 0
            while t_i < len(tokens):
                tok = tokens[t_i]
                if tok == "delete" and not seen_delete:
                    seen_delete = True
                    t_i += 1
                    continue

                if tok in ("-n", "--namespace") and t_i + 1 < len(tokens):
                    namespace = tokens[t_i + 1]
                    t_i += 2
                    continue
                if tok.startswith("--namespace="):
                    namespace = tok.split("=", 1)[1]
                    t_i += 1
                    continue
                if tok.startswith("-n") and len(tok) > 2 and not tok.startswith("--"):
                    namespace = tok[2:]
                    t_i += 1
                    continue

                if tok in ("-f", "--filename", "-k", "--kustomize") and t_i + 1 < len(tokens):
                    manifest_files.append(tokens[t_i + 1])
                    t_i += 2
                    continue
                if tok.startswith(("--filename=", "--kustomize=")):
                    manifest_files.append(tok.split("=", 1)[1])
                    t_i += 1
                    continue

                if tok in KUBECTL_FLAGS_WITH_VALUE and t_i + 1 < len(tokens):
                    t_i += 2
                    continue
                if tok.startswith("-"):
                    t_i += 1
                    continue

                if seen_delete:
                    positional_after_delete.append(tok)
                t_i += 1

            if (
                not namespace
                or PROD_TOKEN_RE.search(namespace)
                or not SAFE_K8S_TEST_NAMESPACE_RE.search(namespace)
            ):
                return True

            if manifest_files:
                if positional_after_delete:
                    return True
                all_local_dev_files = True
                for mf in manifest_files:
                    mf_norm = strip_leading_dot_slash(mf)
                    if (
                        ".." in mf_norm.split("/")
                        or "/full/" in f"/{mf_norm}/"
                        or PROD_TOKEN_RE.search(mf_norm)
                        or not (
                            mf_norm.startswith("_sdlc/deploy/infra/local/")
                            or mf_norm.startswith("_sdlc/deploy/infra/dev/")
                            or mf_norm.startswith("_sdlc/deploy/infra/test/")
                            or mf_norm.startswith("_sdlc/deploy/infra/uat/")
                            or mf_norm.startswith("_sdlc/deploy/infra/cs/")
                            or "/_sdlc/deploy/infra/local/" in mf_norm
                            or "/_sdlc/deploy/infra/dev/" in mf_norm
                            or "/_sdlc/deploy/infra/test/" in mf_norm
                            or "/_sdlc/deploy/infra/uat/" in mf_norm
                            or "/_sdlc/deploy/infra/cs/" in mf_norm
                        )
                    ):
                        all_local_dev_files = False
                        break
                if not all_local_dev_files:
                    return True
                continue

            if not positional_after_delete:
                return True

            first_res = positional_after_delete[0].split("/", 1)[0]
            res_types = [r.strip().lower() for r in first_res.split(",") if r.strip()]
            if not res_types or any(rt not in SAFE_K8S_TEST_RESOURCES for rt in res_types):
                return True

    return False


def check_dangerous_docker_volume(sanitized_cmd: str, base_dir: str) -> bool:
    """Gate `docker volume rm/prune`, `docker system prune`, and non-local/dev `docker compose down -v`."""
    if not (
        DOCKER_VOLUME_OR_PRUNE_RE.search(sanitized_cmd)
        or DOCKER_COMPOSE_DOWN_VOL_RE.search(sanitized_cmd)
    ):
        return False

    effective_cwd = base_dir
    for pipe_seg in split_pipeline_list(sanitized_cmd):
        seg_str = pipe_seg.strip()
        if not seg_str:
            continue

        if len(split_pipe_stages(seg_str)) == 1:
            verb_cd, parts_cd, idx_cd, _ = parse_stage_verb_and_parts(seg_str)
            if verb_cd == "cd" and idx_cd + 1 < len(parts_cd):
                effective_cwd = resolve_cd_dir(effective_cwd, parts_cd[idx_cd + 1])
                continue

        if is_readonly_search_or_view_pipeline(seg_str):
            continue

        if DOCKER_VOLUME_OR_PRUNE_RE.search(seg_str):
            return True

        if DOCKER_COMPOSE_DOWN_VOL_RE.search(seg_str):
            for raw_sub in split_exec_subsegments(seg_str):
                sub = raw_sub.strip()
                if not sub or not DOCKER_COMPOSE_DOWN_VOL_RE.search(sub):
                    continue
                verb, parts, idx, _ = parse_stage_verb_and_parts(sub)
                if verb not in ("docker", "docker-compose"):
                    return True
                if not is_local_or_dev_compose_invocation(parts[idx:], effective_cwd):
                    return True

    return False


def is_explicit_local_dev_db_pipeline(pipe_seg: str, effective_cwd: str) -> bool:
    """Return True if a SQL command pipeline explicitly targets a local loopback/SQLite/local-dev-container DB."""
    if "$(" in pipe_seg or "`" in pipe_seg:
        return False
    if PROD_TOKEN_RE.search(pipe_seg):
        return False

    stages = [s.strip() for s in split_pipe_stages(pipe_seg) if s.strip()]
    if not stages:
        return False

    for st in stages:
        v, _, _, _ = parse_stage_verb_and_parts(st)
        if v in ("ssh", "kubectl"):
            return False

    verb, parts, idx, env_map = parse_stage_verb_and_parts(stages[-1])
    if not verb:
        return False
    args = parts[idx + 1 :]

    if verb == "sqlite3":
        return True

    def is_loopback_host_val(val: str) -> bool:
        cleaned = val.strip().strip("'\"")
        if not cleaned:
            return False
        if cleaned.startswith(LOCAL_SOCKET_PREFIXES):
            return True
        # Handle host:port or host,port (e.g. sqlcmd -S 127.0.0.1,1433)
        host_only = cleaned
        if not host_only.startswith("[") and host_only.count(":") == 1:
            host_only = host_only.split(":", 1)[0]
        elif "," in host_only:
            host_only = host_only.split(",", 1)[0]
        return host_only.lower() in LOCAL_LOOPBACK_HOSTS

    if verb in DB_CLIENT_VERBS:
        for env_key in ("PGHOST", "MYSQL_HOST"):
            if env_key in env_map and is_loopback_host_val(env_map[env_key]):
                return True

        a_i = 0
        while a_i < len(args):
            tok = args[a_i]
            if tok in ("-h", "--host", "-S") and a_i + 1 < len(args):
                if is_loopback_host_val(args[a_i + 1]):
                    return True
                a_i += 2
                continue
            if tok.startswith("--host="):
                if is_loopback_host_val(tok.split("=", 1)[1]):
                    return True
                a_i += 1
                continue
            if tok.startswith("-h") and len(tok) > 2 and not tok.startswith("--"):
                if is_loopback_host_val(tok[2:]):
                    return True
                a_i += 1
                continue
            if LOCAL_DB_URI_RE.match(tok):
                return True
            a_i += 1
        return False

    if verb == "docker" and args and args[0] == "exec":
        # Parse `docker exec [opts] <container> <cmd...>`
        e_i = 1
        exec_val_flags = {"-u", "--user", "-e", "--env", "--env-file", "-w", "--workdir"}
        while e_i < len(args):
            et = args[e_i]
            if et in exec_val_flags and e_i + 1 < len(args):
                e_i += 2
                continue
            if et.startswith("-"):
                e_i += 1
                continue
            break
        if e_i + 1 < len(args):
            rem_bins = {os.path.basename(x) for x in args[e_i + 1 :]}
            if rem_bins & (DB_CLIENT_VERBS | {"sqlite3"}):
                return True
        return False

    if verb in ("docker", "docker-compose"):
        has_exec_or_run = "exec" in args or "run" in args
        rem_bins = {os.path.basename(x) for x in args}
        if (
            has_exec_or_run
            and (rem_bins & (DB_CLIENT_VERBS | {"sqlite3"}))
            and is_local_or_dev_compose_invocation(parts[idx:], effective_cwd)
        ):
            return True

    return False


def check_dangerous_cli_and_sql(sanitized_cmd: str, base_dir: str) -> tuple[list[str], list[str]]:
    """Scan executable command segments for cloud/Helm destruction and non-local destructive SQL."""
    catastrophic: list[str] = []
    confirmable: list[str] = []
    effective_cwd = base_dir

    for pipe_seg in split_pipeline_list(sanitized_cmd):
        seg_str = pipe_seg.strip()
        if not seg_str:
            continue

        stages = [s.strip() for s in split_pipe_stages(seg_str) if s.strip()]
        if len(stages) == 1:
            verb_cd, parts_cd, idx_cd, _ = parse_stage_verb_and_parts(seg_str)
            if verb_cd == "cd" and idx_cd + 1 < len(parts_cd):
                effective_cwd = resolve_cd_dir(effective_cwd, parts_cd[idx_cd + 1])
                continue

        if is_readonly_search_or_view_pipeline(seg_str):
            continue

        for pattern, label in CLI_DANGEROUS_PATTERNS:
            if _re().search(pattern, seg_str, RE_IGNORECASE):
                catastrophic.append(label)

        stage_verbs = [parse_stage_verb_and_parts(st)[0] for st in stages]
        if stage_verbs and all(v in _HTTP_OR_TEST_PAYLOAD_VERBS for v in stage_verbs if v):
            continue

        has_drop_db_or_schema = bool(SQL_DROP_DB_OR_SCHEMA_RE.search(seg_str))
        has_drop_table = bool(SQL_DROP_TABLE_RE.search(seg_str))
        has_non_idemp_drop = bool(SQL_NON_IDEMPOTENT_DROP_RE.search(seg_str))
        has_truncate = bool(SQL_TRUNCATE_RE.search(seg_str))

        if not (has_drop_db_or_schema or has_drop_table or has_non_idemp_drop or has_truncate):
            continue

        if has_drop_db_or_schema:
            catastrophic.append("数据库高危 DROP 删库/删表语句")

        if has_drop_table or has_non_idemp_drop or has_truncate:
            if is_explicit_local_dev_db_pipeline(seg_str, effective_cwd):
                continue
            if has_drop_table and not has_drop_db_or_schema:
                confirmable.append("数据库高危 DROP 删库/删表语句")
            if has_non_idemp_drop:
                confirmable.append("数据库非幂等 DROP 对象删除语句（缺少 IF EXISTS）")
            if has_truncate:
                confirmable.append("数据库高危 TRUNCATE 清表语句")

    return list(dict.fromkeys(catastrophic)), list(dict.fromkeys(confirmable))


def _extract_prd_targets(roots: list[str], manifest_cache: dict[str, dict]) -> list[str]:
    """Extract configured `environments.prd` target host/IP/cluster tokens from manifest.json."""
    targets: list[str] = []
    for r in roots:
        m = manifest_cache.get(r)
        if m is None:
            m = load_manifest(r)
            manifest_cache[r] = m
        envs = m.get("environments")
        if not isinstance(envs, dict):
            continue
        raw_prd = envs.get("prd")
        candidates: list[str] = []
        if isinstance(raw_prd, str):
            candidates.append(raw_prd.strip())
        elif isinstance(raw_prd, dict):
            for k in ("target", "host", "url", "address", "kube_context"):
                v = str(raw_prd.get(k) or "").strip()
                if v:
                    candidates.append(v)
            for mk in ("domains", "subprojectUrls"):
                dm = raw_prd.get(mk)
                if isinstance(dm, dict):
                    for dv in dm.values():
                        sv = str(dv or "").strip()
                        if sv:
                            candidates.append(sv)
        for val in candidates:
            if not val:
                continue
            if "://" in val:
                from urllib.parse import urlsplit

                parsed = urlsplit(val)
                if parsed.hostname:
                    val = parsed.hostname.strip()
            else:
                if ":" in val and val.lower().startswith(("k8s:", "vm:", "docker:")):
                    val = val.split(":", 1)[1].strip()
                if "@" in val:
                    val = val.split("@", 1)[1].strip()
                if "/" in val:
                    val = val.split("/", 1)[0].strip()
                if not val.startswith("[") and val.count(":") == 1:
                    host_part, port_part = val.split(":", 1)
                    if port_part.isdigit():
                        val = host_part.strip()
            if val and val.lower() not in LOCAL_LOOPBACK_HOSTS and val not in targets:
                targets.append(val)
    return targets


def _is_inside_rel_dir(cwd_path: str, roots: list[str], rel_subpath: str) -> bool:
    if not cwd_path:
        return False
    norm_cwd = cwd_path.replace("\\", "/").rstrip("/")
    clean_sub = rel_subpath.strip("/")
    for r in roots:
        target_dir = os.path.join(r, *clean_sub.split("/")).replace("\\", "/").rstrip("/")
        if norm_cwd == target_dir or norm_cwd.startswith(target_dir + "/"):
            return True
    return f"/{clean_sub}/" in (norm_cwd + "/")


def _is_inside_prd_infra_dir(cwd_path: str, roots: list[str]) -> bool:
    return _is_inside_rel_dir(cwd_path, roots, "_sdlc/deploy/infra/prd")


def check_forbidden_local_or_archived_deploy(
    sanitized_cmd: str,
    base_dir: str = "",
    roots: list[str] | None = None,
) -> list[str]:
    """Hard-block execution of `_sdlc/_archived/**` scripts globally, and `_sdlc/deploy/infra/local/**` when `.role.*.md` (`agent-hub`) is active."""
    all_roots = roots or []
    is_hub_managed = any(detect_hub_role_anchor(r) for r in all_roots) or bool(find_hub_anchor_root(base_dir)[0])
    reasons: list[str] = []

    effective_cwd = base_dir
    for pipe_seg in split_pipeline_list(sanitized_cmd):
        seg_str = pipe_seg.strip()
        if not seg_str:
            continue

        if len(split_pipe_stages(seg_str)) == 1:
            verb_cd, parts_cd, idx_cd, _ = parse_stage_verb_and_parts(seg_str)
            if verb_cd == "cd" and idx_cd + 1 < len(parts_cd):
                effective_cwd = resolve_cd_dir(effective_cwd, parts_cd[idx_cd + 1])
                continue

        if is_readonly_search_or_view_pipeline(seg_str):
            continue

        in_local_cwd = _is_inside_rel_dir(effective_cwd, all_roots, "_sdlc/deploy/infra/local")
        in_archived_cwd = _is_inside_rel_dir(effective_cwd, all_roots, "_sdlc/_archived")

        for raw_seg in split_exec_subsegments(seg_str):
            seg = raw_seg.strip()
            if not seg:
                continue

            verb, parts, idx, _ = parse_stage_verb_and_parts(seg)
            if not verb:
                continue
            if verb == "cd" and idx + 1 < len(parts):
                effective_cwd = resolve_cd_dir(effective_cwd, parts[idx + 1])
                in_local_cwd = _is_inside_rel_dir(effective_cwd, all_roots, "_sdlc/deploy/infra/local")
                in_archived_cwd = _is_inside_rel_dir(effective_cwd, all_roots, "_sdlc/_archived")
                continue

            rest = parts[idx + 1 :]
            # Exempt shell syntax checks (`bash -n`) and `--dry-run`
            if verb in ("sh", "bash", "zsh"):
                flags_before_script: list[str] = []
                for tok in rest:
                    if tok == "--":
                        break
                    if tok.startswith("-"):
                        flags_before_script.append(tok)
                        continue
                    break
                if any(
                    f == "--noexec" or (not f.startswith("--") and "n" in f[1:])
                    for f in flags_before_script
                ):
                    continue
            if verb in ("kubectl", "helm", "docker", "docker-compose"):
                if "diff" in rest or any(
                    t == "--dry-run" or (t.startswith("--dry-run=") and t != "--dry-run=none")
                    for t in rest
                ):
                    continue

            hits_archived = bool(ARCHIVED_DEPLOY_EXEC_RE.search(seg)) or (
                in_archived_cwd
                and (
                    verb in ("sh", "bash", "zsh", "kubectl", "helm", "ansible-playbook", "terraform")
                    or parts[idx].startswith("./")
                    or (verb in ("docker", "docker-compose") and any(s in rest for s in ("up", "start", "restart", "run")))
                )
            )
            if hits_archived:
                reasons.append(
                    "严禁执行已归档的历史部署脚本 (`_sdlc/_archived/` 仅作历史留档，请使用活跃 `_sdlc/deploy/infra/<env>/` 脚本)"
                )

            if is_hub_managed:
                hits_local = bool(HUB_LOCAL_DEPLOY_EXEC_RE.search(seg)) or (
                    in_local_cwd
                    and (
                        verb in ("sh", "bash", "zsh", "kubectl", "helm")
                        or parts[idx].startswith("./")
                        or (verb in ("docker", "docker-compose") and any(s in rest for s in ("up", "start", "restart", "run")))
                    )
                )
                if hits_local:
                    reasons.append(
                        "`agent-hub` AI 团队托管工作区（检测到 `.role.*.md`）不存在 `local` 环境，严禁在 AI 宿主机本机执行 `local` 部署或启动常驻容器（`_sdlc/deploy/infra/local/` 仅供人类个人电脑本地调试）"
                    )

    return list(dict.fromkeys(reasons))


def is_prd_deploy_execution(
    sanitized_cmd: str,
    base_dir: str = "",
    roots: list[str] | None = None,
    manifest_cache: dict[str, dict] | None = None,
) -> bool:
    """Detect live `_sdlc/deploy/infra/prd` or configured `environments.prd` target deployments while exempting read-only probes, syntax checks (`bash -n`), and `--dry-run`."""
    all_roots = roots or []
    m_cache = manifest_cache if manifest_cache is not None else {}
    prd_targets = _extract_prd_targets(all_roots, m_cache) if all_roots else []

    effective_cwd = base_dir
    for pipe_seg in split_pipeline_list(sanitized_cmd):
        seg_str = pipe_seg.strip()
        if not seg_str:
            continue

        if len(split_pipe_stages(seg_str)) == 1:
            verb_cd, parts_cd, idx_cd, _ = parse_stage_verb_and_parts(seg_str)
            if verb_cd == "cd" and idx_cd + 1 < len(parts_cd):
                effective_cwd = resolve_cd_dir(effective_cwd, parts_cd[idx_cd + 1])
                continue

        if is_readonly_search_or_view_pipeline(seg_str):
            continue

        in_prd_cwd = _is_inside_prd_infra_dir(effective_cwd, all_roots)

        for raw_seg in split_exec_subsegments(seg_str):
            seg = raw_seg.strip()
            if not seg:
                continue

            verb, parts, idx, _ = parse_stage_verb_and_parts(seg)
            if not verb:
                continue
            if verb == "cd" and idx + 1 < len(parts):
                effective_cwd = resolve_cd_dir(effective_cwd, parts[idx + 1])
                in_prd_cwd = _is_inside_prd_infra_dir(effective_cwd, all_roots)
                continue

            rest = parts[idx + 1 :]
            hits_prd_path = bool(PRD_EXEC_RE.search(seg))
            hits_prd_cwd_exec = in_prd_cwd and (
                verb in ("sh", "bash", "zsh", "kubectl", "helm", "docker", "docker-compose", "ansible-playbook", "terraform", "make")
                or parts[idx].startswith("./")
            )

            hits_prd_target = False
            if prd_targets and any(pt in seg for pt in prd_targets):
                if verb in ("scp", "rsync"):
                    hits_prd_target = True
                elif verb == "ssh":
                    # Exempt pure read-only remote probes (`uname`, `ps`, `docker ps`, `SELECT`, `curl`, `cat`)
                    remote_tail = " ".join(rest)
                    if _re().search(
                        r"\b(?:docker(?:\s+compose|-compose)?\s+(?:up|restart|stop|down|rm|build|pull)|kubectl\s+(?:apply|replace|patch|delete|rollout)|helm\s+(?:install|upgrade|uninstall)|systemctl\s+(?:restart|stop|start|reload)|psql\b[^\n]*\s-f\b|deploy\.sh)\b",
                        remote_tail,
                        RE_IGNORECASE,
                    ):
                        hits_prd_target = True
                elif verb in DB_CLIENT_VERBS:
                    # Exempt read-only SELECT/EXPLAIN impact checks; gate `-f <sql>` file execution or mutating DDL/DML
                    joined_args = " ".join(rest)
                    if any(a == "-f" or a.startswith("-f") or a.startswith("--file") for a in rest) or _re().search(
                        r"\b(?:CREATE|ALTER|INSERT|UPDATE|DELETE|DROP|TRUNCATE)\b",
                        joined_args,
                        RE_IGNORECASE,
                    ):
                        hits_prd_target = True
                elif verb in ("kubectl", "helm"):
                    if any(sub in rest for sub in ("apply", "replace", "patch", "rollout", "install", "upgrade")):
                        hits_prd_target = True

            if not (hits_prd_path or hits_prd_cwd_exec or hits_prd_target):
                continue

            if verb in ("sh", "bash", "zsh"):
                flags_before_script: list[str] = []
                for tok in rest:
                    if tok == "--":
                        break
                    if tok.startswith("-"):
                        flags_before_script.append(tok)
                        continue
                    break
                if any(
                    f == "--noexec" or (not f.startswith("--") and "n" in f[1:])
                    for f in flags_before_script
                ):
                    continue

            if verb == "kubectl":
                if "diff" in rest or any(
                    t == "--dry-run" or (t.startswith("--dry-run=") and t != "--dry-run=none")
                    for t in rest
                ):
                    continue

            if verb == "helm":
                if any(
                    t == "--dry-run" or (t.startswith("--dry-run=") and t != "--dry-run=none")
                    for t in rest
                ):
                    continue

            if verb in ("docker", "docker-compose"):
                if "--dry-run" in rest:
                    continue
                if hits_prd_cwd_exec and not hits_prd_path and not any(
                    sub in rest for sub in ("up", "down", "restart", "stop", "rm", "start", "run", "exec")
                ):
                    continue

            return True

    return False


def check_git_destructive(
    sanitized_cmd: str,
    base_dir: str,
    role: str,
    wt_roots: list[str] | None = None,
) -> tuple[list[str], list[str], list[str]]:
    """Classify destructive Git commands into `(hard_reasons, catastrophic_reasons, confirm_reasons)`."""
    hard_reasons: list[str] = []
    catastrophic_reasons: list[str] = []
    confirm_reasons: list[str] = []

    if not _re().search(r"\bgit\b", sanitized_cmd):
        return hard_reasons, catastrophic_reasons, confirm_reasons

    effective_cwd = base_dir
    for raw_seg in split_exec_subsegments(sanitized_cmd):
        seg = raw_seg.strip()
        if not seg:
            continue
        verb, parts, idx, _ = parse_stage_verb_and_parts(seg)
        if not verb:
            continue
        if verb == "cd" and idx + 1 < len(parts):
            effective_cwd = resolve_cd_dir(effective_cwd, parts[idx + 1])
            continue

        if verb != "git":
            continue

        git_dir = effective_cwd
        g_idx = idx + 1
        while g_idx < len(parts):
            tok = parts[g_idx]
            if tok == "-C" and g_idx + 1 < len(parts):
                git_dir = resolve_cd_dir(git_dir, parts[g_idx + 1])
                g_idx += 2
                continue
            if tok.startswith("-C") and len(tok) > 2:
                git_dir = resolve_cd_dir(git_dir, tok[2:])
                g_idx += 1
                continue
            if tok in ("-c", "--git-dir", "--work-tree") and g_idx + 1 < len(parts):
                if tok == "--work-tree":
                    git_dir = resolve_cd_dir(git_dir, parts[g_idx + 1])
                g_idx += 2
                continue
            if tok.startswith("--work-tree="):
                git_dir = resolve_cd_dir(git_dir, tok.split("=", 1)[1])
                g_idx += 1
                continue
            if tok.startswith("-"):
                g_idx += 1
                continue
            break

        if g_idx >= len(parts):
            continue

        subcmd = parts[g_idx]
        sub_args = parts[g_idx + 1 :]
        in_worktree = bool(git_dir and is_task_worktree_dir(git_dir.replace("\\", "/"), wt_roots))

        if subcmd == "worktree" and role in ("tech-lead", "ops", "qa"):
            wt_action = next((a for a in sub_args if not a.startswith("-")), "")
            if wt_action in ("add", "remove", "move"):
                hard_reasons.append(
                    f"角色 `{role}` 严禁创建或操作开发工作树 (git worktree {wt_action})，隔离编码与清理归属 @Developer 执行"
                )
        elif subcmd == "reset" and "--hard" in sub_args:
            if not in_worktree:
                confirm_reasons.append("Git 主工作区破坏性重置 (git reset --hard)")
        elif subcmd == "clean" and any(
            a == "--force" or (a.startswith("-") and not a.startswith("--") and "f" in a[1:])
            for a in sub_args
        ):
            if not in_worktree:
                confirm_reasons.append("Git 主工作区强制清理未跟踪文件 (git clean -f)")
        elif subcmd == "push":
            has_delete = "--delete" in sub_args or "-d" in sub_args
            if has_delete and role in ("developer", "ops", "qa"):
                ref_args = [a for a in sub_args if not a.startswith("-")]
                non_task_refs = [r for r in ref_args[1:] if not r.replace("refs/heads/", "").startswith("task/")]
                if non_task_refs:
                    hard_reasons.append(
                        f"角色 `{role}` 严禁删除远端版本分支或主干分支 ({', '.join(non_task_refs)})，远端版本分支清理仅在上线归档时由 @Tech-Lead 执行"
                    )
            has_raw_force = any(
                a == "--force" or (a.startswith("-") and not a.startswith("--") and "f" in a[1:])
                for a in sub_args
            )
            has_lease = any(a.startswith("--force-with-lease") for a in sub_args)
            if has_raw_force or has_lease:
                ref_args = [a for a in sub_args if not a.startswith("-")]
                is_safe_task_lease = (
                    has_lease
                    and not has_raw_force
                    and len(ref_args) >= 2
                    and all(r.split(":")[-1].startswith("task/") for r in ref_args[1:])
                )
                if not is_safe_task_lease:
                    if role in ("developer", "ops", "qa"):
                        hard_reasons.append(
                            f"角色 `{role}` 严禁对共享或主干分支执行强制推送 (git push --force)"
                        )
                    else:
                        catastrophic_reasons.append("Git 远端分支强制推送 (git push --force)")

    return hard_reasons, catastrophic_reasons, confirm_reasons


_SOLO_HAZARD_TOKEN_RE = lazy_re(
    r"(?:^|[\s;|&()/'\"])(?:"
    r"rm|rmdir|find|mv|cp|dd|tee|sed|perl|patch|install|rsync|scp|ssh"
    r"|kubectl|helm|docker|docker-compose|ansible-playbook|terraform|make"
    r"|psql|mysql|mariadb|pgcli|mycli|sqlcmd|clickhouse-client|mongosh|redis-cli"
    r"|az|aws|gcloud|drop|truncate|reset|clean|push|bash|sh|zsh"
    r")\b|\./",
    RE_IGNORECASE,
)

_TEAM_FAST_METACHARS = frozenset({">", "<", "$", "`", "'", '"', "(", ")", "\\", "\r", "\n"})
_TEAM_FAST_FORBIDDEN_SUBSTRS = (
    ".role.",
    "hooks.json",
    "gzdc-sdlc",
    "_archived",
    "full",
    "prd",
    "prod",
    "_sdlc",
    ".mcp.json",
    ".agents",
    ".codex",
    ".qwen",
    ".claude",
)
_TEAM_FAST_RO_VERBS = frozenset(
    {"ls", "pwd", "whoami", "uname", "date", "true", "which", "wc", "head", "tail", "cat", "stat", "rg", "grep", "egrep", "fgrep"}
)
_TEAM_FAST_GIT_RO_SUBS = frozenset(
    {"status", "diff", "log", "show", "rev-parse", "ls-files", "blame"}
)
_DEV_FAST_RUNNERS = frozenset({"pytest", "ruff", "mypy", "flake8", "vitest", "jest", "tsc", "eslint"})
_DEV_FAST_NPM_SCRIPTS = frozenset({"test", "lint", "build", "typecheck", "check"})


def _is_solo_safe_fast_cmd(
    cmd: str,
    base_dir: str,
    roots: list[str],
    manifest_cache: dict[str, dict],
) -> bool:
    """Zero-parse O(1) fast-allow for routine solo dev/lint/test/build/git commands when no hazard tokens exist."""
    if any(has_active_parallel_lock(r) for r in roots):
        return False
    if any(ch in cmd for ch in (">", "$", "`")):
        return False
    cmd_low = cmd.lower()
    if any(tok in cmd_low for tok in (".role.", "_archived", "full", "prd", "prod")):
        return False
    norm_base = (base_dir or "").replace("\\", "/").lower()
    if "/deploy/infra/prd" in norm_base or "/_archived" in norm_base:
        return False
    if _SOLO_HAZARD_TOKEN_RE.search(cmd):
        return False
    for r in roots:
        m = manifest_cache.get(r)
        if m is None:
            m = load_manifest(r)
            manifest_cache[r] = m
        if get_frozen_patterns(m):
            return False
        extra_full = m.get("protectedFullPaths")
        if isinstance(extra_full, list) and any(
            isinstance(p, str) and p.strip() and "full" not in p.lower() for p in extra_full
        ):
            return False
    for pt in _extract_prd_targets(roots, manifest_cache):
        if pt.lower() in cmd_low:
            return False
    return True


def _is_team_safe_fast_cmd(
    cmd: str,
    base_dir: str,
    roots: list[str],
    role: str,
    manifest_cache: dict[str, dict],
) -> bool:
    """Strict whitelist O(1) fast-allow for quote/redirect/subshell-free read-only & @Developer test/lint commands."""
    if not roots:
        return False
    if any(ch in _TEAM_FAST_METACHARS for ch in cmd):
        return False
    cmd_low = cmd.lower()
    if any(tok in cmd_low for tok in _TEAM_FAST_FORBIDDEN_SUBSTRS):
        return False
    norm_base = (base_dir or "").replace("\\", "/").lower()
    if "/deploy/infra/prd" in norm_base or "/_archived" in norm_base:
        return False
    if any(has_active_parallel_lock(r) for r in roots):
        return False
    for r in roots:
        m = manifest_cache.get(r)
        if m is None:
            m = load_manifest(r)
            manifest_cache[r] = m
        if get_frozen_patterns(m):
            return False
        extra_full = m.get("protectedFullPaths")
        if isinstance(extra_full, list) and any(
            isinstance(p, str) and p.strip() and "full" not in p.lower() for p in extra_full
        ):
            return False
    for pt in _extract_prd_targets(roots, manifest_cache):
        if pt.lower() in cmd_low:
            return False

    raw_segs = cmd.strip().replace("&&", ";").replace("||", ";").replace("|", ";").split(";")
    for seg in raw_segs:
        tokens = seg.split()
        if not tokens:
            return False
        v0 = tokens[0]
        if v0 == "cd" and len(tokens) == 2:
            continue
        if v0 in _TEAM_FAST_RO_VERBS:
            continue
        if v0 == "git" and len(tokens) >= 2 and tokens[1] in _TEAM_FAST_GIT_RO_SUBS:
            if not any(t.startswith(("-c", "--work-tree", "--git-dir", "--output")) for t in tokens[1:]):
                continue
            return False
        if role == "developer":
            if v0 in _DEV_FAST_RUNNERS and "-c" not in tokens and "-e" not in tokens:
                continue
            if len(tokens) >= 3 and v0 == "uv" and tokens[1] == "run" and tokens[2] in _DEV_FAST_RUNNERS and "-c" not in tokens:
                continue
            if len(tokens) >= 2 and v0 in ("npm", "pnpm", "yarn"):
                if tokens[1] in _DEV_FAST_NPM_SCRIPTS:
                    continue
                if len(tokens) >= 3 and tokens[1] == "run" and tokens[2] in _DEV_FAST_NPM_SCRIPTS:
                    continue
        return False
    return True


def check_workspace_path_bypasses(
    payload: dict,
    roots: list[str],
    sanitized_cmd: str,
    role: str,
    manifest_cache: dict[str, dict],
    wt_roots: list[str] | None = None,
    explicit_write_triples: list[tuple[str, str, str]] | None = None,
) -> tuple[list[str], list[str]]:
    """Return (hard_deny_reasons, confirmable_reasons)."""
    base_dir = get_base_dir(payload)
    tokens_with_cwd = extract_candidate_tokens_with_cwd(sanitized_cmd, base_dir)
    if explicit_write_triples is None:
        explicit_write_triples = extract_explicit_shell_write_targets_with_cwd_and_verbs(
            sanitized_cmd, base_dir
        )
    hard_reasons: list[str] = []
    confirm_reasons: list[str] = []

    def get_cached_manifest(r: str) -> dict:
        if r not in manifest_cache:
            manifest_cache[r] = load_manifest(r)
        return manifest_cache[r]

    hard_reasons.extend(check_forbidden_local_or_archived_deploy(sanitized_cmd, base_dir=base_dir, roots=roots))

    if is_prd_deploy_execution(sanitized_cmd, base_dir=base_dir, roots=roots, manifest_cache=manifest_cache):
        if role in ("tech-lead", "developer", "qa"):
            hard_reasons.append(
                f"角色 `{role}` 严禁执行生产环境（`prd`）部署命令（生产环境部署由 @Ops 在获人类 PO 显式批准后执行）"
            )
        elif not any(has_active_prd_deploy_lock(r) for r in roots):
            confirm_reasons.append(
                "生产环境部署执行 (prd · 无头模式下请先向人类 PO 汇报 pre-release 与存量数据影响，获 PO 当轮确认后创建 `.agents/.prd-deploy-lock` 放行并在部署完立即删除)"
            )

    # 1. Frozen subproject protection applies to BOTH read and write shell accesses
    for seg_cwd, tok in tokens_with_cwd:
        matched_root, _, rel = resolve_sdlc_target(roots, seg_cwd, tok, wt_roots)
        if not matched_root or not rel:
            continue

        manifest = get_cached_manifest(matched_root)
        for fp in get_frozen_patterns(manifest):
            if matches_sdlc_pattern(rel, fp):
                msg = f"Shell 命令触碰已冻结子项目 (`{fp}`)"
                if role in ("developer", "ops", "qa"):
                    hard_reasons.append(msg)
                else:
                    confirm_reasons.append(msg)
                break

    # 2. Global anti-tamper, `full/` baseline protection & role write boundaries apply ONLY to actual write targets
    for seg_cwd, wtarget, wverb in explicit_write_triples:
        tamper_err = check_global_or_anchor_tamper(role, wtarget, seg_cwd or base_dir)
        if tamper_err:
            hard_reasons.append(tamper_err)
            continue

        matched_root, is_inside, rel_w = resolve_sdlc_target(roots, seg_cwd, wtarget, wt_roots)
        if not matched_root or not rel_w:
            continue

        clean_rel_w = strip_leading_dot_slash(rel_w)
        if role == "ops" and wverb == "mkdir" and (
            OPS_ALLOWED_DB_FULL_DIR_RE.match(clean_rel_w)
            or is_ops_allowed_env_config_dir(matched_root, clean_rel_w)
        ):
            continue
        if role == "qa" and wverb == "mkdir" and (
            clean_rel_w == "_sdlc/test"
            or clean_rel_w.startswith("_sdlc/test/")
            or is_qa_allowed_doc_dir(matched_root, clean_rel_w)
        ):
            continue
        if role == "tech-lead" and wverb == "mkdir" and is_techlead_initial_sdlc_test_bootstrap(matched_root, clean_rel_w):
            continue

        manifest = get_cached_manifest(matched_root)
        for pat in get_protected_full_patterns(manifest):
            if matches_sdlc_pattern(rel_w, pat):
                if role == "ops" and is_ops_initial_full_env_seed(matched_root, rel_w):
                    break
                if role in ("developer", "ops", "qa"):
                    hard_reasons.append(f"角色 `{role}` 严禁通过 Shell 写入/修改生产全量基线 (`{rel_w}`)")
                elif not (has_active_init_lock(matched_root) or has_active_archive_lock(matched_root, manifest)):
                    confirm_reasons.append(f"Shell 命令尝试写入/修改生产全量基线 (`{rel_w}`)")
                break

        if is_inside and role != "solo":
            rel_parts = [p for p in strip_leading_dot_slash(rel_w).split("/") if p]
            is_ephemeral_cleanup = (
                wverb in ("rm", "rmdir", "mkdir")
                and bool(rel_parts)
                and rel_parts[0] != "_sdlc"
                and any((not any(ch in seg for ch in "*?[")) and seg in SAFE_EPHEMERAL_DIRS for seg in rel_parts)
            )
            if is_ephemeral_cleanup:
                continue
            role_err = check_role_write_restriction(role, rel_w, root=matched_root)
            if role_err:
                hard_reasons.append(f"Shell 写入触犯角色边界（目标 `{rel_w}`：{role_err}）")

    return list(dict.fromkeys(hard_reasons)), list(dict.fromkeys(confirm_reasons))


def _is_readonly_git_branch_args(sub_args: list[str]) -> bool:
    has_query_flag = False
    positional: list[str] = []
    i = 0
    while i < len(sub_args):
        arg = sub_args[i]
        if arg in PARALLEL_MUTATING_BRANCH_FLAGS or arg.startswith(("--set-upstream-to=",)):
            return False
        if arg in ("--contains", "--no-contains", "--merged", "--no-merged", "--points-at"):
            has_query_flag = True
            i += 2 if (i + 1 < len(sub_args) and not sub_args[i + 1].startswith("-")) else 1
            continue
        if arg in ("--list", "-l"):
            has_query_flag = True
            i += 1
            continue
        if arg.startswith(tuple(f"{f}=" for f in PARALLEL_QUERY_BRANCH_FLAGS)):
            has_query_flag = True
            i += 1
            continue
        if arg.startswith(("--format=", "--sort=", "--color=", "--abbrev=")):
            i += 1
            continue
        if arg in ("--format", "--sort") and i + 1 < len(sub_args):
            i += 2
            continue
        if arg.startswith("-"):
            if not arg.startswith("--") and any(ch in arg[1:] for ch in "dDmMcCfu"):
                return False
            i += 1
            continue
        positional.append(arg)
        i += 1
    return not positional or has_query_flag


def check_parallel_lock_restrictions(
    roots: list[str],
    expanded_cmds: list[tuple[str, str]],
    role: str,
    wt_roots: list[str] | None,
    explicit_write_triples: list[tuple[str, str, str]],
) -> list[str]:
    """Enforce `_sdlc/.parallel-lock` physical protection during same-directory parallel subagent windows:
    1. Hard-block all state-mutating `git` subcommands (`add`, `commit`, `checkout`, `switch`, `restore`, `reset`, `merge`, `push`, etc.);
    2. Hard-block any shell write/delete targeting `protectedFiles` registered in `_sdlc/.parallel-lock`;
    3. Allow standalone `rm -f _sdlc/.parallel-lock` by `developer`/`solo` to release the lock once subagents finish,
       while hard-blocking lock tampering/overwrites or compound `rm _sdlc/.parallel-lock && git commit/...` bypasses.
    """
    active_lock_roots = [r for r in roots if has_active_parallel_lock(r)]
    if not active_lock_roots:
        return []

    active_set = set(active_lock_roots)
    hard_reasons: list[str] = []
    git_mutating_cmds: list[str] = []

    # 1. Inspect `git` commands across all execution subsegments (including unwrapped `sh/bash/zsh -c` & `eval`)
    for level_cwd, level_cmd in expanded_cmds:
        if not _re().search(r"\bgit\b", level_cmd):
            continue
        effective_cwd = level_cwd
        for raw_seg in split_exec_subsegments(level_cmd):
            seg = raw_seg.strip()
            if not seg:
                continue
            verb, parts, idx, _ = parse_stage_verb_and_parts(seg)
            if not verb:
                continue
            if verb == "cd" and idx + 1 < len(parts):
                effective_cwd = resolve_cd_dir(effective_cwd, parts[idx + 1])
                continue
            if verb != "git":
                continue

            git_dir = effective_cwd
            g_idx = idx + 1
            while g_idx < len(parts):
                tok = parts[g_idx]
                if tok in ("-C", "--work-tree") and g_idx + 1 < len(parts):
                    git_dir = resolve_cd_dir(git_dir, parts[g_idx + 1])
                    g_idx += 2
                    continue
                if tok.startswith("-C") and len(tok) > 2:
                    git_dir = resolve_cd_dir(git_dir, tok[2:])
                    g_idx += 1
                    continue
                if tok in ("-c", "--git-dir") and g_idx + 1 < len(parts):
                    if tok == "--git-dir":
                        cand_gd = resolve_cd_dir(git_dir, parts[g_idx + 1])
                        git_dir = os.path.dirname(cand_gd) if os.path.basename(cand_gd) == ".git" else cand_gd
                    g_idx += 2
                    continue
                if tok.startswith("--work-tree="):
                    git_dir = resolve_cd_dir(git_dir, tok.split("=", 1)[1])
                    g_idx += 1
                    continue
                if tok.startswith("--git-dir="):
                    cand_gd = resolve_cd_dir(git_dir, tok.split("=", 1)[1])
                    git_dir = os.path.dirname(cand_gd) if os.path.basename(cand_gd) == ".git" else cand_gd
                    g_idx += 1
                    continue
                if tok.startswith("-"):
                    g_idx += 1
                    continue
                break
            if g_idx >= len(parts):
                continue

            target_root = walk_up_for_sdlc(git_dir) if git_dir else (active_lock_roots[0] if active_lock_roots else "")
            if target_root and target_root not in active_set:
                continue

            subcmd = parts[g_idx]
            sub_args = parts[g_idx + 1 :]
            if subcmd in PARALLEL_SAFE_GIT_SUBCOMMANDS:
                continue
            if subcmd == "branch" and _is_readonly_git_branch_args(sub_args):
                continue
            git_mutating_cmds.append(f"git {subcmd}")

    for gm in dict.fromkeys(git_mutating_cmds):
        hard_reasons.append(
            f"并发编码窗口期（存在活跃 `_sdlc/.parallel-lock`）严禁执行 Git 写状态操作 (`{gm}`)，须待子智能体全部返回并由主控单独 `rm -f _sdlc/.parallel-lock` 后统一暂存提交"
        )

    # 2. Inspect explicit shell write/delete targets
    protected_cache: dict[str, list[str]] = {}
    touches_parallel_lock_delete = False
    has_other_writes = False

    for seg_cwd, wtarget, wverb in explicit_write_triples:
        if wverb == "patch-multifile":
            has_other_writes = True
            hard_reasons.append(
                "并发编码窗口期（`_sdlc/.parallel-lock`）严禁执行无显式单文件目标的 `patch` 批量补丁命令（无法静态校验是否触碰公共受保护文件），请改用文件编辑工具或指定单文件目标"
            )
            continue
        matched_root, _, rel_w = resolve_sdlc_target(roots, seg_cwd, wtarget, wt_roots)
        if not matched_root or matched_root not in active_set or not rel_w:
            if wtarget and strip_leading_dot_slash(wtarget) != PARALLEL_LOCK_REL:
                has_other_writes = True
            continue
        clean_rel_w = strip_leading_dot_slash(rel_w)
        if clean_rel_w == PARALLEL_LOCK_REL:
            if role not in ("solo", "developer"):
                hard_reasons.append(f"角色 `{role}` 严禁操作并发锁 `{PARALLEL_LOCK_REL}`")
            elif wverb in ("rm", "unlink", "inline-delete"):
                touches_parallel_lock_delete = True
            else:
                hard_reasons.append(
                    "并发编码窗口期（存在活跃 `_sdlc/.parallel-lock`）严禁通过 Shell 覆写或篡改并发锁内容"
                )
            continue

        if wverb in ("rm", "rmdir", "mv", "find-delete") and (
            clean_rel_w in ("", ".") or PARALLEL_LOCK_REL.startswith(clean_rel_w.rstrip("/") + "/")
        ):
            has_other_writes = True
            hard_reasons.append(
                f"并发编码窗口期（存在活跃 `_sdlc/.parallel-lock`）严禁对包含并发锁的父目录 `{clean_rel_w or '.'}` 执行批量删除或移动 (`{wverb}`)"
            )
            continue

        has_other_writes = True
        pats = protected_cache.get(matched_root)
        if pats is None:
            pats = get_parallel_lock_protected_patterns(matched_root)
            protected_cache[matched_root] = pats
        matched_pat = match_parallel_lock_protected(
            clean_rel_w,
            pats,
            include_ancestor_dirs=(wverb != "mkdir"),
        )
        if matched_pat:
            hard_reasons.append(
                f"并发编码窗口期（`_sdlc/.parallel-lock`）严禁通过 Shell 修改或删除公共受保护文件 `{clean_rel_w}`（命中 `{matched_pat}`）"
            )

    if touches_parallel_lock_delete:
        non_unlock_verbs: list[str] = []
        for _, level_cmd in expanded_cmds:
            for raw_seg in split_exec_subsegments(level_cmd):
                seg = raw_seg.strip()
                if not seg:
                    continue
                v_seg, _, _, _ = parse_stage_verb_and_parts(seg)
                if v_seg and v_seg not in ("rm", "unlink", "cd", "true", "echo", "printf"):
                    non_unlock_verbs.append(v_seg)
        if has_other_writes or git_mutating_cmds or non_unlock_verbs:
            hard_reasons.append(
                "解除 `_sdlc/.parallel-lock` 必须单独执行 `rm -f _sdlc/.parallel-lock`（严禁与修改其他文件、子 Shell 包装、内联脚本或 Git 写命令合并在同一条复合命令中绕过并发门禁）"
            )

    return list(dict.fromkeys(hard_reasons))


def run_with_payload(payload: Any, argv: list[str]) -> dict[str, Any]:
    begin_turn_caches()
    try:
        return _run_with_payload_inner(payload, argv)
    finally:
        end_turn_caches()


def _run_with_payload_inner(payload: Any, argv: list[str]) -> dict[str, Any]:
    if not isinstance(payload, dict) or not payload:
        return build_pre_tool_decision(resolve_host(argv, {}), allow=True)

    host = resolve_host(argv, payload)
    base_dir = get_base_dir(payload)
    role = resolve_role(argv, base_dir)
    _, args = extract_tool_invocation(payload)
    cmd = args.get("CommandLine") or args.get("command") or args.get("cmd") or ""
    if not isinstance(cmd, str) or not cmd.strip():
        return build_pre_tool_decision(host, allow=True)

    roots = find_all_sdlc_roots(payload)
    manifest_cache: dict[str, dict] = {}
    if role == "solo":
        if not roots and ">" not in cmd and ".role." not in cmd.lower() and not _SOLO_HAZARD_TOKEN_RE.search(cmd):
            return build_pre_tool_decision(host, allow=True)
        if roots and _is_solo_safe_fast_cmd(cmd, base_dir, roots, manifest_cache):
            return build_pre_tool_decision(host, allow=True)
    elif roots and _is_team_safe_fast_cmd(cmd, base_dir, roots, role, manifest_cache):
        return build_pre_tool_decision(host, allow=True)

    sanitized_cmd = expand_static_shell_vars(sanitize_cmd_for_pattern_scan(cmd))
    expanded_cmds = expand_nested_shell_commands(sanitized_cmd, base_dir)
    per_level_writes: list[list[tuple[str, str, str]]] = []
    explicit_writes: list[tuple[str, str, str]] = []
    for lvl_cwd, lvl_cmd in expanded_cmds:
        lw = extract_explicit_shell_write_targets_with_cwd_and_verbs(lvl_cmd, lvl_cwd)
        per_level_writes.append(lw)
        explicit_writes.extend(lw)

    for seg_cwd, wt_raw, wverb in explicit_writes:
        if wverb == "patch-multifile":
            continue
        tamper_err = check_global_or_anchor_tamper(role, wt_raw, seg_cwd or base_dir)
        if tamper_err:
            return build_pre_tool_decision(host, allow=False, reason=tamper_err, hard_deny=True)

    # Stay silent in non-SDLC workspaces unless this is an uninitialized agent-hub managed role workspace (.role.{developer,ops,qa}.md)
    if not roots:
        if role in ("developer", "ops", "qa"):
            anchor_root, anchor_file = find_hub_anchor_root(base_dir)
            if anchor_root:
                norm_ar = anchor_root.replace("\\", "/").rstrip("/")
                for seg_cwd, wt_raw, wverb in explicit_writes:
                    if wverb == "patch-multifile":
                        continue
                    exp_wt = os.path.expanduser(wt_raw)
                    abs_wt = os.path.abspath(exp_wt) if os.path.isabs(exp_wt) else os.path.abspath(os.path.join(seg_cwd or anchor_root, exp_wt))
                    norm_wt = abs_wt.replace("\\", "/")
                    if norm_wt == norm_ar or norm_wt.startswith(norm_ar + "/"):
                        rel_uninit = strip_leading_dot_slash(norm_wt[len(norm_ar) :])
                        rel_parts = [p for p in rel_uninit.split("/") if p]
                        if wverb in ("rm", "rmdir", "mkdir") and any(s in SAFE_EPHEMERAL_DIRS for s in rel_parts):
                            continue
                        return build_pre_tool_decision(
                            host,
                            allow=False,
                            reason=(
                                f"[gzdc-sdlc · 未初始化防抢跑门禁] 当前托管协作项目（检测到 `{anchor_file}`）尚未初始化 `_sdlc/` 目录，"
                                f"角色 `{role}` 严禁通过 Shell 直接写入工作区文件 `{rel_uninit or '.'}`。"
                                "请先交由 @Tech-Lead 执行 `gzdc-sdlc-init` 完成初始化与 Sprint 锁单（👉 交接：@Tech-Lead）。"
                            ),
                            hard_deny=True,
                        )
        return build_pre_tool_decision(host, allow=True)

    wt_roots = get_configured_worktree_roots(roots, manifest_cache)

    hard_labels: list[str] = []
    catastrophic_labels: list[str] = []
    confirmable_labels: list[str] = []

    for lvl_idx, (lvl_cwd, lvl_cmd) in enumerate(expanded_cmds):
        rm_hit, rm_catastrophic = check_dangerous_rm(lvl_cmd, roots, lvl_cwd, role, manifest_cache, wt_roots)
        if rm_hit:
            (catastrophic_labels if rm_catastrophic else confirmable_labels).append("高危文件递归/强制删除 (rm -rf)")

        if check_dangerous_kubectl_delete(lvl_cmd):
            confirmable_labels.append("Kubernetes 资源删除 (kubectl delete)")

        if check_dangerous_docker_volume(lvl_cmd, lvl_cwd):
            confirmable_labels.append(
                "Docker 数据卷删除或全局清理 (docker volume rm/prune / system prune / compose down -v)"
            )

        cli_catastrophic, cli_confirm = check_dangerous_cli_and_sql(lvl_cmd, lvl_cwd)
        catastrophic_labels.extend(cli_catastrophic)
        confirmable_labels.extend(cli_confirm)

        git_hard, git_catastrophic, git_confirm = check_git_destructive(lvl_cmd, lvl_cwd, role, wt_roots)
        hard_labels.extend(git_hard)
        catastrophic_labels.extend(git_catastrophic)
        confirmable_labels.extend(git_confirm)

        lvl_payload = dict(payload)
        if lvl_cwd:
            lvl_payload["cwd"] = lvl_cwd
        lvl_writes = per_level_writes[lvl_idx]
        path_hard, path_confirm = check_workspace_path_bypasses(
            lvl_payload,
            roots,
            lvl_cmd,
            role,
            manifest_cache,
            wt_roots,
            explicit_write_triples=[t for t in lvl_writes if t[2] != "patch-multifile"],
        )
        hard_labels.extend(path_hard)
        confirmable_labels.extend(path_confirm)

    parallel_hard = check_parallel_lock_restrictions(
        roots,
        expanded_cmds,
        role,
        wt_roots,
        explicit_writes,
    )
    hard_labels.extend(parallel_hard)

    if hard_labels:
        summary = "、".join(dict.fromkeys(hard_labels + catastrophic_labels + confirmable_labels))
        return build_pre_tool_decision(
            host,
            allow=False,
            reason=f"[gzdc-sdlc] 检测到角色边界越权或禁区写入（{summary}），已被硬门禁拦截。",
            hard_deny=True,
        )
    if catastrophic_labels or confirmable_labels:
        summary = "、".join(dict.fromkeys(catastrophic_labels + confirmable_labels))
        return build_pre_tool_decision(
            host,
            allow=False,
            reason=(
                f"[gzdc-sdlc] 检测到受保护路径操作、生产部署或高危命令（{summary}）。"
                "按团队流程红线，执行前必须明确告知影响范围并获得用户显式批准。"
            ),
            hard_deny=False,
            catastrophic=bool(catastrophic_labels),
        )
    return build_pre_tool_decision(host, allow=True)


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}
    print(json.dumps(run_with_payload(payload, sys.argv), ensure_ascii=False))


if __name__ == "__main__":
    main()
