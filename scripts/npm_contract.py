"""组件与发行仓共享的只读数据契约。此处不执行任何仓库命令。"""
from base64 import b64encode
from datetime import date
from hashlib import sha256, sha512
from io import BytesIO
import json
import re
import tarfile

NAME = "@du-abp/abp-ng2-module"
TARGET = {"registry": "https://registry.npmjs.org/", "access": "public", "tag": "latest"}
TOOLS = {"node": "24.22.3", "npm": "11.21.2", "yarn": "1.22.22", "angular": "21.2.4",
         "typescript": "5.9.3", "ngPackagr": "21.2.0"}
TESTS = dict.fromkeys(("karma", "production", "archive", "types", "interceptor"), "passed")
CANDIDATE = {"candidate.tgz", "index.json", "checks.json"}
ATTACHMENTS = {"index.json", "checks.json", "acceptance.json"}
SHA = "[0-9a-f]{40}"
HASH = "[0-9a-f]{64}"
ID = "[1-9][0-9]*"
VERSION = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def pattern(value, expression, field):
    require(isinstance(value, str) and re.fullmatch(expression, value), f"{field} 格式不符")
    return value


def version(value):
    return tuple(map(int, pattern(value, VERSION, "版本").split(".")))


def parse(raw):
    def unique(items):
        result = {}
        for key, value in items:
            require(key not in result, "JSON 重复字段")
            result[key] = value
        return result

    def invalid(_):
        raise ValueError("非法 JSON 数值")

    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid)


def digest(raw):
    return sha256(raw).hexdigest()


def integrity(raw):
    return "sha512-" + b64encode(sha512(raw).digest()).decode()


def fields(obj, expected, extra=()):
    require(isinstance(obj, dict) and obj.keys() == set(expected).union(extra),
            f"字段集合不符，期望 {sorted(set(expected).union(extra))}")
    for key, value in expected.items():
        require(type(obj[key]) is type(value) and obj[key] == value, f"{key} 不符")


def source(manifest, *, subsequent=True):
    require(isinstance(manifest, dict), "生产清单格式错误")
    v = version(manifest.get("version"))
    require(v[0] == 13 and (v > (13, 1, 0) or (not subsequent and v == (13, 1, 0))), "版本越界")
    peers = {"@angular/common": "^21.2.4 || ^22.0.0", "@angular/core": "^21.2.4 || ^22.0.0",
             "rxjs": "^7.8.2"}
    fields(manifest, {"name": NAME, "license": "MIT", "publishConfig": TARGET,
                      "repository": {"type": "git", "url": "git+https://github.com/dusdong/abp-ng2-module.git"},
                      "peerDependencies": peers, "dependencies": {"tslib": "^2.8.1"}},
           {"version", "author", "description", "bugs", "keywords"})
    return manifest["version"]


def component(report, adapter, lock, tar):
    fields(report, {"schema": 1, "adapterSha": pattern(adapter, SHA, "A"),
                    "lockSha256": pattern(lock, HASH, "原锁"), "tarSha256": pattern(tar, HASH, "归档"),
                    "tests": TESTS}, {"tools"})
    tools = report["tools"]
    fields(tools, TOOLS, {"image", "chrome", "python"})
    pattern(tools["image"], r".*\S.*", "镜像")
    pattern(tools["chrome"], r"[0-9]+(?:\.[0-9]+){3}", "Chrome")
    require(version(tools["python"]) >= (3, 11, 0), "需要 Python 3.11+")
    return report


def validate_component(raw, adapter, lock, tar):
    return component(parse(raw), adapter, lock, tar)


def members(data):
    """仅在内存读取六个普通文件，不按待验路径解压。"""
    result = {}
    try:
        with tarfile.open(fileobj=BytesIO(data), mode="r:gz") as archive:
            for item in archive:
                require(item.type in (tarfile.REGTYPE, tarfile.AREGTYPE) and not item.linkname
                        and 0 < item.size <= 2**20 and len(result) < 6, "归档成员类型、大小或数量不符")
                name = pattern(item.name, r"package/(?:[\w-]+/)?[\w-][\w.-]*", "包路径")[8:]
                require(name not in result, "归档成员重复")
                result[name] = archive.extractfile(item).read()
    except (tarfile.TarError, OSError, EOFError) as error:
        raise ValueError("归档读取失败") from error
    require(len(result) == 6 and "package.json" in result, "缺少生产文件")
    return result


def inspect_index(index, manifest, release, adapter, lock):
    source(manifest)
    provenance = {"releaseCommit": pattern(release, SHA, "R"), "adapterCommit": pattern(adapter, SHA, "A"),
                  "yarnLockSha256": pattern(lock, HASH, "原锁")}
    fields(index, {"source": "fixed-commit", "provenance": provenance, "archive": "candidate.tgz",
                   "upstream": "abp-ng2-module@13.0.0", "target": TARGET},
           {"manifest", "files", "sha256", "integrity", "size"})
    require(type(index["size"]) is int and 0 < index["size"] <= 2**20, "归档大小不符")
    pattern(index["sha256"], HASH, "归档")
    pattern(index["integrity"], r"sha512-[A-Za-z0-9+/]{85}[AQgw]==", "SRI")
    pkg = index["manifest"]
    fields(pkg, {**manifest, "sideEffects": False}, {"module", "typings", "exports"})
    js = pattern(pkg["module"], r"fesm2022/[\w.-]+\.mjs", "module")
    types = pattern(pkg["typings"], r"types/[\w.-]+\.d\.ts", "typings")
    fields(pkg["exports"], {".": {"types": "./" + types, "default": "./" + js},
                            "./package.json": {"default": "./package.json"}})
    fields(index["files"], {}, {"README.md", "LICENSE", "package.json", js, js + ".map", types})
    for name, item in index["files"].items():
        pattern(item, HASH, name)


def records(files, release, adapter, lock, manifest):
    index = parse(files["index.json"])
    inspect_index(index, manifest, release, adapter, lock)
    canonical = (json.dumps(index, indent=2, sort_keys=True) + "\n").encode()
    require(files["index.json"] == canonical, "冻结清单不符合原始格式")
    binding = {"schema": 1, "releaseSha": release, "adapterSha": adapter,
               "tarSha256": index["sha256"], "indexSha256": digest(canonical)}
    checks = parse(files["checks.json"])
    fields(checks, binding, {"component", "matrix"})
    component(checks["component"], adapter, lock, index["sha256"])
    pending = {(a, m) for a in ("21.2.4", "22.0.0", "22.3.3") for m in ("direct", "alias")}
    require(isinstance(checks["matrix"], list), "消费矩阵无效")
    for group in checks["matrix"]:
        fields(group, {"result": "passed"}, {"angular", "mode", "lockSha256"})
        pattern(group["lockSha256"], HASH, "消费锁")
        pair = (group["angular"], group["mode"])
        require(all(isinstance(s, str) for s in pair) and pair in pending, "消费组合错误或重复")
        pending.remove(pair)
    require(not pending, "消费矩阵不完整")
    return index, binding


def validate_candidate(files, release, adapter, lock, manifest):
    require(files.keys() == CANDIDATE, "候选文件集合不符")
    index, _ = records(files, release, adapter, lock, manifest)
    raw = files["candidate.tgz"]
    require(len(raw) == index["size"] and digest(raw) == index["sha256"]
            and integrity(raw) == index["integrity"], "归档大小或摘要不符")
    contents = members(raw)
    require({k: digest(v) for k, v in contents.items()} == index["files"], "包内文件摘要不符")
    require(parse(contents["package.json"]) == index["manifest"], "实包清单不符")
    return index


def validate_permit(files, release, adapter, lock, manifest):
    require(files.keys() == ATTACHMENTS | {"current.json", "permit.json"}, "许可文件集合不符")
    index, binding = records(files, release, adapter, lock, manifest)
    fields(parse(files["current.json"]), {"schema": 1, "version": manifest["version"],
                                         "permitSha256": digest(files["permit.json"])})
    permit = parse(files["permit.json"])
    ids = {"prepareRunId", "prepareAttempt", "artifactId", "stageRunId"}
    fields(permit, {**binding, **TARGET, "name": NAME, "version": manifest["version"], "lockSha256": lock,
                    "integrity": index["integrity"], "checksSha256": digest(files["checks.json"]),
                    "acceptanceSha256": digest(files["acceptance.json"]), "pendingReview": "clear"}, ids)
    for key in ids:
        pattern(permit[key], ID, key)
    require(permit["stageRunId"] != permit["prepareRunId"], "运行 ID 重复")
    acceptance = parse(files["acceptance.json"])
    fields(acceptance, binding, {"applications", "firstFailure", "limitations", "reviewedOn"})
    for k in ("firstFailure", "limitations"):
        pattern(acceptance[k], r".*\S.*", k)
    date.fromisoformat(pattern(acceptance["reviewedOn"], r"[0-9]{4}-[0-9]{2}-[0-9]{2}", "日期"))
    apps = acceptance["applications"]
    require(isinstance(apps, list) and len(apps) == 2, "缺少代表性验收")
    for app in apps:
        fields(app, {"trial": "passed", "restore": "passed"}, {"angular", "scope"})
        pattern(app["scope"], r".*\S.*", "范围")
    require({version(app["angular"])[0] for app in apps} == {21, 22}, "代表性应用版本不符")
    return permit
