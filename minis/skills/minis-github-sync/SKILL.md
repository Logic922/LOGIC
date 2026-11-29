---
name: minis-github-sync
version: 1.0.0
description: 把 /var/minis 下的技能库、GLOBAL.md、SOUL.md 同步/备份到 GitHub 仓库（默认 Logic922/LOGIC 的 minis/ 目录），并检查本地与线上差异。用于「同步技能到仓库」「备份 minis 配置」「更新 github 仓库」「把 skill 推上去」「看看仓库和本地差什么」等请求。
triggers: 同步仓库,备份minis,更新github,推送技能
---

# Minis 配置同步（minis-github-sync）

把本地 Minis 配置（技能库 + 人格 + 全局提示词）整理后推到 GitHub 备份仓库。
**核心原则：只传差异、不克隆整库、一次 commit、事后校验。**

## 一、明确的目标形态

```
minis/
├── GLOBAL.md          # /var/minis/memory/GLOBAL.md
├── SOUL.md            # /var/minis/memory/SOUL.md
├── SOUL.icon.png      # /var/minis/memory/SOUL.icon.png
├── README.md          # 技能清单（脚本维护，手写描述保留）
└── skills/<name>/…    # /var/minis/skills/ 整目录镜像（SKILL.md + scripts/ + assets/ + references/）
```

- 仓库与分支默认取环境变量 `MINIS_SYNC_REPO` / `MINIS_SYNC_BRANCH`，未设则 `Logic922/LOGIC` / `main`。
- 凭据只用环境变量 `GITHUB_PAT`（变量名就是它，不要去找 GH_PAT/GITHUB_TOKEN）。**绝不把 token 写进脚本或命令行参数。**
- 每日日志（`memory/YYYY-MM-DD.md`）默认**不同步**（含个人内容）；用户明确要时才加 `--with-logs`，落到 `minis/logs/`。

## 二、标准流程（用脚本，别手搓）

```sh
python3 /var/minis/skills/minis-github-sync/scripts/sync.py status   # 只看差异
python3 /var/minis/skills/minis-github-sync/scripts/sync.py push     # 推差异（推送前必须拿到用户确认）
```

脚本做的事：

1. `GET /repos/{repo}/git/trees/{branch}?recursive=1` 拿线上 `minis/**` 的 blob sha；
2. 本地用 `git hash-object` 算 blob sha（**与 GitHub 同一算法，是内容哈希，比 md5/size 可靠**）；
3. 三分：`NEW`（本地新增）、`DIFF`（内容变化）、`ORPHAN`（线上有、本地已删）；
4. 有差异才推：逐个 `POST /git/blobs`（base64）→ `POST /git/trees`（`base_tree` = 当前 head 的 tree）→ `POST /git/commits` → `PATCH /git/refs/heads/{branch}`；
5. 推完重新拉树，逐文件比对 sha，输出「线上文件数 N / 不一致 [ ]」。

## 三、硬性纪律（每条都踩过坑）

1. **不要 `git clone` 整个仓库**：LOGIC 仓库有几十 MB 图片，iSH 上很慢。`--filter=blob:none --sparse` 也被用户打断过。用 Contents/Trees API 只传文本文件。
2. **不删线上文件**：`ORPHAN` 只在报告里列出，不自动删除。删文件要用户单独确认。
3. **推送前必须得到用户明确确认**（GLOBAL.md 第 9 条）：用户说「同步/更新仓库」= 授权本次推送；但涉及删除、改目录结构、改 README 结构时先问一句。
4. **一次 commit 推完所有改动**，commit message 说明改了什么（`sync minis skills: add X, refresh Y`）。
5. 推完必须校验 sha 一致，把 commit sha 报给用户。
6. 临时文件（脚本外的 json、对比用副本）用完删掉。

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
- [ ] 推送后 sha 校验全过
- [ ] 删除/改动结构的操作已获用户确认
