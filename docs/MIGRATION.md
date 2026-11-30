# Migration for existing research projects

Build each candidate in a new output directory from an exact revision of this repository. Keep the original runtime, package, experiment configuration and results with their existing provenance. Compare new runs in a separate location. The Windows examples below assume an authorized HoloOcean 2.3.0 checkout, Unreal Engine 5.3, and the official Windows Ocean 2.3.0 package. Run the installer from this repository and see `python install.py --help` for the source, Unreal, and package overrides.

## HoloHybridAutomaton

Use `sonar`. It preserves the original drag force application and includes the client and engine required by `env.rebuild_sonar_octree()`. The v46 B2 campaign accepted 27 of 27 runs under HoloHybridAutomaton revision `7d8662f6e19e8e7d0cc010963507dfd12b681f2d`. All 54 archived B0/B2 run configurations identify the historical sonar build as `a8d3070` with executable SHA-256 `a5e9aa1fb7756c06b83af3a0896e42e6188f0390dd7a3d3d6e6e0532549fa028`. The consolidated profile has its own source and binary identity. [Public validation report](https://github.com/AndreaBedei1/HoloHybridAutomaton/blob/4a50f4da9d762c7b25aa328207fe59294562e1c7/docs/validation-report.md) · [Paired campaign summary](https://github.com/AndreaBedei1/HoloHybridAutomaton/blob/4a50f4da9d762c7b25aa328207fe59294562e1c7/results/final_paired_validation.json) · [Historical sonar regression receipt](https://github.com/AndreaBedei1/HoloHybridAutomaton/blob/4a50f4da9d762c7b25aa328207fe59294562e1c7/results/calibration/octree_patch/regression.json)

The existing launcher reads `HOLO_FLEET_HOLOOCEAN_ROOT` and expects a legacy `PATCH_INFO.json` in that directory and each sibling slot. Its slot setup script creates private writable caches and verifies executable hashes. The commands below derive the compatibility receipt from the new installation and write new results. Run them in a fresh PowerShell session. Replace the relative checkout paths to match your workspace. [Root loader](https://github.com/AndreaBedei1/HoloHybridAutomaton/blob/4a50f4da9d762c7b25aa328207fe59294562e1c7/holo_fleet/sim/holoocean_setup.py) · [Slot setup script](https://github.com/AndreaBedei1/HoloHybridAutomaton/blob/4a50f4da9d762c7b25aa328207fe59294562e1c7/scripts/prepare_engine_roots.ps1)

```powershell
$fleet = (Resolve-Path -LiteralPath '../HoloHybridAutomaton').Path
$arena = (Resolve-Path -LiteralPath '../HoloDroneCompetition').Path
$installation = Join-Path $env:TEMP ('holo-fleet-sonar-' + [guid]::NewGuid())
python install.py --profile sonar --output $installation
if ($LASTEXITCODE -ne 0) { throw 'The sonar installation failed.' }

$receipt = Get-Content -LiteralPath (Join-Path $installation 'provenance.json') -Raw |
    ConvertFrom-Json
if ($receipt.status -ne 'installed' -or $receipt.profile -ne 'sonar') {
    throw 'A completed sonar installation is required.'
}
$engine = $receipt.unreal_engine
$runtime = Join-Path $installation 'runtime'
@{
    patch = 'sonar-octree-rebuild'
    source = 'HoloOcean-Research-Patches'
    source_commit = $receipt.patch_repository_commit
    upstream_commit = $receipt.upstream_commit
    holoocean = $receipt.upstream_version
    unreal = "$($engine.MajorVersion).$($engine.MinorVersion).$($engine.PatchVersion)"
    exe_sha256 = $receipt.executable_sha256
    built = $receipt.timestamp_utc
} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runtime 'PATCH_INFO.json') -Encoding utf8

$env:HOLO_FLEET_HOLOOCEAN_ROOT = $runtime
$env:MARINE_RACE_ARENA_ROOT = $arena
$env:HOLO_FLEET_ENGINE_SLOTS = '2'
$env:HOLO_FLEET_SLOT_REGISTRY = Join-Path $installation 'fleet-slots'
$py = Join-Path $installation '.venv/Scripts/python.exe'
$validation = Join-Path $installation 'fleet-validation'
New-Item -ItemType Directory -Path $validation | Out-Null
Push-Location $fleet
try {
    & ./scripts/prepare_engine_roots.ps1 -SourceRoot $runtime -Slots 0,1
    & $py -m pip install -e .
    if ($LASTEXITCODE -ne 0) { throw 'The fleet project installation failed.' }
    & $py scripts/verify_engine_isolation.py --out "$validation/isolation" --instances 2
    if ($LASTEXITCODE -ne 0) { throw 'The two-engine isolation check failed.' }
    & $py calibration/octree_rebuild_regression.py --out "$validation/octree-regression.json"
    if ($LASTEXITCODE -ne 0) { throw 'The fleet sonar regression failed.' }
} finally {
    Pop-Location
}
```

Before claiming campaign equivalence, run the original v46 matrix with the archived scenario and package settings and compare terminal outcomes, P1–P3 metrics, and sonar and vehicle traces. Keep the baseline record tied to the historical binary above and record the new executable hash on the rerun. The existing campaign documentation gives the inputs and audit procedure. [v46 reproduction steps](https://github.com/AndreaBedei1/HoloHybridAutomaton/blob/4a50f4da9d762c7b25aa328207fe59294562e1c7/docs/validation-report.md#7-reproduction)

## BlueROV2-Sim2Real

The historical Linux ArduSub SITL experiments use the stock 2.3.0 Ocean binary and leave the bridge's drag compensation enabled. The bridge computes the missing 99% in still water using the last observed velocity and a submerged-fraction approximation. The same bridge compensation would add drag on top of the native correction in `sonar-drag`. Keep the bridge setting for the historical executable and for a `sonar` comparison that uses the stock force law. [Phase 2 reproduction guide](https://github.com/AndreaBedei1/BlueROV2-Sim2Real/blob/4f4c5b9f2bce2d7993c4be760371ff59a26053b6/docs/phase2/REPRODUCE.md) · [Compensation implementation](https://github.com/AndreaBedei1/BlueROV2-Sim2Real/blob/4f4c5b9f2bce2d7993c4be760371ff59a26053b6/src/bluerov2_sim2real/drag.py)

For a future corrected backend compatible with the bridge's platform, select `sonar-drag`, point `HOLODECKPATH` at its isolated package root, and run the bridge with `--no-drag-compensation`. Python callers pass `drag_compensation=False` to `HoloOceanBackend`. Keep the same tested 200 Hz SITL/bridge rate for the comparison and supply the matching unused SITL instance and a new output directory.

```sh
export HOLODECKPATH="/path/to/isolated/runtime"
python scripts/run_bridge.py --backend holoocean --no-drag-compensation \
    --rate 200 --instance "$SITL_INSTANCE" --out results/patched-comparison
```

The current bridge runner targets Linux. It uses `signal.SIGHUP` and records the executable hash from the Linux package layout. The Windows package from this installer therefore cannot substitute into the current reproduction commands. Use the historical Linux environment until a corrected Linux engine is verified or the bridge is ported and validated on Windows. Before adopting either route, confirm that the run manifest records `drag_compensation: false` and that the corrected engine passes the stage-one force and frame checks and the lockstep axis, depth, and soak experiments with the new executable. [Bridge launch and manifest code](https://github.com/AndreaBedei1/BlueROV2-Sim2Real/blob/4f4c5b9f2bce2d7993c4be760371ff59a26053b6/scripts/run_bridge.py) · [Physics audit](https://github.com/AndreaBedei1/BlueROV2-Sim2Real/blob/4f4c5b9f2bce2d7993c4be760371ff59a26053b6/docs/phase1/simulator-review/holoocean-physics-audit.it.md)

## HoloEnergy (HoloVirtualBattery)

Use `sonar-drag` for new native BlueROV2 energy studies. HoloEnergy passes the current to the simulator in native mode and computes energy from the actuator effort. Its native verification checks the backend and applies no external drag scaling. Historical final experiments used the separate drag-corrected backend at 100 Hz and record its identity per run. The earlier verified-build receipt identifies SHA-256 `4d6c2d46be8703758fbe4e9b62a99d4037aec0e220cca3a60b22b488d441684a`. The consolidated profile requires a new backend check and new run provenance. [Backend compatibility](https://github.com/AndreaBedei1/HoloVirtualBattery/blob/69654111ae1ae6aa1ff15d74118a8375f9d4c55c/docs/holoocean_compatibility.md) · [Historical build receipt](https://github.com/AndreaBedei1/HoloVirtualBattery/blob/69654111ae1ae6aa1ff15d74118a8375f9d4c55c/sources/verified_backend/build_provenance/patched-after_manifest.json) · [Final experiment protocol](https://github.com/AndreaBedei1/HoloVirtualBattery/blob/03e6484c76c0707860314ea98bd9f5bd139f4dd9/docs/paper/FINAL_EXPERIMENTS.md)

Use a HoloVirtualBattery revision that contains the native workflow, such as the one linked above. From the patch repository, install the combined profile. In a new PowerShell session, point the check to the isolated package and the patched source checkout. Require reported PASS for the current and still-water drag, and require the physics step to agree with the requested 100 Hz client rate.

```powershell
$battery = (Resolve-Path -LiteralPath '../HoloVirtualBattery').Path
$installation = Join-Path $env:TEMP ('holo-energy-drag-' + [guid]::NewGuid())
python install.py --profile sonar-drag --output $installation
if ($LASTEXITCODE -ne 0) { throw 'The sonar-drag installation failed.' }

$env:HOLODECKPATH = Join-Path $installation 'runtime'
$py = Join-Path $installation '.venv/Scripts/python.exe'
$exe = Join-Path $env:HOLODECKPATH '2.3.0/worlds/Ocean/Windows/Holodeck/Binaries/Win64/Holodeck.exe'
$source = Join-Path $installation 'source'
Push-Location $battery
try {
    & $py -m pip install -e .
    if ($LASTEXITCODE -ne 0) { throw 'The battery project installation failed.' }
    & $py tools/check_holoocean_backend.py --binary $exe --source-dir $source `
        --ticks-per-sec 100 --output "$installation/energy-backend-check.json"
    if ($LASTEXITCODE -ne 0) { throw 'The energy backend check failed.' }
} finally {
    Pop-Location
}
```

For a representative closed-loop comparison, feed `$exe` and `$source` to `experiments/run_final_experiments.py` with an explicit new `--output-dir`. Start with the native station-keeping and transit cases in the project's EXP5 group. Compare actuator effort, position/velocity traces, and energy totals at the original rate and configuration. Preserve the old energy results and their recorded dependency versions. The 100 Hz setting is the historical BlueROV2 baseline. Recheck stability when changing mass, drag coefficient, speed, current or tick rate. [Backend check](https://github.com/AndreaBedei1/HoloVirtualBattery/blob/03e6484c76c0707860314ea98bd9f5bd139f4dd9/tools/check_holoocean_backend.py) · [Timestep report](https://github.com/AndreaBedei1/HoloVirtualBattery/blob/69654111ae1ae6aa1ff15d74118a8375f9d4c55c/docs/holoocean_timestep_report.md)

## HoloOceanSpawner and sonar mapping

HoloOceanSpawner has an independent custom-world path with `SpawnAsset`, `ClearSpawned`, and `RespawnFromConfig` commands, its own Unreal content, and an octree dirty-flag mechanism. Use its existing environment for scenes that need those interfaces. For new scenarios using stock HoloOcean prop functions, start with `sonar`, queue the supported geometry changes, call `env.rebuild_sonar_octree()`, then tick until a fresh capture. When porting a custom world separately, reconcile the overlapping octree logic and verify its custom spawn, clear, respawn, and multi-sensor paths on the exact target before adopting it. [Spawner implementation and workspace requirements](https://github.com/AndreaBedei1/HoloOceanSpawner/blob/38ffd153a0a87671d546cfdc9404e46e0b8b4cce/README.md) · [Custom command reference](https://github.com/AndreaBedei1/HoloOceanSpawner/blob/38ffd153a0a87671d546cfdc9404e46e0b8b4cce/engine/Content/Config/runtime_world_commands_README.md)

HoloBathymetry (local PointsSonar project, revision `914f4d7610de3224e6f5346ffd4d4668b9ab141a`) uses Linux, ROS 2 Jazzy, HoloOcean 2.3.0, the Dam world, and the official bridge's `ProfilingSonar` encoder. Keep that platform for existing maps and ROS bags. Once a compatible Linux `sonar` build has been verified, pin the bridge revision and use a fresh runtime cache. Compare the same mission's ping geometry and timestamps, SONAR image frame and ordering, map coverage, and depth error against the existing ground-truth protocol. If the scene moves at runtime, the owner of the HoloOcean environment must issue the rebuild and allow fresh captures before publishing. Existing recorded and live Surveyor data continue to use the project's real-data path. [Official bridge revision](https://github.com/byu-holoocean/holoocean-ros/commit/83f90813ef60007c0df9aeeeaebcc307c3bab38d)

## Cite the exact installation

For new work, cite [CITATION.cff](../CITATION.cff) and the upstream simulator, and record the patch revision, profile, upstream revision, Unreal and Python versions, executable SHA-256, world/package, tick rate, and downstream configuration and revision. Archive the installation's `provenance.json` with the experiment metadata. Until a version DOI is minted, cite the patch commit's permanent GitHub URL. After publication, cite the version DOI for the corresponding release and retain the profile and binary hash in the methods or run record.
