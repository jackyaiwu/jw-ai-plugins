# jw-ai-plugins — `GZDC SDLC`

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Version: 2.13.1](https://img.shields.io/badge/Version-2.13.1-0F766E.svg)](./CHANGELOG.md)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB.svg)](https://www.python.org/)

**让 AI 像正规研发团队一样做项目，而不是在聊天框里“盲猜乱改”。**

`GZDC SDLC` 是一套开源、极简、零第三方依赖的 **AI 研发全生命周期治理插件**，原生适配 **Google Antigravity (`agy`)**、**Claude Code (`claude`)**、**OpenAI Codex (`codex`)** 与 **Qwen Code (`qwen`)** 四大主流 AI 编程工具。

[核心卖点](#一解决了什么问题做到了什么) · [研发闭环](#二它是怎么工作的极简三件事) · [单人 vs 多 AI 组团](#三两种使用模式个人单兵-vs-多-ai-组团) · [30 秒安装](#四30-秒一键安装个人全栈版) · [3 分钟上手](#五3-分钟快速上手说人话就能跑) · [技术细节文档](#六技术细节与进阶文档)

---

## 一、解决了什么问题？做到了什么？

用 AI 写小 Demo 很爽，但一进**真实工程或持续迭代的老项目**，往往容易翻车。`GZDC SDLC` 专门解决 AI 编程落地中最痛的 **4 个工程难题**：

| 没有它时，AI 写项目的常见痛点 | 用上 `GZDC SDLC` 后，直接做到了什么 |
| :--- | :--- |
| **1. 需求散在聊天里，边猜边写越改越乱**<br/>几轮对话后上下文丢失，改东坏西，写一半还不停弹窗反问打断思路。 | **先锁任务契约，再一口气自动写完**<br/>改代码前先把任务方案对齐落盘（支持本地 Markdown 或 [Outline](https://github.com/outline/outline) 知识库）；个人 `solo` 模式直接在当前版本分支热上下文极速直通开发（多角色团队版支持免 `.WorkTree` 同目录 `AllowedFiles` + `_sdlc/.parallel-lock` 聚类并发开发），**写码途中零打断**。 |
| **2. 前端界面没对清，盲写几千行全返工**<br/>还没看清页面长什么样，AI 就直接生成一堆前端业务代码，跑起来发现不对只能推翻重来。 | **1:1 产品保真纯 HTML 原型先行，大小改动按模式提速**<br/>改界面生成浏览器双击直开的 1:1 真实产品 HTML 交互原型（情景切换/重置等演示辅助统一隔离于页面正上方双重标注顶栏，支持自动同步本机 Web 目录生成预览链接）；个人 `solo` 模式支持**新页面先确认原型、局部小改/修 Bug 免打断直通**（团队版保持全量前置 PO 确认）。 |
| **3. 忘写增量 SQL、误改生产配置导致炸库**<br/>改了代码却漏写数据库迁移脚本，或者没核查生产存量数据就直接跑脚本覆盖线上。 | **数据库与多环境部署“基线 + 增量”双轨演进**<br/>已上线生产基线（`full/`）研发期物理禁改，本版改动统一归口增量目录（`delta/`）；**部署前自动对比目标库真实存量数据**，正式上线后一键合流归档并打 Git Tag。 |
| **4. 靠提示词拦不住删库、越权与“裁判自己改代码”**<br/>叮嘱 AI“别删库、别动废弃老目录”经常失效；多 AI 协作时测试员测出 Bug 自己下场乱改源码。 | **代码级安全硬门禁 + 多 AI 物理分权**<br/>内置零依赖 Python Hook，物理拦截高危删库/强推、触碰冻结目录与篡改生产基线；同时提供 **单人全栈版** 与 **4 角色物理隔离团队版**（架构、开发、运维、测试各司其职）。 |

### 为什么它用起来不笨重？（4 个体验亮点）

- **极简零形式主义**：只管研发真正落地的 **4 件事（迭代任务、HTML 原型、部署脚本、统一验收测试 `_sdlc/test/`）**，绝不在仓库里生成八股文架构说明或长篇验收报告（QA 测出问题直接在当期迭代建 `🐛 缺陷` 单闭环）。
- **普通项目 0 打扰**：全局安装后，**只有在启用了 `_sdlc/` 的项目中才激活**；日常随便打开其他仓库写脚本、问问题，插件 100% 静默隐身。
- **老项目一句话无感接入**：自动扫描代码识别子项目与数据库，自动将散落的存量 SQL、部署脚本与原型归口迁入 `_sdlc/`、同步更新全仓引用，并清晰汇报每一处 `原路径 -> _sdlc 新路径`。
- **四大 AI 工具一套标准通吃**：无论你习惯用 Antigravity、Claude Code、Codex 还是 Qwen Code（甚至不同团队角色混搭不同工具），工作流与安全门禁 100% 一致。

---

## 二、它是怎么工作的？（极简三件事）

启用插件后，AI 只会在你的项目根目录维护一个清爽的 **`_sdlc/`** 目录，把全流程串成闭环：

```mermaid
flowchart LR
    A["1. 对齐需求与原型<br/>_sdlc/scrum & design"] --> B["2. 免 Worktree 直通 / 同目录聚类并发编码<br/>自动写代码 + 单测 + 增量 SQL"]
    B --> C["3. 存量数据核查与部署<br/>_sdlc/deploy (Dev/Test/UAT/Prd)"]
    C --> D["4. 审查实测与缺陷闭环<br/>零废话报告 · Bug 直落迭代单"]
    D --> E["5. 上线一键归档<br/>增量合流基线 + Git 合分支打 Tag"]
```

`_sdlc/` 内部只包含以下四块核心资产：

```text
<你的项目根目录>/_sdlc/
├── README.md & manifest.json    # 项目画像、Git 开发分支、原型预览域名、环境 IP 与安全门禁配置
├── scrum/                       # 1. 迭代管理：需求池、当前迭代任务表与历史归档（或连接 Outline 云端知识库）
├── design/                      # 2. 产品原型：双击直开的纯 HTML 完整交互原型（高复杂流程按需附流程图）
├── deploy/                      # 3. 部署管理：数据库脚本 (db) + 多环境容器/K8s 部署脚本 (infra)
└── test/                        # 4. 验收测试：验收与 E2E 测试唯一目录（初始化含 .gitkeep；QA 仅查此处决定是否有自动化用例要跑）
```

> 📖 想看 `_sdlc/` 完整目录树、`manifest.json` 字段、统一 8 列 15 态角色+多环境任务流转、免 `.WorkTree` 同目录 `AllowedFiles` 并发隔离机制及老项目自动迁入细则？请点击查看 👉 **[《`_sdlc/` 极简四域规范与全流程机制详解》](./docs/sdlc-directory-and-workflow.md)**

---

## 三、两种使用模式（个人单兵 vs 多 AI 组团）

根据你的工作方式二选一即可：

- **模式 1：个人全栈开发（`1 人 + 1 个 AI` · 默认推荐）**
  你自己配合一个 AI 工具包办需求对齐、HTML 原型、编码自测、数据库存量核查、环境部署与发版归档。直接按下方第 4 节安装**个人全栈版**（`gzdc-sdlc-antigravity / claude / codex / qwen`）即可。
- **模式 2：多 AI 角色组团协同（`1 人类 PO + 4 核心 AI` · 物理防越权）**
  适合在飞书 / 企微群或多台服务器中组建 AI 研发团队：**`@Tech-Lead`**（群聊需求按需采集、产品原型与技术方案设计）、**`@Developer`**（编码与自测）、**`@Ops`**（存量数据核查与多环境只读部署）、**`@QA`**（独立代码审查、实测/冒烟与缺陷建单）。每个角色安装专属裁剪插件，由底层 Hook 物理隔离权限（裁判绝不能下场改代码；配合 `agent-hub` 更支持 **100% 零询问自动初始化** 与 `@Tech-Lead /collect` 按需整理群聊需求）。
  👉 团队组团架构与 16 个团队角色专用插件安装请看：**[《多 AI 角色组团协同开发指南》](./README_TEAM.md)**

---

## 四、30 秒一键安装（个人全栈版）

> **前置要求**：本机已安装 **Python 3.9+**（安全门禁脚本仅使用 Python 标准库，零第三方依赖）。支持 **GitHub** 与 **Gitee 国内镜像** 双源一键安装。

### 1. Google Antigravity（[`gzdc-sdlc-antigravity`](./gzdc-sdlc-antigravity/README.md)）

```bash
# 从 GitHub 安装
agy plugin install https://github.com/jackyaiwu/jw-ai-plugins/tree/main/gzdc-sdlc-antigravity

# 或从 Gitee（国内镜像）安装
git clone --depth 1 https://gitee.com/jackyaiwu/jw-ai-plugins.git /tmp/jw-ai-plugins && agy plugin install /tmp/jw-ai-plugins/gzdc-sdlc-antigravity && rm -rf /tmp/jw-ai-plugins
```

### 2. Claude Code（[`gzdc-sdlc-claude`](./gzdc-sdlc-claude/README.md)）

```bash
# 从 GitHub 安装
claude plugin marketplace add jackyaiwu/jw-ai-plugins && claude plugin install gzdc-sdlc-claude@jw-ai-plugins

# 或从 Gitee（国内镜像）安装
claude plugin marketplace add https://gitee.com/jackyaiwu/jw-ai-plugins.git && claude plugin install gzdc-sdlc-claude@jw-ai-plugins
```

### 3. OpenAI Codex（[`gzdc-sdlc-codex`](./gzdc-sdlc-codex/README.md)）

```bash
# 从 GitHub 安装
codex plugin marketplace add jackyaiwu/jw-ai-plugins && codex plugin add gzdc-sdlc-codex@jw-ai-plugins

# 或从 Gitee（国内镜像）安装
codex plugin marketplace add https://gitee.com/jackyaiwu/jw-ai-plugins.git && codex plugin add gzdc-sdlc-codex@jw-ai-plugins
```

### 4. Qwen Code（[`gzdc-sdlc-qwen`](./gzdc-sdlc-qwen/README.md)）

```bash
# 从 GitHub 安装
git clone --depth 1 https://github.com/jackyaiwu/jw-ai-plugins.git /tmp/jw-ai-plugins && qwen extensions install /tmp/jw-ai-plugins/gzdc-sdlc-qwen && rm -rf /tmp/jw-ai-plugins

# 或从 Gitee（国内镜像）安装
git clone --depth 1 https://gitee.com/jackyaiwu/jw-ai-plugins.git /tmp/jw-ai-plugins && qwen extensions install /tmp/jw-ai-plugins/gzdc-sdlc-qwen && rm -rf /tmp/jw-ai-plugins
```

*(各工具日常查看、停用与卸载命令请见对应子目录 README 或 [《命令大全与架构详解》](./docs/commands-and-architecture.md)。)*

---

## 五、3 分钟快速上手（说人话就能跑）

安装后打开你的项目，**直接用大白话跟 AI 聊天**即可自动触发对应流程，也可以输入命令显式调用（Antigravity / Qwen 用 `/命令`，Codex 用 `$命令`，Claude Code 用 `/gzdc-sdlc-claude:命令`）：

| 你想做什么 | 直接跟 AI 这样说（或输入命令） | AI 会帮你完成什么 |
| :--- | :--- | :--- |
| **1. 新项目启用 / 老项目接入** | `按 gzdc-sdlc 规范初始化当前项目`<br/>*(命令：`/gzdc-sdlc-init`)* | 自动扫描代码识别子项目与数据库，一次确认 Git 开发分支、原型预览目录与域名、实际部署环境及 IP、Scrum 存放方式后建好 `_sdlc/`（老项目存量 SQL/部署脚本自动迁入并汇报迁移路径对照表）。 |
| **2. 画界面交互原型** | `帮我先设计退款管理页的交互原型`<br/>*(命令：`/gzdc-sdlc-design`)* | 生成同壳离线直开的 `index.html` 并同步到本机 Web 目录发你预览链接；**新页面/大改版先等你确认，局部小改/修 Bug 免停顿直通**。 |
| **3. 开发新功能或跑完整个迭代** | `帮我加个按手机号导出订单的功能` 或 `开始把当前 sprint 的任务开发完`<br/>*(自然语言直通，规范已内建)* | 切出版本分支，**免建 `.WorkTree`、免中间排队态空转**，直接在当前热上下文连续写完代码、单测、增量 SQL 与部署配置。 |
| **4. 核查存量数据并部署环境** | `检查 DB 改动对存量数据的影响并部署到 Dev（或 UAT / Prd）`<br/>*(自然语言直通，规范已内建)* | 先对比增量 SQL 与目标库真实存量数据防炸库；`local / dev / test / uat / cs` 自动部署，`prd` 生产环境先跑 `audit-sdlc.py --mode pre-release` 并经你确认后执行。 |
| **5. 代码审查、实测与就地修 Bug** | `对当前已部署任务做代码审查与实测（或做 Smoke Test）`<br/>*(自然语言直通，规范已内建)* | 聚焦审查增量 `git diff` 并按 `_sdlc/test/` 及变更接口实测；**非生产发现问题当场改码修好重验**，一步置 `✅ QA通过({env})`。 |
| **6. 正式上线后归档发版** | `当前版本已正式上线，请执行发版收口归档`<br/>*(命令：`/gzdc-sdlc-archive`)* | 自动把增量 SQL/配置合流进 `full/` 生产基线、归档当前迭代、开启下一版本，并将版本分支合并回开发分支、打版本 Tag 推送远端。 |

*(附加实用命令：本地迭代任务想一键搬上团队 Outline 云端知识库？直接说 `把本地 _sdlc/scrum 迁移到 Outline` 或输入 `/gzdc-sdlc-migrate-outline` 即可。)*

---

## 六、技术细节与进阶文档

为了保持主页清爽易读，所有底层设计规范、命令参考与多智能体架构细节均整理在以下独立文档中，按需点击查阅：

| 文档专页 | 适合谁看 / 包含哪些内容 |
| :--- | :--- |
| **[《`_sdlc/` 极简四域规范与全流程机制详解》](./docs/sdlc-directory-and-workflow.md)** | `_sdlc/` 完整目录树、`manifest.json` 配置、老项目自动迁入机制、Scrum 统一 8 列（兼容存量 9 列）4 类 15 态角色+环境显式规则、免 `.WorkTree` 同目录 `AllowedFiles` + `_sdlc/.parallel-lock` 聚类并发机制、HTML 原型分级确认与 DB/Infra 双轨合流细则。 |
| **[《命令大全、四层架构与 Python Hook 安全门禁详解》](./docs/commands-and-architecture.md)** | 四大平台命令前缀对照、全部 **9 个 Skills + 4 个 Subagents** 参数速查、四层协同架构图、Python Hook 高危拦截与本地降噪规则、五角色物理权限矩阵。 |
| **[《多 AI 角色组团协同开发指南（1 PO + 4 Agents）》](./README_TEAM.md)** | 为什么多 AI 协作必须物理分权、`@Tech-Lead / @Developer / @Ops / @QA` 跨服务器接力时序图、`agent-hub` 零询问初始化与 **16 个团队角色专用插件**安装指南。 |
| **[《参与贡献与构建指南 (`CONTRIBUTING.md`)》](./CONTRIBUTING.md)** | 单核源码 `core/gzdc-sdlc/` 如何零依赖一键编译出 20 个插件包，以及如何运行全套单元测试提交 PR。 |
| **[《版本更新日志 (`CHANGELOG.md`)》](./CHANGELOG.md)** | 历次版本演进与特性变更记录。 |

---

## 开源协议

本项目基于 [MIT License](./LICENSE) 开源，欢迎 Star、Fork 与提交 Issue / PR！
