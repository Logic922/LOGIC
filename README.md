# LOGIC

**🌐 在线作品集：[logic922.github.io/LOGIC](https://logic922.github.io/LOGIC/)**

一个 iOS 上的个人仓库：AI 助手的配置、自己做的教学演示，还有一些奇怪小东西。
全部是**纯前端 / 单文件 / 无构建**的东西——丢进浏览器就能跑，不需要 npm、不需要联网（除了调外部 API 的那几个）。

```
LOGIC/
├── minis/              Minis 助手配置：人格、全局提示词、技能库
├── projects/
│   └── 学习资源/        按学科组织：物理 / 化学 / 语文
└── 奇怪小制作/          Chat.html — 单文件聊天界面
```

---

## minis/ — AI 助手配置

Minis 是 iOS 上的 AI 助手，内置 iSH / Alpine Linux 环境，可以跑真实 shell 命令。
这里备份它的人格文件、全局提示词和自建技能库。

| 文件 | 说明 |
|---|---|
| `GLOBAL.md` | 全局提示词：思考纪律、精确编辑、收尾清理、LaTeX 排版、联网检索偏好 |
| `SOUL.md` + `SOUL.icon.png` | 人格（语气、习性、底线）与图标 |
| `skills/` | 16 个技能，每个含 `SKILL.md`（+ 可选 `scripts/`、`references/`） |

### 技能清单

**iOS / iSH 环境**

| 技能 | 用途 |
|---|---|
| `drawthings-ios-draw` | 调 iOS 本机 Draw Things 的 HTTP API 出图（Illustrious SDXL），含探活判据与耗时基线 |
| `ish-multithread-download` | iSH 里用 curl Range 分片并发下载 GB 级文件（aria2 在 iSH 上必崩） |
| `ish-hash-verify` | iSH 里校验完整性：大小判据 + 抽样哈希，避免对 GB 文件跑 sha256sum 把设备烤了 |

**生成与排版**

| 技能 | 用途 |
|---|---|
| `math-figure` | matplotlib 中文 + 数学公式混排教学图，带 mathtext 报错对照与越界/重叠自检 |
| `chinese-pdf-report` | reportlab 中文 PDF 报告（JSON → A4 排版引擎） |
| `physics-sim-html` | 把物理题做成单文件 HTML 交互动画（Canvas，播放/拖动/变速/关键帧），产物进 `shared/教学资源/物理/模拟动画/` |

**教学工具**

| 技能 | 用途 |
|---|---|
| `dictation-sheet` | 英语短文 → Vim 风四档递进挖词默写单（单文件 HTML，可打印） |
| `exam-vocab` | 英语试卷 → 按 CEFR 分级的生词表 HTML（需牛津高阶词典索引） |
| `listening-audio-analysis` | 听力音频转写成中英对照原文，结合试卷照片做逐题解析 |
| `paper-report` | 试卷扫描 + 答案 → 可打印的 A4 分析报告（得分结构 / 错因 / 提分建议） |
| `wenyan-zhuyin` | 文言文段落 → 注音背诵版 HTML（ruby 拼音 + 释义 + 骨架 + 自测） |

**工程纪律**

| 技能 | 用途 |
|---|---|
| `precise-code-edit` | 精确编辑已有代码：计数断言替换 + 语法/悬空引用/清单 diff 四级自检 |
| `code-review-subagent` | 编辑后派子代理通读整文件复核，迭代到收敛 |
| `skill-creator` | 编写 / 更新技能的规范指南 |

**还原方法**：`skills/*` 放进 `/var/minis/skills/`，`GLOBAL.md`、`SOUL.md` 放进 `/var/minis/memory/`。

---

## MIDI8BIT — 独立项目

在线版：[logic922.github.io/MIDI8BIT](https://logic922.github.io/MIDI8BIT/) · 源码：[Logic922/MIDI8BIT](https://github.com/Logic922/MIDI8BIT)

单文件 8-bit MIDI 播放器（Web Audio，示波器 / 音符卷帘 / 播放列表 / 后台预渲染 / 四档位深导出），
带 manifest + service worker，可装到桌面当 PWA 用。源码与构建流程在本仓库之外单独维护。

---

## projects/学习资源/ — 教学资源（按学科）

单文件 HTML / 纯前端，双击即开，无需联网。本地源目录是 `/var/minis/shared/教学资源/`，
由 `minis-github-sync` 同步到这里；每个成品一个目录，主文件固定 `index.html`。

### 物理

| 条目 | 知识点 | 形态 |
|---|---|---|
| [波沙盒](projects/学习资源/物理/模拟动画/wave-sandbox/) | 波的干涉、衍射（惠更斯） | Three.js 3D 沙盒 |
| [圆环三球](projects/学习资源/物理/模拟动画/ring3/) | 圆周运动、约束与能量 | 动画 + 解法页 |
| [斜面圆弧动铰摆](projects/学习资源/物理/模拟动画/ramp-hinge/) | 斜面 + 圆弧 + 动铰摆复合运动 | 单文件 |
| [摆的沙盒](projects/学习资源/物理/模拟动画/pendulum-sandbox/) | 单摆 / 动铰摆 | 单文件 |
| [凹槽传送带](projects/学习资源/物理/模拟动画/belt-groove/) | 相对运动 / 传送带模型 | HTML + CSS + JS |
| [双环双摆](projects/学习资源/物理/模拟动画/two-rings.html) | 约束动力学、碰撞 | 单文件 |
| [双棒斜导轨](projects/学习资源/物理/模拟动画/rail-double-bar/) | 电磁感应 / 安培力，固定视角伪 3D | 单文件 |

### 化学

| 条目 | 知识点 | 形态 |
|---|---|---|
| [CO₂ 制甲醇](projects/学习资源/化学/模拟动画/co2-meoh/) | CO₂ 加氢制甲醇的分流机制与速率 | 双页 HTML |

### 语文

| 条目 | 内容 | 形态 |
|---|---|---|
| [《离骚》评屈原段](projects/学习资源/语文/注音背诵/lisao-ping/) | 逐句注音、释义、背诵骨架 | 单文件 HTML，A4 |
| [《屈原列传》第三段](projects/学习资源/语文/注音背诵/quyuan-p3/) | 同上 | 单文件 HTML，A4 |

---

## 奇怪小制作/ — Chat.html「月见 · 私语」

40 KB 单文件聊天界面，深色玻璃拟态，手机端优先。

- 可填任意 OpenAI 兼容的 `baseUrl`（默认 DeepSeek）+ API Key，流式输出
- Key 只存 `localStorage`，页面里没有硬编码密钥
- 背景图走 `api.waifu.best` 随机图接口，可调标签 / 分级 / 方向
- 零依赖，打开即用

---

## 说明

- 代码以实用为主，注释是给自己看的，不保证对外可读性。
- 学习资源里的 `.html` 多为一次性作品，数值与题意对齐某个具体题目，泛用性有限。
- `minis/skills` 里的经验条目多来自实际踩坑，换环境未必复现。

---

## 许可

Copyright (C) 2026 Logic922

本仓库以 **GNU General Public License v3.0** 发布，许可证全文见 [LICENSE](LICENSE)。
你可以自由地使用、修改、再发布，但衍生作品必须以同样的许可证公开其源码。

## 致谢

- 光标拖尾的交互效果受 [kitty](https://github.com/kovidgoyal/kitty) 终端（GPL-3.0）
  的 cursor trail 启发，本实现为独立编写的 Canvas 版本，未使用其源码。
- 界面的终端式布局与交互方式，灵感来自 NyxNiri 项目（现名 Nyxuri）。
- 深色配色取自 shorin 的 Arch / Niri 配置
  （[Shorin-ArchLinux-Guide](https://github.com/SHORiN-KiWATA/Shorin-ArchLinux-Guide)）
  里的 kitty 主题，色板由 matugen 生成。
