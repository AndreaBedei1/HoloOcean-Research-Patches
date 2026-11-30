# HoloOcean-Research-Patches

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24687594.svg)](https://doi.org/10.5281/zenodo.24687594)

Source patches and a Windows installer for underwater robotics research in HoloOcean **2.3.0** with Unreal Engine **5.3**. Both profiles let a running simulation rebuild its sonar octree after geometry changes. The second profile also corrects the units of HoloOcean's built-in quadratic drag.

| Profile | Sonar octree | Quadratic drag |
| --- | --- | --- |
| `sonar` | Runtime full and regional rebuild, agent lifecycle fixes, boundary occupancy | Upstream 2.3.0 force scale |
| `sonar-drag` | Same sonar changes | Converts SI newtons to kg·cm/s² before applying the existing force |

The distribution is pinned to upstream tag `v2.3.0` at `49e70552dfd97273b7dfbe755fbe65d7738b24b7`. It requires an authorized HoloOcean checkout or authenticated GitHub access, a local official Windows Ocean 2.3.0 package, Unreal Engine 5.3, and the Windows C++ toolchain. See [installation](docs/INSTALLATION.md) and [third-party notices](THIRD_PARTY_NOTICES.md).

## Install on Windows

```powershell
git clone https://github.com/AndreaBedei1/HoloOcean-Research-Patches.git
Set-Location HoloOcean-Research-Patches
python install.py --help
python install.py --profile sonar --output ../holoocean-sonar --source ../HoloOcean-2.3.0
python install.py --profile sonar-drag --output ../holoocean-sonar-drag --source ../HoloOcean-2.3.0
```

Use a different output directory for each profile or rebuild. The installer clones authorized source, verifies the pinned commit and patch digests, compiles the Win64 executable, copies the installed Ocean package to an isolated runtime, and creates a dedicated Python environment. It writes `provenance.json` and `logs/` to the output.

```powershell
$env:HOLODECKPATH = (Resolve-Path ../holoocean-sonar/runtime).Path
& ../holoocean-sonar/.venv/Scripts/python.exe my_scenario.py
```

After spawning, moving or removing sonar-visible geometry, request a rebuild and advance the simulation until the new data is ready.

```python
# env is an active patched HoloOcean environment.
ticks = env.rebuild_sonar_octree(region=([1, -3, -6], [4, 2, -2]))
for _ in range(ticks):
    state = env.tick()
```

Omit `region` for a full rebuild. Region coordinates are in client-world metres and should include both positions of moved geometry. See [technical details](docs/TECHNICAL_DETAILS.md) and [validation](docs/VALIDATION.md).

## Verify and cite

Run `python -m unittest discover -s tests -v` for the public source checks. The real-engine commands and test coverage are in [validation](docs/VALIDATION.md). See [compatibility](docs/COMPATIBILITY.md) for environment limits, [reproducibility](docs/REPRODUCIBILITY.md) for what to retain, and the [migration guide](docs/MIGRATION.md) for project-specific changes.

Cite Bedei, A. (2026). *HoloOcean-Research-Patches* (v1.0.0). Zenodo. Use the version DOI for experiments and the concept DOI for the software series. Record the profile and executable SHA-256 in experimental methods. [GitHub release](https://github.com/AndreaBedei1/HoloOcean-Research-Patches/releases/tag/v1.0.0) · [Version DOI](https://doi.org/10.5281/zenodo.24687594) · [Concept DOI](https://doi.org/10.5281/zenodo.24687593) · [Citation metadata](CITATION.cff).

Cite HoloOcean separately where appropriate. [HoloOcean publications](https://byu-holoocean.github.io/holoocean-docs/v2.3.0/).
