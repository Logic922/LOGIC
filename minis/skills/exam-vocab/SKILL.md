---
name: exam-vocab
description: 把英语试卷（PDF/图片转出的文字）整理成按 CEFR 分级的生词表单文件 HTML。用于「做生词表」「试卷字词分析」「把这张卷子的生词整理出来」「词汇梳理/分级」「B2 以上难词」等请求。产出 Vim 风深色词表（屏幕交互用，非打印件）：搜单词或中文、板块/等级筛选、A→Z、原文对照点词查义、★标记。
---

# 试卷生词表（exam-vocab）

输入一份英语试卷，产出**单文件 HTML 生词表**：每段（听力/A/B/C/D/七选五/完形/语法/写作）
一组词，词条带 CEFR 等级、词性、中文释义、原文语境，能搜索、能筛选、能打印。

**只交付 HTML，不转 PDF**（渲染 PDF 又慢又不方便改，用户明确要求过）。

> **两种用途都要成立：屏幕交互优先，同时打印也得能直接打出来。**
> 屏幕：Vim 风深色页面，搜词、按板块/等级筛选、A→Z、★标记、点词查义——移动端优先，窄屏不横向溢出。
> 打印：`@media print` 里排成干净 A4（黑白、控件隐藏、词条不跨页、字号收紧），`ctx` 保留，只隐藏折叠详情 `.det`。
> 两条都要做，但**设计目标是这两张脸**——不要为了打印把屏幕版做成白底文档，也不要为了屏幕让打印出黑底。

## 一、先取文本

```sh
pdftotext -layout -enc UTF-8 试卷.pdf /tmp/paper.txt   # 先用 pdfinfo 看页数
sed -n '1,80p' /tmp/paper.txt                          # 确认抽出来的是正常英文
```

- 抽出来是乱码/空/半角全丢 ⇒ 扫描件，先用 `apple-vision ocr` 或让用户发文字稿。
- 抽出来是图片型 PDF 时也可以直接用 `apple-vision document`，但**别**逐页截图读图。

## 二、跑脚本

```sh
python3 /var/minis/skills/exam-vocab/scripts/vocab.py /tmp/paper.txt --out /var/minis/attachments
# --b1 放宽到 B1（默认只收 B2/C1/C2 + 未收录的超纲词/短语）
```

实测 3 秒出结果，输出 `附件/<卷名>_生词表.html`（`shared-XXXX_` 前缀会自动去掉）。
脚本会打印 `OK 路径 N词 / M段 / KB`。

## 二·五、强制约束：原文对照必须按原件换行

**硬性要求，任何一次生成都必须满足**（用户明确定过：不按原件换行就没法定位原文）。

- 抽取阶段：`build_sections()` **必须保留空行**（空行存成 `(行号, '')` 标记，代表段落分隔），
  且 `section.text` 用 `'\n'.join(…)` 而不是空格拼接 —— 一旦用空格拼成一整段，原文对照就退化成
  无法定位的文本块，视为不合格。
- 渲染阶段：`renderSrc()` **必须逐行输出**，每行 `<br>`，空行 → 闭合当前 `<p class="para">`
  另起一段；禁止把整段塞进一个 `<p>` 里靠宽度自动折行。
- 生成后自检（必做）：
  ```sh
  python3 - <<'EOF'
  import re,json
  h=open('/var/minis/attachments/XX_生词表.html',encoding='utf-8').read()
  d=json.loads(re.search(r'const DATA = (\{.*?\});',h,re.S).group(1))
  s=d['sections'][1]
  print('lines', len(s['lines']), '空行', sum(1 for x in s['lines'] if not x[1]))
  print(repr(s['text'][:120]))   # 必须能看到 \n
  EOF
  ```
  再看浏览器「原文对照」：题目行、A/B/C/D 选项行应各自独占一行，段落之间留白。
  若看到整段挤在一起 ⇒ 模板被回滚成旧版，重新套用 `renderSrc` 逐行版。

## 三、必须做的自检（不能省）

1. **看板块数对不对**：`M段` 应≈卷面板块数。切块靠 `第二部分 / A / B / C…` 这类行首，
   版面特殊时会多切或少切 —— 多了就在 `build_sections()` 的 `HEAD` 正则里加规则。
2. **抽查覆盖率**：把词表 dump 出来，对着原文扫一遍，看有没有明显漏掉的高难词：
   ```sh
   python3 - <<'EOF'
   import re,json
   h=open('/var/minis/attachments/XX_生词表.html',encoding='utf-8').read()
   d=json.loads(re.search(r'const DATA = (\{.*?\});',h,re.S).group(1))
   for s in d['sections']:
       print('##',s['title'],len(s['words']));print(', '.join(f"{w['w']}({w['lv']})" for w in s['words']))
   EOF
   ```
   漏的典型原因：词形还原没覆盖（`-ise/-ment/-ity` 派生词、不规则动词）、
   词被拆行/带连字符、首字母大写的专名被误滤。**难词宁多勿漏，熟悉词别堆**。
3. **浏览器看一眼**：`minis://attachments/XX_生词表.html`（或 workspace 副本），确认
   首屏、原文对照、中文搜索（输入「免疫」这类中文能命中）、A→Z 都正常。

## 四、能改什么

| 想改 | 改哪 |
|---|---|
| 收录门槛（B1/B2/C1） | `vocab.py` 里 `lv in ('a1','a2')` / `--b1` |
| 释义/例句字段 | `assets/template.html`（`rowHTML` / `detHTML`） |
| 配色、字体、打印页边距 | `assets/template.html` 顶部 `:root` 变量与 `@media print` |
| 顶栏标题 | 脚本用文件名替换 `__TITLE__`，或直接传改好的 `--out` 名 |
| 词形还原规则 | `vocab.py` 的 `lemmas()` 与 `IRR` 不定式表 |

`assets/template.html` 里 `const DATA = __DATA__;` 是唯一数据入口，脚本把 JSON 注入此处。

## 五、词典与依赖

- 释义库：`/var/minis/shared/词典索引/oald.db`（牛津高阶10 英汉双解 → SQLite，
  298866 词条，含 `lv`(CEFR)/`pos`/`en`/`cn`/`ex`/`score`）。缺失时用
  `scripts/build_index.py`（需要 `readmdict` + `python-lzo` + 原 MDX）重建，约 3 分钟。
- 只需要 `pdftotext`（poppler）和 Python 标准库，无需联网。

## 六、经验（别踩）

- **模板的高亮正则绝对不能再用大 alternation + lookbehind**。原版
  `new RegExp('(?<![A-Za-z])(' + alts + ')(?![a-z])','gi')`（alts 里每个词还带 `(?:s|es|ed|ing|d)?`）
  在无标点的长听力段落上会灾难性回溯，WebView 直接卡死（实测导航 300 s 无响应）。
  已改为**按单词切分 + Map 查表 + 后缀剥离**（见模板 `mark()`），线性复杂度，8 段 300 词秒开。
- **打印也是真实用途，必须打得出来**：`@media print` 要做完整的 A4 版式——`@page{size:A4;margin:14mm 12mm}`、配色全转黑白（`-webkit-print-color-adjust:exact` 保底）、搜索框/chips/★/tab 全部 `display:none`、`.word{break-inside:auto}` ＋ `.hw{break-after:avoid}`（词条可跨页但不丢内容，避免整条被推到下页留白；单条实测 ≤250px 时才可改回 avoid）、字号收紧到 10pt / ctx 8.5pt、`.sechd` 加 `break-after:avoid`。
  能砍的只有**折叠面板里的详情**（`.det` 的词典例句与英文释义，那是点词才展开的二级内容）；`ctx`（原文语境）是词表本体，一律保留。
- 原文对照里的**听力文本要人工润色**：脚本转写是毛坯（无标点、切块残句、`shit`/`RRT` 这类误识），
  直接塞进词表很难看。用"加标点 + 删噪声 + 缺失处留 `…`"的方式轻度整理，并给每段加 `【第 N 段材料】`。
- **A1/A2 一律丢**，否则整页都是 the/get 这种；A2 里真正难的小词（如 `cope`）可在需求里点名放行。
- 无 CEFR 等级的**大写词**按人名/地名/机构名丢掉；全大写缩写（PFAS/STEM）保留原形。
- 未收录的小写词（`nonprofit`、`subsidize`、`harvested` 之类新词/派生词）标为「超纲」保留，
  这往往是学生最需要背的。
- 熟词僻义（`address v. 处理`、`observe v. 遵守`）自动释义只会给出首义，需在 `note` 里手写提示。
- prints: 打印媒体里必须把配色变量全部改成黑白/浅色，否则深色背景会印出来。
- **fixed 弹层会被打印引擎一起排版**：点词查义的 `.sheet`（`position:fixed;bottom:0`）和 `.mask` 在打印时会冒出来，
  表现为词条中间一块黑色圆角方块。必须 `@media print{ .sheet,.mask,#sheet,#mask{display:none !important;visibility:hidden !important} }`，
  并同时给 `html,body{background:#fff}`、`header{position:static}`、`footer{display:none}`。

## 七、交付前审查（必做，两步都跑）

**不要只靠"我看着没问题"。** 词表有两张脸（屏幕 / 纸面），两张都要机械检查一遍。

### 第 1 步：打印形态模拟（脚本化，30 秒）

```sh
cd <输出目录> && python3 - <<'EOF'
h=open('vocab.html',encoding='utf-8').read()
h=h.replace('@page{size:A4;margin:14mm 12mm}','')
h=h.replace('@media print{','@media screen and (min-width:0px){',1)   # 把打印规则强行生效
open('_printcheck.html','w',encoding='utf-8').write(h)
EOF
```

浏览器打开 `_printcheck.html`，视口设成 A4 内容宽（**700×1000**），然后逐项查：

| 检查项 | 判定 | 查法 |
|---|---|---|
| 弹层/遮罩残留 | 必须无 | JS：`[...document.querySelectorAll('*')].filter(e=>getComputedStyle(e).position==='fixed').map(e=>e.className)` → 只允许 `[]` |
| `.sheet` 是否隐藏 | `none` | `getComputedStyle(document.querySelector('.sheet')).display` |
| 横向溢出 | 无 | `document.documentElement.scrollWidth <= innerWidth` |
| 深色底透出 | 无 | 截图上半页与下半页，整页应白底 |
| 控件残留 | 无 | 搜索框 / chips / ★ / 底部 tab 都不该出现 |
| 跨页断裂 | 内容不丢、无大片空白 | `.word` 可跨页；检查页尾空白是否 < 1/4 页，词条不被无声截掉 |
| 语境是否保留 | 有 | 每个词下面应有 1—2 行 `ctx`，不是只剩词头 |

检查完 `rm _printcheck.html`。

### 第 2 步：屏幕形态复核（真实文件，不模拟）

- 390 宽打开原文件：首屏正常、chip 横向可滑、无横向溢出；
- 点一个词 → 弹层出现、释义正确、点遮罩能关；
- 搜一个中文词（如「免疫」）能命中；
- 切「原文对照」→ 每行独立、段落有留白、高亮词可点。

### 第 3 步：内容审查（词表最容易翻车的地方）

- **误收专名**：`jersey`(New Jersey)、`accord`(According to) 这类必须删；
- **释义与语境不符**：`washer` 词典首义是"垫圈"、这里要"洗衣机"；`belonging` 首义"适应"、这里要"随身物品"——按 ctx 改 `cn` 并写 `note`；
- **词形还原漏网**：`narrows` 应归为 `narrow`；`leaning` 来自选项，检查是否该留；
- 抽 10 个词对着原文核一遍释义，错一个就整批重扫。

