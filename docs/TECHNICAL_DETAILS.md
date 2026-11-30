# Technical details

## Runtime sonar geometry

HoloOcean 2.3.0 traverses a static scene octree and samples separate octrees for moving buoyant agents. The scene cache persists per map and octree resolution. Changes to static geometry after initialization can leave a new object invisible or an already removed object present as a stale echo.

`rebuild_sonar_octree(region=None)` queues a client command. The game thread invalidates the relevant cache files and drops registered sonar components' in-memory scene trees. Each sensor resumes the normal delayed initialization and capture sequence. The method returns a conservative tick count derived from current client-side sonar capture periods. The command runs when the client ticks. Live buoyant agents are resolved at capture time, and each parallel worker gets a separate scratch row. Per-agent geometry uses its own collision query, while world occupancy uses a 5 mm boundary margin so a surface lying on a cell face can be represented.

Regional rebuilds clear the root inventory and invalidate intersecting cache cells expanded by the occupancy margin. Use a full rebuild after widespread scene changes. Each invocation resets the in-memory sonar state. Unreal logs cache deletion errors and cancels the reset. A filesystem error during regional deletion can leave some targeted files removed.

The occupancy margin, cache regeneration, and lifecycle corrections can alter sonar observations relative to an older binary. A historical campaign must retain its original executable and provenance.

The patch retains HoloOcean's single-world cache state per engine process. Per-agent sweeps still use the first blocking hit, so overlapping collision geometry can mask a vehicle's surface in its octree. Use distinct runtime directories for experiments with different static scene states.

## Drag scaling

Let `u = v_vehicle − v_water`. HoloOcean computes `F = −½ρ C_D A ‖u‖u` in newtons and multiplies it by the submerged fraction. Both velocities are metres per second in Unreal world axes at the force site. The incoming current is converted to those axes upstream. The force unit conversion preserves its existing direction, including the Y sign.

Unreal uses kg·cm/s² for this force call, so one newton corresponds to 100 Unreal force units. `sonar-drag` applies `UEUnitsPerMeter` once before `AddForceAtLocation`. The existing submerged fraction, application point, drag coefficient and area are preserved. Equal water and vehicle velocities imply zero drag, and the drag dot relative velocity is nonpositive. The patch corrects the implementation of HoloOcean's equation. Real-vehicle calibration of mass, geometry, drag coefficients and energy consumption is outside this validation.

For still water, a first explicit velocity update has a factor of roughly `1 − Δt (ρ C_D A / 2m) ‖u‖` in the fully submerged case. Large relative speed, a large drag coefficient or a long physical step can reverse the sign in one update. Historical measurements found that below 30 ticks/s the physics step caps at 1/30 s while the client clock continues at the configured step. For the measured HoloVirtualBattery configurations, 100 Hz was the working choice and 200 Hz was used to assess convergence. Other vehicles and high-drag transients need a timestep sweep. [Historical backend and timestep evidence](https://github.com/AndreaBedei1/HoloVirtualBattery/blob/69654111ae1ae6aa1ff15d74118a8375f9d4c55c/docs/verified_backend_report.md).
