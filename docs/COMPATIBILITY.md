# Compatibility

| Component | Scope |
| --- | --- |
| HoloOcean | Official private GitHub tag `v2.3.0`, commit `49e70552dfd97273b7dfbe755fbe65d7738b24b7` |
| Engine and package | Epic Launcher Unreal 5.3, Win64 Development target, authorized Windows Ocean 2.3.0 package |
| Python | Patched client from the same source tree, Python 3.11 or newer and NumPy 2 or newer. Native validation used Python 3.14.2 and NumPy 2.5.5. |
| Linux | Source CI can run without Unreal. The Linux engine, installation, and simulation remain unverified. |
| Unreal Editor | Runtime validation uses an isolated packaged process. Multi-world PIE is unsupported because upstream keeps octree state process-wide. |

The two profiles use the same patch series through the sonar fix. `sonar` leaves the upstream quadratic drag scale in place. `sonar-drag` adds the factor-of-100 force conversion. Keep the client, engine and profile together. Build on a new output path when changing profiles.

HoloOcean 2.4.0 and `develop` are outside the supported source revision. The checked upstream 2.4.0 client has no equivalent runtime octree rebuild method. The vehicle-level buoyancy paths examined in 2.4.0 and `develop` still submit an unscaled SI drag vector. Those versions have additional drag code paths that would require their own review. [Authorized upstream](https://github.com/byu-holoocean/HoloOcean) · [Upstream 2.3.0 documentation](https://byu-holoocean.github.io/holoocean-docs/v2.3.0/).

Use a separate runtime per simulator instance to isolate mutable caches and logs. For properties of the original simulations and required project-level comparisons, see [migration](MIGRATION.md).
