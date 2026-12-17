---
name: minis-github-sync
version: 1.2.0
description: 把 /var/minis 下的技能库、GLOBAL.md、SOUL.md 同步/备份到 GitHub 仓库（默认 Logic922/LOGIC 的 minis/ 目录），并把 /var/minis/shared/教学资源/ 同步到仓库 projects/学习资源/（即个人主页展示的教学资源），同时检查本地与线上差异，并在同步后核对主页「学习资源」条目是否与仓库资源一一对应。用于「同步技能到仓库」「备份 minis 配置」「更新 github 仓库」「把 skill 推上去」「同步教学资源/教学制作」「看看仓库和本地差什么」等请求。
triggers: 同步仓库,备份minis,更新github,推送技能,同步教学资源
---

# Minis 配置同步（minis-github-sync）

把本地 Minis 配置（技能库 + 人格 + 全局提示词）整理后推到 GitHub 备份仓库。
**核心原则：只传差异、不克隆整库、一次 commit、事后校验。**

## 一、明确的目标形态

一次同步覆盖两块内容：

```
minis/                                  # ← /var/minis/skills + memory
├── GLOBAL.md          # /var/minis/memory/GLOBAL.md
├── SOUL.md            # /var/minis/memory/SOUL.md
├── SOUL.icon.png      # /var/minis/memory/SOUL.icon.png
├── README.md          # 技能清单（脚本维护，手写描述保留）
└── skills/<name>/…    # /var/minis/skills/ 整目录镜像（SKILL.md + scripts/ + assets/ + references/）

projects/学习资源/                      # ← /var/minis/shared/教学资源/ 整目录镜像
├── README.md          # 学科目录说明（本地维护，随同步上传）
├── 物理/模拟动画/<slug>/index.html
├── 化学/模拟动画/<slug>/index.html
├── 语文/注音背诵/<slug>/index.html
├── 英语/重点背诵/<slug>/index.html    # 英语只同步这一棵子树
└── 数学/配图|试卷分析/…
```

**教学资源是「本地目录 = 线上目录」一一镜像**：本地 `/var/minis/shared/教学资源/物理/模拟动画/x/index.html`
对应线上 `projects/学习资源/物理/模拟动画/x/index.html`，主页链接即指向后者。所以
改完产物直接 `sync.py push` 就完成发布，不需要另走一次上传。

### 主页条目（同步完必须对一遍）

主页 `/var/minis/mounts/HTML5builder/logicmokou/index.html` 的 `const DB` 里，「学习资源」是手写条目，逐个指向 `projects/学习资源/…`。教学资源增删后主页不会自动跟着变，所以**每次同步完都要核对一遍**：

- 每个可访问页面一个条目：目录页 `.../<slug>/index.html`，或独立页 `.../x.html`；
- `test.html`、`README.md`、`minis/skills/*/assets/*.html` 不进主页；
- 条目大小写**整个目录**的总字节（例：`ring3/` = `anim.html` + `anim.js` = 17K），不是单个 html；
- 描述别和相邻条目重复（动画条目不要写「附第 (3) 问解法」，解法已单列就不重复）；
- 失效条目（主页有、资源已删）要删掉。

自查命令（只报告，不改文件）：

```sh
python3 /var/minis/skills/minis-github-sync/scripts/sync.py home
```

输出 `[主页] 学习资源条目与仓库一致（N 个）` 才算同步完整；有「未列出 / 失效」就改 DB，再把主页 `index.html` 推上去（用 `github-api-ops` 的 `gh.py put index.html:index.html`）。

- 教学资源默认参与同步；只想推技能时加 `--no-teach`。
- **`教学资源/英语/` 只同步 `重点背诵/`**（用户 2026-12-06 改口径）：脚本 `TEACH_WHITELIST_TOP = {"英语": ("重点背诵",)}`，
  生词表/词典/默写单永不上传。其余学科整棵子树照常同步。
- 跳过 `.pyc/.tmp/.bak/.log/.swp/*~` 与隐藏文件。
- 线上独有（本地已删）的教学资源文件同样只报告、不自动删。

- 仓库与分支默认取环境变量 `MINIS_SYNC_REPO` / `MINIS_SYNC_BRANCH`，未设则 `Logic922/LOGIC` / `main`。
- 凭据只用环境变量 `GITHUB_PAT`（变量名就是它，不要去找 GH_PAT/GITHUB_TOKEN）。**绝不把 token 写进脚本或命令行参数。**
- 每日日志（`memory/YYYY-MM-DD.md`）默认**不同步**（含个人内容）；用户明确要时才加 `--with-logs`，落到 `minis/logs/`。

## 二、标准流程（用脚本，别手搓）

```sh
python3 /var/minis/skills/minis-github-sync/scripts/sync.py status            # 只看差异（按项目编号，含教学资源）
python3 /var/minis/skills/minis-github-sync/scripts/sync.py status --no-teach # 只看技能/人格差异
python3 /var/minis/skills/minis-github-sync/scripts/sync.py push --only=1,2   # 只推 status 里勾中的项目（不写 --only 推全部）
python3 /var/minis/skills/minis-github-sync/scripts/sync.py push --only=1 --dry-run  # 干跑：只打印不推送
python3 /var/minis/skills/minis-github-sync/scripts/sync.py home     # 只查主页条目差集（推送后必跑）
# 需要删线上文件时（用户明确点头后）：push --prune-prefix=minis/skills/wenyan-zhuyin/ [--prune-prefix=…]
# 不同步清单（用户说「这个别同步了」就加进去，以后不再出现在任何列表里）
python3 /var/minis/skills/minis-github-sync/scripts/sync.py skip list
python3 /var/minis/skills/minis-github-sync/scripts/sync.py skip add projects/学习资源/语文/屈原列传批改
python3 /var/minis/skills/minis-github-sync/scripts/sync.py skip rm  <路径>
```

**不同步清单**：`skills/minis-github-sync/skip.txt`（仓库路径或前缀，一行一条，`#` 注释）。
命中的文件从 `status` / `push` / `verify` / `home` 一律过滤，只在 status 末尾显示一行「已忽略 N 条」。
用户勾选项没被选中的，同样可以加进这个清单，避免下次又冒出来。

脚本做的事：

1. `GET /repos/{repo}/git/trees/{branch}?recursive=1` 拿线上 `minis/**` 的 blob sha；
2. 本地用 `git hash-object` 算 blob sha（**与 GitHub 同一算法，是内容哈希，比 md5/size 可靠**）；
3. 三分：`NEW`（本地新增）、`DIFF`（内容变化）、`ORPHAN`（线上有、本地已删）；
4. 差异路径前缀两套：`minis/…` 与 `projects/学习资源/…`，同一 commit 推完；
5. 有差异才推：逐个 `POST /git/blobs`（base64）→ `POST /git/trees`（`base_tree` = 当前 head 的 tree）→ `POST /git/commits` → `PATCH /git/refs/heads/{branch}`；
6. 推完重新拉树，逐文件比对 sha，输出「线上文件数 N / 不一致 [ ]」；
7. 再跑 `home` 检查（`push` 结束会自动附带），把「未列出 / 失效」的资源反映到主页 DB，改了主页就顺手推 `index.html`。

## 三、硬性纪律（每条都踩过坑）

1. **不要 `git clone` 整个仓库**：LOGIC 仓库有几十 MB 图片，iSH 上很慢。`--filter=blob:none --sparse` 也被用户打断过。用 Contents/Trees API 只传文本文件。
2. **不删线上文件**：`ORPHAN` 只在报告里列出，不自动删除。删文件要用户单独确认。
3. **推送前必须得到用户明确确认**（GLOBAL.md 第 9 条）：用户说「同步/更新仓库」= 授权本次推送；但涉及删除、改目录结构、改 README 结构时先问一句。
   - **按项确认**（2026-12-17 起，**以项目为单位**，不按文件细分）：先跑 `status`，输出是带序号的项目清单 —— 一个技能 = 一整项（`[1] 技能 minis/skills/<name>`），一个教学资源 = 一整项（`[N] 教学资源 <学科>/<slug>`，同目录 `index.html` + 附属 js/css/图 归一起），`minis/GLOBAL.md`、`SOUL.md`、`README.md` 各自一项。用多选卡片让用户勾选（卡片选项写「[1]+[2]」这类序号），**只推用户勾中的**：`sync.py push --only=1,2`（不写 `--only` 才推全部）。技能更新就是整个技能一起更新，不拆文件。用户标记「不同步」的项写进 `skip.txt`（`sync.py skip add <路径>`），之后不再出现在清单里。
   - **`push` 支持 `--dry-run`**（只打印将推/未选中，不发任何请求），拿不准先干跑。**任何子命令都不支持 `--help`**：`--help` 会被当成未知 flag 忽略然后真执行，查用法只看本文件/读源码。
   - `教学资源/README.md` 的差异不要原样推：英语的 听力/试卷分析 等仅本地目录不得写进线上 README（连存在都不能暴露），只推公开目录的说明（如语文加新目录）。做法：先把本地 README 的英语段恢复成线上版本，核对 diff 只剩公开部分再推。
4. **一次 commit 推完所有改动**，commit message 说明改了什么（`sync minis skills: add X, refresh Y`）。
5. 推完必须校验 sha 一致，把 commit sha 报给用户。
6. 临时文件（脚本外的 json、对比用副本）用完删掉。
7. **同步教学资源后必须核对主页条目**：跑 `sync.py home`，差异清零（或明确向用户说明为什么不加）；只改 DB 和主页 index.html，别顺手改版式。

## 四、README 维护

`minis/README.md` 的目录结构段与技能清单表格：

- 已有技能的「用途」描述**保留手写版**，脚本不覆盖；
- 新增技能自动追加一行 `| \`name\` | <description 首个中文分句，截 70 字> |`；
- 本地已删除的技能在表格里标注 `（已移除）`，不硬删（便于回溯）。

skills 有增删时脚本会自动重写 README 再一起提交。

## 五、输出给用户的内容

- 改了什么：逐文件列出 `NEW / DIFF`；
- commit sha 与线上校验结果（`线上文件数 39 / 不一致 []`）；
- 未同步的内容及原因（如每日日志、ORPHAN 文件）。

## 六、自查清单

- [ ] 本地每个 SKILL.md 的 frontmatter 合法（description ≤300 字符、triggers ≤50 字符）
- [ ] 没有把 token、密码、PAT 写进任何提交内容
- [ ] 没有把临时产物（/tmp 下、workspace 里的中间文件）混进 skills
- [ ] 教学资源目录里没有混入调试图/临时帧/备份文件（脚本按扩展名过滤，但定稿前自己看一眼）
- [ ] 推送后 sha 校验全过
- [ ] `sync.py home` 显示「学习资源条目与仓库一致」（新增进主页、删除的条目已移除）
- [ ] 删除/改动结构的操作已获用户确认
