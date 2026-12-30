---
name: gzdc-sdlc-infra
description: >-
  Manage flat Dockerfiles, Compose, K8s manifests, and deploy scripts under `_sdlc/deploy/infra/{dockerfiles,<env>}/`
  (owned by `@Ops`/`solo`, archiving retired env scripts to `_sdlc/_archived/<YYYYMMDD>/deploy/infra/`).
---

# 基础设施与扁平化分环境部署管理 (`_sdlc/deploy/infra/`)

## 1. 前置检查

操作前先读取唯一事实源 `_sdlc/manifest.json`（及自动渲染视图 `_sdlc/README.md`）：
1. 获取项目登记的 `environments`（结构化目标：`docker` / `vm` 的 `host` + `deploy_dir` + `registry`，或 `k8s` 的 `kube_context` + `namespace` + `registry`；**`agent-hub` 托管模式下不含 `local`**）；
2. 检查 `_sdlc/deploy/infra/_ref.md` 是否存在（若为 `external_ref` 则在原路径维护，严禁双写）；全局忽略 `_sdlc/_archived/**` 历史归档目录。

---

## 2. 扁平化极简目录结构与旧环境归档（废除 Infra 下的 `full/delta` 双轨）

因为容器与 K8s 清单本身就是声明式配置且受 Git 版本分支 `{x.y.z}` 追踪，`_sdlc/deploy/infra/` **全面采用扁平化组织，不设 `full/` 与 `delta/` 子目录**：

```text
_sdlc/
├── _archived/                             # （按需）环境切换淘汰的旧脚本统一归档区（所有 AI 与 Auditor 全局自动忽略）
│   └── 20261229/
│       └── deploy/infra/dev/              # 例：从旧 Compose 宿主机迁往新 K8s 时用 git mv 归档留痕
└── deploy/infra/
    ├── dockerfiles/                       # 跨环境共用的各子项目镜像构建文件
    │   ├── server.Dockerfile
    │   └── admin.Dockerfile
    ├── local/                             # （仅个人电脑本地开发调试用；agent-hub 托管下物理保留但硬门禁禁止 AI 执行）
    ├── dev/                               # （按 manifest.json 实际拥有环境建立）
    ├── test/
    ├── uat/
    ├── cs/
    └── prd/                               # 生产环境（扁平化拆分资源清单 + 统一入口 deploy.sh）
        ├── namespace.yaml
        ├── service.yaml
        ├── ingress.yaml                   # （仅当 PO 要求映射业务域名时按需配置）
        ├── deployment.yaml
        └── deploy.sh
```
*(例外边界：微信小程序 `project.config.json`、Expo `app.json` / `eas.json` 等三方 CLI 强制要求在源码根目录的文件保留在对应子项目根目录。)*

---

## 3. 核心机制：角色归属、全量/增量自动识别与域名解耦

1. **角色职责边界（`@Ops` 全权编写维护 `infra/` 与分环境配置文件，`@Developer` 不碰 `infra/`）**：
   - 多角色协作下，`_sdlc/deploy/infra/**`（含 `dockerfiles/` 与各 `<env>/`）及旧环境脚本归档 `_sdlc/_archived/<YYYYMMDD>/deploy/infra/**` 统一由拥有目标环境访问权限的 **`@Ops`** 编写维护并在 `{x.y.z}` 分支提交推送（Hook 硬门禁禁止 `@Developer` 与 `@QA` 修改 `infra/`；活跃子项目内的分环境配置文件如 `.env.<env>`、`application-<env>.yml`、`config.<env>.yaml`、`appsettings.<Env>.json`、`secrets_<env>.env` 允许 `@Ops` 直接维护，免与 `@Developer` 来回打回）。
   - **配置入库中立与缺凭证零盲试**：插件对项目各环境配置/密码（含非生产与 `prd`）是否入库 Git 保持 100% 中立；若项目采用外置未入库配置且目标环境缺失或 SSH/Registry 鉴权失败，`@Ops` 严禁交互输密码、猜口令或编造假密钥，0 重试即刻置 `⚠️ 待PO裁决` 直报人类 PO。
   - **换环境归档纪律**：当项目迁入新环境、下线旧环境或切换部署形态（如从 Docker Compose 迁往 K8s）时，`@Ops` 先执行 `mkdir -p _sdlc/_archived/<YYYYMMDD>/deploy/infra && git mv _sdlc/deploy/infra/<old_env> _sdlc/_archived/<YYYYMMDD>/deploy/infra/<old_env>` 归档旧脚本，再直连新环境探测并编写新编排脚本，确保活跃 `infra/<env>/` 零新旧混放。
2. **扁平化目录下的「首次全套初始化 vs 日常迭代精准增量」机制**：
   - 将环境资源按职责拆分为独立幂等文件（如 K8s 拆为 `namespace.yaml`、`configmap.yaml`、`service.yaml`、`ingress.yaml`、`deployment.yaml` + `deploy.sh`）：
   - **首次落新环境（Bootstrap）**：`@Ops` 探活发现目标环境尚未初始化（尚无目标 `namespace` / `deployment` 或部署目录为空）时，按序执行全套资源初始化；
   - **日常迭代部署**：通过 `git diff --name-only <devBranch>...{x.y.z} -- _sdlc/deploy/infra/<env>/` 自动对比本版本分支与已上线 `<devBranch>` 基线——**若无文件变更，仅执行常规镜像构建与工作负载滚动更新（`deploy`）；若本迭代修改了特定资源（如 `service.yaml`），则精准一并 apply 变更资源 + 镜像滚动更新**；版本上线归档合并回 `<devBranch>` 后，下一迭代 `git diff` 自动归零，回归只跑 `deploy`。
3. **部署环境与业务域名解耦**：
   - 平台环境配置只定义部署宿主机 IP 或 K8s Context，不绑定域名；默认部署完成后直接以实际可达地址（如 `http://<宿主机IP>:<端口>` 或集群入口地址）交付验证并汇报 PO；
   - 仅当人类 PO 在群内明确要求为项目/子项目绑定业务域名时，才将域名写入对应 `<env>/` 部署脚本（如 Ingress / Nginx）并在 `manifest.json` 的 `environments.<env>.domains` 中登记。
4. **`local` 禁令与 `prd` 审批红线**：
   - 存在 `.role.*.md`（`agent-hub` 模式）时，Hook 硬拦截执行 `infra/local/` 部署；
   - 任何针对 `prd/` 的真实部署执行或高危资源删除（生产 `kubectl delete`、`helm uninstall`、云资源销毁、数据卷删除）必须由 `@Ops`（或 `solo`）先汇报影响面并获人类 PO 当轮显式批准。
