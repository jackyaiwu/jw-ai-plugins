---
name: gzdc-sdlc-infra
description: >-
  On-demand reference playbook for flat Dockerfiles, Compose, and K8s manifests under `_sdlc/deploy/infra/{dockerfiles,<env>}/`
  (routine `@Ops` infra & `_archived/` rules are already pre-loaded via SessionStart).
---

# 基础设施与扁平化分环境部署管理 (`_sdlc/deploy/infra/`)

> **前置检查**：读 `_sdlc/manifest.json` 的 `environments`（`agent-hub` 托管模式下不含 `local`）；若有 `_sdlc/deploy/infra/_ref.md` 在原路径维护；全局忽略 `_sdlc/_archived/**`。

## 1. 扁平化目录与淘汰归档（废除 Infra `full/delta` 双轨）

- `_sdlc/deploy/infra/dockerfiles/<subproject>.Dockerfile`：跨环境共用镜像构建文件；
- `_sdlc/deploy/infra/<env>/`（如 `local/`, `dev/`, `test/`, `uat/`, `cs/`, `prd/`）：按实际拥有环境平铺拆分幂等资源清单（如 `namespace.yaml`, `service.yaml`, `ingress.yaml`, `deployment.yaml`）与统一入口 `deploy.sh`；
- `_sdlc/_archived/<YYYYMMDD>/deploy/infra/<old_env>/`：换环境或切换部署形态淘汰旧脚本时，用 `git mv` 归档至此留痕。

## 2. 职责边界与全量/增量自动识别

1. **`@Ops` 专属维护权**：`deploy/infra/**`、`_archived/**/deploy/infra/**` 及活跃子项目分环境配置文件（`.env.<env>`、`application-<env>.yml`、`config.<env>.yaml`、`appsettings.<Env>.json`、`secrets_<env>.env` 等）由 `@Ops` 维护（禁擅自将项目环境配置加 `.gitignore` 或脱敏；缺外置凭证 0 重试置 `⚠️ 待PO裁决` 直报 PO）。
2. **首次全套 vs 日常增量**：首次落新环境跑全套资源初始化；既有环境按 `git diff --name-only <devBranch>...{x.y.z} -- _sdlc/deploy/infra/<env>/` 自动一并 apply 变更资源 + 镜像滚动更新（无文件变更仅跑常规 `deploy`）。
3. **域名解耦与门禁**：默认以实际可达 IP:端口/入口地址交付，仅 PO 明确要求绑域名时写 Ingress 并在 `manifest.json` 登记 `domains`；`agent-hub` 硬拦截 `local` 部署，`prd` 部署与高危删资源必获 PO 当轮批准。
