---
name: github-api-ops
version: 1.0.0
description: 在 iSH 里用 GitHub REST API 读写仓库：列目录、取文件、多文件一次 commit 上传、删除、看提交历史、查 Pages 状态。用于「把这个文件传到 github」「读仓库里的 xx」「更新仓库某文件」「删掉仓库里的 xx」「看最近的 commit」「仓库怎么访问快」等请求。
triggers: github操作,上传仓库,读仓库文件,gh api,commit
---

# GitHub 仓库操作（github-api-ops）

iSH 里没有靠谱的 git 大仓库能力（clone 慢、LFS 差），日常读写一律走 **REST API + 脚本**。

## 一、凭据与默认值

- `GITHUB_PAT`（环境变量，必需）。**绝不 echo、不写进命令行参数或提交内容**。
- 默认仓库 `GH_REPO`（未设则 `Logic922/LOGIC`），分支 `GH_BRANCH`（未设则 `main`）。
- 每次调用可 `--repo owner/name` / `--branch x` 覆盖。

## 二、脚本

```sh
G=/var/minis/skills/github-api-ops/scripts/gh.py
python3 $G ls school                 # 列目录（含 blob sha、大小）
python3 $G tree minis/               # 递归列前缀下的文件
python3 $G cat README.md              # 打印文件内容
python3 $G get school/homework.png /tmp/h.png   # 下载二进制
python3 $G put a.html:school/a.html b.js:school/b.js -m "update school"   # 多文件一次 commit
python3 $G rm school/old.html -m "remove old"    # 删除（tree 里 sha=null）
python3 $G log school/view.html -n 5  # 某文件的提交历史
python3 $G pages                     # Pages 构建状态与地址
python3 $G sha <path>                # 单文件当前 sha
```

`put` / `rm` 都有 `--dry-run`。`put` 会自动用 `base_tree = 当前 head 的 tree`，所以是**原子的一次 commit**，不是逐文件 PUT。

## 三、手工 API 速查（脚本覆盖不到时）

所有请求带：

```sh
-H "Authorization: Bearer $GITHUB_PAT"
-H "Accept: application/vnd.github+json"
-H "X-GitHub-Api-Version: 2022-11-28"
```

| 目的 | 请求 |
|---|---|
| 取文件字节（**省 33%，不走 base64**） | `GET /repos/{r}/contents/{p}?ref={b}`，Accept 改 `application/vnd.github.raw` |
| 单文件提交 | `PUT /repos/{r}/contents/{p}` body `{message, content(base64), sha(更新时必填)}` |
| 批量/原子提交 | `POST /git/blobs` → `POST /git/trees`（`base_tree`）→ `POST /git/commits` → `PATCH /git/refs/heads/{b}` |
| 提交历史 | `GET /repos/{r}/commits?path={p}&per_page=5` |
| 建 release | `POST /repos/{r}/releases` body `{tag_name, name, body, target_commitish}` |
| 触发 workflow | `POST /repos/{r}/actions/workflows/{id}/dispatches` body `{ref, inputs}` |

## 四、国内网络实测（2026-11 结论，iSH 内 curl）

| 路径 | 表现 |
|---|---|
| `api.github.com` 同域 raw | 241KB 冷下载 2.2s–17s，抖动大 |
| `raw.githubusercontent.com` | 25s 只下 131KB/521KB（基本不可用） |
| `cdn.jsdelivr.net/gh/owner/repo@<full-sha>` | 2.7s 全下完，**读公开文件优先用它**，按 sha 定址永久缓存 |
| `owner.github.io` Pages 同源 | ≈26KB/s，慢且缓存滞后 |

推论：
- **写**只能走 `api.github.com`（jsDelivr 只读），写前别做大文件往返。
- **读公开文件**优先 `https://cdn.jsdelivr.net/gh/{r}@{sha}/{p}`；jsDelivr 只认完整 40 位 sha，不接受短 sha；`@main` 有 12h 缓存滞后，**要新内容必须用 sha**。
- Pages 部署后偶有 curl 空响应，重试一次即可。

## 五、纪律

1. 未经用户明确确认，不 push、不 PUT、不 DELETE、不动 Pages/release（GLOBAL.md 第 9 条）。
2. 删除是破坏性操作：先 `ls` 确认路径存在，再执行；结果里如实报删了哪些文件。
3. 二进制内容不要用 `contents` API 的 base64 往返读（多 33% 流量 + 内存翻倍），用 `raw` 或 jsDelivr。
4. 大文件（>10MB）`contents` API 不适用，必须 `git/blobs`（上限 100MB）。
5. `contents` API 匿名限流 60 次/小时，带 PAT 5000 次/小时；循环里每文件打一次 API 前先想能不能合并成 tree 提交。
6. 推完报 commit sha；改线上内容后给用户可访问的 `https://github.com/.../commit/<sha>` 链接。

## 六、自查

- [ ] 没有把 token 写进任何命令回显、文件、提交
- [ ] 删除/覆写操作已获确认
- [ ] 多文件改动合并成一个 commit
- [ ] 推完校验（`gh.py cat` 或比对 blob sha）
- [ ] 临时下载文件已清理
