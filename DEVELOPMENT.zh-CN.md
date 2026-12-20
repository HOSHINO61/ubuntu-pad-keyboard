# PAD-OSK 开发文档

面向想改代码、报 bug 或做移植的人。用户向的安装与功能说明在 [README.md](README.md)。

> English version: [DEVELOPMENT.md](DEVELOPMENT.md)
>
> 本文对应：包版本 `1.1.2`、`metadata.json` 的 `version: 13`、`shell-version: 46–50`。

---

## 1. 定位与边界

PAD-OSK 是一个 **GNOME Shell 扩展**，在合成器内部画一块 PC 布局的屏幕键盘，并用 `Clutter.VirtualInputDevice` 注入真实按键事件。

它**不绑定机型**：代码里没有任何设备名、DTS 名或厂商判断。任何跑 GNOME 46–50 Wayland 的设备都可以装，只是我们只在两台机器上实测过（一台 arm64 平板、一台 amd64 桌面）。

它**不寄生系统键盘**：不 patch `keyboard.js`、不改系统 OSK 的布局、不接管 Fcitx5 的候选窗。键盘、设置卡片、表情层全部由本扩展自绘。

它**只做一件事**：在需要打字的时候提供一块不抢焦点、能进 Electron 的键盘。不做输入法、不做剪贴板管理器、不做系统级手势。

### 不是什么

- 不是输入法。中文靠系统里的 IBus/Fcitx5，本扩展只负责把 `Super+Space` 送过去。
- 不是无障碍替代品。系统自带的屏幕键盘仍在，GDM 登录界面用的就是它（扩展在登录界面不加载）。
- 不是跨桌面方案。Plasma、Sway、Xfce 都不适用，理由见下一节。

---

## 2. 为什么必须是 Shell 扩展

这是整个项目的设计起点，改动前请先理解这两条约束。

**约束一：mutter 拒绝第三方注入。** 它不提供 `zwp_virtual_keyboard_v1`，也不实现 `wlr-layer-shell`。想在应用层做一个虚拟键盘，注入路径是断的。

**约束二：普通窗口一被点就抢焦点。** 屏幕键盘如果是一个 GTK 窗口，用户点它的瞬间，目标输入框失焦，光标消失，字打到别处。这是所有"外挂式屏幕键盘"在 Wayland 上的死结。

Shell 扩展同时绕开两条：

- `Clutter.VirtualInputDevice` 在合成器进程内产生输入事件，等价于真实键盘，所有客户端都收得到。
- 扩展的 UI 是 shell 的 chrome actor，不是窗口，**永远不会成为焦点**。

顺带的好处：Chromium/Electron（Chrome、QQ、VS Code）从不实现 `zwp_text_input_v3`，但它们收真实按键事件，所以能正常打字。

---

## 3. 环境与兼容性

| 项目 | 要求 |
| --- | --- |
| 桌面 | GNOME Shell 46 / 47 / 48 / 49 / 50 |
| 会话 | Wayland（X11 未测试，不承诺） |
| 发行版 | Ubuntu 24.04（GNOME 46）到 26.04（GNOME 50）；其它带 GNOME 的发行版同理 |
| 架构 | `Architecture: all`，arm64 与 amd64 同一份包 |
| 依赖 | `gnome-shell (>= 46)`、`libglib2.0-bin`；推荐 `ibus` + `ibus-libpinyin`（中文） |

`metadata.json` 的 `shell-version` 是 `["46","47","48","49","50"]`，`DEBIAN/control` 的 `Depends` 下限也是 46 —— 两处必须一致。扩版本不是改个数字了事，依据见第 10 节。

---

## 4. 仓库结构

```
scripts/pad-osk-ext/        扩展本体（安装后整个目录进 /usr/share/gnome-shell/extensions/pad-osk@local/）
  extension.js              入口，约 2.8 KB：只负责按需 import impl.js，见 6.1
  impl.js                   全部逻辑，单文件，约 360 KB
  metadata.json             uuid / 版本 / shell-version / version-name
  sounds/v100|v75|v50|v25/  按键音，四档音量各 90 个 wav，见 7.11
  icons/coolapk.png         关于页的品牌图标
  locale/                   msgfmt 的产物，构建时生成，不进仓库
scripts/pad-osk-toggle.sh   命令行开关，写状态文件（安装为 /usr/bin/pad-osk）
scripts/pad-osk.desktop     应用列表里的图标入口
po/zh_CN.po                 简体中文翻译（英文 msgid 为源）
tools/gen-key-sounds.py     生成 sounds/ 下全部 wav，见 7.12
tools/check-i18n.py         检查代码里的 T() 是否都有对应 msgid
packaging/build-deb.sh      打包脚本，产物 dist/pad-osk_<ver>_<arch>.deb
packaging/README.md         打包细节与排错
docs/                       项目站点源文件（index / tech / dev）
                            注意：docs/ 与 WEBSITE.md 被 .gitignore 排除，
                            不进仓库，随服务器单独维护、单独发布
```

扩展**没有构建步骤**：两个 `.js` 被 shell 直接加载。这是刻意的——任何 transpile/bundle 都会让"改一行看效果"变慢。

---

## 5. 快速开始

### 5.1 从源码构建 deb

在 Debian/Ubuntu（或任何有 `dpkg-deb` 的机器）上：

```sh
sudo apt install dpkg-dev gettext
git clone https://github.com/HOSHINO61/ubuntu-pad-keyboard.git
cd ubuntu-pad-keyboard
sh packaging/build-deb.sh      # → dist/pad-osk_<ver>_all.deb
sudo apt install ./dist/pad-osk_<ver>_all.deb
```

`build-deb.sh` 会做五件事：校验版本号两处一致、拷贝源码树（`*.js` 全带，不再逐个列名）、用 `msgfmt` 编译 `po/*.po` 到 `locale/<lang>/LC_MESSAGES/`、设置权限（`DEBIAN` 必须 0755，否则 `dpkg-deb` 拒绝构建）、调用 `dpkg-deb --build --root-owner-group`。

### 5.2 开发时的迭代方式

**改 `impl.js` 不需要重启。** 入口是一个 loader，它用带时间戳的 `import()` 加载 `impl.js`（见 6.1），所以下列任一操作都会重新读盘并执行新代码，约一秒：

```sh
# 1. 设置卡片 → 关于 → 热重载
# 2. 或者命令行
gnome-extensions disable pad-osk@local && gnome-extensions enable pad-osk@local
```

推送代码到开发机上的快捷方式：

```sh
scp scripts/pad-osk-ext/impl.js user@tablet:/tmp/impl.js
ssh user@tablet 'sudo cp /tmp/impl.js /usr/share/gnome-shell/extensions/pad-osk@local/impl.js
                 gnome-extensions disable pad-osk@local
                 gnome-extensions enable pad-osk@local'
```

**热重载救不了的三类改动，必须重启会话（注销或重启整机）：**

| 改动 | 为什么 |
| --- | --- |
| `po/*.po` 的新 msgid | gettext 编目在 shell 启动时读入内存，没有重载 API |
| `metadata.json` | shell 启动时缓存扩展元数据 |
| `extension.js` 本身 | loader 自己是被缓存的那个模块 |

替换 `sounds/*.wav` 不用重启：每次播放都按路径重新打开文件。

也可以用符号链接代替反复安装（但同 uuid 两份会互相遮蔽，链接过去后别再留 `/usr/share` 下的副本）：

```sh
ln -sfn "$PWD/scripts/pad-osk-ext" \
  ~/.local/share/gnome-shell/extensions/pad-osk@local
```

### 5.3 看日志

```sh
journalctl --user -f -o cat /usr/bin/gnome-shell | grep pad-osk
```

`enable()` 会打印 gettext 是否就绪、是否关掉了系统键盘、快捷开关有没有挂上；`_reflow()` 会打印面板实测宽度和占屏幕百分比——调尺寸时不用截图就能核对。

---

## 6. 架构总览

### 6.1 两个文件：loader 与 impl

```
extension.js  (GNOME 加载的入口，约 2.8 KB)
  └── enable() → await import('impl.js?v=<时间戳>') → impl.create(this) → impl.enable()
```

**为什么要拆。** GNOME 把已加载扩展的模块缓存在 ESM 注册表里一整个会话，所以改 `extension.js` 之后 `gnome-extensions disable/enable` 不会重新读盘——实测：把磁盘上的日志字符串改成 `v99`，toggle 后打印的仍是 `v15`。

**为什么拆了就能热重载。** GJS 的模块缓存键是**完整 URI（含查询串）**。给 `impl.js` 加一个变化的 `?v=`，每次都拿到一个新模块，这就是热重载的全部原理（实测：同一进程内 `?v=1` 与 `?v=2` 得到两份不同代码）。

**loader 的注意事项：**

- `enable()` 里发起异步 import，GNOME 不等它结束就把扩展记为"已启用"。加载失败会落在 `impl load failed` 日志，而不是抛到 shell。
- `disable()` 可能发生在 import 还没回来的时刻，所以 `_loadImpl()` 在 `await` 之后要复查 `_alive`。
- 带 `?v=` 的 import 万一失败（老版本 GJS 不接受文件 URI 带查询串），会退回普通 `import()`：热重载失效，键盘照常。
- 关于页的「热重载」按钮调的就是 `loader.reload()`：先 `impl.disable()`，再用新时间戳加载一次。不需要经过 ExtensionManager。

### 6.2 生命周期

`impl.enable()` 的顺序是有讲究的，不要随意调换：

1. 绑定 gettext（实例方法优先，模块级导出兜底），并从 `metadata.json` 的 `version-name` 取版本号
2. 取 Clutter seat，创建 `KEYBOARD_DEVICE` 虚拟设备；失败就直接 return（没有注入能力，画出来也没用）
3. 关掉 a11y 的系统屏幕键盘，记下原值
4. 初始化状态（修饰键、连发、各种按钮引用数组）
5. `_migrateConfig()`：把旧配置目录一次性搬到 `~/.config/pad-osk`
6. `_loadConfig()`，恢复尺寸/主题/透明/圆角/背景/表情模式/按键音/音量/自定义音效
7. 建 actor：容器（BinLayout）→ 面板（BoxLayout）→ 握把 → 设置卡片 → 表情层 → 按键行
8. `addTopChrome(container)`，**不带任何参数**
9. 设置卡片挂到 `Main.uiGroup`（原因见 7.6）
10. 接信号：allocation、面板拖动、monitors-changed
11. 监视状态文件、启动模态对话框轮询
12. 异步 import Quick Settings 模块并挂开关

`disable()` 必须**逆序**拆干净：销毁 indicator、移除所有 timeout/monitor、detach 卡片、`removeChrome` + destroy 容器、清空所有引用、把模块级 `THEME/OPACITY/RADIUS/BACKGROUND_URI` 复位、恢复 a11y 设置、`_vdev = null`。

模块级变量（`THEME`、`OPACITY`、`RADIUS`、`BACKGROUND_URI`、`APP_VERSION`）会在多个实例间存活，`disable()` 不复位就会污染下一次 `enable()`。

### 6.3 actor 树

```
Main.uiGroup
├── (top chrome) this._container        BinLayout，铺满工作区
│   └── this._box                       面板：圆角、背景、透明度都在这层
│       ├── grip                         握把：⚙ / ⌄ / ✕
│       ├── this._settings               设置页内容（在卡片里，见下）
│       ├── this._emojiPanel             表情层（与按键行互斥显示）
│       └── this._rowsBox                按键行
└── this._settingsCard                  设置卡片，独立 floating actor
```

卡片不在 `_container` 里的原因：top chrome 容器的输入区域只有它子节点的首选尺寸那么大，卡片画到外面就点不到。挂 `uiGroup` 才有点击。

### 6.4 一次触摸的完整链路

```
TOUCH_BEGIN
  → St.Button 内部 click gesture
  → _attachRepeat 的 button-press/touch-event 回调
  → _repeatStart(fire, btn)        记下动作，起 620ms 延迟
      ├─ 620ms 到点 → _repeatTick() → _emit(keysym) → vdev.notify_keyval(PRESSED/RELEASED) → 客户端
      └─ 抬手 → _repeatEnd()
            ├─ 从未发过且抬手仍在键内 → 补发一次（短按）
            └─ _repeatCancel()        清定时器、断开 stage 监听

TOUCH_UPDATE 移出键面 → stage 捕获 → _repeatCancel()  这次按键作废
TOUCH_END / TOUCH_CANCEL → stage 捕获 → _repeatEnd()  兜底
```

`_emit()` 是所有字符的统一出口，负责：按当前粘滞修饰键依次按下 Ctrl/Alt/Super/Shift、发目标 keysym、逆序抬起、清空修饰状态、更新视觉、播放按键音。

---

## 7. 关键实现

### 7.1 布局数据与尺寸

键盘布局是纯数据（`LAYOUT`，5 行），每个键是一个描述符：

```js
ch('a')                 // 字符键：base + shifted，默认 minW 64，kind 'key'
act('Tab', XK.Tab, 96)  // 功能键：固定 keysym，kind 'act'
md('Shift', 'shift')    // 修饰键：参与粘滞状态机，kind 'mod'
```

`kind` 不只是样式选择器——它同时决定按键音的类别（见 7.11）。

按键宽度用**像素 min-width**（64 / 82 / 88 / 96 / 100 / 108 / 120 / 136 / 340），不是字符数也不是 grid。`px(value, scale)` 一律四舍五入到整数像素——St 在分数像素下字会发虚。

五档尺寸（`SIZE_STEPS`）：

| name | scale | 目标屏宽占比 |
| --- | --- | --- |
| xsmall | 0.60 | 45% |
| small | 0.72 | 55% |
| medium（默认） | 0.85 | 66% |
| large | 0.99 | 76% |
| xlarge | 1.08 | 85% |

真正的 scale 不是表里的常数，而是按显示器宽度反推：

```
scale = clamp(fraction × monitor.width / REFERENCE_PANEL_WIDTH)
REFERENCE_PANEL_WIDTH = 1310   // scale 1.00 时的面板宽度
```

反推之后还有一次**实测修正**（`_fitWidth`）：面板实际分配到的宽度和目标的误差超过 2% 就按比例微调一次。因为键宽取整，某些宽度取不到（54% → 56% 跳过 55%），修正会记下当前最优值、在两端之间做一次中点探测（最多两次），取最接近的那个并停止，避免"54/56 来回抖"的死循环。

### 7.2 按键注入与 Shift/Caps 语义

`Clutter.VirtualInputDevice.notify_keyval(time_us, keyval, state)` 有三点容易踩：

1. **不应用 shift 层。** 传 `!` 的 keysym 会打出 `1`。所以 shifted 字形必须拆成"base keysym + 真实 Shift 按下"。
2. **时间是微秒。** `Clutter.get_current_event_time()` 给的是毫秒，必须 `* 1000`。搞错时间戳的表现是按键偶发丢失或顺序错乱，很难查。
3. **签名在 46 就已是三参。** 不需要按版本分支。

大写字母走 `Clutter.unicode_to_keysym()` + `upper = caps XOR shift`，符号走 `base + useShift`。

### 7.3 粘滞修饰键

触摸屏按不住键，所以 Ctrl/Alt/Super/Shift 是**粘滞**的：点一下武装，下一次按键发完自动清除。

- Caps 是**锁存**：点一下常亮，再点取消。
- Shift 点一下只影响下一个键。
- 修饰键状态变化后 `_updateVisuals()` 原地改样式，不重建按钮——重建会在按下与抬起之间换掉 actor，release 落到新按钮上，冒出一个多余的字符。

### 7.4 长按连发

参数：

```js
REPEAT_DELAY_MS    = 620   // 延迟，用来放过普通点击
REPEAT_INTERVAL_MS = 125   // 起步 ~8/s
REPEAT_FAST_MS     = 60    // 超过 10 次后 ~17/s
REPEATABLE = {BackSpace, Left, Up, Right, Down}   // 只有这些功能键连发
```

设计要点：

- **按下不发，延迟到点才发。** 旧版按下即发，手指划开也收不回来，这是最初那个 bug 的根。
- **短按补偿。** 延迟内松手、且松手点仍在键内，补发一次；划出去的不发。
- **字母和符号恒连发**（走 `_emitChar`，不查 `REPEATABLE`）；Esc/Tab/Enter/Del 故意单发。
- **两级兜底。** 键自己可能收不到 release（手指滑出、gesture 吞事件），所以 stage 上挂 `captured-event`，见到 `TOUCH_END/TOUCH_CANCEL/BUTTON_RELEASE` 就结束；见到越界的 `TOUCH_UPDATE` 立即取消整次按键。
- **重复 start 去抖。** 一次触摸会同时来 `touch-event` 和模拟的 `button-press`，`if (this._repeatFire) return;` 防止重置定时器导致连发永远起不来。

**与系统 OSK 的冲突（真机 bug 的根因）**：a11y 的系统屏幕键盘虽然不可见，仍占据屏幕底部同一块输入区域，会抢走触摸序列，我们的键收到 `TOUCH_CANCEL` 后 `_repeatCancel()`，表现就是"连发忽断"。解决方式是 `enable()` 里把 `org.gnome.desktop.a11y.applications screen-keyboard-enabled` 置 false，`disable()` 按原值恢复。

### 7.5 定位、拖动、多显示器

- 面板用 `BinLayout` 容器 + `set_translation()` 定位，**不要**用固定 layout 的 `set_position()`。
- 整块面板可拖：`captured-event` 里判断按点是否落在按键/按钮上（`_pressLandsOnControl`），不是就进入拖动。
- 首次放置不能发生在只有握把的中间态（那时测到的是 263×66），所以在 `_placeIfNeeded()` 里等按键行建好再放。
- `monitors-changed` 后 `_refitForMonitor()`：重新按新屏宽算 scale 并重锚位置；转屏时用 `_reanchorToMonitor(prev)` 保持相对位置，而不是把键盘甩到屏幕外。
- 收起（`⌄`）只留握把，此时宽度不是键盘宽度，`_reflow` 的日志会标 `collapsed` 并且跳过 `_fitWidth`。

### 7.6 设置卡片

设置卡片是**独立 floating actor**，挂在 `Main.uiGroup`，不在键盘容器内。

- 打开时按键盘上方/下方的剩余空间决定放哪边，放不下就压缩高度并出现滚动。
- 行样式是**仿 MIUIX 的分组行**：图标 + 标题/副标题 + 当前值 + 展开箭头，点击展开详情区。这是自绘实现，不引用任何 MIUI 组件或资源。
- 展开/收起走 `_toggleSection(key)`，同时只允许一个 section 展开（`_syncSectionValues()` 保证标题右侧的当前值始终正确，按键音那行显示「清脆 100%」这种组合值）。
- 卡片可整体拖动（`_onSettingsCardDrag`），拖动与滚动手势用 `_scrollSwallowRelease` 区分，避免"想滚却把卡片拖走"。
- 每次打开都回到默认位置（`_cardOffsetX/Y = 0`）：上次拖到哪里只对那一次有效。
- 详情区的**行高很贵**：卡片只显示一屏，一个 section 里塞两行以上容易掉到折叠线以下。音量那行因此用了小一号的 chip（`sizeBtnCompactStyle`）。

### 7.7 配色与自定义取色

- 四套预置主题（Graphite / Light / Warm / High contrast），每套定义 `panel/key/mod/act/on/shift/grip/accent` 等颜色。
- 自定义调色板是五个角色：`panel`（面板）、`key`（键面）、`mod`（修饰）、`act`（功能键）、`on`（按下/激活）。
- 取色器是 HSV 圆盘 + 明度条 + hex 输入；hex 输入带一个自制小键盘（因为屏幕键盘可能正被设置卡片挡住）。
- 所有样式在 `_applyScale()` 里按当前 scale 重算，颜色改一个值就整盘重绘。
- 透明度是**整块 actor 的 opacity**（0–255），不是给每个键加 alpha——这样"整块变淡"是一步到位的，不需要维护每个键的样式。

### 7.8 背景图

- 目录：`~/.config/pad-osk/backgrounds/`，启动时确保存在。
- 选择器优先用 portal/文件选择器，不可用时退到 `zenity`；打开选择器前 `_yieldForPicker()` 先把键盘藏起来（否则选择器被键盘挡住），选完 `_restoreAfterPicker()` 恢复。
- "无"只关闭显示，路径仍记住，再点能回来（`background_enabled` 与 `background` 分开存）。
- 删除是两段式：点"确认删"进入待删状态，再点一次才真删（`_pendingDelete` + 5 秒超时复位）。

### 7.9 表情层

- 数据是硬编码的 3 页 × 32 个 emoji（`EMOJI_PAGES`），不进系统 emoji 选择器。
- 两种发送模式：`keysym`（直接注入 Unicode keysym）和 `paste`（写剪贴板再 Ctrl+V）。默认 `paste`，因为部分应用对高位 keysym 处理不一致。
- 表情层与按键行互斥显示，保持面板宽度不变，底部功能键仍然可用。

### 7.10 中文输入

扩展**不做**输入法。中文由系统的 IBus/Fcitx5 负责，扩展只提供 `IME` 键：发 `Super+Space`（GNOME 的"切换输入源"）。

这条 chord 直接发真实按键序列，不走粘滞修饰键路径，避免把 Super 留在武装状态污染下一次按键。

### 7.11 按键音

平板上没有振动马达，声音是唯一的触觉替代。整个音效系统的设计目标是"别像机关枪"。

**播放方式**

```js
global.display.get_sound_player().play_from_file(file, 'pad-osk key', null);
```

走 mutter 的 `Meta.SoundPlayer`：不起独立进程、不抢焦点、受系统音量控制、能和其他声音混音。

**五套音色**

| 名称 | 内部 id | 来源 | 听感 |
| --- | --- | --- | --- |
| 清脆 | `crisp` | 历史样本 blue | 高频、极短 |
| 圆润 | `round` | 历史样本 brown | 中频、稍长 |
| 沉稳 | `deep` | 历史样本 red | 更低更厚、更长 |
| 木质 | `wood` | 合成（阻尼 520/1180 Hz 共振 + 攻击噪声） | 中低频"嗒" |
| 电子 | `beep` | 合成（0.9 kHz 三角波） | 干净短音 |

外加 `off`（关）和 `custom`（用户自己的 wav/mp3）。**旧的 `blue/brown/red` 作为别名仍然认**，老配置不会坏。

**按类分音**

同一个音色下，三类键的取法不同：

| 类 | 判定 | 处理 |
| --- | --- | --- |
| 大写键 `big` | keysym 是 BackSpace / Return / space / Tab | 音高 ×0.86、更闷、**+2.5 dB** |
| 修饰键 `mod` | `_playClick(null, 'mod')` 直接指定 | 音高 ×1.12、更亮、**−3 dB** |
| 普通键 | 其余 | 原样 |

**消除"机关枪"**：每类有 6 个 take，随机选，且**不会连续两次选同一个**。take 之间差音高 ±2%、亮度 ±5%、电平 ±1 dB。

**四档音量**

`Meta.SoundPlayer.play_from_file()` **没有音量参数**（`SoundPlayer` 只有 `play_from_file` 和 `play_from_theme` 两个方法），所以音量是烘焙进文件的：

```
sounds/v100/  v75/  v50/  v25/     每档 90 个 wav（5 音色 × 3 类 × 6 take）
```

文件命名：

```
<id>.wav            普通键 take 0（也是参考 take）
<id>_1..5.wav       普通键其余 take
<id>_big_0..5.wav   大键
<id>_mod_0..5.wav   修饰键
```

缺类目文件时回退到参考 take，所以只放一个 `<id>.wav` 也能工作。

**节流**：45 ms（`CLICK_MIN_GAP_US`），约 22 次/秒上限，按住连发时不会糊成噪音。

**自定义音效**

- 文件复制到 `~/.config/pad-osk/sounds/`（原文件移动后仍可用）
- 校验：只收 `.wav` / `.mp3`、≤ 5 MB、≤ 3 秒；不合格会在行尾显示原因 5 秒
- WAV 时长精确解析 `fmt `/`data` chunk；MP3 按帧头码率估算（CBR 假设，VBR 可能判偏，只会"误判为太长"）
- 一个文件管所有键：没有变体、没有大键/修饰键区分
- **音量档对它无效**（四档是烘焙在内置包里的），所以选中自定义时音量行会自动隐藏

### 7.12 音效资源生成

`sounds/` 下的 360 个 wav 全部由 [`tools/gen-key-sounds.py`](tools/gen-key-sounds.py) 生成，不要手改：

```sh
python3 tools/gen-key-sounds.py
```

脚本做的事，以及为什么：

| 处理 | 原因 |
| --- | --- |
| 尾部 2.5 ms 淡出 + 2 ms 真静音 | 历史样本 brown/red 在满幅处硬切，每下点击结尾都有爆音 |
| 三套响度对齐到各自目标（crisp .080 / round .082 / deep .088 / wood .078 / beep .072） | 原样本 RMS 差 3.1 dB，换音色时音量会跳 |
| 每类 6 个 take（音高/亮度/电平抖动） | 单采样重复是"机关枪"的根 |
| 大键 +2.5 dB、修饰键 −3 dB | 真实键盘的空格/回车比字母沉，修饰键更轻 |
| 四个音量目录 | `play_from_file()` 没有音量参数 |

脚本结尾会打印每类每档的 RMS、零交叉率、时长和尾部静音，并检查削波 —— 这些就是可核对的验收指标。

### 7.13 Quick Settings 与跨进程显隐

- 开关类用 `GObject.registerClass` 注册，**GType 名带每次求值唯一的后缀**（`PadOskToggle<时间戳+随机>`）。原因：热重载会让 `impl.js` 重新求值，固定 GType 名第二次注册会抛 `Type name ... is already registered`；那个异常会被 `enable()` 的 try/catch 吞掉，表现是**快捷开关静默消失**而键盘照常工作——曾经真的踩过。
- 通过 `Main.panel.statusArea.quickSettings.addExternalIndicator()` 挂上去（半公开 API，见第 10 节）。
- 开关的 `notify::checked` 要防回环：程序自己改 `checked` 时会再触发一次信号，`_syncingToggle` 用来吞掉这个回声，否则键盘会把自己写成"关闭"再也不出来。
- 跨进程显隐靠状态文件 `~/.config/pad-osk/visible`，内容只有 `"1"` 或 `"0"`。`scripts/pad-osk-toggle.sh` 写它，扩展用 `Gio.FileMonitor` 监听。这样终端里 `pad-osk on/off` 能立刻生效，不需要和 shell 通信。

### 7.14 国际化

- 所有面向用户的字符串用英文写（作为 msgid），渲染时过 `T()`。
- `T()` 用 `this._ext.gettext`（Extension 实例方法），它在实例创建时把 text domain 绑到本扩展的 uuid 和 `locale/` 目录。
- **不要用 `GLib.bindtextdomain()`**：GJS 没有这个函数，调用会抛错；即使 `.mo` 装对了，所有字符串也会静默保持英文。
- 打包时 `msgfmt --check` 编译 `po/*.po`；缺 `msgfmt` 会直接构建失败（故意的，避免打出没有翻译的包）。
- 改完 `po` 之后跑一次 `python3 tools/check-i18n.py`：它把代码里所有 `T('...')` 和 po 的 msgid 对一遍，列出缺失项。
- **gettext 编目在 shell 启动时读进内存，没有重载 API。** 新增 msgid 之后热重载看到的仍是英文，必须重启会话——这不是 bug。

---

## 8. 配置文件

### 8.1 `~/.config/pad-osk/position.kf`

Kf 风格（GLib KeyFile），三个组：

```ini
[position]
x=120
y=980

[layout]
size=medium
theme=light
opacity=0.6
radius=16
emoji_mode=paste
sound=crisp
sound_volume=100
sound_file=/home/user/.config/pad-osk/sounds/my-click.wav
background=/home/user/.config/pad-osk/backgrounds/wall.webp
background_enabled=1
scale_small=0.62
scale_medium=0.85
scale_large=0.99

[custom]
panel=#1b1d22
key=#2a2d34
mod=#33373f
act=#3d424c
on=#4c8dff
```

| 键 | 取值 | 说明 |
| --- | --- | --- |
| `position.x/y` | 整数 | 面板左上角，逻辑像素 |
| `layout.size` | `xsmall`…`xlarge` | 五档 |
| `layout.theme` | 主题名或 `custom` | 找不到就回落默认 |
| `layout.opacity` | 0.5–1.0 | 整块透明度 |
| `layout.radius` | 0–40 | 圆角基数，其它圆角由它派生 |
| `layout.emoji_mode` | `paste` / `keysym` | 表情发送方式 |
| `layout.sound` | `off` / `crisp` / `round` / `deep` / `wood` / `beep` / `custom` | 按键音；`blue`/`brown`/`red` 作为旧别名仍认 |
| `layout.sound_volume` | `100` / `75` / `50` / `25` | 内置音色的音量档，写别的值回落 100 |
| `layout.sound_file` | 绝对路径 | 自定义音效；文件不存在会回落 `crisp` |
| `layout.background` | 绝对路径 | 背景图，关掉也保留 |
| `layout.background_enabled` | `0` / `1` | 背景是否显示 |
| `layout.scale_*` | 数值 | 手动微调的 scale 覆盖，存在时优先于按屏宽反推 |
| `custom.*` | `#rrggbb` | 自定义五色 |

**实现注意**：`_saveConfig()` 每次都要先 `_loadConfig()` 读回 `scale_*` 和 `custom` 再整文件重写——用一个新的 KeyFile 直接写会把用户手调的值抹掉。另外不要在新建的 KeyFile 上调 `remove_key()`，不存在的键会抛异常并中断整个保存。

### 8.2 `~/.config/pad-osk/visible`

单字节文本，`"1"` 显示 / `"0"` 隐藏。扩展启动时按它决定初始状态，运行时由 `Gio.FileMonitor` 跟随变化。

### 8.3 配置迁移

`_migrateConfig()` 在 `enable()` 早期跑一次：把旧目录（历史包名）整个复制到 `~/.config/pad-osk`，保留位置、尺寸、配色和开关状态。

---

## 9. 调试与排错

### 9.1 工具

```sh
# 跟日志
journalctl --user -f -o cat /usr/bin/gnome-shell | grep -i pad-osk

# 语法检查（两个文件都是 ES module，node 当解析器足够）
node --check scripts/pad-osk-ext/impl.js
node --check scripts/pad-osk-ext/extension.js

# 校验 metadata
python3 -m json.tool scripts/pad-osk-ext/metadata.json

# 翻译覆盖
python3 tools/check-i18n.py

# 重生成音效
python3 tools/gen-key-sounds.py
```

GNOME 自带 Looking Glass（`Alt+F2` → `lg`）：`Errors` 页看异常栈，`Evaluator` 页可以直接摸 `Main.layoutManager`、`global.display`，比加日志快。

### 9.2 常见症状对照

| 症状 | 多半是 | 处理 |
| --- | --- | --- |
| 键盘画出来但打字没反应 | `_vdev` 为 null，seat 没取到 | 看日志 `no Clutter seat`；确认是 Wayland 会话 |
| 出现 `!` 变成 `1` | shifted 字形被直接当 keysym 发 | 必须 base + 真 Shift，见 7.2 |
| 按键偶发丢失/顺序乱 | 时间戳单位错（毫秒当微秒） | 统一 `* 1000` |
| 长按连发中途断 | 系统 OSK 抢触摸 | 确认 a11y `screen-keyboard-enabled` 已被置 false |
| 打一个字冒出两个 | 按下与抬起之间重建了按钮 | 改样式不要重建 actor（用 `_styledKeys` 原地改） |
| 设置卡片点不动 | 卡片被挂进了 top chrome 容器 | 必须挂 `Main.uiGroup` |
| 快捷开关自己弹回去 | `notify::checked` 回声 | 用 `_syncingToggle` 挡掉程序性写入 |
| **快捷开关消失**，键盘正常 | GType 名重复注册（`already registered`） | 检查 `QS_GEN` 还在；异常被 enable 吞了，看日志 |
| 中文全是英文 | gettext 没绑上，或编目是旧的 | 用 `_ext.gettext`；新 msgid 要重启会话 |
| **某个新词还是英文，别的正常** | gettext 编目在启动时缓存 | 重启会话，不是代码问题 |
| 改了 `impl.js` 没变化 | 走的是旧模块 | 点「关于 → 热重载」，或 `gnome-extensions disable/enable pad-osk@local` |
| 热重载报 `impl load failed` | `impl.js` 有语法错，或 import 失败 | 先 `node --check`；loader 会退回普通 import |
| 换了音效文件听不到变化 | 音量档目录不对 | 确认 `sounds/v<档>/` 下有对应文件 |
| 自定义音效选不上 | 超限 | 行尾会显示原因：格式/大小/时长 |

---

## 10. 跨版本兼容（46–50）

已经核实的事实：

- `clutter_virtual_input_device_notify_keyval()` 在 mutter 46.0 的头文件里就是三参数（`device, time_us, keyval, state`），和 50 一致，**不需要版本分支**。
- `Clutter.get_current_event_time()` 在所有目标版本返回毫秒。

已知的 API 风险，按危险程度排：

1. **动态 `import()` 带查询串** — 热重载的地基。GJS 按完整 URI 缓存（在 50.1 上实测有效），但这属于"语言特性用在非常规位置"。老版本若拒绝文件 URI 带 `?v=`，loader 会退回普通 import：**热重载失效，键盘照常**。46–49 **尚未真机验证**。
2. **`Main.panel.statusArea.quickSettings.addExternalIndicator()`** — 半公开。GNOME 没有把它写进稳定扩展 API，但 45–50 一直在用；如果哪天改了，快捷开关会失效（键盘本体不受影响）。
3. **`Main.layoutManager.addTopChrome()`** — 公开，但行为有坑：GNOME 50 会拒绝 `affectsInputRegion` 参数，且被拒的参数仍会把 actor 加成半配置状态、直接搞坏会话。**调用时不要传任何参数。**
4. **大量依赖 `St` 的 CSS 属性**（`border-radius`、`background-image` 等）。St 的 CSS 支持是 GNOME 自己实现的子集，新版本收紧过语法，升级大版本时要过一遍视觉。
5. **`Clutter.VirtualInputDevice`** — 公开且稳定，是整个方案的地基，也是唯一不能失去的能力。

版本策略：`shell-version` 写全 46–50，但每次 GNOME 大版本发布后要在新版本上真机过一遍，不要假设"没改就能用"。

---

## 11. 打包与发布

### 11.1 打包

```sh
sh packaging/build-deb.sh
# → dist/pad-osk_<version>_all.deb
```

- **版本号两处必须一致**：`packaging/pad-osk/DEBIAN/control` 的 `Version:` 和 `metadata.json` 的 `version-name`。`build-deb.sh` 会比对，不一致直接构建失败。`metadata.json` 另有整数 `version`（扩展自己的版本号，每次发布 +1），GNOME 用它判断扩展是否更新。
- 关于页显示的版本号从 `metadata.json` 的 `version-name` 读，不再在代码里写死。
- 安装路径：扩展 `/usr/share/gnome-shell/extensions/pad-osk@local/`，命令 `/usr/bin/pad-osk`，桌面入口 `/usr/share/applications/pad-osk.desktop`。
- `postinst` 负责启用扩展、提示注销；`postrm` 负责清理（保留用户配置）。
- 权限：`DEBIAN` 目录 0755，`.js`/`.json` 644，可执行脚本 755，`icons/`、`sounds/` 递归 `a+rX`（否则 shell 打不开图标和音频）。
- 翻译：`msgfmt --check` 逐个编译 `po/*.po`，任一失败即构建失败。
- 源码树用 `cp "$ROOT"/scripts/pad-osk-ext/*.js` 整体拷贝，新增 `.js` 文件不需要改脚本。

### 11.2 发布清单

1. 改 `control` 的 `Version` 和 `metadata.json` 的 `version-name`（整数 `version` +1）
2. 如果动了音效，跑 `python3 tools/gen-key-sounds.py`
3. 跑 `python3 tools/check-i18n.py`，确认零缺失
4. 更新 `README.md` 的功能/已知限制、`docs/tech.html` 的技术说明
5. `sh packaging/build-deb.sh`，本地装一遍，确认能启用、能打字、设置项都在
6. 写 release note（`docs/releases/<ver>.md`），附 `sha256`
7. 推 Gitee（`origin`）和 GitHub（`github`），打 tag
8. 上传站点资源（`docs/` 整目录）

站点与仓库的同步脚本是 `scripts/sync-github.sh`，它只做 dry-run 校验，**不要用它的 `--push`**（会移动 `v1.0` 标签），确认后手动 `git push`。

---

## 12. 贡献指南

### 12.1 报 bug

请带上：

- GNOME 版本、发行版、会话类型（`echo $XDG_SESSION_TYPE`）
- 复现步骤，越具体越好（"长按 ⌫ 三秒后停住"比"连发有问题"有用）
- `journalctl --user -b -o cat /usr/bin/gnome-shell | grep pad-osk` 的相关片段
- 如果是显示问题，附截图和屏幕分辨率/缩放

### 12.2 改代码

- 代码风格跟现有文件：4 空格、单引号、句尾分号、`const` 优先。
- 注释写**为什么**，不写**是什么**。这个项目里几乎每个不直观的写法背后都有一个踩过的坑，坑不写下来就会被下一个人"优化"回去。
- 不要在 `enable()` 里做重活（读大文件、同步网络、创建大量 actor 后立刻测量）。
- 新增可配置项时，同时处理：默认值、`_loadConfig`、`_saveConfig`、设置卡片行、`_applyScale` 里的重绘、`po/zh_CN.po` 的新 msgid、`tools/check-i18n.py` 跑一遍。
- 新增音频/图片资源时，记得确认 `build-deb.sh` 会带上（`icons/`、`sounds/` 是整目录递归拷贝）。
- 改 `extension.js`（loader）要额外小心：它自己不能热重载，改错一次就得重启会话。

### 12.3 提交前自测

- [ ] `node --check` 两个文件都通过
- [ ] `metadata.json` 是合法 JSON，`version-name` 与 `control` 一致
- [ ] `python3 tools/check-i18n.py` 零缺失
- [ ] 热重载一次，日志无异常
- [ ] 字母、数字、shifted 符号各打几个
- [ ] 长按 ⌫ 和方向键，连发不断
- [ ] 空格/回车/退格的声音明显比字母沉；Shift/Ctrl 有声音
- [ ] 点开设置卡片，每一项都能改且立即生效
- [ ] 关掉再打开键盘（Quick Settings 和 `pad-osk off/on` 各一次）
- [ ] 中文输入法能切出来

### 12.4 commit 信息

中英均可，说清"改了什么 + 为什么"。本项目使用以下 trailer：

```
Assisted-by: LLM
Co-Authored-By: DeepSeek V4.1 flash <noreply@deepseek.com>
```

**但不要把它们写进 release 正文。** 提交日志是开发记录，发布页是给用户看的，
那里只写改了什么、要注意什么。

---

## 13. 已知限制

- **Wayland only**：X11 会话未测试。
- **GDM 登录界面不加载扩展**，那里用的是系统自带屏幕键盘。
- **中文依赖系统输入法**：没装 IBus/Fcitx5 就只能打英文。
- **表情走剪贴板时**会覆盖用户剪贴板内容（`paste` 模式）。
- **未在 GNOME 46–49 真机验证**：代码层面已按 46 的 API 对齐，但没有设备实测；热重载依赖的查询串 import 同样没在老版本上验过（失败会退回普通加载）。
- **快捷开关依赖半公开 API**：`addExternalIndicator` 若变更，开关会消失，键盘本体仍可用。
- **自定义音效只有一个声音**：没有变体、没有大键/修饰键区分。
- **自定义音效不受音量档控制**：四档是烘焙在内置包里的，用户文件按原音量播放。
- **热重载不覆盖翻译**：新增 msgid 必须重启会话。
- **音效资源占约 1.8 MB**：四档音量 × 五音色 × 三类 × 六 take。想减半可以缩到两档音量或每类 3 个 take。

---

## 14. 许可与致谢

MITNC-1.0（MIT + NO CLAUDE），见 [LICENSE](LICENSE)。

实现过程中参考过 GNOME Shell 自带 `keyboard.js` 的组织方式与若干 GJS/Clutter 的公开文档；按键布局与交互参考了常见 PC 键盘和移动端输入法的通行做法。设置卡片的视觉风格是**仿 MIUIX** 的自绘实现，不包含任何第三方组件或资源。

---

维护者：[@HOSHINO61](https://github.com/HOSHINO61) · 项目站点：<https://osk.mybailu.cn/>
