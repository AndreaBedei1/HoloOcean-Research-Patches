import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import install


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / "source"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "user.name", "Tests")
        self.git("config", "user.email", "tests@example.invalid")
        self.files = {name: self.repo / (name + ".txt") for name in ("sonar", "drag")}
        for path in self.files.values():
            path.write_bytes(b"pristine\n")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        self.base = self.git("rev-parse", "HEAD").decode().strip()
        self.patches = {}
        for name, path in self.files.items():
            path.write_bytes(b"patched\n")
            patch = self.root / (name + ".patch")
            patch.write_bytes(self.git("diff", "--", path.name))
            self.git("restore", path.name)
            self.patches[name] = (name, patch, hashlib.sha256(patch.read_bytes()).hexdigest())

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo)

    def test_profiles_are_independent_and_repeatable(self):
        sonar = [self.patches["sonar"]]
        combined = [*sonar, self.patches["drag"]]
        tree = install.apply_profile(self.repo, self.base, sonar)
        self.assertEqual(self.files["drag"].read_bytes(), b"pristine\n")
        self.assertEqual(tree, install.apply_profile(self.repo, self.base, sonar))
        with self.assertRaisesRegex(ValueError, "selected profile"):
            install.apply_profile(self.repo, self.base, combined)
        self.git("reset", "--hard", "-q")
        self.assertNotEqual(tree, install.apply_profile(self.repo, self.base, combined))
        self.assertEqual(self.files["sonar"].read_bytes(), b"patched\n")
        self.assertEqual(self.files["drag"].read_bytes(), b"patched\n")
        with self.assertRaisesRegex(ValueError, "selected profile"):
            install.apply_profile(self.repo, self.base, sonar)

    def test_rejects_wrong_base_or_unrelated_changes(self):
        patches = [self.patches["sonar"]]
        with self.assertRaisesRegex(ValueError, "Unsupported upstream revision"):
            install.apply_profile(self.repo, "0" * 40, patches)
        self.files["drag"].write_bytes(b"local changes\n")
        with self.assertRaisesRegex(ValueError, "working tree"):
            install.apply_profile(self.repo, self.base, patches)
        self.assertEqual(self.files["drag"].read_bytes(), b"local changes\n")
        self.assertEqual(self.files["sonar"].read_bytes(), b"pristine\n")

    def test_rejects_patch_with_wrong_hash(self):
        patch_id, path, _ = self.patches["sonar"]
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            install.apply_profile(self.repo, self.base, [(patch_id, path, "0" * 64)])
        self.assertFalse(self.git("status", "--porcelain"))

    def test_ocean_config_cannot_redirect_executable(self):
        ocean = self.root / "Ocean"
        ocean.mkdir()
        config = dict(name="Ocean", version="2.3.0", platform="Windows", path="../../Other")
        (ocean / "config.json").write_text(json.dumps(config), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Ocean 2.3.0"):
            install.validate_ocean(ocean)

    def test_provenance_refuses_mixed_or_tampered_install(self):
        output = self.root / "new-install"
        output.mkdir()
        requested = {"profile": "sonar", "patches": ["fixture"]}
        exe = output / "Holodeck.exe"
        exe.write_bytes(b"built")
        manifest = dict(requested, status="installed", executable="Holodeck.exe",
                        executable_sha256=hashlib.sha256(b"built").hexdigest())
        (output / "provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
        self.assertEqual(install.existing_install(output, requested, "installed"), manifest)
        with self.assertRaisesRegex(ValueError, "profile or revision"):
            install.existing_install(output, dict(requested, profile="sonar-drag"), "installed")
        exe.write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "executable hash"):
            install.existing_install(output, requested, "installed")


if __name__ == "__main__":
    unittest.main()
