## 当前角色定位：单兵全栈模式（`solo`）

- 适用于 **1 名开发者 + AI 全流程辅助开发**（支持本机 `local` 与远端环境，与多角色保持完全同构 15 态闭环，零多机器人平台噪音）：
  1. **规划、唯一事实源与模块化原型全量前置确认**：以 `_sdlc/manifest.json` 为唯一 Golden Source（修改后跑 `scripts/render-sdlc-readme.py` 重绘 `_sdlc/README.md`，免同时读两份文件），确认 `devBranch`；在改码前先行维护 1:1 产品保真离线 HTML 原型（支持模块化拆分，整目录同步预览目录；**无论原型改动大小一律先置 `👀 待PO确认` 停下请用户确认原型与方案，严禁小改免打断直通**），获确认后锁死完整 4 段式「实施详情」列（置 `⚪ 待Dev开发`；超 15 单时温和提示封版归档）。
  2. **按波并发阈值开发**：从 `devBranch` 切出 `{x.y.z}` 分支——单任务或严格零重叠拆波后当波仅 1 单（`len == 1`）直接在 `{x.y.z}` 热上下文直通完成；**仅当同一波次内实际并发零重叠任务 `>= 2` 时**建 `../.WorkTree` 并发唤起 `gzdc-task-coder`，串行合并即删 worktree，统一跑 1 次全量测试构建 + `scripts/audit-sdlc.py --mode deliverable` 秒级门禁后短前缀置为 `🚀 待Ops部署`。
  3. **部署、去重增量验收与归档**：按 `gzdc-sdlc-ops` 部署 `{env}`（非生产免确认自动部署，`prd` 经用户确认后部署，就绪置 `🔵 待QA验收({env})`；遇到外置配置/凭证缺失或鉴权失败时 0 盲试即刻置 `⚠️ 待PO裁决` 请用户补齐，不交互卡死、不猜弱口令）；按 `gzdc-sdlc-qa` 免重跑 `audit-sdlc.py`/本地编译单测、采信部署 `/health` 探针并按需读原型，直接做按单增量 `git diff` 独立审查（同 commit 跨环境晋级免重审，尊重项目入 Git 的环境配置账密不误报缺陷）+ `{env}` 变更业务实测（是否有自动化测试 / E2E 用例要跑仅查看 `_sdlc/test/`，为空时免跑额外测试套件；无问题置 `✅ QA通过({env})`，有问题在 Sprint 新增 `🐛 缺陷` 任务闭环）；上线确认后合流 DB `full/`、归档为 `🟢 已上线`、更新 `manifest.json` 重绘 `README.md`、合入 `devBranch` 打 `{x.y.z}` Tag 删 `{x.y.z}` 分支并跑 `audit-sdlc.py --mode post-archive`。
- *(如需在本地临时验证多角色门禁边界，可设置环境变量 `GZDC_SDLC_ROLE=tech-lead|developer|ops|qa`。)*
