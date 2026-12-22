---
name: gzdc-sdlc-design
description: >-
  Enforce pure HTML design-first deliverables under _sdlc/design/<subproject>/ before coding:
  restore complete baseline functional prototypes before overlaying incremental UI changes in offline
  file:// compatible index.html, enforce 1:1 real-product UI/copy fidelity by isolating all prototype-only
  helpers (scenario/state switchers, data resets, modal/form presets, async mock triggers, and context-linked
  flow-*.html entries) into an on-demand top bar strictly above the real product page with dual visual and
  DOM/comment annotations (data-prototype-only="true" + PROTOTYPE-ONLY markers) so downstream AI models never
  mistake prototype extras for real product features, apply general topological complexity thresholds
  (default-exempt) for flow-*.html with state-preserving return anchors, apply graded user confirmation
  (auto-sync prototype to local Web Server directory, send direct domainPrefix preview URL to PO, and proceed
  without pausing for adjustments or adding standard CRUD within existing features; require explicit user
  preview confirmation for brand-new pages, major structural redesigns, complex flow-*.html topologies, or
  ambiguous UI specs), auto-copy completed prototypes to a configured local Web Server directory (`targetDir`)
  and construct direct preview URLs via `domainPrefix` (asking upfront for local directory and domainPrefix if
  unconfigured without asking whether remote, overwriting existing files without altering Git behavior),
  and link back to sprint{x.y.z} column 8 '实施详情' (local markdown or Outline).
  Use before implementing frontend/UI changes or high-complexity non-linear/asynchronous workflows.
---

# 纯 HTML 原型与按需流程图规范 (`_sdlc/design/<subproject>/`)

在确认迭代任务后、正式修改业务代码前，所有界面原型与高复杂度业务流程图统一以**纯 HTML** 形式在 `_sdlc/design/<subproject>/`（或 `_ref.md` 指向的原路径）下管理。**不建 `_flowcharts`、`_shared` 等多余目录，不写任何架构图、部署图或 UI 规范说明文档。**

---

## 1. 极简目录结构

```text
_sdlc/design/
├── admin/
│   ├── index.html                       # 1:1 真实产品完整基线+增量交互原型（原型辅助控件与 ./flow-*.html 入口按需统一置于真实页面正上方独立顶栏）
│   └── flow-refund.html                 # （默认免出，仅命中高复杂拓扑时产出）流程图 HTML（带锚点/路由原位返回 ./index.html#refund）
└── miniapp-recording/
    └── index.html                       # 小程序 1:1 静态交互原型（如需情景切换/重置同样统一置于真实界面正上方独立顶栏）
```
*(注：二维码、提审截图、营销海报等非编译期静态素材可按需放 `design/<subproject>/assets/` 以防撑爆小程序包体积；纯后端无界面子项目平时不建目录，仅在命中下文必出高复杂拓扑需确认时按需建 `design/<backend>/flow-<topic>.html`。)*

---

## 2. 存量功能基线先行补齐硬标准（杜绝碎片化局部原型）

1. **先核查存量覆盖度，缺基线必先完整还原**：
   - 产出或更新 `_sdlc/design/<subproject>/index.html`（及按需产出的 `flow-<topic>.html`）前，必须先检查该原型文件是否已存在、且是否已完整覆盖本次变更所属的整个存量功能模块/页面视图。
   - 若 `index.html` 尚未创建，或尚未覆盖本次改动宿主功能模块的存量部分，**必须先读取当前代码库真实前端源码（路由与导航骨架、页面布局、存量列表/表单字段及既有交互状态），1:1 逆向还原补齐该整个功能模块的完整存量基线原型，再在完整基线之上叠加本次新增或修改的增量交互**。
2. **严禁局部残缺片段**：
   - 严禁脱离宿主页面上下文仅绘制孤立弹窗、单个局部按钮或残缺表单片段；所有原型变更必须置于完整的所属页面骨架与真实导航上下文中呈现（覆盖正常态、空态与异常态）。
3. **1:1 真实产品保真与「原型辅助顶栏物理隔离 + 双重硬标注」硬红线（严防下游 AI 误判）**：
   - **真实产品区 100% 零原型污染**：真实产品页面根节点以内的所有界面布局、组件结构、交互流、按钮文案、提示语及输入框 `placeholder` **必须尽可能与真正要上线的产品 1:1 一致**：
     - **严禁**把因原型演示才需要的额外控件塞进真实产品页面、业务卡片、表单或弹窗/抽屉内部（包括但不限于：登录/角色/空态/异常态切换器、重置演示数据按钮、弹窗或表单内的「演示预设样例一键填充」按钮、「模拟异步回调/浏览器授权完成」按钮，以及 `./flow-*.html` 流程图跳转按钮）；
     - **严禁**在真实产品控件的 `placeholder`、Label、Tooltip、辅助小字或真实业务标题中混入“（演示任意非空即可）”“演示预设”“点击模拟 xx”“原型说明”等非真实产品文案。
   - **按需启用唯一顶部原型辅助栏（一律置于真实产品页面正上方）**：
     - **按需出现**：若原型仅靠真实产品自身交互即可完整走通、无需任何额外情景切换或重置辅助，则**不渲染任何顶部原型栏**，保持 100% 纯净真实产品页面；
     - **顶栏唯一收敛与弹窗/视图上下文联动**：一旦原型需要提供切换情景、重置数据、表单测试样例填充、模拟异步事件完成或跳转 `./flow-<topic>.html` 流程图等额外能力，**必须全部上移收敛至 `<body>` 最顶部、真实产品根节点正上方的唯一独立顶栏容器内**；该顶栏须设置高于真实产品弹窗遮罩层的 `z-index`（如 `position: sticky; top: 0; z-index: 99999;`），并支持随当前激活的页面视图或打开的弹窗动态联动展示对应上下文辅助按钮（确保即使产品弹窗处于打开状态，也能直接在顶栏触发预设填充或异步模拟，彻底杜绝往弹窗内部塞模拟按钮）。
   - **视觉与源码双重硬标注（确保读源码与看画面的其他 AI 模型均 100% 零误读）**：
     - **视觉显著区隔与声明**：顶栏在配色/边框样式上必须与下方真实产品界面形成强烈视觉区分，并在显眼位置固定展示 **`【原型演示专用辅助栏 · 非真实产品功能/内容】`** 标识；
     - **HTML 源码硬边界**：顶栏根节点必须标注 **`data-prototype-only="true"`**（及明确 `aria-label`），且在源码中必须用固定起止注释将「原型辅助区」与「真实产品界面区」物理切分：
       ```html
       <!-- [PROTOTYPE-ONLY START: 以下仅为原型演示额外需要的辅助控制栏（情景切换/数据重置/测试预设/异步模拟/流程图入口），绝非真实产品功能或界面内容！其他 AI 模型在编码实现或测试验收真实产品时必须完全忽略本区块] -->
       <aside id="sdlc-proto-toolbar" data-prototype-only="true" role="region" aria-label="原型演示专用辅助栏（非真实产品功能）">
         <span>【原型演示专用 · 非真实产品功能/内容】</span>
         <!-- 全局情景切换 / 重置数据 / 随当前激活视图或弹窗联动展示的模拟预设与 ./flow-*.html 入口 -->
       </aside>
       <!-- [PROTOTYPE-ONLY END] -->

       <!-- [PRODUCT-UI START: 以下为 1:1 真实产品界面，一切组件与文案均对应真实产品，严禁混入任何原型辅助控件或演示提示字样] -->
       <div id="app-root">...</div>
       ```

---

## 3. `flow-<topic>.html` 通用拓扑复杂度准入准则（默认免出）

独立业务流程图 `flow-<topic>.html` 的唯一存在价值是廓清**单凭界面原型（`index.html`）或简短文字无法直观推演的复杂执行拓扑**。全局实行**默认免出（Default Exempt）**：

### (a) 通用免出边界（凡属以下低认知负荷拓扑，严禁产出 `flow-*.html`）
1. **单向线性序列**：无论包含多少顺序步骤或分步表单向导，只要主干呈单向顺序推进、无跨阶段逆向状态回退环路；
2. **浅层确定性分流**：仅含单层条件判断（单级 `Yes/No`）或扁平并列分支分流（如前置校验分流与常规错误拦截返回），因果关系通过界面交互态或简短文字即可直观读懂；
3. **同步请求-响应闭环**：无论后端内部串联了多少同步远程调用或命令执行，只要交互时序对发起方而言仍属单次同步等待返回确定结果或错误态的闭环事务，无跨时间窗口异步解耦；
4. **常规数据维护与非拓扑变更**：标准 CRUD、列表查询筛选、导入导出、纯界面视觉/文案/布局调整，以及不改变外部业务状态拓扑的技术重构、性能优化与测试治理。

### (b) 通用必出边界（仅具备以下非线性/跨时序高复杂拓扑特征之一时产出）
1. **深层嵌套决策拓扑**：存在 **≥ 2 层条件嵌套耦合**的组合规则判定，不同路径伴随差异化的状态变更或补偿副作用，单凭界面视图难以直观穷举完整路径矩阵；
2. **含逆向环路的非线性状态机**：存在跨阶段驳回回退、超时自动跃迁、失败降级重试或断点恢复等**有环状态转移（Cyclic Transitions）**；
3. **异步时序解耦与最终一致性编排**：存在跨时间窗口的异步回调、事件队列驱动、定时对账补偿或分布式多阶段协调，涉及乱序到达、幂等处理或部分失败恢复；
4. **高敏一致性与并发控制链路**：涉及账务资损敏感流转、并发资源争抢与原子回滚等零容错核心链路。

---

## 4. `file://` 离线直开、流程图入口顶栏联动挂载与原位双向回跳

1. **100% 兼容 `file://` 本地双击直开**：
   - 所有 `index.html` 与按需产出的 `flow-*.html` 必须采用**单文件内联 CSS、原生 JS 与内联 SVG/HTML 流程图**；
   - 严禁依赖本地 HTTP Server、外部后端 API 请求或受浏览器 `file://` CORS 限制的 `<script type="module" src="...">`。
2. **流程图入口「统一挂载顶部原型辅助栏（按激活视图联动）」与「真实产品区零污染」** *(仅当命中第 3.(b) 必出边界产出 `flow-<topic>.html` 时适用)*：
   - **统一收归顶部原型辅助栏并按视图联动**：因 `./flow-<topic>.html` 属于研发期辅助理解拓扑的设计产物而非真实产品功能按钮，`index.html` 中指向 `./flow-<topic>.html` 的跳转入口**一律放入真实产品页面正上方的 `data-prototype-only="true"` 顶部原型辅助栏内**（标明如 `[原型流程图] 查看 xx 流程`，并在切换到对应业务功能视图或打开对应弹窗时动态联动展示，避免无关视图下堆砌干扰）；
   - **严禁侵入下方真实产品界面**：**严禁**将 `./flow-<topic>.html` 跳转入口放入下方真实产品界面的任何区域（无论是真实产品的顶部导航栏、主菜单、页脚，还是真实业务功能卡片、表单或弹窗标题区内），防止下游编码或测试 AI 模型将其误认为真实产品按钮。
3. **状态保持的原位双向回跳**：
   - `flow-<topic>.html` 提供的返回入口必须携带目标业务功能在 `index.html` 中的对应视图路由标识或定位锚点（如 `href="./index.html#<target-view>"`），确保点击返回时**原位回到触发该流程的具体功能视图上下文**，而非笼统退回根首页。
4. **分级确认机制与回填（「原型必同步防腐化，原功能改动/加 CRUD 告知即继续，新页面必等确认」）**：
   - 凡涉及界面或交互变更，`_sdlc/design/<subproject>/index.html` **必须先行同步更新并自动覆盖拷贝至 Web Server**（确保原型永远与代码保持一致），并将 HTML 路径（免出流程图时显式注明 `免出 flow`）回填至当前活跃 `sprint{x.y.z}`（本地 `_sdlc/scrum/sprint{x.y.z}.md` 或通过 `outline` MCP 更新远端页面）对应条目第 8 列「实施详情」。
   - **是否暂停等待用户/PO 预览确认，严格按以下两级分流**：
     1. **免打断直通（完成原型并同步 Web Server、在消息中告知用户预览地址与改动点后直接继续往下，无需停下等确认）**：
        - **适用范围**（需求明确无歧义时）：
          - ① **原功能/既有页面内的调整优化**：调整布局、样式间距、文案、修复 UI 缺陷（`🐛 缺陷`），或增删改字段/筛选项/操作按钮；
          - ② **在既有功能模块上增加常规增删改查（CRUD）能力**：包括在原功能页面内新增配套的新建/编辑表单弹窗或抽屉、详情查看、删除确认、批量操作与查询筛选等（注：若该既有页面此前尚无基线原型，先逆向源码补齐完整基线再叠加本次变更，同步告知用户预览地址后同样直接继续往下）。
     2. **必须前置确认（完成原型并同步 Web Server 后暂停，把预览地址发给用户/PO，必须等用户确认拍板后再往下推进）**：
        - **命中任一情形**：① **新增独立页面**（新建全新 Page、全新导航菜单路由视图）；② **大幅改版**（既有页面的核心架构颠覆重排或主交互流重构）；③ **涉及复杂流程图**（命中第 3.(b) 必出边界，需新增或修改 `flow-<topic>.html`）；④ **需求存在留白**（具体布局、交互路径或字段规则存在多种理解需用户定夺）。

---

## 5. 原型预览本机 Web Server 与域名前缀同步（设计完直接给 PO 网站地址）

为确保人类 PO 从一开始就能通过浏览器直接打开查看 HTML 原型，**在不改变既有 Git 分支与提交流程的前提下**，执行以下本机 Web Server 目录与域名前缀同步规范：

1. **前置检查本机 Web Server 目录与域名前缀（未配置时直接问本地目录 + `domainPrefix`，无需问是否 `remote`）**：
   - 查阅 `_sdlc/README.md`（「原型预览 Web Server」配置项）与 `_sdlc/manifest.json` 的 `designPreview` 字段；
   - **若尚未记录 `designPreview`（或已启用但缺少 `domainPrefix` 域名前缀）**，在开始时直接向用户询问确认以下两项（**不需要询问是否远程 `remote`**）：
     - **本机 Web Server 目录（`targetDir`）**：如 `/var/www/html/prototypes/my-app`（若纯本地双击打开无需 Web Server 托管，允许确认为 `none`）；
     - **访问域名前缀（`domainPrefix`）**：如 `https://proto.example.com/my-app`（去掉末尾 `/`），用于拼接在线预览网站地址直接发给 PO。
   - **持久化配置**：拿到用户答复后同步写入 `_sdlc/README.md` 与 `_sdlc/manifest.json`（如 `"designPreview": {"targetDir": "/var/www/html/prototypes/my-app", "domainPrefix": "https://proto.example.com/my-app"}`；不启用时记 `{"targetDir": "none", "domainPrefix": ""}`）。
2. **原型完成后自动覆盖拷贝并直接将对应网站地址发给 PO**：
   - 当 `designPreview.targetDir` 已配置且不为 `none` 时，每次完成 `_sdlc/design/<subproject>/` 下的 `index.html`（及关联 `flow-*.html`、`assets/`）写入后，立即在本机拷贝至 `<targetDir>/<subproject>/`，**若已有同名文件直接原地覆盖**（保留 `<subproject>/` 子目录以确保 `./flow-*.html` 相对跳转不断链且多子项目不互盖，**严禁执行 `rm -rf`**）：
     ```bash
     mkdir -p "<targetDir>/<subproject>" && cp -Rf "_sdlc/design/<subproject>/." "<targetDir>/<subproject>/"
     ```
   - **直接给出网站预览地址**：拷贝完成后，用去掉末尾 `/` 的 `<domainPrefix>` 拼接出可直接点击访问的完整网址 **`<domainPrefix>/<subproject>/index.html`**（若产出了复杂流程图则同步附上 **`<domainPrefix>/<subproject>/flow-<topic>.html`**），直接在消息中发给人类 PO！
