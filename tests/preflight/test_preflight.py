"""Offline acceptance for the shared publication gate; synthetic Git repos only."""
from pathlib import Path
import importlib.util
import io
import json
import os
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("preflight", ROOT / "tools/preflight.py")
assert spec is not None and spec.loader is not None
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class GateContract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Synthetic Tester")
        self.git("config", "user.email", "test@example.invalid")
        (self.repo / "content.txt").write_text("initial\n")
        self.git("add", "content.txt")
        self.git("commit", "-qm", "initial")
        self.sha = self.git("rev-parse", "HEAD").strip()

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, capture_output=True, text=True, check=True).stdout

    def test_push_uses_all_exact_outgoing_commits_not_head(self):
        one, two = "a" * 40, "b" * 40
        text = f"refs/heads/one {one} refs/heads/one {'0'*40}\nrefs/heads/two {two} refs/heads/two {one}\nrefs/tags/two {two} refs/tags/two {'0'*40}\n"
        self.assertEqual(gate.outgoing_shas(text), [one, two])

    def test_deletion_and_empty_push_need_no_candidate(self):
        self.assertEqual(gate.outgoing_shas(""), [])
        self.assertEqual(gate.outgoing_shas(f"(delete) {'0'*40} refs/heads/old {'a'*40}\n"), [])

    def test_malformed_push_input_is_refused_not_normalised(self):
        for text in ["not four fields", f"refs/heads/a bad refs/heads/a {'0'*40}", f"refs/heads/a {'A'*40} refs/heads/a {'0'*40}"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                gate.outgoing_shas(text)

    def test_snapshot_is_the_requested_commit_not_modified_worktree(self):
        (self.repo / "content.txt").write_text("uncommitted\n")
        target = Path(self.tmp.name) / "snapshot"
        gate.snapshot(self.repo, self.sha, target)
        self.assertEqual((target / "content.txt").read_text(), "initial\n")
        self.assertFalse((target / ".git").exists())

    def test_snapshot_excludes_instructions_and_private_without_writing_them(self):
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w") as archive:
            for name in ["visible.txt", "AGENTS.md", "nested/CLAUDE.md", ".private/never-read.txt"]:
                info = tarfile.TarInfo(name)
                payload = b"synthetic"
                info.size = len(payload)
                archive.addfile(info, io.BytesIO(payload))
        with patch.object(gate, "git_bytes", return_value=data.getvalue()):
            target = Path(self.tmp.name) / "snapshot"
            gate.snapshot(self.repo, self.sha, target)
        self.assertEqual([str(p.relative_to(target)) for p in target.rglob("*")], ["visible.txt"])

    def test_snapshot_rejects_path_escape_and_symlink(self):
        for name, kind in [("../escape", tarfile.REGTYPE), ("link", tarfile.SYMTYPE)]:
            data = io.BytesIO()
            with tarfile.open(fileobj=data, mode="w") as archive:
                info = tarfile.TarInfo(name)
                info.type = kind
                info.linkname = "/outside"
                archive.addfile(info)
            with self.subTest(name=name), patch.object(gate, "git_bytes", return_value=data.getvalue()), self.assertRaises(ValueError):
                gate.snapshot(self.repo, self.sha, Path(self.tmp.name) / name.replace("/", "_"))

    def test_clean_commit_required_and_untracked_source_refused(self):
        gate.ensure_clean(self.repo)
        (self.repo / "new.py").write_text("pass\n")
        with self.assertRaises(RuntimeError):
            gate.ensure_clean(self.repo)
        (self.repo / "new.py").unlink()
        (self.repo / "content.txt").write_text("changed\n")
        with self.assertRaises(RuntimeError):
            gate.ensure_clean(self.repo)

    def test_child_builds_cannot_discover_the_parent_git_metadata(self):
        work = self.repo / ".git/preflight/synthetic-run"
        work.mkdir(parents=True)
        env = gate.child_environment(work)
        package = Path(env["TMPDIR"]) / "unpacked-sdist"
        package.mkdir()
        result = subprocess.run(["git", "rev-parse", "--git-dir"], cwd=package, env=env, capture_output=True)
        self.assertNotEqual(result.returncode, 0, "Build tools must not mistake the parent metadata directory for their own Git checkout")

    def hook_source(self):
        folder = self.repo / ".githooks"
        folder.mkdir()
        (folder / "pre-push").write_bytes((ROOT / ".githooks/pre-push").read_bytes())
        return folder / "pre-push"

    def test_install_is_local_executable_idempotent_and_preserves_other_hooks(self):
        source = self.hook_source()
        commit_hook = self.repo / ".git/hooks/pre-commit"
        commit_hook.write_text("retained\n")
        gate.install_hook(self.repo)
        gate.install_hook(self.repo)
        installed = self.repo / ".git/hooks/pre-push"
        self.assertEqual(installed.read_bytes(), source.read_bytes())
        self.assertTrue(os.access(installed, os.X_OK))
        self.assertEqual(commit_hook.read_text(), "retained\n")
        self.assertTrue(self.git("config", "--local", "--get", "preflight.python").strip())

    def test_custom_push_hook_and_custom_hooks_path_are_not_overwritten(self):
        self.hook_source()
        target = self.repo / ".git/hooks/pre-push"
        target.write_text("#!/bin/sh\nexit 99\n")
        with self.assertRaises(RuntimeError):
            gate.install_hook(self.repo)
        self.assertIn("exit 99", target.read_text())
        target.unlink()
        self.git("config", "core.hooksPath", "custom-hooks")
        with self.assertRaises(RuntimeError):
            gate.install_hook(self.repo)
        self.assertFalse(target.exists())

    def test_receipt_must_bind_exact_tree_driver_and_artifact_bytes(self):
        path = self.repo / "tools"
        path.mkdir()
        (path / "preflight.py").write_text("synthetic driver\n")
        (self.repo / "preflight.json").write_text('{"profile":"host","python":"3.14"}\n')
        self.git("add", "tools", "preflight.json")
        self.git("commit", "-qm", "driver")
        sha = self.git("rev-parse", "HEAD").strip()
        store = gate.state_dir(self.repo, sha)
        store.mkdir(parents=True)
        artifact = store / "dist/test.whl"
        artifact.parent.mkdir()
        artifact.write_bytes(b"original")
        receipt = gate.receipt_identity(self.repo, sha)
        receipt.update(passed=True, artifacts={"dist/test.whl": gate.digest(artifact)})
        (store / "PASS.json").write_text(json.dumps(receipt))
        self.assertTrue(gate.cached_pass(self.repo, sha))
        artifact.write_bytes(b"changed")
        self.assertFalse(gate.cached_pass(self.repo, sha))
        artifact.write_bytes(b"original")
        receipt["tree"] = "0" * 40
        (store / "PASS.json").write_text(json.dumps(receipt))
        self.assertFalse(gate.cached_pass(self.repo, sha))

    def test_failed_phase_never_creates_success_receipt(self):
        (self.repo / "tools").mkdir()
        (self.repo / "tools/preflight.py").write_bytes((ROOT / "tools/preflight.py").read_bytes())
        (self.repo / "preflight.json").write_text('{"profile":"host","python":"3.14"}\n')
        self.git("add", "preflight.json", "tools")
        self.git("commit", "-qm", "candidate")
        sha = self.git("rev-parse", "HEAD").strip()
        with patch.object(gate, "run_profile", side_effect=RuntimeError("synthetic phase failed")) as run:
            with self.assertRaisesRegex(RuntimeError, "synthetic phase failed"):
                gate.check_revision(self.repo, sha)
            run.assert_called_once()
        self.assertFalse((gate.state_dir(self.repo, sha) / "PASS.json").exists())


if __name__ == "__main__":
    unittest.main()
