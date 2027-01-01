---
name: gzdc-sdlc-design
description: >-
  Manage 1:1 product-faithful offline `file://` HTML prototypes under `_sdlc/design/<subproject>/` for solo mode:
  modular CSS/JS, top-isolated `data-prototype-only` helpers, tiered fast-track confirmation, and Web Server sync.
---

# 纯 HTML 离线原型、模块化拆分与弹性确认规范 (`_sdlc/design/<subproject>/`)

界面原型与高复杂度流程图统一以**可读纯 HTML/CSS/JS 源码**在 `_sdlc/design/<subproject>/`（或 `_ref.md` 指向的原路径）下维护，**不建 `_flowcharts`、`_shared` 等冗余说明目录**。

---

## 1. 模块化离线兼容结构（全功能同壳连通 · 零跨域白屏）

每个 UI 子项目维护**一套共享统一产品导航外壳的可交互产品原型**（严禁按单需求建脱离全局导航外壳的孤立 `.html`）。小型原型（`< 1,500` 行）可用单文件 `index.html`；中大型原型推荐按真实前端架构拆分，使每次仅需读写目标业务页文件：

- **方案 A（SPA / 管理台默认）**：轻量 `index.html`（全局导航骨架 + 经典 `<link>`/`<script>` 加载）+ `styles/proto.css` + `scripts/{core,boot}.js` + `pages/<module>.js`（挂载至 `window.ProtoPages`）。
- **方案 B（多独立页站点）**：`index.html` + `<page>.html` 共同引入 `styles/common.css` 与 `scripts/shell.js`（由 `shell.js` 渲染统一导航并通过 `sessionStorage` 保持跨页角色与演示数据连贯）。

> **4 条离线硬红线（`audit-sdlc.py` 自动把关）**：
> 1. **可读纯源码**：严禁将 React/Vue/Vite 编译压缩后的 minified bundle / `dist` 产物拷入充当原型。
> 2. **严禁 `<script type="module">` 与本地 `fetch("./...")`**：避免 `file://` 双击离线直开触发 CORS 报错，一律使用经典 `<script src="./...">` 与 `<link rel="stylesheet" href="./...">`。
> 3. **严禁根绝对路径 `/...`**：本地静态资源与跳转统一使用 `./` 相对路径。
> 4. **渐进式基线与同壳连通**：新项目随迭代自然累积完整存量基线原型；存量老项目接入时，若尚无完整原型基线，**无需为小需求一次性逆向重画全站所有历史页面**，只需建立/复用真实产品的全局导航外壳并将本次触达的业务模块完整纳入同壳导航即可（已有原型模块则直接在其上增量演进）。

---

## 2. 1:1 真实产品保真与顶部原型辅助栏双向隔离

1. **真实产品区 100% 零原型污染**：真实产品根节点以内的布局、组件、交互与 `placeholder`/文案须与上线产品 1:1 一致——严禁在业务页面、表单或弹窗内塞入情景切换、重置数据、样例填充、异步模拟或 `./flow-*.html` 入口，也严禁在演示顶栏内反向放置真实业务模块导航菜单。
2. **唯一顶部原型辅助栏（双重硬标注）**：若需情景/角色切换、重置、预设填充或 `./flow-<topic>.html` 入口，一律集中置于 `<body>` 最顶部、真实产品根节点正上方的唯一独立顶栏内，同时标注视觉标签与 **`data-prototype-only="true"` + `PROTOTYPE-ONLY` 注释**（编码真实前端时自动忽略该顶栏）：
   ```html
   <!-- [PROTOTYPE-ONLY START: 原型演示专用辅助栏，编码真实产品时完全忽略] -->
   <aside id="sdlc-proto-toolbar" data-prototype-only="true" aria-label="原型演示专用辅助栏">
     <span>【原型演示专用 · 非真实产品功能/内容】</span>
   </aside>
   <!-- [PROTOTYPE-ONLY END] -->
   <!-- [PRODUCT-UI START] -->
   <div id="app-root">...</div>
   ```

---

## 3. `flow-<topic>.html` 流程图（默认免出）

独立流程图 `flow-<topic>.html` 全局实行**默认免出（Default Exempt）**：单向线性流程、单层浅分支、同步请求闭环与常规 CRUD **一律免出**；仅当命中 **≥ 2 层嵌套规则耦合、含逆向回退环路的状态机、跨窗口异步补偿编排或高敏资损并发链路** 时按需产出（入口挂顶部 `data-prototype-only="true"` 辅助栏，返回链接带锚点 `./index.html#<view>` 原位回跳）。

---

## 4. `solo` 分级弹性确认与 Web Server 整目录同步

1. **Web Server 整目录镜像同步（配置了 `designPreview.targetDir` 且非 `none` 时）**：
   ```bash
   mkdir -p "<targetDir>/<subproject>" && (rsync -a --delete "_sdlc/design/<subproject>/" "<targetDir>/<subproject>/" 2>/dev/null || cp -Rf "_sdlc/design/<subproject>/." "<targetDir>/<subproject>/")
   ```
   始终向用户给出统一主入口 **`<domainPrefix>/<subproject>/index.html`** 并注明产品内点击路径。
2. **`solo` 两级弹性确认（兼顾界面对齐与单人开发速度）**：
   - **需先确认（置 `👀 待PO确认` 暂停等用户拍板后再写业务代码）**：新增独立业务页面/新模块、复杂多步交互流或大幅布局改版、产出 `flow-*.html` 的复杂状态机，或用户明确说“先看原型”；
   - **免打断直通（无需停在 `👀 待PO确认` 等二次回复）**：既有页面的局部字段/按钮/文案/样式微调、UI `🐛 缺陷` 修复，或用户已明确要求直接改代码实现——直接完成业务代码修改（若该模块已有原型页则顺手同步更新原型保持一致，零停顿直通收口）。
