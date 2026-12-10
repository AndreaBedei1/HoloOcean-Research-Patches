# HoloOcean-Research-Patches

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24687593.svg)](https://doi.org/10.5281/zenodo.24687593)

Original research patches and a Windows installer for HoloOcean **2.3.0** with Unreal Engine **5.3**. The patches are the exact sonar patch of the historical HoloHybridAutomaton engine source `a8d3070` and the original HoloVirtualBattery drag patch. Version 1.2.0 adds a drag-only profile and a prerequisite check.

| Profile | Sonar octree | Quadratic drag |
| --- | --- | --- |
| `sonar` | Original patch. Runtime full and regional rebuild, agent octrees and boundary occupancy. | Upstream 2.3.0 force scale |
| `sonar-drag` | Same original sonar patch | Original drag patch converts SI newtons to kg·cm/s² before applying the existing force |
| `drag` | Upstream 2.3.0 sonar | Same original drag patch, alone. Used by [HoloEnergy](https://github.com/AndreaBedei1/HoloVirtualBattery) |

The v1.0.0 sonar variant is preserved under `patches/reference/`. The `sonar` and `sonar-drag` profiles select the historical sonar patch, as in v1.1.0. The [source comparison](docs/SONAR_PATCH_COMPARISON.md) describes the differences and links the [historical provenance](docs/historical-provenance.json).

The distribution is pinned to upstream tag `v2.3.0` at `49e70552dfd97273b7dfbe755fbe65d7738b24b7`. It requires an authorized HoloOcean checkout or authenticated GitHub access, a local official Windows Ocean 2.3.0 package, Unreal Engine 5.3, and the Windows C++ toolchain. See [installation](docs/INSTALLATION.md) and [third-party notices](THIRD_PARTY_NOTICES.md).

## Install on Windows

```powershell
git clone https://github.com/AndreaBedei1/HoloOcean-Research-Patches.git
Set-Location HoloOcean-Research-Patches
git switch --detach v1.2.0
python install.py --check
python install.py --profile sonar --output ../holoocean-sonar --source ../HoloOcean-2.3.0
python install.py --profile sonar-drag --output ../holoocean-sonar-drag --source ../HoloOcean-2.3.0
python install.py --profile drag --output ../holoocean-drag --source ../HoloOcean-2.3.0
```

Use Python 3.12 if the environment will also run HoloEnergy with DESERT. `--check` reports Python, Git, Unreal Engine 5.3 (found in the default location or from the Epic Launcher record), the Visual Studio C++ tools, the official Ocean 2.3.0 package and access to the pinned HoloOcean source, and builds nothing.

Use a different output directory for each profile or rebuild. The installer never modifies an existing installation. It clones authorized source, verifies the pinned commit and patch digests, compiles the Win64 executable, copies the installed Ocean package to an isolated runtime, and creates a dedicated Python environment. It writes `provenance.json` and `logs/` to the output.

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

Cite Bedei, A. (2026). *HoloOcean-Research-Patches* (v1.2.0). Zenodo. For historical results, also record the original engine source commit, executable SHA-256 and experiment revision. Cite the exact version used for new simulations. [GitHub release](https://github.com/AndreaBedei1/HoloOcean-Research-Patches/releases/tag/v1.2.0) · [Concept DOI (all versions)](https://doi.org/10.5281/zenodo.24687593) · [Citation metadata](CITATION.cff).

Cite HoloOcean separately where appropriate. [HoloOcean publications](https://byu-holoocean.github.io/holoocean-docs/v2.3.0/).
