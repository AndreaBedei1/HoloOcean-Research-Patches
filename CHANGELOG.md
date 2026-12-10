# Changelog

## 1.2.0

- Add the `drag` profile: the original drag units patch alone on upstream v2.3.0, for projects such as HoloEnergy that need the corrected force without the sonar changes. The `sonar` and `sonar-drag` profiles and all patch bytes are unchanged.
- Add `install.py --check`, which reports the detected prerequisites without building, and find Unreal Engine 5.3 from the Epic Launcher record when it is not in the default folder.
- Make the installation smoke test profile-aware: the `drag` profile checks the engine handshake and pose, the sonar profiles also the octree rebuild command.
- Document the HoloEnergy configuration and why no precompiled executable is published.

## 1.1.0

- Restore the exact 18,519-byte sonar patch exported from HoloHybridAutomaton's historical `a8d3070` engine source.
- Retain the original drag units patch. Both installer profiles use the original sonar patch.
- Preserve the separately reviewed v1.0.0 sonar variant under `patches/reference/` and document the source differences, patch hashes, and historical build provenance.
- Verify the original patch bytes, source files, and profile application. Keep engine runs and measurements associated with their recorded binaries.

## 1.0.0

- Pin the supported source to HoloOcean v2.3.0 and Unreal Engine 5.3.
- Provide runtime sonar octree rebuilds and separate sonar-only and sonar-plus-drag profiles.
- Build and install into an isolated Windows directory with package hashes, build logs and smoke-test evidence.
- Provide source-level checks and genuine simulator validation tools.
