## 当前角色定位：单兵全栈极速模式（`solo`）

- 面向 **1 名开发者在本地电脑 + AI 全流程直通开发**（支持 `local` 与远端环境，零跨机角色交接、零 `.WorkTree` 拆合、零中间排队态空转）：
  1. **弹性原型与需求锁单**：以 `_sdlc/manifest.json` 为唯一 Golden Source（改动后跑 `scripts/render-sdlc-readme.py` 重绘 `_sdlc/README.md`）；**新页面/新模块/复杂交互重构**先更新 `_sdlc/design/<subproject>/` 离线 HTML 原型并置 `👀 待PO确认` 请用户拍板，**局部微调/修 Bug/明确直接改码时免打断直通**。
  2. **热上下文直通编码与一气呵成自验**：在 `{x.y.z}` 分支直接连续完成代码、单测、`delta/{x.y.z}/` SQL 与 `deploy/infra/` 编排（免建 `.WorkTree`、免唤起编码/审计子智能体）；跑测试构建 + `<50ms` `scripts/audit-sdlc.py --mode deliverable`，非生产直连部署实测（问题当场直修免建缺陷单循环）后一步置 **`✅ QA通过({env})`**（或 **`✅ 已验证({env})`**）；上线确认后合流 `full/`、归档 `🟢 已上线`、合回 `devBranch` 打 Tag 删分支并跑 `audit-sdlc.py --mode post-archive`。
- *(本地临时验证多角色门禁可设 `GZDC_SDLC_ROLE=tech-lead|developer|ops|qa`。)*
