# Installation

## Prerequisites

Use 64-bit Windows with Git, Python 3.11 or newer, the Epic Launcher build of Unreal Engine 5.3 with bundled .NET and UnrealBuildTool, and Visual Studio with x64 C++ tools and a Windows SDK. A GPU capable of running the selected Ocean world is required even with off-screen rendering. Allow space for the upstream source, compilation intermediates and a separate copy of the cooked Ocean package for each profile. [Upstream Windows build guidance](https://byu-holoocean.github.io/holoocean-docs/v2.3.0/develop/start.html).

Follow HoloOcean's access instructions to link GitHub and Epic, accept the invitation and obtain the official Ocean 2.3.0 package. Use the authorized upstream Python client to install that package. The path defaults to `%LOCALAPPDATA%\holoocean\2.3.0\worlds\Ocean`. [Upstream installation and package access](https://byu-holoocean.github.io/holoocean-docs/v2.3.0/usage/installation.html).

## Build and install

Pin the release with `git switch --detach v1.1.0`. Both v1.1.0 profiles select the original `a8d3070` sonar patch. The `sonar-drag` profile adds the original HoloVirtualBattery drag patch. The v1.0.0 sonar variant under `patches/reference/` is retained for comparison. [Patch identities](SONAR_PATCH_COMPARISON.md).

Run this command from a committed checkout of the patch project. `--source` accepts an authorized Git checkout containing the exact upstream commit. With `--source` omitted, configure Git credentials for the official upstream URL. The installer verifies the remote tag before cloning. A source ZIP of upstream lacks the Git object needed for the exact-revision check.

```powershell
python install.py --profile sonar-drag --output ../holoocean-sonar-drag --source ../HoloOcean --ue (Join-Path $env:ProgramFiles 'Epic Games/UE_5.3')
```

Add `--ocean` for a differently located official package. UnrealBuildTool selects the compiler and SDK by default. Use `--compiler-version` and `--windows-sdk` to reproduce a specific toolchain and `--jobs` to set compiler concurrency. Use `--prepare-only` to verify the patched source tree without Unreal, cooked content, or an engine launch. Preparation and a full build each require a separate output directory.

A successful installation can be requested again with the same arguments. The installer checks the recorded patch identity and executable hash. A different profile, a different patch commit, or an interrupted install requires a new output directory. The logs in an interrupted output identify the failing step and are retained.

The output contains the Git-pinned `source/` with its patch delta staged, a private `runtime/`, a Python `.venv/`, `provenance.json` and `logs/`. Point `HOLODECKPATH` at the runtime directory one level above `2.3.0` and use the installed Python executable together with it. Give concurrent simulations separate runtime copies so caches and logs stay isolated.

## Build scope

The installer builds the Holodeck Win64 Development game target against the Epic Launcher engine and pairs it with the local official Ocean 2.3.0 package. It uses upstream's compiled shaders and cooked worlds. Custom projects that change assets, modules, serialization or the Unreal version need their own cook and package verification.
