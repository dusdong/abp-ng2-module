"""离线仓库对象、托管事件、候选和暂存回执。所有网络及 npm 写调用均用内存替身。"""
from contextlib import chdir
from io import BytesIO
import json
from pathlib import Path
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import npm_check as check
import npm_contract as c
import npm_release as release

R, A, P = ("a" * 40, "b" * 40, "c" * 40)
LOCK = c.digest(b"lock")
V = "13.2.0"


def encode(data):
    return (json.dumps(data, sort_keys=True, indent=2) + "\n").encode()


def candidate(manifest):
    js, types = "fesm2022/lib.mjs", "types/lib.d.ts"
    pkg = dict(manifest, module=js, typings=types, sideEffects=False,
               exports={".": {"default": "./" + js, "types": "./" + types},
                        "./package.json": {"default": "./package.json"}})
    parts = dict.fromkeys((js, types, "README.md", js + ".map", "LICENSE"), b"example")
    parts["package.json"] = encode(pkg)
    buf = BytesIO()
    with tarfile.open(mode="w:gz", fileobj=buf) as tar:
        for name, data in parts.items():
            item = tarfile.TarInfo("package/" + name)
            item.size = len(data)
            tar.addfile(item, BytesIO(data))
    raw = buf.getvalue()
    index = encode(dict(source="fixed-commit", upstream="abp-ng2-module@13.0.0", target=c.TARGET,
                        provenance=dict(releaseCommit=R, adapterCommit=A, yarnLockSha256=LOCK),
                        archive="candidate.tgz", size=len(raw), sha256=c.digest(raw), integrity=c.integrity(raw),
                        manifest=pkg, files={k: c.digest(v) for k, v in parts.items()}))
    binding = dict(schema=1, releaseSha=R, adapterSha=A, tarSha256=c.digest(raw), indexSha256=c.digest(index))
    tools = dict(c.TOOLS, image="test", chrome="159.0.0.1", python="3.12.4")
    component = dict(schema=1, adapterSha=A, lockSha256=LOCK, tarSha256=c.digest(raw), tools=tools, tests=c.TESTS)
    matrix = [dict(angular=a, mode=m, result="passed", lockSha256=LOCK)
              for a in ("21.2.4", "22.0.0", "22.3.3") for m in ("direct", "alias")]
    checks = encode(dict(binding, component=component, matrix=matrix))
    apps = [dict(angular=a, scope="示例", trial="passed", restore="passed") for a in ("21.2.4", "22.3.3")]
    acceptance = encode(dict(binding, applications=apps, firstFailure="无", limitations="无", reviewedOn="2026-12-17"))
    permit = dict(binding, **c.TARGET, lockSha256=LOCK, version=V, name=c.NAME, integrity=c.integrity(raw),
                  prepareRunId="42", prepareAttempt="1", artifactId="43", stageRunId="44", pendingReview="clear",
                  checksSha256=c.digest(checks), acceptanceSha256=c.digest(acceptance))
    return ({"candidate.tgz": raw, "index.json": index, "checks.json": checks},
            {"acceptance.json": acceptance, "checks.json": checks, "index.json": index}, permit)


def zip_bytes(files):
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        for key, data in files.items():
            z.writestr(key, data)
    return buf.getvalue()


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.manifest = c.parse((ROOT / check.PROJECT / "package.json").read_bytes())
        self.manifest["version"] = V
        self.files, self.records, self.permit = candidate(self.manifest)
        self.event = dict(repository={"full_name": release.A, "private": False, "fork": True},
                          inputs=dict(mode="stage", release_sha=R, prepare_run_id="42"))
        self.env = dict(GITHUB_JOB="stage", GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_REPOSITORY=release.A,
                        GITHUB_WORKFLOW_REF=f"{release.A}/{release.FLOW}@refs/heads/master", GITHUB_SHA=A,
                        GITHUB_REF="refs/heads/master", GITHUB_REF_PROTECTED="true", RUNNER_ENVIRONMENT="github-hosted",
                        GITHUB_WORKFLOW_SHA=A, GITHUB_EVENT_PATH=str(self.tmp / "event"), STAGE_ENABLED="true",
                        GITHUB_RUN_ATTEMPT="1", GITHUB_REPOSITORY_ID="5", GITHUB_RUN_ID="44", PATH="",
                        ACTIONS_ID_TOKEN_REQUEST_URL="mock", ACTIONS_ID_TOKEN_REQUEST_TOKEN="mock", RUNNER_TEMP=str(self.tmp),
                        GITHUB_OUTPUT=str(self.tmp / "output"))
        self.enterContext(patch.object(release, "ENV", self.env))
        self.enterContext(patch.object(release, "summary"))
        self.enterContext(patch.object(release, "git", side_effect=self.git))
        self.enterContext(patch.object(release, "clone"))
        self.enterContext(patch.object(release, "blob", side_effect=self.blob))
        self.enterContext(patch.object(release, "api", side_effect=self.api))
        self.enterContext(patch.object(release, "read", side_effect=self.read))
        self.enterContext(patch.object(release, "FIRST", c.digest(b"first")))
        self.enterContext(patch.object(subprocess, "check_output", side_effect=lambda cmd, **kw: c.TOOLS[cmd[0]]))
        self.npm = self.enterContext(patch.object(subprocess, "run"))
        self.receipt = dict(id=c.NAME + "@" + V, name=c.NAME, version=V, integrity=self.permit["integrity"],
                            size=len(self.files["candidate.tgz"]), stageId="abcdef98-7654-3210-9876-abcdef123456")
        self.npm.return_value.stdout = encode({c.NAME: self.receipt})
        repo = dict(id=5, full_name=release.A)
        self.prepare = dict(id=42, run_attempt=1, path=release.FLOW, event="workflow_dispatch", head_sha=A,
                            head_branch="master", display_title="npm prepare " + R, status="completed",
                            conclusion="success", repository=repo, head_repository=repo)
        self.zip = zip_bytes(self.files)
        self.env["EXPECTED_ARTIFACT"] = "43-" + c.digest(self.zip)
        self.artifact = dict(name="npm-candidate-42-1", id=43, digest="sha256:" + c.digest(self.zip),
                             expired=False, expires_at="2099-01-01T00:00:00Z",
                             workflow_run=dict(id=42, head_sha=A, head_branch="master", repository_id=5, head_repository_id=5))
        self.stage = dict(status="in_progress", run_attempt=1, head_sha=A, display_title="npm stage " + R)
        self.review = dict(state="approved", environments=[dict(name="npm-stage")])
        self.first = dict(name=c.NAME, version="13.1.0",
                          dist=dict(tarball=c.TARGET["registry"] + c.NAME + "/-/abp-ng2-module-13.1.0.tgz",
                                    integrity=c.integrity(b"first")))
        self.latest = "13.1.0"
        self.versions = {"13.1.0": self.first}
        self.protected = True
        self.link = A

    def api(self, repo, path):
        if not path:
            return dict(full_name=repo, visibility="public")
        if path.startswith("/branches/"):
            return dict(name=path.split("/")[-1], protected=self.protected, commit=dict(sha=A if repo == release.A else P))
        return {"/actions/runs/42": self.prepare, "/actions/runs/44": self.stage,
                "/actions/runs/44/approvals": [self.review],
                "/actions/runs/42/artifacts?name=npm-candidate-42-1": dict(total_count=1, artifacts=[self.artifact])}[path]

    def read(self, url, **kwargs):
        if url.endswith("/43/zip"):
            return self.zip
        if url.endswith(".tgz"):
            return b"first"
        self.assertEqual(url, c.TARGET["registry"] + "@du-abp%2fabp-ng2-module")
        return encode({"name": c.NAME, "versions": self.versions, "dist-tags": {"latest": self.latest}})

    def git(self, path, command, *args):
        if command == "merge-base":
            self.assertIn(args, [("--is-ancestor", R, P), ("--is-ancestor", A, A), ("--is-ancestor", P, P)])
            return b""
        return {"rev-parse": A.encode(), "cat-file": b"commit\n",
                "ls-tree": f"160000 commit {self.link}\tabp-ng2-module\n".encode()}[command]

    def blob(self, path, commit, name):
        if commit == A:
            return b"lock" if name == "yarn.lock" else encode(self.manifest)
        self.assertEqual(commit, P)
        if name == release.ROOT + "/current.json":
            return encode(dict(schema=1, version=V, permitSha256=c.digest(encode(self.permit))))
        return {**self.records, "permit.json": encode(self.permit)}[name.removeprefix(f"{release.ROOT}/{V}/")]

    def start(self):
        (self.tmp / "event").write_bytes(encode(self.event))
        release.main(self.env["GITHUB_JOB"])

    def test_stage_sends_original_once(self):
        self.start()
        self.npm.assert_called_once()
        args, kw = self.npm.call_args
        self.assertEqual(args[0], ["npm", "stage", "publish", "./candidate.tgz", "--registry=https://registry.npmjs.org/",
                                   "--access=public", "--tag=latest", "--ignore-scripts", "--fetch-retries=0", "--json"])
        self.assertEqual((kw["cwd"] / "candidate.tgz").read_bytes(), self.files["candidate.tgz"])
        self.assertNotIn("ACTIONS_READ", kw["env"])
        with self.assertRaises(FileExistsError):
            self.start()
        self.npm.assert_called_once()

    def test_preflight_prepare_verify_are_read_only(self):
        self.env["GITHUB_JOB"] = "check"
        del self.env["ACTIONS_ID_TOKEN_REQUEST_URL"], self.env["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]
        self.start()
        self.assertIn(self.env["EXPECTED_ARTIFACT"], (self.tmp / "output").read_text())
        for mode, ref in (("prepare", R), ("verify", P)):
            self.event["inputs"] = dict(mode=mode, release_sha=ref)
            with patch.object(release, "batch") as batch:
                self.start()
                batch.assert_called_once_with(self.tmp / "release", mode, (R, A, LOCK, self.manifest), P)
        self.npm.assert_not_called()

    def test_retained_placeholder_requires_real_first_release(self):
        key = "0.0.0-stage"
        stub = dict(name=c.NAME, version=key, _id=c.NAME + "@" + key, stub=True)
        self.versions[key] = stub
        release.available("13.1.1")
        for change in (dict(name="other"), dict(version="0.0.0"), dict(_id="other@" + key),
                       dict(stub=False), dict(stub=1), dict(stub="true")):
            with self.subTest(change=change), patch.dict(stub, change), self.assertRaises(ValueError):
                self.start()
        for version in ("0.0.0-other", "13.1.1-rc.1", "13.3.0", V):
            record = dict(name=c.NAME, version=version)
            with self.subTest(version=version), patch.dict(self.versions, {version: record}), self.assertRaises(ValueError):
                self.start()
        with patch.object(self, "latest", key), self.assertRaises(ValueError):
            self.start()
        with patch.object(self, "versions", {key: stub}), self.assertRaises(ValueError):
            self.start()
        with patch.dict(self.first, stub=True), self.assertRaises(ValueError):
            self.start()
        with patch.object(release, "FIRST", "0" * 64), self.assertRaises(ValueError):
            self.start()
        self.npm.assert_not_called()

    def test_all_bad_gates_stop_before_submission(self):
        for data, change in (
            (self.env, dict(GITHUB_RUN_ATTEMPT="2")), (self.env, dict(GITHUB_RUN_ID="45")),
            (self.env, dict(STAGE_ENABLED="false")), (self.env, dict(GITHUB_REF_PROTECTED="false")),
            (self.env, dict(GITHUB_WORKFLOW_SHA=R)), (self.env, dict(GITHUB_REF="refs/tags/test")),
            (self.event["repository"], dict(full_name="fork/abp-ng2-module")),
            (self.event["inputs"], dict(mode="verify")), (self.event["inputs"], dict(prepare_run_id="01")),
            (self.permit, dict(pendingReview="unknown")), (self.permit, dict(pendingReview="pending")),
            (self.permit, dict(lockSha256="9" * 64)), (self.permit, dict(artifactId="222")),
            (self.permit, dict(stageRunId="100")), (self.permit, dict(tarSha256="f" * 64)),
            (self.prepare, dict(conclusion="cancelled")), (self.prepare, dict(path="other")),
            (self.prepare, dict(head_repository={"id": 0, "full_name": "fake/repo"})),
            (self.artifact, dict(expired=True)), (self.artifact, dict(digest="bad")),
            (self.env, dict(EXPECTED_ARTIFACT="other")), (self.stage, dict(status="cancelled")),
            (self.review, dict(state="rejected")), (self.versions, {V: dict(name=c.NAME, version=V)}),
            (self.first["dist"], dict(integrity="changed")),
        ):
            with self.subTest(change=change), patch.dict(data, change), self.assertRaises(ValueError):
                self.start()
        for key, value in (("link", R), ("protected", False), ("versions", {}),
                           ("versions", {"0.0.0-stage": {}}), ("records", {})):
            with self.subTest(key=key), patch.object(self, key, value), self.assertRaises((KeyError, ValueError)):
                self.start()
        self.npm.assert_not_called()

    def test_bad_checks_and_acceptance_even_after_rehash(self):
        for key in ("acceptance", "checks"):
            name = key + ".json"
            original = c.parse(self.records[name])
            for change in ([dict(applications=[]), dict(indexSha256="0" * 64)] if key == "acceptance" else
                           [dict(matrix=original["matrix"][:-1]), dict(matrix=original["matrix"][:1] * 6),
                            dict(component=dict(original["component"], tests=dict(c.TESTS, karma="not-run")))]):
                self.records[name] = encode(dict(original, **change))
                self.permit[key + "Sha256"] = c.digest(self.records[name])
                with self.assertRaises(ValueError):
                    self.start()
            self.records[name] = encode(original)
            self.permit[key + "Sha256"] = c.digest(self.records[name])
        self.npm.assert_not_called()

    def test_receipt_unknown_never_retries(self):
        self.npm.return_value.stdout = encode({c.NAME: dict(self.receipt, stageId="")})
        with self.assertRaises(SystemExit):
            self.start()
        self.npm.assert_called_once()

    def test_timeout_never_retries(self):
        self.npm.side_effect = subprocess.TimeoutExpired("npm", 180)
        with self.assertRaises(SystemExit):
            self.start()
        self.npm.assert_called_once()

    def test_archive_validation(self):
        args = (R, A, LOCK, self.manifest)
        for name, value in (("../x", b"bad"), ("candidate.tgz", b"bad"), ("checks.json", b"{}"),
                            ("index.json", self.files["index.json"].replace(R.encode(), P.encode()))):
            with self.assertRaises(ValueError):
                c.validate_candidate({**self.files, name: value}, *args)
        link = ZipInfo("candidate.tgz")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for key in ("../escape", link, "extra"):
            with self.assertRaises(ValueError):
                release.archive(zip_bytes({key: b"x"}))
        with self.assertRaises(ValueError):
            c.parse(b'{"test": 1,"test": 1}')
        self.npm.assert_not_called()


class ComponentTests(unittest.TestCase):
    def test_inputs_and_immutable_lock(self):
        with tempfile.TemporaryDirectory() as temp, chdir(temp), patch.object(check, "git", return_value=b""), \
                patch.object(check, "blob", side_effect=lambda repo, head, path: (ROOT / path).read_bytes()):
            check.PROJECT.mkdir(parents=True)
            for file in (check.LOCK, Path("package.json"), check.PROJECT / "package.json"):
                file.write_bytes((ROOT / file).read_bytes())
            lock, v = check.check_input(A)
            self.assertEqual(lock, c.digest(check.LOCK.read_bytes()))
            self.assertEqual(v, c.parse((check.PROJECT / "package.json").read_bytes())["version"])
            check.LOCK.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                check.check_input(A)

    def test_reject_invalid_source(self):
        data = c.parse((ROOT / check.PROJECT / "package.json").read_bytes())
        for change in (dict(version="13.1.0"), dict(version="13.2.0-rc.0"), dict(version="14.0.0"),
                       dict(version=V, private=True), dict(version=V, publishConfig=dict(c.TARGET, tag="next"))):
            with self.assertRaises(ValueError):
                c.source(dict(data, **change))

    def test_pack_once_and_timeout(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(check, "run") as command:
            path = Path(temp) / "tarballs"
            command.side_effect = lambda *args: (path / f"du-abp-abp-ng2-module-{V}.tgz").touch()
            check.pack(path, V)
            with self.assertRaises(FileExistsError):
                check.pack(path, V)
            command.assert_called_once()
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("ng", 60)), \
                self.assertRaises(subprocess.TimeoutExpired):
            check.run("ng", timeout=60)

    def test_permissions(self):
        folder = ROOT / ".github/workflows"
        ci = (folder / "npm-ci.yml").read_text()
        flow = (folder / "npm-release.yml").read_text()
        self.assertNotIn("write", ci)
        self.assertNotIn("environment:", ci)
        self.assertNotIn("pull_request_target", ci)
        self.assertEqual(flow.count(": write"), 1)
        self.assertNotIn("id-token", flow.split("\n  stage:")[0])
        for value in ("environment: npm-stage", "id-token: write", "cancel-in-progress: false",
                      "group: npm-stage-du-abp-abp-ng2-module"):
            self.assertEqual(flow.count(value), 1)


if __name__ == "__main__":
    unittest.main()
