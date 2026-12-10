import json
import math
import re
import subprocess
import unittest

import install


class DistributionTests(unittest.TestCase):
    def test_historical_patch_bytes_and_separate_v1_0_0_variant(self):
        patch_dir = install.ROOT / "patches"
        for path, size, digest in (
            ("sonar-octree.patch", 18519, "963624952884277d87f79d4faff75c0d5dad9b98f14baa8b79b20d2b0243c37e"),
            ("drag-units.patch", 597, "00f1b30383f4f40544a44c8660b84c4ade31c25bf6409b0d662a21728ab488fa"),
            ("reference/sonar-octree-v1.0.0.patch", 25608, "93252df7a741e879c00c746573c2a26394faf7c273d66e4ecf2e79970d9be8b4"),
        ):
            with self.subTest(path=path):
                patch = patch_dir / path
                self.assertEqual(patch.stat().st_size, size)
                self.assertEqual(install.sha256(patch), digest)

    def test_patch_hashes_and_source_only_scope(self):
        directory = install.ROOT / "patches"
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(set(manifest), {name for names in install.PROFILE_PATCHES.values()
                                         for name in names})
        changed = {}
        for name, digest in manifest.items():
            patch = directory / f"{name}.patch"
            self.assertEqual(install.sha256(patch), digest, name)
            summary = subprocess.check_output(["git", "apply", "--numstat", str(patch)],
                                              cwd=install.ROOT, text=True)
            paths = set()
            for line in summary.splitlines():
                added, removed, path = line.split("\t", maxsplit=2)
                self.assertTrue(added.isdigit() and removed.isdigit(), line)
                self.assertRegex(path, r"^(client/[\w/]+\.py|engine/Source/Holodeck/[\w/]+\.(cpp|h))$")
                paths.add(path)
            self.assertTrue(paths, name)
            changed[name] = paths
        self.assertTrue(changed["sonar-octree"].isdisjoint(changed["drag-units"]))
        self.assertEqual(changed["drag-units"], {
            "engine/Source/Holodeck/HolodeckCore/Private/HolodeckBuoyantAgent.cpp",
        })

    def test_drag_force_conversion_is_applied_once_without_axis_conversion(self):
        patch = (install.ROOT / "patches/drag-units.patch").read_text(encoding="utf-8")
        additions = "\n".join(line for line in patch.splitlines()
                              if line.startswith("+") and not line.startswith("+++"))
        self.assertEqual(re.findall(r"DragForce \*= UEUnitsPerMeter;", additions),
                         ["DragForce *= UEUnitsPerMeter;"])
        self.assertNotIn("ConvertLinearVector", additions)

        for density, coefficient, area in ((1000, 0.6, 0.4), (1025, 4, 0.2)):
            for velocity, current in (
                ((0, 0, 0), (0, 0, 0)),
                ((1, -2, 3), (1, -2, 3)),
                ((-1, 0, 0), (0, 0, 0)),
                ((0, -2, 0), (0, -0.2, 0)),
                ((1, 2, 0), (0.5, 3, 0)),
                ((0, 0, 0), (-1, 2, -3)),
            ):
                with self.subTest(velocity=velocity, current=current, coefficient=coefficient):
                    relative = tuple(v - u for v, u in zip(velocity, current))
                    scale = density * coefficient * area / 2
                    force = tuple(-scale * math.hypot(*relative) * v for v in relative)
                    unreal = tuple(100 * value for value in force)
                    self.assertLessEqual(sum(f * v for f, v in zip(unreal, relative)), 0)
                    self.assertAlmostEqual(math.hypot(*unreal), 100 * scale * sum(v * v for v in relative))
                    self.assertEqual(math.hypot(*unreal) == 0, math.hypot(*relative) == 0)

    def test_citation_metadata_matches_distribution(self):
        metadata = json.loads((install.ROOT / ".zenodo.json").read_text(encoding="utf-8"))
        citation = (install.ROOT / "CITATION.cff").read_text(encoding="utf-8")
        self.assertNotIn("version", metadata)
        self.assertIn(f"version: {install.PROJECT_VERSION}\n", citation)
        self.assertIn(f'title: {metadata["title"]}\n', citation)
        self.assertIn(f'license: {metadata["license"].upper()}\n', citation)
        family, given = metadata["creators"][0]["name"].split(", ")
        self.assertIn(f"given-names: {given}\n", citation)
        self.assertIn(f"family-names: {family}\n", citation)


if __name__ == "__main__":
    unittest.main()
