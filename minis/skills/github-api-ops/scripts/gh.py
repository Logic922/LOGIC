#!/usr/bin/env python3
"""GitHub 仓库操作小工具（iSH / REST API，无 git 依赖）。

用法:
  gh.py ls [path]                    列一层目录
  gh.py tree [prefix]                递归列文件
  gh.py cat <path>                   打印文件内容（可重定向）
  gh.py get <path> <outfile>         下载任意文件（二进制安全）
  gh.py sha <path>                   打印文件当前 blob sha
  gh.py put <local:remote>... -m msg [--dry-run]   多文件一次 commit
  gh.py rm <path>... -m msg [--dry-run]            删除文件
  gh.py log [path] [-n 10]           提交历史
  gh.py pages                        Pages 状态
  gh.py api <method> <api-path> [json]  直接透传（如 api GET /repos/x/y）

通用参数: --repo owner/name  --branch name
凭据: 环境变量 GITHUB_PAT；默认仓库 GH_REPO / GH_BRANCH。
"""
import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

TOKEN = os.environ.get("GITHUB_PAT", "")
DEFAULT_REPO = os.environ.get("GH_REPO") or "Logic922/LOGIC"
DEFAULT_BRANCH = os.environ.get("GH_BRANCH") or "main"
API = "https://api.github.com"


def die(msg):
    sys.stderr.write("错误: %s\n" % msg)
    sys.exit(1)


def call(method, path, body=None, raw=False, repo=None, branch=DEFAULT_BRANCH):
    if not TOKEN:
        die("环境变量 GITHUB_PAT 未设置")
    url = API + path
    headers = {
        "Authorization": "Bearer " + TOKEN,
        "Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json",
        "User-Agent": "minis-gh",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            content = r.read()
            return content if raw else (json.loads(content) if content else None)
    except urllib.error.HTTPError as e:
        detail = e.read()[:400].decode("utf-8", "replace")
        if e.code == 403 and "rate limit" in detail.lower():
            die("API 限流（403）。带 PAT 每小时 5000 次；稍后再试或减少请求数。")
        die("%s %s -> HTTP %d\n%s" % (method, path, e.code, detail))
    except urllib.error.URLError as e:
        die("网络不可达: %s（api.github.com 在国内可能抽风，重试一次）" % e.reason)


def contents_url(repo, path, ref):
    return "/repos/%s/contents/%s?ref=%s" % (repo, urllib.parse.quote(path), ref)


def cmd_ls(repo, branch, path=""):
    path = path.strip("/")
    items = call("GET", contents_url(repo, path, branch), repo=repo)
    if isinstance(items, dict):  # 是文件
        print("%-10s %8d  %s" % ("file", items["size"], items["path"]))
        return
    for it in sorted(items, key=lambda x: (x["type"] != "dir", x["name"])):
        tag = "dir " if it["type"] == "dir" else "file"
        print("%s %8s  %s" % (tag, it.get("size", "-"), it["path"]))


def cmd_tree(repo, branch, prefix=""):
    tree = call("GET", "/repos/%s/git/trees/%s?recursive=1" % (repo, branch), repo=repo)
    prefix = prefix.strip("/")
    n = 0
    for x in tree.get("tree", []):
        if x["type"] == "blob" and x["path"].startswith(prefix):
            print("%8d  %s" % (x.get("size", 0), x["path"]))
            n += 1
    print("--- %d 个文件" % n)


def cmd_cat(repo, branch, path):
    out = call("GET", contents_url(repo, path, branch), raw=True, repo=repo)
    sys.stdout.write(out.decode("utf-8", "replace"))


def cmd_get(repo, branch, path, outfile):
    data = call("GET", contents_url(repo, path, branch), raw=True, repo=repo)
    open(outfile, "wb").write(data)
    print("已保存 %s（%d 字节）" % (outfile, len(data)))


def cmd_sha(repo, branch, path):
    d = call("GET", contents_url(repo, path, branch), repo=repo)
    print(d["sha"] if isinstance(d, dict) else "(目录)")


def head_commit(repo, branch):
    return call("GET", "/repos/%s/git/ref/heads/%s" % (repo, branch), repo=repo)["object"]["sha"]


def cmd_put(repo, branch, pairs, message, dry):
    entries = []
    for local, remote in pairs:
        if not os.path.isfile(local):
            die("本地文件不存在: " + local)
        data = open(local, "rb").read()
        if dry:
            print("would put %s -> %s (%d B)" % (local, remote, len(data)))
            continue
        blob = call("POST", "/repos/%s/git/blobs" % repo,
                    {"content": base64.b64encode(data).decode(), "encoding": "base64"}, repo=repo)
        entries.append({"path": remote.strip("/"), "mode": "100644", "type": "blob", "sha": blob["sha"]})
    if dry:
        return
    commit_entries(repo, branch, entries, message)


def cmd_rm(repo, branch, paths, message, dry):
    entries = [{"path": p.strip("/"), "mode": "100644", "type": "blob", "sha": None} for p in paths]
    if dry:
        for p in paths:
            print("would delete " + p)
        return
    commit_entries(repo, branch, entries, message)


def commit_entries(repo, branch, entries, message):
    head = head_commit(repo, branch)
    tree = call("POST", "/repos/%s/git/trees" % repo, {"base_tree": head, "tree": entries}, repo=repo)
    commit = call("POST", "/repos/%s/git/commits" % repo,
                  {"message": message, "tree": tree["sha"], "parents": [head]}, repo=repo)
    call("PATCH", "/repos/%s/git/refs/heads/%s" % (repo, branch),
         {"sha": commit["sha"], "force": False}, repo=repo)
    print("COMMIT %s" % commit["sha"])
    print("https://github.com/%s/commit/%s" % (repo, commit["sha"]))


def cmd_log(repo, branch, path, n):
    q = "/repos/%s/commits?sha=%s&per_page=%d" % (repo, branch, n)
    if path:
        q += "&path=" + urllib.parse.quote(path.strip("/"))
    for c in call("GET", q, repo=repo):
        print("%s  %s  %s" % (c["sha"][:7], c["commit"]["author"]["date"][:16].replace("T", " "),
                              c["commit"]["message"].splitlines()[0]))


def cmd_pages(repo):
    d = call("GET", "/repos/%s/pages" % repo, repo=repo)
    print("地址: %s" % d.get("html_url"))
    print("来源: %s / %s" % (d.get("source", {}).get("branch"), d.get("source", {}).get("path")))
    b = call("GET", "/repos/%s/pages/builds/latest" % repo, repo=repo)
    print("最近构建: %s  %s" % (b.get("status"), b.get("updated_at")))


def main():
    args = sys.argv[1:]
    repo, branch = DEFAULT_REPO, DEFAULT_BRANCH
    dry, message, n = False, None, 10
    rest = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--repo":
            repo = args[i + 1]; i += 2
        elif a == "--branch":
            branch = args[i + 1]; i += 2
        elif a == "--dry-run":
            dry = True; i += 1
        elif a in ("-m", "--message"):
            message = args[i + 1]; i += 2
        elif a == "-n":
            n = int(args[i + 1]); i += 2
        else:
            rest.append(a); i += 1
    if not rest:
        die(__doc__)
    cmd, argv = rest[0], rest[1:]
    try:
        if cmd == "ls":
            cmd_ls(repo, branch, argv[0] if argv else "")
        elif cmd == "tree":
            cmd_tree(repo, branch, argv[0] if argv else "")
        elif cmd == "cat" and argv:
            cmd_cat(repo, branch, argv[0])
        elif cmd == "get" and len(argv) >= 2:
            cmd_get(repo, branch, argv[0], argv[1])
        elif cmd == "sha" and argv:
            cmd_sha(repo, branch, argv[0])
        elif cmd == "put" and argv:
            pairs = []
            for a in argv:
                if ":" not in a:
                    die("put 参数格式 local:remote，例如 a.html:school/a.html")
                local, remote = a.split(":", 1)
                pairs.append((local, remote))
            cmd_put(repo, branch, pairs, message or "update via gh.py", dry)
        elif cmd == "rm" and argv:
            cmd_rm(repo, branch, argv, message or "delete via gh.py", dry)
        elif cmd == "log":
            cmd_log(repo, branch, argv[0] if argv else None, n)
        elif cmd == "pages":
            cmd_pages(repo)
        elif cmd == "api" and len(argv) >= 2:
            body = json.loads(argv[2]) if len(argv) > 2 else None
            out = call(argv[0].upper(), argv[1], body, repo=repo)
            print(json.dumps(out, ensure_ascii=False, indent=2)[:8000] if out is not None else "")
        else:
            die(__doc__)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
