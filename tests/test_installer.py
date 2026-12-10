import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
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

    def test_drag_profile_applies_only_the_drag_patch(self):
        self.assertEqual(install.PROFILE_PATCHES["drag"], ("drag-units",))
        self.assertEqual(install.PROFILE_PATCHES["sonar"], ("sonar-octree",))
        self.assertEqual(install.PROFILE_PATCHES["sonar-drag"], ("sonar-octree", "drag-units"))
        drag = [self.patches["drag"]]
        tree = install.apply_profile(self.repo, self.base, drag)
        self.assertEqual(self.files["drag"].read_bytes(), b"patched\n")
        self.assertEqual(self.files["sonar"].read_bytes(), b"pristine\n")
        self.assertEqual(tree, install.apply_profile(self.repo, self.base, drag))
        self.git("reset", "--hard", "-q")
        sonar_tree = install.apply_profile(self.repo, self.base, [self.patches["sonar"]])
        self.assertNotEqual(tree, sonar_tree)

    def test_unreal_is_found_from_the_epic_launcher_record(self):
        explicit = self.root / "Custom UE"
        self.assertEqual(install.find_unreal(explicit), explicit.resolve())
        programs, data = self.root / "Programs", self.root / "ProgramData"
        record = data / "Epic/UnrealEngineLauncher/LauncherInstalled.dat"
        record.parent.mkdir(parents=True)
        engine = self.root / "Engines/UE_5.3"
        record.write_text(json.dumps({"InstallationList": [
            {"AppName": "UE_5.2", "InstallLocation": str(self.root / "Engines/UE_5.2")},
            {"AppName": "UE_5.3", "InstallLocation": str(engine)},
        ]}), encoding="utf-8")
        with patch.dict(install.os.environ, {"ProgramFiles": str(programs), "ProgramData": str(data)}):
            self.assertEqual(install.find_unreal(), engine.resolve())
            # A leftover default folder without an engine does not hide the launcher record.
            (programs / "Epic Games/UE_5.3").mkdir(parents=True)
            self.assertEqual(install.find_unreal(), engine.resolve())
            build = programs / "Epic Games/UE_5.3/Engine/Build/Build.version"
            build.parent.mkdir(parents=True)
            build.write_text("{}", encoding="utf-8")
            self.assertEqual(install.find_unreal(), (programs / "Epic Games/UE_5.3").resolve())
        for broken in ({"InstallationList": None}, {"InstallationList": 5}, [1, 2],
                       {"InstallationList": [5, {"AppName": "UE_5.3", "InstallLocation": 7}]}):
            record.write_text(json.dumps(broken), encoding="utf-8")
            with patch.dict(install.os.environ, {"ProgramFiles": str(self.root / "none"),
                                                 "ProgramData": str(data)}):
                self.assertEqual(install.find_unreal(),
                                 (self.root / "none/Epic Games/UE_5.3").resolve())
        record.write_text("not json", encoding="utf-8")
        with patch.dict(install.os.environ, {"ProgramFiles": str(self.root / "none"),
                                             "ProgramData": str(data)}):
            self.assertEqual(install.find_unreal(), (self.root / "none/Epic Games/UE_5.3").resolve())

    def test_check_reports_missing_prerequisites_without_building(self):
        args = argparse.Namespace(ue=self.root / "no-engine", ocean=self.root / "no-ocean",
                                  source=self.repo)
        results = {name: (ok, detail) for name, ok, detail in install.check_environment(args)}
        self.assertEqual(len(results), 6)
        self.assertTrue(results["Git"][0])
        self.assertFalse(results["Unreal Engine 5.3 and Visual Studio C++ tools"][0])
        self.assertFalse(results["Official Ocean 2.3.0 package"][0])
        self.assertFalse(results["HoloOcean 2.3.0 source"][0])
        self.assertFalse(any(self.root.glob("**/provenance.json")))

    def test_smoke_checks_the_sonar_rebuild_only_for_sonar_profiles(self):
        for profile, sonar in (("sonar", True), ("sonar-drag", True), ("drag", False)):
            with self.subTest(profile=profile):
                command = install.smoke_command("python", "Holodeck.exe", profile)
                self.assertEqual(command[:3], ["python", install.ROOT / "smoke.py", "Holodeck.exe"])
                self.assertEqual("--no-sonar" in command, not sonar)

    def test_smoke_rejects_unknown_arguments_before_importing_holoocean(self):
        smoke = install.ROOT / "smoke.py"
        result = subprocess.run([sys.executable, str(smoke), "Holodeck.exe", "--bogus"],
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("usage: smoke.py", result.stderr)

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
        ocean = output / "runtime/2.3.0/worlds/Ocean"
        exe = ocean / install.OCEAN_EXE
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"built")
        config = dict(name="Ocean", version="2.3.0", platform="Windows",
                      path=install.OCEAN_EXE.with_suffix("").as_posix())
        config_path = ocean / "config.json"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        for path in install.OCEAN_PAKS:
            pak = ocean / path
            pak.parent.mkdir(parents=True, exist_ok=True)
            pak.touch()
        python = output / ".venv/Scripts/python.exe"
        python.parent.mkdir(parents=True)
        python.touch()
        manifest = dict(requested, status="installed", executable=exe.relative_to(output).as_posix(),
                        python_executable=python.relative_to(output).as_posix(),
                        executable_sha256=hashlib.sha256(b"built").hexdigest(),
                        ocean_config_sha256=install.sha256(config_path))
        (output / "provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
        self.assertEqual(install.existing_install(output, requested, "installed"), manifest)
        with self.assertRaisesRegex(ValueError, "profile or revision"):
            install.existing_install(output, dict(requested, profile="sonar-drag"), "installed")
        exe.write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "executable hash"):
            install.existing_install(output, requested, "installed")
        exe.write_bytes(b"built")
        (ocean / install.OCEAN_PAKS[-1]).unlink()
        with self.assertRaisesRegex(ValueError, "Incomplete Ocean"):
            install.existing_install(output, requested, "installed")

    def test_inherited_git_environment_cannot_redirect_install(self):
        inherited = dict(os.environ, GIT_DIR=str(self.root / "missing.git"),
                         GIT_WORK_TREE=str(self.root), GIT_INDEX_FILE=str(self.root / "foreign-index"))
        with patch("install.os.environ", inherited):
            install.apply_profile(self.repo, self.base, [self.patches["sonar"]])
        self.assertEqual(self.files["sonar"].read_bytes(), b"patched\n")
        self.assertFalse((self.root / "foreign-index").exists())

    def test_exported_revision_does_not_require_a_git_checkout(self):
        (self.root / "release-revision.txt").write_text(self.base + "\n", encoding="ascii")
        with patch("install.ROOT", self.root), patch("install.git") as git:
            self.assertEqual(install.patch_revision(), self.base)
            git.assert_not_called()


if __name__ == "__main__":
    unittest.main()
