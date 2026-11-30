# Validation

The public source checks run patch integrity and installer tests without upstream access or Unreal. Real-engine validation uses the authorized Windows runtime with one engine per test process, unique IPC names, no LCM sockets, and separate runtime copies for mutable sonar caches.

```powershell
python -m unittest discover -s tests -v
$sonar = Resolve-Path ../holoocean-sonar
$both = Resolve-Path ../holoocean-sonar-drag
& "$sonar/.venv/Scripts/python.exe" tests/engine/validate_sonar.py --package-root "$sonar/runtime/2.3.0/worlds/Ocean" --output sonar.json
& "$both/.venv/Scripts/python.exe" tests/engine/validate_sonar.py --package-root "$both/runtime/2.3.0/worlds/Ocean" --output sonar-drag-sonar.json
& "$sonar/.venv/Scripts/python.exe" tests/engine/validate_drag.py --package-root "$sonar/runtime/2.3.0/worlds/Ocean" --expected-scale 0.01 --output sonar-drag-baseline.json
& "$both/.venv/Scripts/python.exe" tests/engine/validate_drag.py --package-root "$both/runtime/2.3.0/worlds/Ocean" --output sonar-drag-physics.json
```

The sonar test exercises static geometry, runtime updates, removal, repeat and regional rebuilds, and multiple sensors and agents. The physics test measures velocity changes against the expected quadratic drag. These describe the designed test coverage. Outcomes appear below as runs complete.

## Fresh evidence

Engine verification is in progress. A stable release and DOI are pending the release checks.

## Historical evidence

The earlier [HoloHybridAutomaton campaign](MIGRATION.md#holohybridautomaton) used its original sonar-only binary. Separately, the [HoloVirtualBattery backend report](https://github.com/AndreaBedei1/HoloVirtualBattery/blob/69654111ae1ae6aa1ff15d74118a8375f9d4c55c/docs/verified_backend_report.md) records a roughly 0.01 observed-to-expected drag ratio on stock 2.3.0 and a roughly 1.0 ratio after the drag correction in runs at 60, 100 and 200 Hz. It records divergent client and physics timesteps at 20 Hz. These are historical runs and retain their own executable identities.
