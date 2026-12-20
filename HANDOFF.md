# 交给 GPT 续写开发文档：交接说明 + 提示词

这份文件不是文档正文，是**交接包**。用法三步：

1. 把三个文件一起给 GPT：`HANDOFF.md`（本文件）、`DEVELOPMENT.zh-CN.md`、`docs/dev.html`
2. 复制第 5 节的提示词整段粘过去
3. 它交回来后，按第 6 节逐条验收

---

## 1. 项目事实（给 GPT 的硬约束，不许改写）

以下每一条都在代码里核对过，GPT 不能"顺手改得更通顺"。写错一条就是事实错误。

### 1.1 基本盘

| 项 | 值 |
| --- | --- |
| 项目 | PAD-OSK，GNOME Shell 屏幕键盘扩展 |
| uuid | `pad-osk@local` |
| 扩展版本 | `metadata.json` 的 `version: 13` |
| 包版本 | `packaging/pad-osk/DEBIAN/control` 的 `1.1.2` |
| shell-version | `["46","47","48","49","50"]` |
| 会话 | Wayland（X11 未测试） |
| 架构 | `Architecture: all`，arm64 / amd64 同一份包 |
| 许可 | MITNC-1.0（MIT + NO CLAUDE） |
| 代码规模 | `extension.js` 单文件，约 6600 行，147 个方法 |

### 1.2 技术事实（写文档时最容易编错的地方）

- 注入靠 `Clutter.VirtualInputDevice`，通过 `seat.create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE)` 取得；seat 取不到就 `return`，不画界面。
- `notify_keyval(time_us, keyval, state)` **三参数**，mutter 46.0 的头文件里就是这样，不需要版本分支。
- **时间单位是微秒**，`Clutter.get_current_event_time()` 返回毫秒，必须 `* 1000`。
- `notify_keyval` **不应用 shift 层**：传 `!` 的 keysym 会打出 `1`。shifted 字形必须发 base keysym + 真实 Shift 按下。
- 面板定位：`BinLayout` 容器 + `set_translation()`，**不用**固定 layout 的 `set_position()`。
- `Main.layoutManager.addTopChrome(this._container)` **不传任何参数**：GNOME 50 会拒绝 `affectsInputRegion`，且被拒参数仍会让 actor 处于半配置状态、搞坏会话。
- 设置卡片挂在 `Main.uiGroup`，**不在** top chrome 容器内——容器的输入区域只有子节点首选尺寸那么大，画到外面点不到。
- 尺寸五档（`SIZE_STEPS`）：`xsmall` 0.60 / 45%、`small` 0.72 / 55%、`medium` 0.85 / 66%（默认）、`large` 0.99 / 76%、`xlarge` 1.08 / 85%。
- scale 由 `fraction × monitor.width / REFERENCE_PANEL_WIDTH` 反推，`REFERENCE_PANEL_WIDTH = 1310`，夹在 0.40–2.00。
- 反推后有实测修正 `_fitWidth`：误差 >2% 调一次，因键宽取整会有取不到的宽度，记最优值并在两端间做一次中点探测（最多两次），避免 54%/56% 来回抖。
- 键宽是**像素 min-width**（64/82/88/96/100/108/120/136/340），`px()` 一律取整（St 在分数像素下字发虚）。
- 连发：`REPEAT_DELAY_MS = 620`、`REPEAT_INTERVAL_MS = 125`、`REPEAT_FAST_MS = 60`（超过 10 次后）。
- `REPEATABLE` 只有 `BackSpace / Left / Up / Right / Down`；字母和符号恒连发（走 `_emitChar`）。
- 连发语义：**按下不发**，延迟到点才发第一下；延迟内松手且仍在键内才补发一次；划出键面整次作废。
- 两层兜底：stage 的 `captured-event` 收 `TOUCH_END/TOUCH_CANCEL/BUTTON_RELEASE` 结束；越界 `TOUCH_UPDATE` 立即取消。
- 系统 OSK 冲突：`enable()` 把 `org.gnome.desktop.a11y.applications` 的 `screen-keyboard-enabled` 置 false，`disable()` 按原值恢复。原因：它不可见但占着屏幕底部同一块区域，抢触摸导致连发中断。
- 配置：`~/.config/pad-osk/position.kf`，组 `[position]`（x/y）、`[layout]`（size/theme/opacity/radius/emoji_mode/sound/background/background_enabled/scale_small/scale_medium/scale_large）、`[custom]`（panel/key/mod/act/on）。
- 状态文件：`~/.config/pad-osk/visible`，只有 `1` / `0`，`Gio.FileMonitor` 监听，CLI `pad-osk` 写它。
- 按键音：`global.display.get_sound_player().play_from_file(file, 'pad-osk key', null)`，在 `_emit()` 末尾调用，45ms 节流（`CLICK_MIN_GAP_US`），三个 wav 是 44.1kHz/16bit/单声道。
- i18n：英文 msgid 经 `this.gettext` 解析（Extension 实例方法绑定 uuid 与 `locale/`）；**不要**用 `GLib.bindtextdomain()`，GJS 没这个函数，会让所有字符串静默保持英文。
- 打包：`packaging/build-deb.sh`，需要 `dpkg-deb` + `msgfmt`；`DEBIAN` 目录必须 0755；`icons/`、`sounds/` 递归 `a+rX`；缺 `msgfmt` 直接构建失败（故意的）。
- 快捷开关：`GObject.registerClass` 在模块作用域只注册一次（GType 名进程内唯一）；`_syncingToggle` 用来吞掉程序性写 `checked` 的回声。
- 模态对话框：`Main.layoutManager.modalDialogGroup` 每 250ms 轮询可见子节点（不能靠信号，session dialog 在 shell 启动时就构造好了）。

### 1.3 措辞红线

- 设置卡片是**仿 MIUIX 风格的自绘实现**。不要写成"MIUIX 组件""MIUIX 设计系统""使用 MIUIX"。
- **不要提及任何上游项目或其它实现的好坏**，不写对比、不写评价、不写"某某不靠谱"。
- 不提"erhai"作为机型或代号（板级代号只存在于历史 GType 名里，文档不写）。
- 不承诺 X11、不承诺 GNOME 46–49 已真机验证（只写"代码按 46 的 API 对齐，未真机验证"）。
- 不给性能数字、不给"比谁快"这类没有测量的结论。

---

## 2. 现有文档资产

| 文件 | 规模 | 状态 |
| --- | --- | --- |
| `DEVELOPMENT.zh-CN.md` | 约 520 行 | 内容可用，结构 OK |
| `DEVELOPMENT.md` | 约 520 行 | 与中文版同源对齐 |
| `docs/dev.html` | 约 800 行 | **问题在版式**，内容基本可复用 |
| `README.md` | 约 545 行 | 用户向，已链到上面三份 |

`dev.html` 的中文章节顺序：定位 → 为什么是扩展 → 环境 → 仓库 → 快速开始 → 架构 → 关键实现 → 配置 → 调试 → 兼容 → 发布 → 贡献 → 限制。

**不要重写内容**，除非发现事实错误；任务是把版式改成文档站，并补齐导航。

---

## 3. `dev.html` 为什么"像宣传页"（诊断，逐条可验证）

1. **首屏是营销结构**：`h1` 用 `clamp(1.9rem,4vw,2.9rem)`，配 `eyebrow` 小标和 `chip` 徽章，是首页那套 hero。
2. **章节间距按营销节奏**：`.section` 的 `padding-block: clamp(56px,8vw,104px)`，一屏放不下两节。
3. **带动画**：`.reveal` 入场淡入 + `h2` 的 `clip-path` 揭示，读文档时每次滚动都触发。
4. **没有文档导航**：只有一张"章节/你会看到"的表格代替目录，没有固定侧栏，没有当前章节高亮。
5. **没有上下页**：读完一章只能滚回去。
6. **代码块是站点样式**：`.code pre` 13px、没有语法高亮、没有语言标签、没有复制按钮（站点 JS 只给带 `.copy` 的元素挂）。
7. **表格当卡片用**：`th` 是浅灰底、行距大，适合展示卖点，不适合当参数表。
8. **缺文档元信息**：没有版本、适用 GNOME 版本、最后更新日期、对应代码 commit。

结论：内容没问题，**壳子是营销页的**。

---

## 4. 目标版式：正规文档站该有什么

给 GPT 的验收标准，按重要性排序。

### 4.1 布局

- 三段式：左侧固定目录（240–280px）+ 中间正文（`max-width: 78ch`）+ 右侧"本页目录"（可选）。
- 目录随滚动高亮当前 `h2`（`IntersectionObserver`），移动端折叠成顶部下拉。
- 正文与目录各自独立滚动，目录不随内容滚走。
- 顶部一条细 header：项目名 + 版本 + 语言切换 + 返回首页，**不要**大标题区。

### 4.2 排版

- 正文 15–16px，行高 1.75–1.85；`h2` 22–26px，`h3` 17–18px，标题不要 `clamp` 到 2.9rem。
- 章节之间留白 40–56px 即可，不要 104px。
- 段落、列表、表格、代码块四者的垂直节奏统一（建议 12/16px 栅格）。
- 中英混排：英文术语与代码用等宽体，中文用正文字体；行内代码不要用高饱和底色。

### 4.3 代码块

- 深色底、等宽 13px、行高 1.6、横向可滚、保留缩进。
- 右上角复制按钮；有语言时标 `sh` / `js` / `ini`。
- 需要语法高亮就用自带的轻量高亮（不引外部 CDN，站点现在是零外链）。
- 长行不换行，靠横向滚动，避免命令被折断。

### 4.4 表格

- 参数表要紧凑：`th` 用小号大写字距标签，行高 36–40px，首列等宽或固定宽。
- 表格可以横向滚动，但不要变成卡片。
- 表头吸顶（长表有用）。

### 4.5 导航与元信息

- 每章末尾"上一章 / 下一章"。
- 页面顶部或侧栏显示：适用版本（GNOME 46–50 / 扩展 1.1.2）、最后更新日期、对应 commit 短哈希。
- 锚点要稳定（`#scope`、`#arch` 这类既有 id 保留，避免外部链接失效）。

### 4.6 其它

- 深浅主题都正常（站点已有 `data-theme` 机制，沿用）。
- 可打印：打印时展开目录、去掉背景色。
- 不用入场动画；`prefers-reduced-motion` 下也不该有任何位移。
- 键盘可达：目录链接可 Tab，焦点可见。

### 4.7 实现约束

- 新建 `docs/assets/css/docs.css` 覆盖营销样式，**不要**大改 `site.css`（首页/技术页还在用）。
- 保留站点既有中英切换：中文写在标签里，英文写 `data-en` / `data-en-html`。
- 零外部依赖：不引 CDN、不引 web font、不引高亮库。
- 单文件 HTML，内联少量必要 JS（目录高亮、复制按钮），或复用 `site.js`。

---

## 5. 提示词（整段复制给 GPT）

```
你是给一个开源 GNOME Shell 扩展写开发者文档的技术写作者。任务是把现有的一页开发文档，改写成一份"正规文档站"版式的页面。

一、先读三个文件
1. HANDOFF.md —— 第 1 节是项目事实清单，第 3 节是现有页面的问题诊断，第 4 节是目标版式规范。第 1 节的事实**不许改写**。
2. DEVELOPMENT.zh-CN.md —— 内容源，章节结构和正文以它为准。
3. docs/dev.html —— 现有页面，内容和锚点可复用，版式要重做。

二、任务
输出一个新的 docs/dev.html（单文件），要求：
- 三段式布局：左侧固定目录 + 中间正文（max-width 78ch）+ 顶部细 header
- 目录随滚动高亮当前章节；移动端折叠
- 每章末尾加"上一章 / 下一章"
- 代码块：深色、等宽、右上角复制按钮、标语言、横向滚动
- 表格：紧凑参数表，表头吸顶
- 顶部显示：适用版本（GNOME 46–50 / 扩展 1.1.2）、最后更新日期、commit 短哈希占位
- 无入场动画；深浅主题都正常；可打印
- 新建 docs/assets/css/docs.css 承载文档样式，不要大改 site.css
- 保留中英双语机制：中文在标签内，英文用 data-en / data-en-html
- 零外部依赖（不引 CDN、不引字体、不引高亮库）
- 保留既有锚点 id（#scope #why #requirements #tree #start #arch #impl #config #debug #compat #release #contrib #limits）

三、硬约束（违反即不合格）
- 第 1.2 节的技术事实必须一字不差地遵守，尤其是：notify_keyval 三参数、时间单位微秒、shifted 字形要 base + 真 Shift、addTopChrome 不传参数、设置卡片挂 uiGroup、连发 620/125/60、系统 OSK 的 a11y key 名、配置文件的组名与键名。
- 设置卡片只能写成"仿 MIUIX 的自绘实现"，不许写成 MIUIX 组件或设计系统。
- 不许提及、比较、评价任何其它项目或上游实现。
- 不许出现"erhai"作为机型或代号。
- 不许承诺 X11 支持，不许写 GNOME 46–49 已真机验证。
- 不许编造性能数字、基准、用户量。
- 不许改内容事实来"让句子更通顺"；只允许改版式和措辞。

四、输出
1. 完整的 docs/dev.html
2. 完整的 docs/assets/css/docs.css
3. 一段 10 行以内的变更说明：改了哪些版式问题、保留了哪些结构

五、自检
交之前对照 HANDOFF.md 第 6 节逐条检查，并在回复里说明通过情况。
```

---

## 6. 验收清单

拿到 GPT 的产物后，逐条过。前六条是硬性，后四条是质量。

**硬性**

- [ ] 事实抽查 5 条：`notify_keyval` 三参、微秒、`addTopChrome` 无参数、连发 620/125/60、a11y key 全名 —— 与第 1.2 节完全一致
- [ ] 全文搜 `MIUIX`，只出现在"仿 MIUIX 的自绘实现"这类表述里
- [ ] 全文搜上游项目名、`erhai`，零命中
- [ ] 没有 X11 支持、没有"46–49 已验证"这类表述
- [ ] 锚点 id 全在，外部旧链接不失效
- [ ] 零外部依赖（搜 `http` 只应出现在 GitHub/Gitee 链接和 og 图）

**质量**

- [ ] 1440 宽下，首屏是"header + 左侧目录 + 正文开头"，不再是大标题 hero
- [ ] 滚动时目录高亮跟随，当前章节可见
- [ ] 代码块有复制按钮，长命令不被折断
- [ ] 手机宽度（390px）下目录折叠、无横向滚动
- [ ] 深色/浅色切换后表格、代码块、行内代码都正常
- [ ] 打印预览：无大片背景色、目录展开

---

## 7. 改完还要做的事（容易漏）

1. `docs/` 与 `WEBSITE.md` 被 `.gitignore` 排除，**改完不会进仓库**，需要手动上传到服务器。
2. 上线后确认 `https://osk.mybailu.cn/dev.html` 返回 200，且导航里 index / tech / dev 三页互通。
3. 如果新增了 `docs.css`，记得把版本参数（`?v=`）一起改，避免 CDN 缓存旧样式。
4. 内容若与 `DEVELOPMENT.md` / `DEVELOPMENT.zh-CN.md` 出现分歧，以仓库里的 Markdown 为准，回头同步页面。

---

维护者：[HOSHINO61](https://github.com/HOSHINO61) · 站点：<https://osk.mybailu.cn/>
