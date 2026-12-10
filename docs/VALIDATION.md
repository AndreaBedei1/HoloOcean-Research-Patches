# Validation

## v1.2.0 drag profile verification

All three profiles were prepared with `--prepare-only` from an authorized checkout of upstream `49e70552dfd97273b7dfbe755fbe65d7738b24b7` on Windows 11. The resulting Git trees equal the values recorded in the [historical provenance](historical-provenance.json): `drag` gives `2c86274c85a4bbd956313d8ac3f9328e334d7707` (historical drag), `sonar-drag` gives `19bfdeeccba97e63d4b0359d81973993547db27b` and `sonar` gives `4442861840ce90df6f79462fd66c92597a56dcce`. The `drag` tree changes only `HolodeckBuoyantAgent.cpp`, whose blob `b457d148c5d21e2fe038bd845e96f8ec3de804e9` is identical to the source of the drag-corrected HoloEnergy executable used for its published results. A repeated request returned the recorded preparation. `install.py --check` found every prerequisite on the same machine. Building and running the `drag` profile was not part of this verification: the first build re-runs the profile-aware smoke test, and quantitative use requires the drag check below or HoloEnergy's backend check on the new executable.

## v1.1.0 historical source verification

This release verifies patch identity and the resulting source. The original sonar patch matches all 12 changed source blobs in `a8d3070`. The original drag patch matches HoloVirtualBattery's artifact and resulting C++ blob. Both installer profiles were prepared against the authorized upstream commit and their resulting trees were compared with the recorded values. Each historical executable and its experiment results retain their original provenance. [Source comparison](SONAR_PATCH_COMPARISON.md) · [Historical evidence](historical-provenance.json).

## v1.0.0 runtime evidence

The commands and measurements below describe the v1.0.0 sonar variant. Use the v1.0.0 tag to reproduce that suite. Real-engine validation uses an authorized Windows runtime with one engine per test process, unique IPC names, no LCM sockets, and separate runtime copies for mutable sonar caches.

```powershell
git switch --detach v1.0.0
python install.py --profile sonar --output ../holoocean-v1.0.0-sonar
python install.py --profile sonar-drag --output ../holoocean-v1.0.0-sonar-drag
$sonar = Resolve-Path ../holoocean-v1.0.0-sonar
$both = Resolve-Path ../holoocean-v1.0.0-sonar-drag
& "$sonar/.venv/Scripts/python.exe" tests/engine/validate_sonar.py --package-root "$sonar/runtime/2.3.0/worlds/Ocean" --output sonar.json
& "$both/.venv/Scripts/python.exe" tests/engine/validate_sonar.py --package-root "$both/runtime/2.3.0/worlds/Ocean" --output sonar-drag-sonar.json
& "$sonar/.venv/Scripts/python.exe" tests/engine/validate_drag.py --package-root "$sonar/runtime/2.3.0/worlds/Ocean" --expected-scale 0.01 --output sonar-drag-baseline.json
& "$both/.venv/Scripts/python.exe" tests/engine/validate_drag.py --package-root "$both/runtime/2.3.0/worlds/Ocean" --output sonar-drag-physics.json
& "$sonar/.venv/Scripts/python.exe" tests/engine/validate_sonar.py --package-root (Join-Path $env:LOCALAPPDATA 'holoocean/2.3.0/worlds/Ocean') --upstream-baseline --output stock-sonar.json
```

The validation harness makes a writable copy of the specified package. Windows Job Objects bound the lifetime of each test worker and any descendant engine. The stock control does not depend on the patched rebuild API.

### Recorded Windows results

Both profiles built and installed independently on Windows 11 x64 on 2026-11-30. The toolchain was Unreal Engine 5.3.2, MSVC 14.36.32548 from Visual Studio 2022, Windows SDK 10.0.26100.0, Python 3.14.2 and NumPy 2.5.5. Both installer smoke tests confirmed an engine handshake, a finite pose and removal of a sentinel from the selected map's isolated cache.

| Profile or control | Sonar checks | Drag checks | Executable SHA-256 |
| --- | ---: | ---: | --- |
| `sonar` | 66/66 | 66/66 at the original force scale | `5c7d3227e4f8ab29193302e5e64cc6666997bb8212d579c06be4d05a2d8bfc47` |
| `sonar-drag` | 66/66 | 66/66 at the corrected force scale | `d18623c0057f980c3522b8751a43c62e8465d9542e1571ebfa7620323b08dd5e` |
| Original Ocean 2.3.0 | 9/9 controls | — | `8c206c9cc05c640fb2efea6bd43bda33c585536ab16a931c55780855e7602253` |

The sonar tests checked three sensors on two observers, an initial and a late-spawned buoyant agent, baked geometry against a rangefinder, axis-aligned boxes on cell boundaries, repeated regional rebuilds, untouched cache cells, and stale echoes after a reset. All six rebuilds in each profile produced valid observations at the advertised 21-tick deadline. The original engine detected baked geometry. An independent rangefinder detected the runtime-spawned prop that its three sonar sensors missed.

The drag fixtures measured acceleration due to current and deceleration in still water, including signed X, Y and Z velocities, rotated vehicles, zero relative velocity, quadratic scaling and reference loads. At 60, 100 and 200 Hz the median observed-to-SI force ratio was approximately 0.0100000 for `sonar` and 1.0000000 for `sonar-drag`. At 100 Hz, a stationary HoveringAUV in a +X current of 0.4 m/s received approximately +0.287136 N with `sonar` and +28.713600 N with `sonar-drag`. Tests with other density, coefficient and area combinations cover the force equation at the source level. The native measurements use the stock HoveringAUV parameters.

The [v1.0.0 validation record](windows-validation.json) includes the exact build receipts, Git tree hashes, log hashes, Python dependency versions, sonar observations and drag statistics by update rate. The receipts identify the checkout used to compile those v1.0.0 binaries.

Independent review covered force units and axes, octree pointer lifetime and worker scratch, regional invalidation, Git environment isolation, package provenance and public distribution scope. The known multi-world and collision-overlap limits are described in [technical details](TECHNICAL_DETAILS.md).

The installer also prepared the combined profile from the authenticated upstream GitHub repository without a supplied checkout. A second request against the same preparation returned the recorded tree.

## Historical evidence

The earlier [HoloHybridAutomaton campaign](MIGRATION.md#holohybridautomaton) used its original sonar-only binary. Separately, the [HoloVirtualBattery backend report](https://github.com/AndreaBedei1/HoloVirtualBattery/blob/69654111ae1ae6aa1ff15d74118a8375f9d4c55c/docs/verified_backend_report.md) records a roughly 0.01 observed-to-expected drag ratio on stock 2.3.0 and a roughly 1.0 ratio after the drag correction in runs at 60, 100 and 200 Hz. It records divergent client and physics timesteps at 20 Hz. These are historical runs and retain their own executable identities.
