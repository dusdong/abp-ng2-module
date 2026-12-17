"""仅供组件仓受保护的手动工作流调用。候选和许可均作为数据验证。"""
from datetime import datetime, timezone
from io import BytesIO
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile

from npm_check import PROJECT, blob, git, run, tools
from npm_contract import (ATTACHMENTS, CANDIDATE, ID, NAME, SHA, TARGET, TOOLS, digest,
                          fields, integrity, parse, pattern, require, source, validate_candidate,
                          validate_permit, version)

A = "dusdong/abp-ng2-module"
D = "dusdong/du.aspnetboilerplate"
FLOW = ".github/workflows/npm-release.yml"
ROOT = "docs/maintenance/npm"
FIRST = "670fca9c84ea370ed09962b5e1d6b59655f30062dd64dc376ad93718add463e6"
LIMIT = 4 * 1024 * 1024
ENV = os.environ


def summary(line):
    print(line, flush=True)
    with open(ENV["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
        print(line, file=out)


class Redirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 仅 Actions 归档下载可跳转到签名地址，不转发 API 身份。
        require(req.full_url.startswith(f"https://api.github.com/repos/{A}/actions/artifacts/")
                and req.full_url.endswith("/zip") and newurl.startswith("https://"), "意外重定向")
        return Request(newurl)


def read(url, *, actions=False):
    req = Request(url)
    if actions:
        req.add_unredirected_header("Authorization", "Bearer " + ENV["ACTIONS_READ"])
    with build_opener(Redirect).open(req, timeout=30) as response:
        data = response.read(LIMIT + 1)
        require(response.status == 200 and len(data) <= LIMIT, "下载状态或大小异常")
        return data


def api(repo, path):
    return parse(read(f"https://api.github.com/repos/{repo}{path}", actions=path.startswith("/actions/")))


def branch(repo, name):
    info = api(repo, "")
    require(info["full_name"] == repo and info["visibility"] == "public", "登记仓不符或不公开")
    ref = api(repo, "/branches/" + name)
    require(ref["name"] == name and ref["protected"] is True, f"{repo} 主线未保护")
    return pattern(ref["commit"]["sha"], SHA, "主线")


def dispatch(job, env):
    require(job in ("check", "stage") and env["GITHUB_JOB"] == job
            and env["GITHUB_EVENT_NAME"] == "workflow_dispatch" and env["GITHUB_REPOSITORY"] == A
            and env["GITHUB_WORKFLOW_REF"] == f"{A}/{FLOW}@refs/heads/master"
            and env["GITHUB_REF"] == "refs/heads/master" and env["GITHUB_REF_PROTECTED"] == "true"
            and env["RUNNER_ENVIRONMENT"] == "github-hosted", "运行环境或来源不符")
    head = pattern(env["GITHUB_SHA"], SHA, "事件 SHA")
    require(env["GITHUB_WORKFLOW_SHA"] == head == git(".", "rev-parse", "HEAD").decode().strip(),
            "工作流或实际检出 SHA 不符")
    event = parse(Path(env["GITHUB_EVENT_PATH"]).read_bytes())
    require(event["repository"]["full_name"] == A and event["repository"]["private"] is False,
            "非指定公开仓")
    inputs = event["inputs"]
    require(set(inputs) <= {"mode", "release_sha", "prepare_run_id"}, "未知输入")
    mode = pattern(inputs["mode"], "prepare|verify|stage", "模式")
    ref = pattern(inputs["release_sha"], SHA, "发行仓提交")
    prepare = inputs.get("prepare_run_id", "")
    if mode == "stage":
        pattern(prepare, ID, "prepare 运行")
        require(env["STAGE_ENABLED"] == "true" and env["GITHUB_RUN_ATTEMPT"] == "1", "未启用暂存或重跑")
    else:
        require(job == "check" and prepare == "", "禁止跨模式输入")
    for key in ("ACTIONS_ID_TOKEN_REQUEST_URL", "ACTIONS_ID_TOKEN_REQUEST_TOKEN"):
        require(bool(env.get(key)) == (job == "stage"), "OIDC 权限不符")
    return mode, ref, prepare, head


def clone(repo, path, name, expected):
    path.mkdir(exist_ok=True)
    require(not any(path.iterdir()), "需要空检出目录")
    url = f"https://github.com/{repo}.git"
    git(path, "clone", "--no-checkout", "--single-branch", "--branch", name, url, ".")
    require(git(path, "remote", "get-url", "origin").decode().strip() == url and
            git(path, "rev-parse", f"origin/{name}").decode().strip() == expected, "远端或主线在检出时变化")


def ancestor(path, commit, tip):
    require(git(path, "cat-file", "-t", commit) == b"commit\n", "对象不是提交")
    git(path, "merge-base", "--is-ancestor", commit, tip)


def link(path, commit):
    line = git(path, "ls-tree", commit, "--", "abp-ng2-module").decode()
    match = re.fullmatch(r"160000 commit ([0-9a-f]{40})\tabp-ng2-module\n", line)
    require(match, "gitlink 不符")
    return match[1]


def permit_files(path, p):
    current = blob(path, p, f"{ROOT}/current.json")
    v = parse(current)["version"]
    version(v)
    return {"current.json": current, **{k: blob(path, p, f"{ROOT}/{v}/{k}")
                                       for k in ATTACHMENTS | {"permit.json"}}}


def inputs(path, mode, ref, head, writing):
    master = branch(A, "master")
    main = branch(D, "main")
    clone(D, path, "main", main)
    ancestor(path, ref, main)
    p = ref if mode == "verify" else main
    records = permit_files(path, p) if writing or mode == "verify" else None
    r = pattern(parse(records["permit.json"])["releaseSha"], SHA, "R") if records else ref
    require(mode == "verify" or r == ref, "许可的 R 不符")
    ancestor(path, r, p)
    a = link(path, r)
    if records:
        require(link(path, p) == a, "P 的 gitlink 不符")
    if mode != "verify":
        require(a == head == master, "组件主线、运行或 gitlink 不符")
    adapter = path / "abp-ng2-module"
    clone(A, adapter, "master", master)
    ancestor(adapter, a, master)
    manifest = parse(blob(adapter, a, PROJECT / "package.json"))
    source(manifest)
    lock = digest(blob(adapter, a, "yarn.lock"))
    args = (r, a, lock, manifest)
    permit = validate_permit(records, *args) if records else None
    summary(f"{mode} workflow={head} R={r} A={a} lock={lock} main={main} "
            f"run=https://github.com/{A}/actions/runs/{ENV['GITHUB_RUN_ID']}")
    if records:
        summary(f"P={p} permit={digest(records['permit.json'])}")
    return args, permit, p


def batch(path, mode, args, p):
    r, a, lock, manifest = args
    adapter = path / "abp-ng2-module"
    for repo, commit in ((path, r), (adapter, a)):
        git(repo, "checkout", "--detach", commit)
        require(git(repo, "rev-parse", "HEAD").decode().strip() == commit, "检出不符")
    require(digest((adapter / "yarn.lock").read_bytes()) == lock and
            (adapter / PROJECT / "package.json").read_bytes() == blob(adapter, a, PROJECT / "package.json"),
            "检出文件与对象不符")
    tool = "eng/npm_batch.py"
    require(blob(path, r, tool) == (path / tool).read_bytes(), "发行工具不是 R 原件")
    if mode == "verify":
        print(tools())
        run("python3", "-B", tool, mode, p, path.parent / "verified", cwd=path, timeout=6000)
        return
    work, out = path.parent / "component", path.parent / "candidate"
    run("python3", "-B", "scripts/npm_check.py", work, cwd=adapter, timeout=2000)
    tgz = work / "tarballs" / f"du-abp-abp-ng2-module-{manifest['version']}.tgz"
    run("python3", "-B", tool, mode, r, tgz, out, cwd=path, timeout=4800)
    require(all(item.is_file() and not item.is_symlink() for item in out.iterdir()), "候选路径异常")
    files = {item.name: item.read_bytes() for item in out.iterdir()}
    validate_candidate(files, *args)
    require(tgz.read_bytes() == files["candidate.tgz"], "交接归档已变化")
    for key, raw in files.items():
        summary(f"{key} SHA-256={digest(raw)}")


def archive(data):
    files = {}
    with ZipFile(BytesIO(data)) as zipped:
        for item in zipped.infolist():
            mode = item.external_attr >> 16
            require(item.orig_filename == item.filename and item.filename in CANDIDATE - files.keys()
                    and stat.S_IFMT(mode) in (0, stat.S_IFREG) and item.file_size <= 2**20, "产物成员不符")
            files[item.filename] = zipped.read(item)
    require(files.keys() == CANDIDATE, "产物缺件")
    return files


def candidate(prepare, args):
    r, a, _, _ = args
    path = "/actions/runs/" + prepare
    run_info = api(A, path)
    attempt = pattern(str(run_info["run_attempt"]), ID, "尝试")
    expected = {"id": int(prepare), "path": FLOW, "event": "workflow_dispatch", "head_branch": "master",
                "head_sha": a, "status": "completed", "conclusion": "success", "display_title": "npm prepare " + r}
    require(all(run_info[key] == val for key, val in expected.items()), "prepare 身份或状态不符")
    repo_id = int(ENV["GITHUB_REPOSITORY_ID"])
    for field in ("repository", "head_repository"):
        require(run_info[field]["full_name"] == A and run_info[field]["id"] == repo_id, "非本仓运行")
    name = f"npm-candidate-{prepare}-{attempt}"
    listing = api(A, path + "/artifacts?name=" + name)
    require(listing["total_count"] == 1 and len(listing["artifacts"]) == 1, "未找到唯一产物")
    item = listing["artifacts"][0]
    artifact = pattern(str(item["id"]), ID, "产物")
    owner = item["workflow_run"]
    require(owner["id"] == int(prepare) and owner["head_sha"] == a and owner["head_branch"] == "master"
            and owner["repository_id"] == owner["head_repository_id"] == repo_id and item["name"] == name
            and item["expired"] is False and datetime.fromisoformat(item["expires_at"]) > datetime.now(timezone.utc),
            "产物过期或归属不符")
    raw = read(f"https://api.github.com/repos/{A}/actions/artifacts/{artifact}/zip", actions=True)
    require("sha256:" + digest(raw) == item["digest"], "Actions 摘要不符")
    files = archive(raw)
    index = validate_candidate(files, *args)
    summary(f"prepare={prepare}/{attempt} artifact={artifact} tar={index['sha256']} "
            f"index={digest(files['index.json'])} checks={digest(files['checks.json'])}")
    return files, {"prepareRunId": prepare, "prepareAttempt": attempt, "artifactId": artifact}, artifact + "-" + digest(raw)


def available(target):
    registry = TARGET["registry"]
    metadata = parse(read(registry + "@du-abp%2fabp-ng2-module"))
    versions = metadata["versions"]
    latest = metadata["dist-tags"]["latest"]
    require(metadata["name"] == NAME and metadata.get("access", "public") == "public"
            and isinstance(versions, dict) and "13.1.0" in versions and latest in versions
            and target not in versions and version(latest) >= (13, 1, 0), "包不存在、仅占位或目标已占用")
    for key, record in versions.items():
        require(isinstance(record, dict) and record.get("name") == NAME and record.get("version") == key,
                "公开版本身份不符")
        # npm 可能在正式首发后保留占位记录，仅从稳定版排序中排除该条。
        if key == "0.0.0-stage":
            require(record.get("stub") is True and record.get("_id") == NAME + "@" + key, "占位记录标识不符")
            continue
        require(record.get("stub", False) is False and version(key) < version(target),
                "公开版本异常或存在更高版本")
    dist = versions["13.1.0"]["dist"]
    url = registry + NAME + "/-/abp-ng2-module-13.1.0.tgz"
    require(dist["tarball"] == url, "首发地址不符")
    first = read(url)
    require(digest(first) == FIRST and integrity(first) == dist["integrity"], "首发归档不符")


def authorize(permit, files, identity, fingerprint, a, p):
    stage_id = pattern(ENV["GITHUB_RUN_ID"], ID, "暂存运行")
    require(ENV["EXPECTED_ARTIFACT"] == fingerprint and permit["stageRunId"] == stage_id
            and all(permit[k] == v for k, v in identity.items()), "许可或预检产物不符")
    for key, field in (("candidate.tgz", "tarSha256"), ("index.json", "indexSha256"), ("checks.json", "checksSha256")):
        require(digest(files[key]) == permit[field], f"{key} 与许可不符")
    reviews = api(A, f"/actions/runs/{stage_id}/approvals")
    require(any(review["state"] == "approved" and any(item["name"] == "npm-stage" for item in review["environments"])
                for review in reviews), "未取得 npm-stage 环境批准")
    require(branch(A, "master") == a and branch(D, "main") == p, "主线变化，停止暂存")
    status = api(A, f"/actions/runs/{stage_id}")
    require(status["status"] == "in_progress" and status["run_attempt"] == 1 and status["head_sha"] == a
            and status["display_title"] == "npm stage " + permit["releaseSha"], "运行已中断或身份不符")


def publish(work, raw, permit):
    work.mkdir(mode=0o700)
    (work / "candidate.tgz").write_bytes(raw)
    # 只将托管运行身份传给 CLI。独立 HOME、空配置和缓存，不继承读产物的令牌。
    env = {k: v for k, v in ENV.items() if k.startswith(("GITHUB_", "RUNNER_", "ACTIONS_ID_TOKEN_REQUEST_"))
           and k != "GITHUB_TOKEN"}
    env.update(PATH=ENV["PATH"], HOME=str(work), CI="true", npm_config_userconfig=os.devnull,
               npm_config_globalconfig=str(work / "empty-npmrc"), npm_config_cache=str(work / "cache"))
    for name in ("node", "npm"):
        value = subprocess.check_output([name, "--version"], cwd=work, env=env, text=True, timeout=15)
        require(value.strip().removeprefix("v") == TOOLS[name], "暂存工具版本不符")
    summary("将尝试一次暂存。中断或缺少有效回执时结果未知，禁止重试。")
    try:
        result = subprocess.run(["npm", "stage", "publish", "./candidate.tgz", "--registry=" + TARGET["registry"],
                                 "--access=public", "--tag=latest", "--ignore-scripts", "--fetch-retries=0", "--json"],
                                env=env, cwd=work, timeout=180, capture_output=True, check=True)
        output = parse(result.stdout)
        fields(output, {}, {NAME})
        receipt = output[NAME]
        require(receipt["name"] == NAME and receipt["version"] == permit["version"]
                and receipt["id"] == NAME + "@" + permit["version"] and receipt["size"] == len(raw)
                and receipt["integrity"] == permit["integrity"] == integrity(raw), "回执身份不符")
        sid = pattern(receipt["stageId"], "[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}", "暂存 ID")
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as error:
        summary(f"暂存结果未知（{type(error).__name__}），人工核查待审和公开状态，禁止重发。")
        raise SystemExit(1) from None
    summary(f"待审 {receipt['id']} stageId={sid} integrity={receipt['integrity']}")


def main(job):
    mode, ref, prepare, head = dispatch(job, ENV)
    path = Path(ENV["RUNNER_TEMP"]) / "release"
    args, permit, p = inputs(path, mode, ref, head, job == "stage")
    if mode != "stage":
        batch(path, mode, args, p)
        return
    files, identity, fingerprint = candidate(prepare, args)
    available(args[3]["version"])
    if job == "check":
        with open(ENV["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            print("artifact=" + fingerprint, file=out)
        return
    authorize(permit, files, identity, fingerprint, head, p)
    publish(path.parent / "submit", files["candidate.tgz"], permit)


if __name__ == "__main__":
    main(sys.argv[1])
