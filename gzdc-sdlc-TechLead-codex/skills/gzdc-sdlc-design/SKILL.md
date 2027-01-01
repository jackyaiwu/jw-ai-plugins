---
name: gzdc-sdlc-design
description: >-
  Manage 1:1 product-faithful offline `file://` HTML prototypes (single-file or classic modular CSS/JS)
  under `_sdlc/design/<subproject>/` with top-isolated `data-prototype-only` helpers, mandatory pre-coding PO confirmation, and full-dir Web Server sync.
---

# 纯 HTML 原型、模块化拆分与全量前置确认规范 (`_sdlc/design/<subproject>/`)

正式改业务源码前，所有界面原型与高复杂流程图统一在 `_sdlc/design/<subproject>/`（或 `_ref.md` 指向路径）以**纯 HTML/CSS/JS** 管理，不建 `_flowcharts`、`_shared` 等冗余目录。

---

## 1. 模块化离线兼容目录（全功能同壳连通 · 单次读写直降 90%+）

一个 UI 子项目对应**一套全部功能集成在同一导航外壳内的完整可交互原型**（禁“一需求一孤立 HTML”）。小于 `~1,500` 行可用单 `index.html`，中大型推荐按产品架构拆分：
- **方案 A（SPA / 管理台默认）**：单壳 `index.html` + `styles/proto.css` + `scripts/{core,boot}.js` + `pages/<module>.js`（挂载 `window.ProtoPages`，仅读写目标页）。
- **方案 B（多独立页站点）**：`index.html` + `<page>.html` 共享 `styles/common.css` 与 `scripts/shell.js`（由 `shell.js` 渲染统一导航并用 `sessionStorage` 保持跨页角色与数据状态连贯）。

> **4 条离线硬铁律（`audit-sdlc.py` 秒级把关）**：
> 1. **可读可维护纯源码**：严禁拷入前端框架编译压缩的 minified bundle / `dist` 产物。
> 2. **严禁 `<script type="module">` 与本地 `fetch("./...")`**：防 `file://` 离线直开 CORS 报错，统一用经典 `<link rel="stylesheet" href="./...">` 与 `<script src="./...">`。
> 3. **严禁根绝对路径 `/...`**：所有本地资源与跳转一律用 `./` 相对路径。
> 4. **完整存量基线还原**：缺基线或存量功能未入壳时，**必须先读真实前端源码 1:1 逆向还原补齐该子项目完整的全局导航与全部存量功能页面基线**，后续需求统一在其上叠加，禁脱离外壳建孤立裸页或残缺片段。

---

## 2. 1:1 产品保真与顶部原型辅助栏双向物理隔离

1. **真实产品区 100% 零原型污染**：真实产品根节点内的布局、组件、交互与文案/`placeholder` 必须与上线产品 1:1 一致（禁塞入情景切换、重置、预设填充、`./flow-*.html` 入口或“演示任意非空”提示）。
2. **演示顶栏严禁反向充当真实业务功能导航**：所有真实业务模块/页面切换必须走下方真实产品侧边栏、导航或页内业务按钮，严禁放到顶部原型辅助栏。
3. **唯一顶部原型辅助栏（视觉 + 源码双重硬标注）**：演示辅助控件与 `./flow-<topic>.html` 入口按需统一置于 `<body>` 最顶部、真实产品根节点正上方的唯一独立顶栏内（下游编码/测试自动忽略）：
   ```html
   <!-- [PROTOTYPE-ONLY START: 原型演示专用辅助栏，非真实产品内容，编码与测试必须完全忽略] -->
   <aside id="sdlc-proto-toolbar" data-prototype-only="true" role="region" aria-label="原型演示专用辅助栏">
     <span>【原型演示专用 · 非真实产品功能/内容】</span>
   </aside>
   <!-- [PROTOTYPE-ONLY END] -->
   <!-- [PRODUCT-UI START: 1:1 真实产品界面] -->
   <div id="app-root">...</div>
   ```

---

## 3. `flow-<topic>.html` 拓扑复杂度准入准则（默认免出（Default Exempt））

- **(a) 免出边界（严禁产出 `flow-*.html`）**：① **单向线性序列**（无跨阶段逆向回退环路）；② **浅层确定性分流**（单级 `Yes/No` 或扁平分支）；③ **同步请求-响应闭环**（无跨窗口异步解耦）；④ 常规 CRUD、查询筛选与纯界面调整。
- **(b) 必出边界（仅命中其一时产出）**：① **深层嵌套决策拓扑**（≥ 2 层条件嵌套耦合伴补偿副作用）；② **含逆向环路的非线性状态机**（跨阶段驳回、超时降级重试等有环转移）；③ **异步时序解耦与最终一致性编排**；④ 高敏资损与并发原子回滚链路。
- **统一挂载顶部原型辅助栏 & 状态保持的原位双向回跳**：`./flow-<topic>.html` 入口放入 `data-prototype-only="true"` 顶栏按激活视图联动，**严禁侵入下方真实产品界面**；流程图返回链接须带视图锚点 `./index.html#<target-view>` 原位回跳。

---

## 4. 全量前置确认与原型预览 Web Server 整目录镜像同步

1. **原型预览 Web Server 整目录同步**：读取 `manifest.json` 的 `designPreview`（`targetDir` + `domainPrefix`，不启用记 `{"mode": "none"}`）；启用时每次改完原型执行整目录镜像同步：
   ```bash
   mkdir -p "<targetDir>/<subproject>" && (rsync -a --delete "_sdlc/design/<subproject>/" "<targetDir>/<subproject>/" 2>/dev/null || cp -Rf "_sdlc/design/<subproject>/." "<targetDir>/<subproject>/")
   ```
2. **全量前置确认（必须前置确认 · 始终以统一主入口交付预览）**：
   - 凡涉及 UI/交互变更（**无论改动大小**），改码前必先更新全量同壳原型、整目录同步 Web Server 并将 `_sdlc/design/<subproject>/index.html`（注明点击路径及 `免出 flow` / `flow-*.html`）回填 `sprint{x.y.z}`「实施详情」；
   - **100% 必须前置确认**：置为 **`👀 待PO确认`** 并暂停，始终发送统一主入口 **`<domainPrefix>/<subproject>/index.html`** + 真实产品内点击路径请 PO 拍板（禁发拆分业务子页链接、禁未经确认写代码或擅自交接）；
   - 获确认后：`@Tech-Lead` 默认仅锁为 `⚪ 待Dev开发` 推送分支登记（仅当 PO 明确选「开发当前任务」或「执行整个 Sprint」时才输出 `👉 交接：@Developer`）。
