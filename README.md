# PAD-OSK

**GNOME 50 Wayland** 下的触屏屏幕键盘，不绑定机型；实测环境是一加 Pad 2 Pro（OPD2413）和一台接实体机的 Dell P2418HT 触控显示器，其它机型请自测。
PC 风格布局、大按键、**支持中文输入**、可在系统菜单/应用抽屉里按需开关。

- 实测环境（arm64）：一加 Pad 2 Pro（OPD2413），Ubuntu 26.04.1 LTS，GNOME Shell 50.1
- 实测环境（amd64）：Dell P2418HT 触控显示器接实体机，GNOME Shell 50.1，触控输入正常
- 实测应用：QQ（Electron）、Chrome、Firefox、终端 —— **均可正常输入，含中文**

> **项目主页：[osk.mybailu.cn](https://osk.mybailu.cn)** —— 功能介绍、截图、安装指引都在这里。
>
> 源码：**中国大陆用户建议访问 [Gitee 镜像](https://gitee.com/HOSHINO6/ubuntu-pad-keyboard)**，
> 下载更快、连接更稳定；**海外用户建议使用 [GitHub](https://github.com/HOSHINO61/ubuntu-pad-keyboard)**。
> 两个仓库内容对等，均可使用。

---

## 适用环境

只要能跑 **GNOME 50 Wayland**，平板和笔记本都能用——这是个普通的 GNOME Shell 扩展，
不绑定机型。下面的实测环境是一加平板 2 Pro 和一台接实体机的 Dell P2418HT 触控显示器，**其它机型请自测**：

| 项目 | 要求 |
|---|---|
| 设备 | 任何触屏设备（实测：一加平板 2 Pro / OPD2413 / SM8750P，arm64；Dell P2418HT 触控显示器接实体机，amd64） |
| 系统 | 实测环境是 Ubuntu 26.04.1，由 yzddmr6 的 [Ubuntu for OnePlus Pad 2 Pro](https://github.com/yzddmr6/onepluspad-2pro-mainline) 提供；别的发行版只要 GNOME 50 也能用 |
| 桌面 | **GNOME 50、Wayland 会话**（这是硬要求） |

本仓库只负责触屏输入；装系统、分区、驱动的问题请到对应项目的 issue 反馈。

> X11 会话、KDE、其他合成器上不能用——本扩展依赖 GNOME Shell 的
> `Clutter.VirtualInputDevice` 和 `Main.layoutManager`。

---

## 为什么需要它

平板上只有触屏，而 GNOME Wayland 下：

- 点 QQ / Chrome 的输入框，**GNOME 自带屏幕键盘不弹**
- 装第三方屏幕键盘（Onboard）能显示，**按键却进不去应用**

根因有两条，都在协议层：

1. **GNOME 自带键盘**只在应用调用 `zwp_text_input_v3` 时出现，而
   Electron/Chromium 默认不实现该协议（[chromium#40113488](https://issues.chromium.org/issues/40113488)）
2. **Wayland 禁止跨应用注入输入**：mutter 不实现 `zwp_virtual_keyboard_v1`，
   Onboard 走 X11 `XInput`，在 Wayland 下必然失败

而且**任何普通窗口都无法做到"接受点击但不抢键盘焦点"**（xdg-shell 的限制），
所以"窗口形态的屏幕键盘"这条路在 GNOME Wayland 上走不通。

---

## 怎么做的

一个 **GNOME Shell 扩展**，跑在 mutter 进程内部：

```
GNOME Shell 进程
├─ St 按键图层（shell chrome，不是窗口 → 不参与焦点竞争）
└─ Clutter.VirtualInputDevice（mutter 内部注入 → 应用当作真实键盘事件）
```

两个直接好处：

- **注入不受限**：应用认不认 `text_input_v3` 都收得到按键
- **不抢焦点**：UI 是 shell 图层不是窗口，点键盘不会让输入框失焦

### 中文为什么能输入

注入的是 mutter 层面的**真实键盘事件**，输入法（ibus + libpinyin）照常截获。
输入法到应用有三条通道，只有第一条需要 `text_input_v3`：

| 通道 | 谁在用 | 需要 text-input-v3 |
|---|---|---|
| `zwp_text_input_v3` | 原生 Wayland 的 GTK/Qt | 需要 |
| **XIM（ibus-x11）** | **Xwayland 下的 X11 客户端** | **不需要** |
| ibus GTK 模块 | GTK 应用 | 不需要 |

所以 Electron 应用跑在 Xwayland 下就能输中文。键盘右下角的 **中/英** 键发
`Super+Space` 切换输入源。

> 这一条是本项目的关键发现：曾经一度判定"Electron 不支持 text-input，
> 所以中文无解"，实际上走的是 XIM 那条路。

---

## 功能

| 功能 | 入口 |
|---|---|
| 显示/隐藏 | 系统菜单「屏幕键盘」/ 应用抽屉 `PAD-OSK` / 键盘上的 `✕` |
| 收起成细条 | 拖动条 `⌄` / `⌃` |
| 设置面板 | 拖动条 `⚙`：尺寸、配色、透明度、背景都在里面 |
| 键盘尺寸 | `⚙` 面板 → `较小` `小` `中` `大` `较大`（五档，跨登录记忆） |
| 配色 | `⚙` 面板 → `深灰` `浅色` `暖色` `高对比`（跨登录记忆） |
| 背景透明 | `⚙` 面板 → `100%` `90%` `80%` `70%` `60%` `50%`（**整块键盘一起变淡**：底板、键面、文字、拖动条，最低 50%） |
| 圆角 | `⚙` 面板 → `直角` `小` `中` `大`（0 / 8 / 16 / 26 px，键面、面板、拖动条一起变） |
| 自定义配色 | `⚙` 面板选 `自定义`，用调色板 / 色相图谱 / 亮度滑条 / 色号小键盘改五个角色；也可手改 `[custom]` |
| 自定义背景 | `⚙` 面板「背景」→ `选图…`（调**系统文件选择器**）；也可把图片放进 `~/.config/pad-osk/backgrounds/` 后直接点名字 |
| 恢复默认 | `⚙` 面板 `恢复默认`：回中档 + 深灰 + 100% + 无背景 + 屏幕底部居中 |
| 表情 | 底部 `😀` 键：字母区换成 3 页 × 32 个表情，再点一次切回 |
| 拖动定位 | 按住拖动条 `⠿ 拖动`（位置跨登录记忆） |
| 中/英切换 | 右下 `中/英` 键 |
| 粘滞修饰键 | `Ctrl` `Alt` `⊞` `Shift` `Caps`（点一次作用于下一个键） |
| 长按连发 | 按住字母/数字/符号/`⌫`/方向键连续输入，松手即停 |
| 上档符号 | `Shift` + 数字/符号键 |
| 模态对话框自动让开 | 关机/重启/注销对话框出现时键盘自动隐藏，关闭后恢复 |

布局：

```
Esc  `~  1!  2@  3#  4$  5%  6^  7&  8*  9(  0)  -_  =+   ⌫
Tab   q w e r t y u i o p  [{  ]}  \|                  Del
Caps   a s d f g h j k l  ;:  '"                      ⏎
Shift   z x c v b n m  ,<  .>  /?                    ↑  Shift
Ctrl  Alt  ⊞        [     空格     ]   中/英  Ctrl  ← ↓ →
```

尺寸可五档切换（拖动条 `⚙` → 设置面板 → `较小` `小` `中` `大` `较大`）。1.0.2 起
档位表示的是**占屏宽的百分比**，不是固定像素：

| 档位 | 占屏宽 | 1696 px 平板 | 2558 px 桌面 |
|---|---|---|---|
| 较小 | **45%** | ≈765 | 1151 |
| 小 | **55%** | 942×349 | 1377×522 |
| 中（默认） | **66%** | 1120×419 | 1708×623 |
| 大 | **76%** | 1293×491 | 1933×712 |
| 较大 | **85%** | ≈1440 | 2174 |

实现上分两步：先按 `屏宽 × 百分比 ÷ 1310` 算出缩放种子，再量一次真实面板宽度做一次
校正。为什么需要校正——`Shift`/`Ctrl` 这类文字标签会撑住键位的 `min-width`，宽度对
缩放**不是严格线性**，比例会漂 1–2 %。

整像素意味着目标值不一定可达：2558 px 下小档的目标 1407 px 正好卡在 1377 和 1437
中间，两边都差 30 px。校正器会记住当前档位下最接近的宽度，发现改不出更好的就**回退
并停手**，不会在两个值之间来回跳。

每次切换尺寸，扩展会往 journal 里记一行，方便核对：

```
pad-osk: panel 1708x623 (67% of 2558px, step medium scale 1.35)
pad-osk: fit 1377 -> 1407px (102%), scale 1.09
pad-osk: fit keep 1.07 (1377px is 2% off)      ← 没有更好的，收手
```

切换时**就地重排、不重建按键**（重建会让正在按下的触摸落到别的键上，产生杂字符），
底边保持不动，所以键盘向上生长、不会跑出屏幕。尺寸与位置一起存在
`~/.config/pad-osk/position.kf` 的 `[position]` 与 `[layout]` 两组里。

想固定某个档位的精确缩放，直接写 `scale_<档位>`（改完点一下尺寸按钮就生效）：

```ini
[layout]
size=medium
theme=graphite
opacity=1.0
scale_small=0.60      ; 写了就不再按屏宽自适应
scale_medium=0.80
scale_large=1.00
```

允许范围 0.40–2.00。三个键都会被保存时原样保留。

### 配色

`⚙` 面板第二行是配色，五个色块按钮各自带着自己的颜色（等于预览），当前配色
描边高亮：

| 名称 | `theme=` | 说明 |
|---|---|---|
| 深灰（默认） | `graphite` | 原来的配色，对比高、夜里不刺眼 |
| 浅色 | `light` | 白键深字，白天靠窗、环境光强时更好读 |
| 暖色 | `warm` | 米黄/棕色系，长时间看不那么累 |
| 高对比 | `contrast` | 纯黑底 + 纯白/黄/青键面，视力不佳时最清楚 |

配色和尺寸一样**就地换装、不重建按键**（改色时手指还按在键上也不会出事），
保存在 `position.kf` 的 `[layout] theme=` 里，跨登录记忆；写错名字会回到深灰。

### 背景透明

`⚙` 面板第三行是 `100%` 到 `50%` 六个档（每档 10%），**整块键盘一起变淡**：
底板、键面、文字、拖动条、设置面板本身都跟着淡，看起来像一整片玻璃，而不是
"透明的框 + 实心的键"。

实现上没去改每个键的颜色，而是直接给整个键盘 actor 设 `opacity`（0–255）——
mutter 会把父节点的 alpha 一起应用到所有子节点，所以换主题、换尺寸都不用重新
计算透明叠加，两套机制互不干扰。

| 档位 | actor opacity | 观感 |
|---|---|---|
| 100% | 255 | 完全不透，和以前一样 |
| 80% | 204 | 轻微透，能隐约看到底下的窗口 |
| 50% | 128 | 下限，字还清楚，但已经明显是"浮在桌面上" |

下限卡在 50%：再低字就糊了。数值存在 `[layout] opacity=`，范围 0.50–1.00，
写超范围会被夹回边界，写坏了回到 1.0。

### 自定义配色

配色行第五个按钮是 `自定义`。选中后设置面板下方展开一个取色器，形状照 Windows 11
的选色对话框做：

```
[面板] [键面] [修饰] [按键] [强调]      ← 先选改哪个角色
[调色板 24 色，两行]                    ← 点一下就改当前角色
[色相·饱和度 图谱]                      ← 横向色相、纵向降饱和
[亮度 滑条]                             ← 黑 → 该色相的纯色
#7cc4ff                    [⌫] [更多]    ← 色号；更多 展开 0-9A-F 小键盘
[完成] [取消]
```

- **只选背景色**，文字颜色按亮度自动取黑或白；拖动条、按钮、关闭键、选中高亮也都从
  这五个颜色推导，所以浅色盘不会留住深色条的残影
- **色号可以直接敲**：点 `更多` 展开 16 键小键盘，6 位十六进制敲完自动生效。键盘面板
  （top chrome）拿不到真实键盘的焦点，面板内的软键盘是这里唯一可行的输入方式
- 每一下触摸都是**即时预览**——键盘就在面板后面，没有「确定了才看效果」这一步。
  所以 `完成` 只是收起面板，`取消` 把调色板退回本次打开面板时的样子
- 五个角色都存进 `position.kf` 的 `[custom]`（`#rrggbb`，三位简写也认）：

```ini
[custom]
panel=#1b2026
key=#3a4048
mod=#4a525c
act=#434c56
on=#7cc4ff
```

- 手写这份配置同样有效：缺的角色用内置默认值补上，写坏的十六进制直接忽略，
  不报错也不影响预设

### 自定义背景

点开 `⚙` 面板的「背景」行，按 `选图…` 就会调出**系统自带的文件选择器**（GNOME 的
XDG portal 对话框），选中的图片立刻铺到键盘底板上。

- **`无` 只是把图关掉，不会忘掉它**：上一张图的路径还记着，按钮也还在行里，再点
  一下就能开回来，不用重新走一遍选择器
- **`管理…`** 进入第二个界面：`backgrounds/` 里的每张图都有自己的 `✕`，删掉文件才是
  真的删除；`返回` 回到选图界面
- **删图要点两下**：第一次点 `✕` 只是把它变成 `确认删` / `取消` 两个按钮，5 秒内不点
  就自动取消——平板上误触太容易，一次点击不该等于删除文件
- `恢复默认` 只把背景**关掉**，路径照样留着——想彻底删就进 `管理…`

两种补充方式：

- 图片放进 `~/.config/pad-osk/backgrounds/`（`png` / `jpg` / `webp`），面板会把这些文件名
  直接列出来，点一下即可；目录不存在时扩展会自动创建
- 也可以直接写绝对路径：

```ini
[layout]
background=/home/user/图片/星空.webp
```

铺法是 `background-size: cover`（等比裁切填满，不拉伸）。图片被删掉时下次加载会
自动回退成无背景，日志里留一行 `background missing`。背景同样吃透明度：选 50% 时
图也跟着淡。

> 为什么走 portal：键盘是 shell 图层（chrome actor），进程里没有可用的 GTK 对话框，
> 只能用桌面的文件选择器服务。portal 不可用时退回 `zenity --file-selection`；
> 两者都没有就只保留文件夹列表。
>
> 选图期间键盘会**自动让开**：它是 chrome 图层，始终画在窗口之上，不收起就会盖住
> 选择框。选择完成或取消后自动恢复，另有 180 秒超时兜底，防止 portal 不回话时
> 键盘一直不回来。代价是选图时屏幕键盘不可用，只能用手指在对话框里点目录。

### 圆角

`⚙` 面板的 `圆角` 一行给四档：`直角` / `小` / `中` / `大`（0 / 8 / 16 / 26 px）。
选 `直角` 时**面板、细条、设置面板也一起归零**（1.0.2 起；此前它们还留着 10–16px 的
圆角，看起来方得不彻底）。
它不是只改键面——面板、拖动条、按钮、设置面板全都按同一个数推导，所以放大之后
整体比例不会散：

| 档位 | `radius=` | 键面 | 面板 | 拖动条 | 小按钮 |
|---|---|---|---|---|---|
| 直角 | 0 | 0 | 16 | 10 | 8 |
| 小（默认） | 8 | 8 | 16 | 10 | 8 |
| 中 | 16 | 16 | 32 | 18 | 16 |
| 大 | 26 | 26 | 52 | 28 | 26 |

默认的 `小` 就是原来的样子，所以不选这一行什么都不会变。值存 `[layout] radius=`，
范围 0–40，手改超出范围会被夹回边界。

### 恢复默认

`⚙` 面板最后一行是 `恢复默认`，点一下把**尺寸回中档、配色回深灰、透明回 100%、
圆角回复默认、背景关掉、位置回屏幕底部居中**。

背景只是关掉，`[layout] background=` 里记的那张图还在——下次点它就回来了。真要删图，
走 `背景` → `管理…` 里的 `✕`。

`[custom]` 里你自己填的配色同理不会被删——那是你的数据，不是这个按钮的设置项。

---

## 截图

1.1 把设置搬出了键盘：点拖动条上的 `⚙`，弹出的是这样一张独立卡片——分组、分隔线、
彩色图标、右侧是当前值 + `›`（这张用的是自定义配色，蓝 + 米白）：

![PAD-OSK 1.1 设置卡片](https://osk.mybailu.cn/assets/img/v1.1-settings.webp)

版本号、恢复默认设置和三条外链收在「关于」这个二级页里：

![「关于」二级页：版本号 1.1 / 恢复默认设置 / 项目网站 · 版本发布 · 作者酷安](https://osk.mybailu.cn/assets/img/v1.1-about.webp)

> 图里的版本号还写着 1.1（那是 1.1 的实拍）；1.1.1 起关于页显示 `1.1.1`，
> 站点图片会在下次换图时一起更新。

「中」档（默认）——Quick Settings 里能看到「屏幕键盘」开关，WiFi 名称已打码：

![Quick Settings 里的屏幕键盘开关（中档）](https://osk.mybailu.cn/assets/img/quick-settings.webp)

三档尺寸（`⚙` 设置面板里选，当前档填充高亮）：

| 小（55%） | 中（66%） | 大（76%） |
|---|---|---|
| ![小](https://osk.mybailu.cn/assets/img/v1.0-size-small.webp) | ![中](https://osk.mybailu.cn/assets/img/v1.0-size-medium.webp) | ![大](https://osk.mybailu.cn/assets/img/v1.0-size-large.webp) |

三张都是同一套外观（浅色、100% 透明、圆角大、无背景），差别只在尺寸。

---

## 界面语言

界面跟随系统语言：源码里的字符串是**英文**（msgid），`po/zh_CN.po` 提供简体中文，
打包时 `msgfmt` 编译成 `locale/zh_CN/LC_MESSAGES/pad-osk@local.mo` 一起装上。
系统语言是中文就显示中文，否则显示英文源文。

加别的语言：复制一份 `po/zh_CN.po` 成 `po/<lang>.po`，翻译 `msgstr` 后重新打包即可，
不用改代码。

## 表情

![表情层：字母区被表情网格顶替，底部那行保留](https://osk.mybailu.cn/assets/img/v1.0.1-emoji.webp)

底部多了一个 `😀` 键。点它是**换层**，不是弹窗：上面四行字母被表情网格顶替，底部那行
（空格 / 回车 / 😀 / 方向键）留着，再点 😀 就切回字母。三页、每页 32 个，`‹ 1/3 ›`
翻页。

表情的送达方式和普通按键不一样：它不在 XKB keymap 里，`notify_keyval` 发出去的
Unicode keysym 很多 toolkit（尤其是 Firefox）会直接丢掉。所以默认走**剪贴板 + Ctrl+V**：

```
点表情 → 字符写入剪贴板 → 注入 Ctrl+V
```

代价是**会覆盖你的剪贴板**（系统自带的 emoji 键盘也这样）。想换回不碰剪贴板的 keysym
方式，改配置即可：

```ini
[layout]
emoji_mode=keysym    ; 默认 paste
```

`keysym` 在部分应用里能用、Firefox 里基本不行，自己试哪种更合适。

## 触摸反馈

按下任何键，键面立刻换成主题的强调色，松手复原；长按连发时高亮一直保持着，等于提示
"这个键正在连发"。

只有视觉反馈——这台平板的 mainline 内核**没有暴露振动硬件**：

```
/sys/class/leds/         只有屏幕背光，没有 vibrator
/sys/class/timed_output/ 空
/proc/bus/input/devices  ff= 0 个（触摸屏无 force feedback）
```

震动方案已放弃：设备本身没有振动马达，不是软件没做。

## 安装

```bash
sudo apt install ./dist/pad-osk_1.1.1_all.deb
```

装完建议**重启**（不建议只注销：部分设备的 gdm 登录界面偶发黑屏 + 触屏失效）。
GNOME 只在 shell 启动时扫描扩展目录，所以必须重启一次会话。

之后两种方式开关键盘：

- 右上角系统菜单 → **屏幕键盘** 开关
- 应用抽屉 → **PAD-OSK** 图标

卸载：

```bash
sudo apt remove pad-osk
```

用户配置 `~/.config/pad-osk/`（位置、开关状态、尺寸、配色）会保留。

> **从 1.0 升级**：扩展的 uuid 从 `erhai-osk@local` 改名成 `pad-osk@local`，
> 包会自动删掉旧目录并在安装会话里启用新扩展。万一没启用，敲一次
> `gnome-extensions enable pad-osk@local`（或点一下应用抽屉里的 PAD-OSK 图标）即可。


### 从源码构建

需要 `dpkg-deb`（无需 debhelper）：

```bash
sh packaging/build-deb.sh
# → dist/pad-osk_1.1.1_all.deb
```

版本号与架构都取自 `packaging/pad-osk/DEBIAN/control`，
产物文件名自动跟随。

### 换行符（重要）

`.gitattributes` 强制 `eol=lf`，这是刻意的：

- `scripts/*.sh`、`packaging/pad-osk/DEBIAN/*` 是 Linux 脚本，
  若被检出成 CRLF，运行时报 `bad interpreter: /bin/sh^M`，安装会直接失败
- `*.deb` 标为 `binary`，不做任何转换

在 Windows 上克隆后如果不小心改坏了换行符，可以这样检查：

```bash
git ls-files --eol scripts/ packaging/pad-osk/DEBIAN/
```

**不要删除 `.gitattributes`**，也不要用白名单式 `.gitignore` 把它排除掉。

---

## 目录结构

```
README.md                    本文件
LICENSE                      MIT
.gitattributes               强制 LF 换行（见下文「换行符」）
dist/                        构建产物 (.deb)
packaging/
  build-deb.sh               打包脚本
  README.md                  打包说明（构建、命名、已知限制）
  pad-osk/DEBIAN/   control / postinst / postrm
scripts/
  pad-osk-ext/             扩展源码
    extension.js
    metadata.json
  pad-osk-toggle.sh 应用图标调用的开关脚本
  pad-osk.desktop   应用抽屉入口
  sync-github.sh             把 master 重放为 GitHub 身份并强推（见下文）
```

站点（`osk.mybailu.cn/`）、截图与完整方案 md 不在本仓库里：它们由网站自己维护，
仓库只放扩展源码、po、打包脚本和 .deb。

---

## 实现要点（踩过的坑）

这些是实际调试中踩出来并修掉的，完整记录在站点的
[技术方案页](https://osk.mybailu.cn/tech.html)：

1. **`addTopChrome(actor, params)` 不能传 `affectsInputRegion`**
   GNOME 50 已移除该参数。传了会抛异常，但 actor **已经半加入** chrome 层，
   留下一个覆盖全屏、又不受 GNOME 键盘模块管理的图层 —— 表现为"画面在动但
   输入全死"，注销时 shell 还会卡到被 systemd `SIGKILL`。
   **正确做法：不传参数。**

2. **mutter 不实现 `wlr-layer-shell`**，`gtk4-layer-shell` 无法工作。

3. **`notify_keyval()` 不套用 shift level**
   直接送 `!` 的 keysym 会打出 `1`。上档字符必须发**基键 + 真按 `Shift_L`**。

4. **切换 Caps/Shift 时不要销毁重建按键**
   触摸的按下与抬起之间若重建控件，抬起事件可能落到同位置的另一个按钮，
   触发多余的 `clicked`（表现为莫名冒出一个字符）。改为就地更新
   `label.text` / `style`。

5. **模态对话框会盖住键盘**
   shell 启动时就把 `modalDialogGroup` 加入 `uiGroup`，而 `addTopChrome`
   是后来追加的，所以键盘在对话框之上；同时对话框 `pushModal` 抢输入，
   形成"关不掉也点不到"。**听 `child-added` 信号无效**（对话框启动时就构造好，
   之后只改可见性），正解是轮询 `modalDialogGroup` 的可见子节点。

6. **两个控制入口必须落在同一个状态上**
   早期应用图标走 `gnome-extensions enable/disable`、系统菜单走"隐藏面板"，
   两套状态导致"要点两下才生效"。改为共用状态文件
   `~/.config/pad-osk/visible`。

7. **粘滞修饰键会和全局快捷键打架**
   `⊞`（Super）是粘滞键，点 `⊞` 再点空格 = `Super+Space` = 切换输入法，
   会误切换。务必定做成独立按键、直接发完整组合键。

8. **设置面板不做成 `St.PopupMenu`**
   弹出菜单要 `pushModal` 抓一把输入，而"抓输入 + 触摸序列"正是这个项目里
   反复出问题的地方（见第 4 条）。设置面板做成键盘内部的一层内联 sheet：
   不抢 grab，开合只是显隐一个 actor，顺带复用尺寸切换那套重排逻辑。

---

## 已知限制

- 支持 GNOME 46–50（`metadata.json` 已标 46–50；代码按 mutter 46 的 API 对齐，
  真机实测 GNOME 50.x）
- 扩展代码在 shell 启动时加载，**改动后必须重启整机**；
  GNOME 50 的 `ReloadExtension` 未实现、`Eval` 已禁用，没有热重载办法
  （部分机型注销会卡在 GDM 黑屏，只能重启）
- **GDM 登录界面不加载本扩展**（greeter 是独立用户，看不到用户扩展）；
  登录时用 GDM 自带的那把——右上角辅助功能菜单 → **屏幕键盘**，输密码够用
- 长按连发先等 0.6 秒才出第一个字：轻点是**松手才出字**，按住后手指划出键面
  这一次就作废（不会再"按下就发、划开收不回"）
- 包标 `Architecture: all`（纯 JS + shell 脚本，没有架构相关文件），arm64 与 amd64 装同一份
- 界面翻译目前只有英文源与简体中文（`po/zh_CN.po`），其它语言需要自己加 `po/<lang>.po`
- 改分辨率、转屏、换主屏会自动重算：`monitors-changed` 后按新屏宽重新取比例种子，
  再用实测宽度做一到两次校正，不用重启会话（1.1）。**位置也跟着搬**：按"面板中心在
  旧屏里的相对位置"落到新屏，底部居中仍然是居中，拖到右边的也还在右边，越界再夹紧

---

## 相关文档

- [开发文档（中文）](DEVELOPMENT.zh-CN.md) —— 架构、关键实现、配置格式、调试与发布
- [Development notes (English)](DEVELOPMENT.md) —— the same document in English
- [开发文档 · 站点版](https://osk.mybailu.cn/dev.html) —— 排版后的阅读版，中英可切
- [技术方案页](https://osk.mybailu.cn/tech.html) —— 完整方案与踩坑记录（随站点维护，不在本仓库）
- [`packaging/README.md`](packaging/README.md) —— 打包说明

## 赞助

这个扩展是业余时间写的，MIT 免费，所有功能都在仓库里，没有「赞助版」，也不靠它盈利。如果它确实帮你省了几个小时，可以扫码请我喝杯咖啡——完全自愿，不影响功能、更新和回复。

<p align="center">
  <img src="https://osk.mybailu.cn/assets/img/sponsor-wechat.png" alt="微信赞赏码" width="300">
</p>

## 致谢

- [yzddmr6](https://github.com/yzddmr6) 的 [Ubuntu for OnePlus Pad 2 Pro](https://github.com/yzddmr6/onepluspad-2pro-mainline)：
  一加 Pad 2 Pro 的设备适配、分区与系统安装。本扩展的实测环境就跑在它装出来的系统上，但它和本项目是两件独立的事。
- GNOME Shell 50.1 的 `keyboard.js` / `layout.js` / `grabHelper.js`：本扩展只调用这些公开接口，
  行为均以该版本源码为准。

## 许可

[MIT](LICENSE)
