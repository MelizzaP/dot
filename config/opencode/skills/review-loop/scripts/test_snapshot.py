import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Optional
import unittest

from snapshot import snapshot


class SnapshotTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.repo = Path(self.directory.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Review loop test")
        self.git("config", "user.email", "review-loop@example.invalid")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "core.filemode", "true")
        (self.repo / "code.py").write_text("value = 1\n")
        (self.repo / ".gitignore").write_text("ignored/\n")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")

    def git(self, *args: str) -> bytes:
        return subprocess.run(
            ["git", "-C", str(self.repo), *args],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"},
        ).stdout

    def fingerprint(self, manifest: Optional[Path] = None) -> str:
        return snapshot(self.repo, manifest)["fingerprint"]

    def manifest(self, entries: list[str]) -> Path:
        manifest = self.repo / ".git/review-loop/test/inputs.json"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps(entries))
        return manifest

    def cli(self, manifest: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(Path(__file__).with_name("snapshot.py")),
             "--repo", str(self.repo), "--manifest", str(manifest)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def test_repeatable_without_touching_index_or_worktree(self) -> None:
        before_status = self.git("status", "--porcelain=v1", "-z")
        before_index = (self.repo / ".git/index").read_bytes()
        first = self.fingerprint()
        self.assertEqual(first, self.fingerprint())
        self.assertEqual(before_index, (self.repo / ".git/index").read_bytes())
        self.assertEqual(before_status, self.git("status", "--porcelain=v1", "-z"))

    def test_unstaged_staged_and_untracked_changes_invalidate(self) -> None:
        fingerprints = [self.fingerprint()]
        (self.repo / "code.py").write_text("value = 2\n")
        fingerprints.append(self.fingerprint())
        self.git("add", "code.py")
        fingerprints.append(self.fingerprint())
        (self.repo / "new\nfile.py").write_text("new = True\n")
        fingerprints.append(self.fingerprint())
        (self.repo / "new\nfile.py").write_text("new = False\n")
        fingerprints.append(self.fingerprint())
        self.assertEqual(len(fingerprints), len(set(fingerprints)))

    def test_deletion_mode_and_symlink_changes_invalidate(self) -> None:
        fingerprints = [self.fingerprint()]
        code = self.repo / "code.py"
        code.chmod(0o755)
        fingerprints.append(self.fingerprint())
        code.unlink()
        fingerprints.append(self.fingerprint())
        code.symlink_to(".gitignore")
        fingerprints.append(self.fingerprint())
        code.unlink()
        code.symlink_to("missing-target")
        fingerprints.append(self.fingerprint())
        self.assertEqual(len(fingerprints), len(set(fingerprints)))

    def test_ignored_outputs_and_run_records_do_not_invalidate(self) -> None:
        before = self.fingerprint()
        ignored = self.repo / "ignored"
        ignored.mkdir()
        (ignored / "output").write_text("test output")
        records = self.repo / ".git/review-loop/test"
        records.mkdir(parents=True)
        (records / "state.json").write_text('{"phase": "reviewing"}')
        self.assertEqual(before, self.fingerprint())

    def test_reviewed_ignored_input_edit_invalidates(self) -> None:
        product = self.repo / "ignored/product.py"
        product.parent.mkdir()
        product.write_text("value = 1\n")
        manifest = self.manifest(["ignored/product.py"])
        before = self.fingerprint(manifest)
        product.write_text("value = 2\n")
        self.assertNotEqual(before, self.fingerprint(manifest))

    def test_manifest_deletion_mode_and_symlink_changes_invalidate(self) -> None:
        product = self.repo / "ignored/product.py"
        product.parent.mkdir()
        product.write_text("value = 1\n")
        manifest = self.manifest(["ignored/product.py"])
        saved_manifest = manifest.read_bytes()
        fingerprints = [self.fingerprint(manifest)]
        product.chmod(0o755)
        fingerprints.append(self.fingerprint(manifest))
        product.unlink()
        fingerprints.append(self.fingerprint(manifest))
        self.assertEqual(fingerprints[-1], self.fingerprint(manifest))
        self.assertEqual(saved_manifest, manifest.read_bytes())
        product.symlink_to("../code.py")
        fingerprints.append(self.fingerprint(manifest))
        product.unlink()
        product.symlink_to("missing-target")
        fingerprints.append(self.fingerprint(manifest))
        self.assertEqual(len(fingerprints), len(set(fingerprints)))

    def test_manifest_identity_includes_membership_but_not_order_or_formatting(self) -> None:
        without = self.fingerprint()
        manifest = self.manifest(["code.py"])
        tracked = self.fingerprint(manifest)
        self.assertNotEqual(without, tracked)
        self.manifest(["code.py", "ignored/deleted.py"])
        missing = self.fingerprint(manifest)
        self.assertNotEqual(tracked, missing)
        manifest.write_text('[\n  "ignored/deleted.py", "code.py"\n]\n')
        self.assertEqual(missing, self.fingerprint(manifest))
        self.manifest(["code.py"])
        self.assertEqual(tracked, self.fingerprint(manifest))

    def test_manifest_still_excludes_unrelated_ignored_outputs_and_records(self) -> None:
        ignored = self.repo / "ignored"
        ignored.mkdir()
        (ignored / "product.py").write_text("value = 1\n")
        manifest = self.manifest(["ignored/product.py"])
        before_index = (self.repo / ".git/index").read_bytes()
        before = self.fingerprint(manifest)
        for content in ("first", "changed"):
            (ignored / "output").write_text(content)
            (manifest.parent / "state.json").write_text(content)
            self.assertEqual(before, self.fingerprint(manifest))
        self.assertEqual(before_index, (self.repo / ".git/index").read_bytes())

    def test_cli_uses_manifest_for_ignored_inputs(self) -> None:
        product = self.repo / "ignored/product.py"
        product.parent.mkdir()
        product.write_text("value = 1\n")
        manifest = self.manifest(["ignored/product.py"])
        before = self.cli(manifest)
        self.assertEqual(0, before.returncode, before.stderr)
        self.assertEqual(self.fingerprint(manifest), json.loads(before.stdout)["fingerprint"])
        product.unlink()
        after = self.cli(manifest)
        self.assertEqual(0, after.returncode, after.stderr)
        self.assertNotEqual(json.loads(before.stdout)["fingerprint"], json.loads(after.stdout)["fingerprint"])

    def test_invalid_manifest_inputs_fail_clearly_at_cli(self) -> None:
        (self.repo / "ignored").mkdir()
        manifest = self.manifest([])
        cases = [
            ("{", "JSON"),
            ('{"paths": []}', "JSON array"),
            ("null", "JSON array"),
            ("[null]", "Invalid review-input path"),
            ('[""]', "Invalid review-input path"),
            ('["code.py", "code.py"]', "Duplicate"),
            (json.dumps([str(self.repo / "code.py")]), "repository-relative"),
            ('["../outside"]', "repository-relative"),
            ('["ignored/../code.py"]', "repository-relative"),
            ('["./code.py"]', "repository-relative"),
            ('["ignored//product.py"]', "repository-relative"),
            ('["ignored/"]', "repository-relative"),
            (json.dumps(["bad\0name"]), "repository-relative"),
            ('["ignored"]', "not a directory"),
            ('[".git/config"]', "Git administrative"),
            ('[".GIT/config"]', "Git administrative"),
        ]
        for content, error in cases:
            with self.subTest(content=content):
                manifest.write_text(content)
                result = self.cli(manifest)
                self.assertEqual(1, result.returncode)
                self.assertEqual("", result.stdout)
                self.assertIn("snapshot failed:", result.stderr)
                self.assertIn(error, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
        manifest.unlink()
        result = self.cli(manifest)
        self.assertEqual(1, result.returncode)
        self.assertIn("snapshot failed:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_manifest_rejects_symlink_escapes_and_git_aliases(self) -> None:
        ignored = self.repo / "ignored"
        ignored.mkdir()
        (ignored / "outside").symlink_to(self.repo.parent, target_is_directory=True)
        (ignored / "admin").symlink_to(self.repo / ".git", target_is_directory=True)
        (ignored / "config").symlink_to(self.repo / ".git/config")
        (ignored / "loop").symlink_to("loop")
        for entry, error in [
            ("ignored/outside/file", "escapes the repository"),
            ("ignored/outside", "escapes the repository"),
            ("ignored/admin/config", "Git administrative"),
            ("ignored/config", "Git administrative"),
            ("ignored/loop", "Cannot resolve"),
        ]:
            with self.subTest(entry=entry):
                result = self.cli(self.manifest([entry]))
                self.assertEqual(1, result.returncode)
                self.assertIn(error, result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_manifest_rejects_nonstandard_git_directory(self) -> None:
        ignored = self.repo / "ignored"
        ignored.mkdir()
        (self.repo / ".git").rename(ignored / "admin")
        (self.repo / ".git").write_text("gitdir: ignored/admin\n")
        manifest = ignored / "inputs.json"
        manifest.write_text('["ignored/admin/config"]')
        with self.assertRaisesRegex(ValueError, "Git administrative"):
            self.fingerprint(manifest)

    def test_same_tree_new_head_invalidates(self) -> None:
        before = self.fingerprint()
        self.git("commit", "--allow-empty", "-qm", "new head")
        self.assertNotEqual(before, self.fingerprint())

    def test_submodules_and_conflicts_are_rejected(self) -> None:
        head = self.git("rev-parse", "HEAD").decode().strip()
        self.git("update-index", "--add", "--cacheinfo", f"160000,{head},nested")
        with self.assertRaisesRegex(ValueError, "Submodules"):
            self.fingerprint()
        self.git("update-index", "--force-remove", "nested")
        self.git("checkout", "-qb", "other")
        (self.repo / "code.py").write_text("value = 3\n")
        self.git("commit", "-qam", "other")
        self.git("checkout", "-q", "-")
        (self.repo / "code.py").write_text("value = 4\n")
        self.git("commit", "-qam", "main")
        with self.assertRaises(subprocess.CalledProcessError):
            self.git("merge", "other")
        with self.assertRaisesRegex(ValueError, "conflicts"):
            self.fingerprint()


if __name__ == "__main__":
    unittest.main()
