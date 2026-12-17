#!/usr/bin/env python3
"""Minis 配置同步：把 /var/minis 的技能库、人格文件与教学制作资源备份到 GitHub 仓库。

- 技能/人格 → 仓库 `minis/`
- 教学资源（`/var/minis/shared/教学资源/`）→ 仓库 `projects/学习资源/`（即个人主页展示的那份）

用法:
    python3 sync.py status [--with-logs] [--no-teach]   # 只看差异（按项目编号）
    python3 sync.py push   [--with-logs] [--no-teach] [--yes] [--only=1,2] [--dry-run]
                                                         # 提交差异；--only 只推 status 里对应序号的项目
                                                         # --dry-run 只打印不推送（测试用）
    python3 sync.py verify [--no-teach]                 # 只校验线上与本地 sha 是否一致
    python3 sync.py home   [--no-teach]                 # 只检查主页条目与教学资源的差集

凭据: 环境变量 GITHUB_PAT（必需）。仓库: MINIS_SYNC_REPO（默认 Logic922/LOGIC）、
MINIS_SYNC_BRANCH（默认 main）。不依赖 git 命令，blob sha 由 hashlib 计算。
"""
import base64
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request

SKILLS = "/var/minis/skills"
MEM = "/var/minis/memory"
TEACH = "/var/minis/shared/教学资源"
TEACH_PREFIX = "projects/学习资源/"
SYNC_PREFIXES = ("minis/", TEACH_PREFIX)
# 教学资源里不该上线上站点的东西
TEACH_SKIP_EXT = (".pyc", ".tmp", ".bak", ".log", ".swp", ".db", ".sqlite", "~")
# 教学资源整科不上传的顶层目录（当前无）
TEACH_EXCLUDE_TOP = ()
# 用户要求（2026-12-06）：英语只上传「课文背诵」(重点背诵) 这棵子树，生词表/词典/默写单留在本地
TEACH_WHITELIST_TOP = {"英语": ("重点背诵",)}
REPO = os.environ.get("MINIS_SYNC_REPO") or "Logic922/LOGIC"
BRANCH = os.environ.get("MINIS_SYNC_BRANCH") or "main"
TOKEN = os.environ.get("GITHUB_PAT", "")
# 用户标记为「不同步」的路径（仓库路径或前缀，一行一条，# 注释）。命中的文件
# 不再出现在 status / verify / home 里，也不会被 push。
SKIP_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skip.txt")


def load_skip():
    if not os.path.exists(SKIP_FILE):
        return []
    out = []
    for line in open(SKIP_FILE, encoding="utf-8"):
        line = line.split("#", 1)[0].strip()
        if line:
            out.append(line.rstrip("/"))
    return out


def is_skipped(path, skips):
    return any(path == s or path.startswith(s + "/") for s in skips)

README_HEAD = """# Minis 助手配置备份（iOS）

Minis（iOS 上的 AI 助手，内置 iSH / Alpine Linux 环境）所用的人格、全局提示词与技能库备份。

## 目录结构

```
minis/
├── GLOBAL.md          # 全局提示词（硬性指令：思考纪律、编辑纪律、LaTeX 排版、检索偏好等）
├── SOUL.md            # 人格文件（猫娘人格：语气、习性、底线）
├── SOUL.icon.png      # 人格图标
├── README.md          # 本文件（技能清单，由 minis-github-sync 脚本维护）
└── skills/            # 技能库，每个子目录含 SKILL.md 及可选 scripts/ references/ assets/
```

## 技能清单

| 技能 | 用途 |
|---|---|
"""

README_TAIL = """
## 使用

把 `skills/*` 放进 Minis 的 `/var/minis/skills/`，`GLOBAL.md`、`SOUL.md` 放进 `/var/minis/memory/`
（或在 Minis 设置 → Soul 里直接编辑）。技能在被需要时由 `SKILL.md` 加载。
"""


# ---------- GitHub API ----------
def api(path, method="GET", body=None, raw=False):
    if not TOKEN:
        sys.exit("ERROR: 环境变量 GITHUB_PAT 未设置")
    req = urllib.request.Request(
        "https://api.github.com" + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": "Bearer " + TOKEN,
            "Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json",
            "User-Agent": "minis-sync",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        sys.exit("GitHub API %s %s -> %s: %s" % (method, path, e.code, e.read()[:300].decode("utf-8", "replace")))
    if raw:
        return data
    return json.loads(data.decode())


def blob_sha(data: bytes) -> str:
    """与 git hash-object 相同的 blob sha。"""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


# ---------- 本地收集 ----------
def read_front_matter(path):
    txt = open(path, "rb").read().decode("utf-8", "replace")
    m = re.match(r"---\s*\n(.*?)\n---", txt, re.S)
    fm = {}
    if not m:
        return fm
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip().strip('"\'')
    return fm


def collect_local(with_logs=False, with_teach=True):
    files = {}
    for root, _dirs, names in os.walk(SKILLS):
        for n in names:
            if n.startswith(".") or n.endswith(".pyc"):
                continue
            p = os.path.join(root, n)
            files["minis/skills/" + os.path.relpath(p, SKILLS)] = p
    for n in ("GLOBAL.md", "SOUL.md", "SOUL.icon.png"):
        p = os.path.join(MEM, n)
        if os.path.exists(p):
            files["minis/" + n] = p
    if with_logs:
        for n in sorted(os.listdir(MEM)):
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.md", n):
                files["minis/logs/" + n] = os.path.join(MEM, n)
    if with_teach and os.path.isdir(TEACH):
        for root, dirs, names in os.walk(TEACH):
            rel = os.path.relpath(root, TEACH)
            parts = [] if rel == "." else rel.split(os.sep)
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            if parts and parts[0] in TEACH_EXCLUDE_TOP:
                dirs[:] = []
                continue
            allow = TEACH_WHITELIST_TOP.get(parts[0]) if parts else None
            if allow is not None:
                if len(parts) == 1:
                    dirs[:] = [d for d in dirs if d in allow]
                elif parts[1] not in allow:
                    dirs[:] = []
                    continue
            for n in names:
                if n.startswith(".") or n.endswith(TEACH_SKIP_EXT):
                    continue
                p = os.path.join(root, n)
                files[TEACH_PREFIX + os.path.relpath(p, TEACH)] = p
    return files


def local_skill_names():
    if not os.path.isdir(SKILLS):
        return []
    return sorted(d for d in os.listdir(SKILLS) if os.path.isfile(os.path.join(SKILLS, d, "SKILL.md")))


def skill_one_liner(name):
    fm = read_front_matter(os.path.join(SKILLS, name, "SKILL.md"))
    desc = fm.get("description", "").strip()
    if not desc:
        return ""
    desc = re.sub(r"\s+", " ", desc)
    # 优先取「用于…」之前的主句；过长则截断
    head = re.split(r"用于|当用户|Use when|This skill should be used", desc)[0].strip(" ，,")
    head = head or desc
    head = re.split(r"。", head)[0]
    if len(head) > 70:
        cut = max(head.rfind(c, 0, 70) for c in "，、；,;、（(")
        head = head[:cut] if cut >= 24 else head[:69].rstrip("，,、 ")
        head = head.rstrip("，,、；;（(") + "…"
    return head.replace("|", "\\|")


def build_readme(remote_text):
    """在保留已有手写描述的前提下，同步技能增删。"""
    if not remote_text:
        remote_text = README_HEAD + "".join(
            "| `%s` | %s |\n" % (n, skill_one_liner(n)) for n in local_skill_names()) + README_TAIL
        return remote_text
    names = local_skill_names()
    lines = remote_text.splitlines(True)
    out, seen = [], set()
    for line in lines:
        m = re.match(r"\|\s*`([^`]+)`\s*\|", line)
        if not m:
            out.append(line)
            continue
        name = m.group(1)
        if name in names:
            seen.add(name)
            out.append(line if "（已移除）" not in line else line.replace("（已移除）", ""))
        else:
            if "（已移除）" in line:
                out.append(line)
            else:
                out.append(line.rstrip("\n").rstrip() + " （已移除）\n")
    missing = [n for n in names if n not in seen]
    if missing:
        idx = None
        for i, line in enumerate(out):
            if line.startswith("| `") and i + 1 < len(out) and not out[i + 1].startswith("|"):
                idx = i + 1
                break
        if idx is None:
            for i, line in enumerate(out):
                if line.startswith("## 使用"):
                    idx = i
                    break
        if idx is None:
            idx = len(out)
        rows = ["| `%s` | %s |\n" % (n, skill_one_liner(n)) for n in missing]
        out[idx:idx] = rows
    return "".join(out)


# ---------- 差异 ----------
def remote_map():
    tree = api("/repos/%s/git/trees/%s?recursive=1" % (REPO, BRANCH))
    return {x["path"]: x["sha"] for x in tree.get("tree", [])
            if x["type"] == "blob" and x["path"].startswith(SYNC_PREFIXES)}


def diff_files(with_logs=False, with_teach=True):
    remote = remote_map()
    local = collect_local(with_logs, with_teach)
    remote.pop("minis/README.md", None)  # README 单独处理
    new, changed = [], []
    for path, p in sorted(local.items()):
        data = open(p, "rb").read()
        sha = blob_sha(data)
        if path not in remote:
            new.append((path, p))
        elif remote[path] != sha:
            changed.append((path, p))
    orphan = sorted(set(remote) - set(local))
    skips = load_skip()
    if skips:
        new = [x for x in new if not is_skipped(x[0], skips)]
        changed = [x for x in changed if not is_skipped(x[0], skips)]
        orphan = [p for p in orphan if not is_skipped(p, skips)]
    return new, changed, orphan


def readme_change(with_logs=False):
    try:
        cur = api("/repos/%s/contents/minis/README.md?ref=%s" % (REPO, BRANCH), raw=True).decode("utf-8", "replace")
    except SystemExit:
        cur = ""
    new = build_readme(cur)
    changed = new != cur
    return changed, new


# ---------- 主页条目检查（同步后要保证主页 DB 与仓库资源一致） ----------
HOME_INDEX = "/var/minis/mounts/HTML5builder/logicmokou/index.html"


def home_entries():
    """主页 DB 里所有 projects/学习资源/ 的 u 路径；没有主页文件时返回 None。"""
    if not os.path.exists(HOME_INDEX):
        return None
    txt = open(HOME_INDEX, encoding="utf-8").read()
    return set(re.findall(r"u:'(projects/学习资源/[^']+)'", txt))


def _dir_size(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def home_resources(with_teach=True):
    """教学资源里「给人看的页面」：{仓库路径: 字节数}。目录页按整目录合计，独立页按文件。"""
    out = {}
    if not with_teach or not os.path.isdir(TEACH):
        return out
    for root, dirs, files in os.walk(TEACH):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        rel = os.path.relpath(root, TEACH)
        parts = [] if rel == "." else rel.split(os.sep)
        if parts and parts[0] in TEACH_EXCLUDE_TOP:
            dirs[:] = []
            continue
        allow = TEACH_WHITELIST_TOP.get(parts[0]) if parts else None
        if allow is not None:
            if len(parts) == 1:
                dirs[:] = [d for d in dirs if d in allow]
            elif parts[1] not in allow:
                dirs[:] = []
                continue
        for n in files:
            if not n.lower().endswith((".html", ".htm", ".pdf")) or n == "test.html":
                continue
            local = os.path.join(root, n)
            size = _dir_size(root) if n == "index.html" else os.path.getsize(local)
            out[TEACH_PREFIX + os.path.relpath(local, TEACH).replace(os.sep, "/")] = size
    return out


def _size_text(n):
    if n >= 1024 * 1024:
        return "%.1fM" % (n / 1048576.0)
    return "%dK" % max(1, round(n / 1024.0))


def report_home(with_teach=True):
    """报告主页条目与教学资源的差集。只提示，不改文件。"""
    entries = home_entries()
    if entries is None:
        print("[主页] 未找到 %s，跳过条目检查" % HOME_INDEX)
        return
    res = home_resources(with_teach)
    skips = load_skip()
    if skips:
        res = {p: v for p, v in res.items() if not is_skipped(p, skips)}
    missing = sorted(p for p in res if p not in entries)
    stale = sorted(p for p in entries if p not in res)
    if not res:
        print("[主页] 教学资源未参与本次检查")
    if missing:
        print("[主页] 未列出的资源 %d 个：" % len(missing))
        for p in missing:
            print("  %-8s %s" % (_size_text(res[p]), p))
    if stale:
        print("[主页] 主页有、资源里没有（失效条目）%d 个：" % len(stale))
        for p in stale:
            print("  " + p)
    if missing or stale:
        print("[主页] 更新 %s 的 DB 条目后再推 index.html（大小按目录总量，不按单个 html）" % HOME_INDEX)
    elif res:
        print("[主页] 学习资源条目与仓库一致（%d 个）" % len(res))


def project_of(path):
    """把仓库路径归到「同步项」：一个技能 / 一个教学资源项目 / 一份配置文件。"""
    if path.startswith("minis/skills/"):
        parts = path.split("/")
        if len(parts) > 3:
            return ("技能", "minis/skills/" + parts[2])
    if path == "minis/README.md":
        return ("说明", path)
    if path.startswith("minis/"):
        return ("配置", path)
    if path.startswith(TEACH_PREFIX):
        parts = path[len(TEACH_PREFIX):].split("/")
        # 与 index.html 同目录的附属文件（js/css/图片）算同一个资源项目
        if len(parts) > 1 and os.path.isfile(os.path.join(TEACH, *parts[:-1], "index.html")):
            return ("教学资源", TEACH_PREFIX + "/".join(parts[:-1]))
        return ("教学资源", path)
    return ("其他", path)


def group_diff(new, changed, rchg):
    """按项目分组并按序号排序；序号即用户勾选/push --only 用的编号。"""
    groups = {}
    for p, _ in new:
        groups.setdefault(project_of(p), {"new": [], "changed": [], "readme": False})["new"].append(p)
    for p, _ in changed:
        groups.setdefault(project_of(p), {"new": [], "changed": [], "readme": False})["changed"].append(p)
    if rchg:
        groups.setdefault(project_of("minis/README.md"), {"new": [], "changed": [], "readme": False})["readme"] = True
    out = []
    for kind, key in sorted(groups, key=lambda k: (k[0] != "技能", k[1])):
        g = groups[(kind, key)]
        out.append({"kind": kind, "key": key, "new": sorted(g["new"]),
                    "changed": sorted(g["changed"]), "readme": g["readme"]})
    return out


def group_size(g):
    total = 0
    for p in g["new"] + g["changed"]:
        lp = collect_local_path(p)
        try:
            total += os.path.getsize(lp) if lp else 0
        except OSError:
            pass
    return total


def collect_local_path(path):
    if path.startswith("minis/skills/"):
        return os.path.join(SKILLS, path[len("minis/skills/"):])
    if path.startswith("minis/logs/"):
        return None
    if path.startswith("minis/"):
        return os.path.join(MEM, path[len("minis/"):])
    if path.startswith(TEACH_PREFIX):
        return os.path.join(TEACH, path[len(TEACH_PREFIX):])
    return None


def print_groups(groups, home=TEACH_PREFIX):
    for i, g in enumerate(groups, 1):
        n = len(g["new"]) + len(g["changed"]) + (1 if g["readme"] else 0)
        size = group_size(g)
        print("[%d] %s  %s  （%d 文件：新增 %d / 修改 %d%s%s）" % (
            i, g["kind"], g["key"].replace(home, "") if g["kind"] == "教学资源" and g["key"].startswith(home) else g["key"],
            n, len(g["new"]), len(g["changed"]) + (1 if g["readme"] else 0),
            "，" + _size_text(size) if size else "", ""))
        for p in g["new"]:
            print("      NEW   " + p[len(g["key"]) + 1:] if p.startswith(g["key"] + "/") else "      NEW   " + p)
        for p in g["changed"]:
            print("      DIFF  " + p[len(g["key"]) + 1:] if p.startswith(g["key"] + "/") else "      DIFF  " + p)
        if g["readme"]:
            print("      DIFF  README.md")


def cmd_status(with_logs=False, with_teach=True, prune_prefixes=()):
    new, changed, orphan = diff_files(with_logs, with_teach)
    rchg, _ = readme_change(with_logs)
    groups = group_diff(new, changed, rchg)
    print_groups(groups)
    for p in orphan:
        tag = "ORPHAN(将删除) " if any(p.startswith(x) for x in prune_prefixes) else "ORPHAN(线上独有,不删) "
        print(tag + p)
    total = len(new) + len(changed) + (1 if rchg else 0)
    print("--- 待同步 %d 项 / %d 个文件（新增 %d / 修改 %d / 线上独有 %d）%s%s" % (
        len(groups), total, len(new), len(changed), len(orphan), "" if with_logs else "；每日日志未包含(--with-logs 可加)",
        "" if with_teach else "；教学资源未包含"))
    skips = load_skip()
    if skips:
        print("（不同步清单 %d 条已忽略：%s）" % (len(skips), ", ".join(skips)))
    if with_teach:
        report_home(with_teach)
    return total


def cmd_push(with_logs=False, assume_yes=False, with_teach=True, prune_prefixes=(), only=None, dry_run=False):
    new, changed, orphan = diff_files(with_logs, with_teach)
    pruned = sorted(p for p in orphan if any(p.startswith(x) for x in prune_prefixes))
    rchg, readme_text = readme_change(with_logs)
    groups = group_diff(new, changed, rchg)
    if only:
        bad = [i for i in only if i < 1 or i > len(groups)]
        if bad:
            sys.exit("--only 序号超出范围（1..%d）：%s" % (len(groups), bad))
        picked = [groups[i - 1] for i in only]
        new = [(p, collect_local_path(p)) for g in picked for p in g["new"]]
        changed = [(p, collect_local_path(p)) for g in picked for p in g["changed"]]
        rchg = any(g["readme"] for g in picked)
        left = [(i, g) for i, g in enumerate(groups, 1) if i not in only]
        if left:
            print("未选中（留在本地）：" + "；".join("[%d] %s %s" % (i, g["kind"], g["key"]) for i, g in left))
    items = new + changed
    if not items and not rchg and not pruned:
        print("无差异，无需推送。")
        return
    print("将推送 %d 个文件：%s" % (len(items) + (1 if rchg else 0),
                                ", ".join([p for p, _ in items] + (["minis/README.md"] if rchg else []))))
    if pruned:
        print("将删除线上 %d 个文件：%s" % (len(pruned), ", ".join(pruned)))
    rest = [p for p in orphan if p not in pruned]
    if rest:
        print("注意：其余线上独有（不会删除）：" + ", ".join(rest))
    if dry_run:
        print("[dry-run] 未推送。")
        return
    if not assume_yes and sys.stdin.isatty():
        if input("确认推送? [y/N] ").strip().lower() not in ("y", "yes"):
            print("已取消。")
            return

    head = api("/repos/%s/git/ref/heads/%s" % (REPO, BRANCH))["object"]["sha"]
    entries = []
    payloads = [(p, open(lp, "rb").read()) for p, lp in items]
    if rchg:
        payloads.append(("minis/README.md", readme_text.encode()))
    for path, data in payloads:
        blob = api("/repos/%s/git/blobs" % REPO, "POST",
                   {"content": base64.b64encode(data).decode(), "encoding": "base64"})
        entries.append({"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"]})
    for path in pruned:
        entries.append({"path": path, "mode": "100644", "type": "blob", "sha": None})
    tree = api("/repos/%s/git/trees" % REPO, "POST", {"base_tree": head, "tree": entries})
    msg = "sync minis: %d file(s) (%s)" % (
        len(entries), ", ".join(sorted({p.split("/")[2] if p.startswith("minis/skills/") else p.split("/")[1]
                                       for p, _ in payloads}))[:200])
    if pruned:
        msg += " [prune %d]" % len(pruned)
    commit = api("/repos/%s/git/commits" % REPO, "POST",
                 {"message": msg, "tree": tree["sha"], "parents": [head]})
    api("/repos/%s/git/refs/heads/%s" % (REPO, BRANCH), "PATCH",
        {"sha": commit["sha"], "force": False})
    print("COMMIT " + commit["sha"])
    if with_teach:
        report_home(with_teach)
    verify(quiet=True)


def verify(quiet=False, with_teach=True):
    remote = remote_map()
    local = collect_local(False, with_teach)
    skips = load_skip()
    bad = []
    for path, p in local.items():
        if path.startswith("minis/README.md") or is_skipped(path, skips):
            continue
        if remote.get(path) != blob_sha(open(p, "rb").read()):
            bad.append(path)
    if "minis/README.md" not in remote:
        bad.append("minis/README.md")
    print("校验：线上 minis + 教学资源文件 %d 个，与本地不一致：%s" % (len(remote), bad if bad else "无"))
    return not bad


def cmd_skip(args):
    skips = load_skip()
    if not args or args[0] == "list":
        print("不同步清单（%d）：" % len(skips))
        for s in skips:
            print("  " + s)
        return
    op, rest = args[0], args[1:]
    if op in ("add", "rm", "remove"):
        if not rest:
            sys.exit("用法: sync.py skip %s <仓库路径或前缀>" % op)
        for p in rest:
            p = p.strip().rstrip("/")
            if not p:
                continue
            if op == "add":
                if p not in skips:
                    skips.append(p)
            else:
                skips = [s for s in skips if s != p]
        with open(SKIP_FILE, "w", encoding="utf-8") as f:
            f.write("# 不同步清单：仓库路径或前缀，一行一条；命中的文件不出现在 status/push/verify/home\n")
            for s in skips:
                f.write(s + "\n")
        print("不同步清单（%d）：" % len(skips))
        for s in skips:
            print("  " + s)
    else:
        sys.exit("用法: sync.py skip [list|add <路径>|rm <路径>]")


def main():
    args = sys.argv[1:]
    cmds = [a for a in args if not a.startswith("--")]
    flags = {a for a in args if a.startswith("--")}
    cmd = cmds[0] if cmds else "status"
    with_logs = "--with-logs" in flags
    with_teach = "--no-teach" not in flags
    prune = tuple(a.split("=", 1)[1] for a in args if a.startswith("--prune-prefix="))
    only = []
    for a in args:
        if a.startswith("--only="):
            try:
                only = [int(x) for x in a.split("=", 1)[1].split(",") if x.strip()]
            except ValueError:
                sys.exit("--only 需要逗号分隔的序号，如 --only=1,2")
    dry_run = "--dry-run" in flags
    if cmd == "status":
        cmd_status(with_logs, with_teach, prune)
    elif cmd == "push":
        cmd_push(with_logs, "--yes" in flags, with_teach, prune, only, dry_run)
    elif cmd == "verify":
        sys.exit(0 if verify(False, with_teach) else 1)
    elif cmd == "skip":
        cmd_skip(cmds[1:])
    elif cmd == "home":
        report_home(with_teach)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
