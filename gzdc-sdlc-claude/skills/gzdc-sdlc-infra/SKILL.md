---
name: gzdc-sdlc-infra
description: >-
  Manage Dockerfiles, Docker Compose, Kubernetes (K8s) manifests, and environment deployment scripts
  under _sdlc/deploy/infra/ (shared dockerfiles/ plus actual project environment folders among local/, dev/, test/, uat/, cs/, prd/ with
  optional full/ and delta/{x.y.z}/ dual-track baselines, or _ref.md external target paths).
  Use when creating, updating, or reviewing container builds, K8s YAML, or deployment scripts.
---

# 基础设施与分环境部署管理 (`_sdlc/deploy/infra/`)

## 1. 前置检查

操作前先读取 `_sdlc/README.md`：
1. 获取项目的「环境列表」及对应服务器 IP 地址（按项目实际拥有的环境登记，如 `dev + prd`、`uat + prd` 或 `dev, test, uat, prd`，不一定有全套环境）与活跃子项目清单；
2. 检查 `_sdlc/deploy/infra/_ref.md`（或某环境下的 `_ref.md`）是否存在：若为 `external_ref` 模式，直接在 `_ref.md` 映射的原物理路径维护，严禁在 `_sdlc/` 内双写。

---

## 2. 极简目录结构（`dockerfiles/` + 各环境目录）

`_sdlc/deploy/infra/` 下统一按 **「共用镜像构建 + 各目标环境」** 直观组织：

```text
_sdlc/deploy/infra/
├── dockerfiles/                           # 跨环境共用的各子项目镜像构建文件
│   ├── server.Dockerfile                  # 例：docker build -f _sdlc/deploy/infra/dockerfiles/server.Dockerfile ./server
│   └── admin.Dockerfile
├── local/                                 # （按需）本地环境编排（如全栈联调 docker-compose.yml / start.sh）
├── dev/                                   # （按实际拥有环境建，不一定有全套）开发环境部署
├── test/                                  # （按需）测试环境部署
├── uat/                                   # （按需）UAT 预发验收环境部署
├── cs/                                    # （按需）Cyber Security 安全测试环境部署
└── prd/                                   # 生产环境部署（按项目实际复杂度弹性组织）
    ├── server/                            # （多微服务时按子项目分；单服务可直接在 prd/ 下放配置）
    │   ├── deploy.sh
    │   ├── full/                          # （按需，如 K8s 基线）已上线稳定 YAML 基线，受 Hook 保护
    │   └── delta/{x.y.z}/                 # （按需）本迭代变更的 YAML 配置（上线后合流回 full/）
    └── admin/
        ├── deploy.sh
        ├── full/
        └── delta/{x.y.z}/
```
*(例外边界：微信小程序 `project.config.json`、Expo `app.json` / `eas.json` 等三方 CLI 硬编码要求在源码根目录的文件保留在对应子项目根目录。)*

---

## 3. 核心原则、角色分工与安全红线

1. **角色职责边界（`@Developer` 编写维护 vs `@Ops` 只读执行）**：
   - 多角色协作下，`_sdlc/deploy/infra/` 下的所有 Dockerfile、Compose、K8s 清单与部署脚本统一由 **`@Developer` 开发与维护**；
   - **`@Ops` 与 `@QA` 严禁修改任何部署脚本**（Hook 硬门禁拦截）。`@Ops` 负责在项目已登记的 `local`、`dev`、`test`、`uat`、`cs`（免确认自动执行）与 `prd`（获人类 PO 确认后执行）只读执行部署脚本：若非生产环境部署脚本报错，直接打回 `@Developer` 修复（连续修改 2 次未通过则中断并通知 PO）；若 `prd` 部署报错，立即中断并通知 PO 确定如何处理。
2. **按环境弹性启用 `full/delta`**：
   - `local/`、`dev/`、`test/`、`uat/`、`cs/` 等非生产环境直接平铺 `docker-compose.yml` 与脚本即可，不强套 `full/delta`；
   - `prd/`（如生产 K8s 清单）若启用了 `full/` + `delta/{x.y.z}/` 双轨，则与数据库纪律一致：**研发期严禁修改 `full/`**，只改 `delta/{x.y.z}/`（无变更不建空 `.yaml`），正式上线后再合流回 `full/`。
3. **环境与机密隔离**：严禁跨环境混写连接串；严禁在纳入 Git 的任何脚本或 YAML 中硬编码明文密码、私钥或 API Key（仅提交 `.env.example` 或云端密钥库键名映射）。
4. **`prd` 生产部署与高危动作必先经用户确认**：
   - **任何针对 `prd/` 生产环境的部署执行命令，必须由 `@Ops`（或 `solo`）先汇报变更影响范围并获得人类 PO 显式确认**（`@Tech-Lead`、`@Developer` 与 `@QA` 硬门禁禁止执行 `prd` 部署）；
   - 执行生产/共享集群 `kubectl delete`、`helm uninstall`、云资源销毁或生产/未指定测试环境的持久化数据卷清理（`docker volume rm / system prune / compose down -v`）前，必须获用户明确批准（`local/`、`dev/`、`test/`、`uat/`、`cs/` 编排的 `docker compose down -v`、常规容器重建 `docker rm -f / rmi`、`-n *dev/*test/*uat/*cs/*staging` 非生产命名空间常规应用资源重建，以及 `prd` 脚本 `bash -n` 语法校验 / `--dry-run` 可自动执行）。
