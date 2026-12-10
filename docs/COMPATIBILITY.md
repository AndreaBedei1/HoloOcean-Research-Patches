# Compatibility

| Component | Scope |
| --- | --- |
| HoloOcean | Official private GitHub tag `v2.3.0`, commit `49e70552dfd97273b7dfbe755fbe65d7738b24b7` |
| Engine and package | Epic Launcher Unreal 5.3, Win64 Development target, authorized Windows Ocean 2.3.0 package |
| Python | Patched client from the same source tree, Python 3.11 or newer and NumPy 2 or newer. The v1.0.0 native validation used Python 3.14.2 and NumPy 2.5.5. |
| Linux | Source CI can run without Unreal. The Linux engine, installation, and simulation remain unverified. |
| Unreal Editor | The recorded v1.0.0 runtime validation used an isolated packaged process. Multi-world PIE is unsupported because upstream keeps octree state process-wide. |

The `sonar` and `sonar-drag` profiles use the original sonar patch. `sonar` leaves the upstream quadratic drag scale in place. `sonar-drag` adds the original factor-of-100 force conversion and was checked as a source composition. `drag` applies only that conversion to upstream v2.3.0 and leaves the upstream sonar unchanged. The v1.0.0 profiles used a later sonar variant. Pin the version, client, engine and profile together. [Source differences](SONAR_PATCH_COMPARISON.md).

HoloOcean 2.4.0 and `develop` are outside the supported source revision. The checked upstream 2.4.0 client has no equivalent runtime octree rebuild method. The vehicle-level buoyancy paths examined in 2.4.0 and `develop` still submit an unscaled SI drag vector. Those versions have additional drag code paths that would require their own review. [Authorized upstream](https://github.com/byu-holoocean/HoloOcean) · [Upstream 2.3.0 documentation](https://byu-holoocean.github.io/holoocean-docs/v2.3.0/).

Use a separate runtime per simulator instance to isolate mutable caches and logs. For properties of the original simulations and required project-level comparisons, see [migration](MIGRATION.md).
