---
name: gzdc-sdlc-infra
description: >-
  Manage flat Dockerfiles, Compose, K8s manifests, and deploy scripts under `_sdlc/deploy/infra/{dockerfiles,<env>}/`
  in solo mode (archiving retired env scripts to `_sdlc/_archived/<YYYYMMDD>/deploy/infra/`).
---

# 基础设施与扁平化分环境部署编排 (`_sdlc/deploy/infra/`)

> **前置检查**：读取 `_sdlc/manifest.json` 的 `environments`（若存在 `_sdlc/deploy/infra/_ref.md` 则在原路径维护；全局忽略 `_sdlc/_archived/**` 历史归档区）。

## 1. 扁平化极简目录结构（不设 `full/delta` 子目录）

```text
_sdlc/
├── _archived/<YYYYMMDD>/deploy/infra/      # （按需）换环境/换架构淘汰的旧脚本 git mv 归档留痕区
└── deploy/infra/
    ├── dockerfiles/                        # 跨环境共用镜像构建：<subproject>.Dockerfile
    ├── local/                              # 本机开发联调编排（如 docker-compose.yml）
    ├── dev/                                # （按 manifest.json 实际拥有环境建立，不强求全套）
    ├── test/
    ├── uat/
    ├── cs/
    └── prd/                                # 生产环境（幂等资源清单 + deploy.sh）
```
*(微信小程序 `project.config.json`、Expo `app.json` 等三方 CLI 强制要求在源码根目录的配置文件保留在原位。)*

## 2. 核心约定

1. **首次全套初始化 vs 日常增量识别**：首次落新环境执行全套资源；既有环境通过 `git diff --name-only <devBranch>...{x.y.z} -- _sdlc/deploy/infra/<env>/` 自动识别本版变更编排一并 apply + 更新镜像（无编排变更仅更新服务镜像）。
2. **旧脚本归档零混放**：切换服务器或部署形态（如 Compose 迁 K8s）时，先用 `git mv` 将淘汰旧目录归档至 `_sdlc/_archived/<YYYYMMDD>/deploy/infra/`，再编写新编排脚本。
3. **配置中立与 `prd` 审批红线**：尊重项目自身环境配置入库安排（不擅自加 `.gitignore` 或脱敏）；任何 `prd` 生产部署与高危资源删除（生产 `kubectl delete`、`helm uninstall`、数据卷删除、云资源销毁）执行前必经用户显式批准。
