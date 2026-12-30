---
name: gzdc-sdlc-design
description: >-
  Manage 1:1 product-faithful offline `file://` HTML prototypes (single-file or classic modular CSS/JS)
  under `_sdlc/design/<subproject>/` with top-isolated `data-prototype-only` helpers, mandatory pre-coding PO confirmation, and full-dir Web Server sync.
---

# 纯 HTML 原型、模块化拆分与按需流程图规范 (`_sdlc/design/<subproject>/`)

在确认迭代任务后、正式修改业务代码前，所有界面原型与高复杂度业务流程图统一以**纯 HTML（支持模块化经典 CSS/JS 拆分）**形式在 `_sdlc/design/<subproject>/`（或 `_ref.md` 指向的原路径）下管理。**不建 `_flowcharts`、`_shared` 等冗余说明目录，不写 UI 规范说明文档。**

---

## 1. 目录结构：单文件或 `file://` 兼容模块化目录（体验 100% 无感一致）

当原型较小（`< 1,500` 行）时可维护单文件 `index.html`；**当原型超过 `~1,500` 行或包含多个业务模块时，强烈推荐拆分为模块化目录结构**，使 AI 每次仅需读写目标业务页（单次读写开销直降 `90%+`），同时保持人类 PO 的点击导航体验与单文件 **100% 无感一致**：

```text
_sdlc/design/
├── admin/                               # 推荐方案 A：单壳 SPA 模块化（适合管理台 / 多视图无刷新秒切）
│   ├── index.html                       # 轻量入口外壳（顶部唯一 data-prototype-only="true" 辅助栏 + 导航骨架 + 经典 <link>/<script> 顺序加载）
│   ├── styles/
│   │   └── proto.css                    # 独立样式表（<link rel="stylesheet" href="./styles/proto.css">）
│   ├── scripts/
│   │   ├── core.js                      # 共享状态种子、弹窗/分页/通知组件与路由切换核心
│   │   └── boot.js                      # 页面挂载完成后的初始化启动入口
│   ├── pages/
│   │   ├── dashboard.js                 # 按真实业务页拆分的视图模板与交互逻辑（<script src="./pages/dashboard.js"></script>）
│   │   └── projects.js                  # 修改某业务页时仅需读写对应单文件！
│   └── flow-refund.html                 # （默认免出，仅命中高复杂拓扑时产出，带锚点返回 ./index.html#refund）
└── portal-site/                         # 可选方案 B：多页共享外壳（适合多独立页站点，./<module>.html 相对互链）
    ├── index.html
    ├── orders.html
    ├── styles/common.css
    └── scripts/shell.js
```

> **模块化拆分 3 条 `file://` 离线铁律（严防跨域白屏）**：
> 1. **严禁 `<script type="module">` 与本地 `fetch()`**：浏览器在 `file://` 双击离线直开下对 ES Module 与 `fetch("./...")` 强制拦截 CORS！拆分文件一律使用经典 `<link rel="stylesheet" href="./...">` 与经典 `<script src="./..."></script>`（通过全局命名空间如 `window.ProtoPages` 挂载模块视图与事件处理函数）。
> 2. **严禁绝对根路径 `/...`**：所有本地 CSS、JS、图片素材（`assets/`）与页面跳转链接一律使用 `./` 相对路径，确保 `file://` 本地直开与 Web Server 子路径托管（`<domainPrefix>/<subproject>/index.html`）100% 零断链。
> 3. **交互与内存态零退化**：拆分后路由锚点、侧边栏切换、弹窗开关及顶部 `data-prototype-only="true"` 联动行为必须与单文件 100% 一致。

---

## 2. 存量功能基线先行补齐硬标准（杜绝碎片化局部原型）

1. **先核查存量覆盖度，缺基线必先完整还原**：
   - 产出或更新 `_sdlc/design/<subproject>/` 原型前，必须先检查原型是否已存在且已完整覆盖本次变更所属的整个存量功能模块/页面视图。
   - 若尚未创建或尚未覆盖宿主功能模块存量部分，**必须先读取当前代码库真实前端源码（路由与导航骨架、页面布局、存量列表/表单字段及既有交互状态），1:1 逆向还原补齐该整个功能模块的完整存量基线原型，再在完整基线之上叠加本次新增或修改的增量交互**。
2. **严禁局部残缺片段**：
   - 严禁脱离宿主页面上下文仅绘制孤立弹窗、单个按钮或残缺表单片段；所有变更必须置于完整页面骨架与真实导航上下文中呈现（覆盖正常态、空态与异常态）。
3. **1:1 真实产品保真与「原型辅助顶栏物理隔离 + 双重硬标注」硬红线（严防下游 AI 误判）**：
   - **真实产品区 100% 零原型污染**：真实产品页面根节点以内的所有界面布局、组件结构、交互流、按钮文案、提示语及输入框 `placeholder` **必须与真正要上线的产品 1:1 一致**：
     - **严禁**把因原型演示才需要的额外控件塞进真实产品页面、业务卡片、表单或弹窗/抽屉内部（情景切换器、重置数据按钮、预设样例填充按钮、模拟异步回调按钮及 `./flow-*.html` 流程图跳转按钮）；
     - **严禁**在真实产品控件的 `placeholder`、Label、Tooltip 或标题中混入“（演示任意非空即可）”“演示预设”“点击模拟 xx”等非真实产品文案。
   - **按需启用唯一顶部原型辅助栏（一律置于真实产品页面正上方）**：
     - 若仅靠真实产品自身交互即可走通，不渲染顶部原型栏；
     - 一旦需要情景切换、重置数据、预设填充、模拟异步事件或跳转 `./flow-<topic>.html`，**必须全部上移收敛至 `<body>` 最顶部、真实产品根节点正上方的唯一独立顶栏容器内**（如 `position: sticky; top: 0; z-index: 99999;`，随激活视图或打开弹窗动态联动展示上下文辅助按钮）。
   - **视觉与源码双重硬标注（确保读源码与看画面的 AI 模型 100% 零误读）**：
     - 顶栏须固定展示 **`【原型演示专用辅助栏 · 非真实产品功能/内容】`** 强烈视觉区隔标识，并在 HTML 源码中标注 **`data-prototype-only="true"`** 与起止注释：
       ```html
       <!-- [PROTOTYPE-ONLY START: 以下仅为原型演示额外需要的辅助控制栏，绝非真实产品功能或界面内容！其他 AI 模型在编码或测试真实产品时必须完全忽略本区块] -->
       <aside id="sdlc-proto-toolbar" data-prototype-only="true" role="region" aria-label="原型演示专用辅助栏（非真实产品功能）">
         <span>【原型演示专用 · 非真实产品功能/内容】</span>
       </aside>
       <!-- [PROTOTYPE-ONLY END] -->

       <!-- [PRODUCT-UI START: 以下为 1:1 真实产品界面，严禁混入任何原型辅助控件或演示提示字样] -->
       <div id="app-root">...</div>
       ```

---

## 3. `flow-<topic>.html` 通用拓扑复杂度准入准则（默认免出）

独立业务流程图 `flow-<topic>.html` 全局实行**默认免出（Default Exempt）**：

### (a) 通用免出边界（严禁产出 `flow-*.html`）
1. **单向线性序列**：主干呈单向顺序推进、无跨阶段逆向状态回退环路；
2. **浅层确定性分流**：仅含单层条件判断（单级 `Yes/No`）或扁平并列分支分流；
3. **同步请求-响应闭环**：对发起方属单次同步等待返回确定结果或错误态的闭环事务，无跨时间窗口异步解耦；
4. **常规数据维护与非拓扑变更**：标准 CRUD、列表查询筛选、导入导出、纯界面调整及不改变业务状态拓扑的重构/优化。

### (b) 通用必出边界（仅命中以下高复杂拓扑特征之一时产出）
1. **深层嵌套决策拓扑**：存在 **≥ 2 层条件嵌套耦合**的组合规则判定且伴随差异化状态/补偿副作用；
2. **含逆向环路的非线性状态机**：存在跨阶段驳回回退、超时跃迁、失败降级重试等**有环状态转移**；
3. **异步时序解耦与最终一致性编排**：跨时间窗口异步回调、事件队列、定时对账补偿或分布式多阶段协调；
4. **高敏一致性与并发控制链路**：账务资损敏感流转、并发资源争抢与原子回滚核心链路。

---

## 4. 流程图顶栏联动、原位回跳与全量前置确认（无论改动大小一律先让 PO 确认原型，严禁直通写代码）

1. **流程图入口「统一挂载顶部原型辅助栏（按激活视图联动）」与「真实产品区零污染」** *(仅命中第 3.(b) 产出 `flow-<topic>.html` 时适用)*：
   - `./flow-<topic>.html` 跳转入口一律放入正上方 `data-prototype-only="true"` 顶部原型辅助栏内按激活视图动态展示，**严禁侵入下方真实产品界面**。
2. **状态保持的原位双向回跳**：
   - `flow-<topic>.html` 返回入口须携带目标视图锚点（如 `href="./index.html#<target-view>"`），确保点击后原位回到触发该流程的具体功能视图上下文。
3. **全量前置确认机制与回填（「取消大小改动分流：无论原型改动大小，一律先经 PO/用户确认后再开发」）**：
   - **先改原型铁律**：凡涉及界面或交互变更（**无论改动大或小**——包含既有页面的局部文案/样式/布局微调、UI `🐛 缺陷` 修复、增删改字段/按钮、新增常规 CRUD、新增独立页面、大幅改版及复杂 `flow-*.html`），在修改任何业务代码前**必须先更新 `_sdlc/design/<subproject>/` HTML 原型并整目录同步至 Web Server**，同时将原型路径（及 `免出 flow` 或 `flow-*.html`）写入活跃 `sprint{x.y.z}`「实施详情」列。
   - **100% 必须前置确认（严禁以“小改动”为由跳过确认直接写代码或自动派单）**：
     1. 完成原型并整目录同步 Web Server 后，**必须将任务置为 `👀 待PO确认` 并暂停**，向人类 PO/用户发送可点击预览地址与 4 段式技术方案请求拍板；**严禁未经 PO/用户确认直接修改业务源码，也严禁擅自输出 `👉 交接：@Developer`**。
     2. **确认后按模式与 PO 选择推进**：
        - **`solo` 单兵模式**：获用户确认后将任务锁死为 `⚪ 待Dev开发`，再进入业务编码；
        - **`@Tech-Lead` 多角色协同模式**：PO 确认原型与技术方案后，默认**仅将任务锁死为 `⚪ 待Dev开发` 登记到 Sprint 并推送版本分支原型（不自动派单开发）**；仅当 PO 明确选择**「开发当前任务」**（精准派单本任务及未开发前置依赖单）或**「执行整个 Sprint」**（整期全量预检通过后派单）时，才输出 `👉 交接：@Developer` 触发下游写代码。

---

## 5. 原型预览 Web Server 整目录镜像同步（确保多文件拆分零缺页）

1. **前置检查配置**：读取 `_sdlc/manifest.json` 的 `designPreview`（`targetDir` 本地目录 + `domainPrefix` 域名前缀；未配置时直接向用户确认这两项，无需询问是否 `remote`；不启用记 `{"mode": "none"}`），更新后运行 `scripts/render-sdlc-readme.py` 重绘 `_sdlc/README.md`。
2. **整目录完整镜像同步并给出预览网址**：
   - 当 `designPreview.targetDir` 已配置且不为 `none` 时，每次更新 `_sdlc/design/<subproject>/` 后，**必须将 `_sdlc/design/<subproject>/` 整个目录树（含 `index.html`、`styles/`、`scripts/`、`pages/`、`*.html`、`flow-*.html`、`assets/`）完整镜像同步至 `<targetDir>/<subproject>/`**（优先用 `rsync` 保持已重命名旧脚本自动清理，无 `rsync` 时用 `cp -Rf` 全树覆盖，严禁 `rm -rf`）：
     ```bash
     mkdir -p "<targetDir>/<subproject>" && (rsync -a --delete "_sdlc/design/<subproject>/" "<targetDir>/<subproject>/" 2>/dev/null || cp -Rf "_sdlc/design/<subproject>/." "<targetDir>/<subproject>/")
     ```
   - 拼接完整预览网址 **`<domainPrefix>/<subproject>/index.html`**（如有流程图附上 `<domainPrefix>/<subproject>/flow-<topic>.html`）直接发给人类 PO。
