"""在组件干净检出中冻结安装，制成唯一归档并运行实包回归。"""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess

from npm_contract import NAME, SHA, TESTS, TOOLS, digest, members, parse, pattern, require, source, validate_component

PROJECT = Path("projects/abp-ng2-module")
LOCK = Path("yarn.lock")


def git(repo, *args):
    return subprocess.check_output(["git", "--no-replace-objects", "-C", repo, *args], timeout=180)


def blob(repo, commit, path):
    line = git(repo, "ls-tree", commit, "--", path)
    require(line.startswith(b"100644 blob "), f"需要 Git 普通文件 {path}")
    return git(repo, "cat-file", "blob", f"{commit}:{path}")


def event(head, env):
    require(env["GITHUB_SHA"] == head, "事件与实际检出不符")
    kind = env["GITHUB_EVENT_NAME"]
    data = parse(Path(env["GITHUB_EVENT_PATH"]).read_bytes())
    ref = env["GITHUB_REF"]
    print(f"event={kind} ref={ref} sha={head} checkout={head}")
    if kind == "pull_request":
        pr = data["pull_request"]
        require(ref == f"refs/pull/{data['number']}/merge" and pr["base"]["ref"] == "master", "PR 引用不符")
        print("pr_head=" + pattern(pr["head"]["sha"], SHA, "PR 来源"))
    else:
        require(ref == "refs/heads/master" and
                ((kind == "push" and data["after"] == head)
                 or (kind == "workflow_dispatch" and data["inputs"]["mode"] == "prepare")), "事件不符")


def run(*cmd, timeout=600, **kwargs):
    print("+", *cmd, flush=True)
    result = subprocess.run(cmd, timeout=timeout, **kwargs)
    print(cmd[0], "exit", result.returncode, flush=True)
    result.check_returncode()
    return result.stdout


def tools():
    chrome = os.environ["CHROME_BIN"]
    actual = {"node": run("node", "-v", stdout=-1, text=True).strip().removeprefix("v"),
              "npm": run("npm", "-v", stdout=-1, text=True).strip(),
              "yarn": run("yarn", "--no-default-rc", "--version", stdout=-1, text=True).strip(),
              "python": platform.python_version(),
              "image": os.getenv("ImageOS", platform.platform()) + " " + os.getenv("ImageVersion", "local"),
              "chrome": run(chrome, "--version", stdout=-1, text=True).split()[-1]}
    print(actual)
    for key in ("node", "npm", "yarn"):
        require(actual[key] == TOOLS[key], f"{key} 版本不符")
    return actual


def check_input(head):
    require(not git(".", "status", "--porcelain", "--untracked-files=all"), "需要干净检出")
    require(not any(Path(p).exists() for p in ("node_modules", "dist", ".angular", ".npmrc")), "需要空构建目录")
    for item in (LOCK, PROJECT / "package.json", Path("package.json")):
        require(blob(".", head, item) == item.read_bytes(), f"源码不符 {item}")
    workspace = parse(Path("package.json").read_bytes())
    require(workspace["private"] is True and workspace["name"] != NAME and
            "publish" not in json.dumps(workspace["scripts"]).lower(), "开发根未受保护")
    return digest(LOCK.read_bytes()), source(parse((PROJECT / "package.json").read_bytes()), subsequent=False)


def pack(directory, version):
    directory.mkdir()
    run("npm", "pack", "./dist/abp-ng2-module", "--ignore-scripts", "--pack-destination", directory)
    archive = directory / f"du-abp-abp-ng2-module-{version}.tgz"
    require(list(directory.iterdir()) == [archive] and not archive.is_symlink(), "归档不唯一或名称不符")
    return archive


def fixture(work, archive, major):
    app = shutil.copytree("tests/consumer", work / ("app" + major))
    data = parse((app / f"package-{major}.json").read_bytes())
    data["dependencies"][NAME] = "file:../tarballs/" + archive.name
    (app / "package.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main(work):
    head = git(".", "rev-parse", "HEAD").decode().strip()
    if os.getenv("GITHUB_ACTIONS"):
        event(head, os.environ)
    lock, version = check_input(head)
    print(f"HEAD={head} yarn.lock={lock} {NAME}@{version}")
    work.mkdir(mode=0o700)
    actual = tools()
    offline = ["--offline", "--network-concurrency", "1", "--child-concurrency", "1"] if os.getenv("YARN_OFFLINE") == "1" else []
    run("yarn", "--no-default-rc", "install", "--frozen-lockfile", "--non-interactive", *offline,
        "--cache-folder", os.getenv("YARN_CACHE_FOLDER", work / "cache"))
    require(digest(LOCK.read_bytes()) == lock, "安装改写原锁")
    for key, dep in {"angular": "@angular/core", "ngPackagr": "ng-packagr", "typescript": "typescript"}.items():
        actual[key] = parse((Path("node_modules") / dep / "package.json").read_bytes())["version"]
        require(actual[key] == TOOLS[key], f"{key} 版本不符")
    ng = "node_modules/.bin/ng"
    karma = [ng, "test", "abp-ng2-module", "--watch=false", "--karma-config=scripts/karma-isolated.cjs"]
    run(*karma)
    run(ng, "build", "abp-ng2-module", "--configuration", "production")
    archive = pack(work / "tarballs", version)
    raw = archive.read_bytes()
    installed = Path("node_modules") / NAME
    installed.mkdir(parents=True)
    for name, data in members(raw).items():
        path = installed / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
    run("node", "--test", "tests/package.test.mjs", env={**os.environ, "ADAPTER_TGZ": str(archive)})
    config = str(PROJECT / "tsconfig.package.json")
    run("node_modules/.bin/tsc", "-p", config, "--noEmit")
    run(*karma, "--include=abp-http-interceptor.package.ts", "--ts-config=" + config)
    for major in ("21", "22"):
        fixture(work, archive, major)
    require(digest(LOCK.read_bytes()) == lock and archive.read_bytes() == raw
            and list(archive.parent.iterdir()) == [archive] and not git(".", "diff", "HEAD"), "检查期间输入变化")
    report = {"schema": 1, "adapterSha": head, "lockSha256": lock, "tarSha256": digest(raw),
              "tools": actual, "tests": TESTS}
    receipt = (json.dumps(report, indent=2) + "\n").encode()
    validate_component(receipt, head, lock, digest(raw))
    (archive.parent / "component.json").write_bytes(receipt)
    print(receipt.decode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    main(parser.parse_args().work.resolve())
