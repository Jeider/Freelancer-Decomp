# Asteroid fields from afar (port-only, RP9)

How the port draws an asteroid field beyond the near field (cubes, billboards, dynamic asteroids). Retail
draws a vertical textured ribbon (`[Band]`, `BandBuildExclusionRings` / `CliAsteroidDrawFarPiece`) lit once
into vertex colours and hidden when you look along it. Every FL_MOD field zone is a thick ellipsoid, so a
cylinder wall around a blob reads wrong, and at Freelancer's scale (fields 15-25 km across, seen from 5-70 km)
the big rocks are resolvable points: 100 m at 20 km is about 10 px.

## Exterior depth and small rocks (2026-12-22)

In the Sigma-8 capture the crater moon is about 26 km away and the fifth field
is about 56 km away. Bucket 2 draws that moon without writing Z. The previous
rock projection also assigned a single Z value to all geometry beyond the
scene far plane. This left the moon unprotected and even the front and back
faces of a single rock could overwrite each other in submission order.

The exterior field list is prepared once. Before the scene writes depth, the
distant slice projects with `z/w = 1 - sceneFar / viewDepth` and clears only Z
when finished. The ordinary slice follows opaque objects and clips any remaining
fragments beyond the same plane. Both slices test the camera-to-fragment
segment against up to 16 visible distant planets and moons, nearest first.
The local fog composite retains its original projection and draw order.

The Tagaki capture includes two overlapping fields at roughly 60 and 82 km.
Fixed-scale mesh decorations below three pixels of projected bounding radius
use a filtered, lit quad with the same placement stream. The mesh returns
between three and four pixels and the quad fades out between four and five.
The full mesh remains available if the small shader or buffers cannot load.
The shader pair is registered for startup precompilation and can also compile
on demand when the system is prepared.

Run `python tools/nebula_control/check_far_depth.py` for the hidden D3D9 probe.
It checks order reversal, partial occultation, the 21 km crossing, and the
edge of the small LOD. It compares a one-pixel pan over 17 frames with 465
instances of the Tagaki A mesh, controlled lighting and white albedo.
The RTX 5080 run measured normalized frame differences of 0.19195 and 0.06999
with a total intensity ratio of 0.999. This is a controlled motion metric.
Actual in-game appearance and frame time still require a flight check.
Update the client and the three shader sources together.

## Server asteroid navigation follow-up (2026-12-02)

### Native obstacle priority and small asteroid turns (3 December, later)

After the placement fix was installed, the user reported hitting a jump gate
without an avoidance attempt. The scope remains **server asteroid avoidance
only**; ordinary gates/stations must keep their existing behavior. Inspection
found an ordering defect in Common: `SelectAvoidancePoint` returned the
asteroid command before asking `Avoidance.GetAvoidPoint`. This also prevented
`RefreshAvoidance` from reaching its second native path, `SelectObstacleDirection`.
Thus a nearby rock could suppress an existing native obstacle maneuver. The
specific gate collision was not captured; this is a reproduced dispatch defect.

`SelectAvoidancePoint` now retains the native choices. `RefreshAvoidance` runs
the asteroid controller only after both native paths have no command. A native
point or nudge clears the automatic asteroid strafe; held manual input remains
owned by the player. Native collision detectors, route geometry, clearances,
target exclusions and NPC rules were not changed by this correction.

The requested course adjustment is limited to 15 degrees **from the route
heading**, not accumulated from the previous correction. It ramps up as the
forecast contact approaches, assists the already selected strafe, and is used
only if its swept path is clear of the sampled rocks. Braking and strafe remain
available; passing the obstacle releases the correction. The wrapper now
passes that direction as the avoidance point instead of always using the goal.

The fixture compiles the production `SelectAvoidancePoint` and `RefreshAvoidance`
with native detector results supplied by the test. The regression failed before
the correction: an active rock maneuver overrode the gate point. Tests now
cover both point/nudge priority with and without rocks, clearing held automatic
strafe, dock-target exclusion, zone/reaction priority, disabled steering and NPCs.
Movement fixtures consume the returned heading, check the 15-degree cap and
collision-free progress around three Badlands yaw angles at normal/cruise speed.
These are offline behavior/drag tests, not a replay of native angular steering
or proof of the user's exact collision. Common-only compilation passed with
4187 exports preserved and 1070 imports checked. Common.dll and its current
symbols are installed and hash-verified; other guarded modules/settings are
unchanged. The receipt is `handoff/navigation/installed.json`; 530.3 MiB of
temporary build/test binaries were removed. Repeat the gate approach and
Badlands flight in the game to validate the result visually.

### Movement-only disappearance: refused promotion (3 December)

PID 31920 was sampled in three 45-second timelines, with foreground-only
screenshots. Records are `disappear_dec03*.jsonl` and `dec03_view/`,
`dec03_close/`, `dec03_sync/` under the navigation output directory. Reading
was asynchronous: neither the game thread nor the process was suspended.
Nearby active bodies in these samples remained alive; no active-body removal
below 900 m or death transition was captured. This does not prove that the
particular reported disappearance at about 200 m has been identified.

The timeline does capture decorative keys becoming `Blocked` on approach.
Key 1125749582987284 first becomes blocked at 21:25:30.571 UTC on 2 December
(3 December local time). Its proposed position is
(20865.544922, 769.961365, -34242.054688), next to active body 826/key
1688699536408597 at (21135.955078, 762.392334, -34338.132812), 287 m away.
The old placement query used the visual radius, 156.103 m, multiplied by 1.5,
and treated any broad-query candidate as a collision. Upright Badlands SUR
bounds are much narrower horizontally. The client deliberately hides `Blocked`
decorations, so this false placement refusal removes the visible rock instead
of promoting it to physics.

Procedural models now retain their root SUR part with the loaded archetype.
The root is looked up by the engine instance CRC, as in native physics creation.
Placement first searches the existing broad sphere, then checks oriented SUR
boxes on 15 separating axes against each candidate. The free-spin pose is
advanced before testing, so it matches the body that will be created. Full
candidate buffers grow before accepting a placement; invalid/missing bounds
remain conservative. True intersections and zone exclusions still block
creation. Legacy random-field placement retains its existing sphere check.

The production-code fixture reproduces the captured pair: the old sphere path
refuses it, the SUR path accepts it, and an already blocked record can create
a live body. Additional cases cover actual overlap, yaw, tilted pillars,
missing bounds and a collision beyond the first 32 query results. The complete
handoff/89-field regression passed. Server-only compilation passed with 542
exports preserved and 1070 imports checked. It links against the actual installed
Common exports, not the stale repository import library. Installation initially
waited for the new game process to close; Server.dll and its current symbols
are now installed and hash-verified. The receipt is
`handoff/placement/installed.json`; 99.3 MiB of task build/test binaries were
removed after verification. No renderer, shader, density, INI or physics
activation distance was changed. Verify the movement-only disappearance in
rh_mnh after installation; this correction is not proof that every reported
visual disappearance has the same cause.

### Stop after passing a rock (2 December, latest)

The next report was a stop after a lateral pass, alongside another close
disappearance. PID 55024 snapshots `disappear_live_01..03.json` are under
`out/graphics_settings/nebula_asteroid_mesh/handoff/navigation/`. The first
snapshot has 24 active and 16 blocked records, no deaths; rock 412 remains
active about 123 m from the sampled ship position, with native visual ownership.
The second snapshot has an active automatic right strafe, path kind 6 and full
throttle scale, without the brake flag. These non-atomic snapshots do not catch
the reported stop/disappearance. The process exited before snapshot four.

A separate deterministic regression reproduced unnecessary braking: after
passing a rock, a held strafe leads into another rock while releasing strafe
leaves a clear full-speed route. The selector previously tested only the held
side before reducing throttle. It now tests full forward speed without strafe
first, including lateral inertia under drag. Direction persistence applies
only while that lateral maneuver is still needed. The regression failed before
the correction and passes afterwards, together with the existing motion and
production input/wrapper tests. This is a demonstrated algorithm defect, not
proof of the exact cause of the user's uncaptured stop.

Common.dll and current symbols were rebuilt and installed with 4183 exports
preserved and 1070 imports checked. Installed hashes and guarded files passed;
530.3 MiB of task build/test binaries were cleaned. No client/server lifetime,
rendering thresholds, models or generated INIs changed in this correction.
The inspector now accepts `--handoff --handoff-seconds 45` to write a JSONL
timeline beside its initial snapshot. It retains loaded symbols and records
per-section read times; it neither suspends nor writes the game process.
Syntax/CLI were checked; live timeline validation awaits the user's next run.
**The close disappearance remains unresolved**, not folded into the brake fix.

The user reported excessive avoidance and an asteroid disappearing at about
200 m in **rh_mnh Badlands**. Correction to the initial diagnosis: its field
**is** in `pythonlancer_asteroid_fields.inl`; PID 35452 also confirmed a live
procedural cache for `Zone_rh_mnh_ast1_asteroids`, with no legacy population.
The earlier ku_tgk snapshot does not diagnose this report. Installed Badlands SUR bounds are
(-10.035, -151.082, -31.938)..(53.421, 123.459, 30.842), with a 145.54 m sphere.
That sphere grossly exaggerates the sideways size of the upright pillar.

The player now uses swept, oriented SUR extents for both hulls, with a 2 m gap;
the sphere remains a fallback when a collision shape is unavailable. Cruise
prediction uses cruise speed/drag. A safe strafe does not inhibit cruise; an
unavoidable contact within 0.35 seconds requests emergency braking. Side choice
is retained through the maneuver. NPCs retain native avoidance. The third native
obstacle scan also excludes these rocks for the player, and the client route
graph no longer turns server rocks into global hazards with the additional
300 m station clearance. Other route hazards remain unchanged.

Production-code fixtures passed: narrow upright and rotated bounds, unchanged
heading, side persistence, moving obstacles, cruise without a stop, imminent
contact, manual strafe ownership, native cruise gate, and map/F2 station routes.
Common and client plus symbols were installed and hash-verified separately;
4182/71 installed exports and 1070 imports were verified. About 1 GiB of task
build copies were removed. Receipts: `handoff/navigation/installed.json` and
`handoff/navigation/route/installed.json` under this topic's output directory.

**Still unresolved:** the particular close disappearance was not captured.
The two rh_mnh snapshots contain no dead records (589/1205 total records,
22/25 active, 15/20 blocked), but do not span the specific visual event closely
enough to identify it. The legacy forward proximity regression cannot validate
this procedural case. The handoff inspector also reads native client draw flags
and the Common pathfinder/strafe state. Capture the event before changing lifetime
or rendering distances; distinguish destruction, blocked physical placement and
native/proxy rendering. No generated INI, model, shader, density or server
lifetime was changed by the navigation follow-up.

### Preventive strafe and manual A/D follow-up (2 December, later)

The user rejected the first correction: automatic strafe began only after a stop,
and A/D cancelled F2. `SetPlayerStrafeBurst` explicitly called
`PlayerRoute::Cancel(true)`; this call is removed. Common now distinguishes held
manual strafe from its own command even when both choose the same direction.
The keyboard release returns control to avoidance without cancelling the route.

The fixed two-second prediction also missed slow lateral escape. Forecast time
now includes the narrow-side distance from oriented SUR bounds, lateral terminal
speed, drag response and a 0.4-second margin, capped at six seconds. This expands
the local search horizon, not the collision bounds. Reduced throttle prefers a
safe lateral exit to the stationary trajectory; when a full pass is impossible,
braking can start together with a safe short strafe rather than waiting to stop.
Cruise still breaks only for imminent contact (0.35 seconds).

Offline motion tests with the installed Badlands dimensions, 16.7 m/s lateral
top speed and three yaw angles start normal-speed strafe at 300--372 m and pass
without stopping. At 300 m/s with a rock first available at 1 km, strafe starts
immediately; emergency braking can still be necessary. Tests check clearance
through the pass and the first brake's contact time. Production client input
and Common dispatch are exercised together, including held A/D, release,
F2 retention and locked flight-action input. These are offline checks, not a
claim of a verified in-game result; PID 35452 had exited before the next capture.

This follow-up is installed: Common and client with matching symbols, installed
hashes verified, 4183/71 exports and 1070 imports checked against the current game.
The client receipt also guards the installed Common files. Task staging binaries,
intermediates and test executables were removed after verification (1041 MiB);
source, reports and current installed symbols remain. No game was launched.

## Badlands upright orientation (2026-12-02)

The random full quaternion introduced by the procedural near layer and far
mesh instances tilted the tall Badlands pillars. The active Pythonlancer
`rh_mnh_ast1_asteroids.ini` has empty `[Cube]`/`[Field]` sections; its original
dynamic implementation spawned with identity orientation. Retail's separate
`li01_badlands_asteroids.ini` limits cube X/Z rotations to 0/180 degrees, but
those cube presets never applied to dynamic or procedural objects.
The actual `badlands_large.3db` extends approximately 63.46 x 274.54 x 62.78 m
along XYZ: Y is the authored upright axis.

Added `upright = 1` to Pythonlancer's Badlands `[DynamicAsteroids]` template and
preserved it in the `[ServerDynamicAsteroids]` converter. This is an explicit per-entry
option, not a model-name test. It removes initial pitch/roll while retaining
deterministic random yaw. Unchanged random draws preserve positions, keys,
models and colours. Both mesh layers take the option from the dynamic entry;
the server applies it when first creating a state. Authoritative entries replace
the initial recipe afterwards, so collision-induced tilt is not straightened.
The existing OS-Y spin agrees between the shader and physical body. No shader,
mesh, LOD, buffer layout, population density or wire protocol changes.

The initial generated rh_mnh INI patch was rejected by the user before
installation. The source change is now published in
`D:/Games/FL_MOD/Assets/Pythonlancer/universe/content/asteroid_definition.py`.
Only the user runs Pythonlancer generation; generated INIs are never patched or
included in runtime packages. The rejected staged INI was removed and the tool's
DATA writing path deleted. Template/converter checks run in memory without DATA
output. Controlled production-code tests cover the server INI parser,
spawn orientation, 1000 seeds over 10000 seconds of spin, mixed upright/free
client models, retained collision tilt through sparse updates/full cell builds,
and the existing 89-field server/client lifecycle suite. Client and Server builds
passed with installed exports preserved (71/542) and 1070 imports checked.
The package and reports are under
`D:/work/Freelancer-Decomp/out/graphics_settings/nebula_asteroid_mesh/handoff/upright/`.
The subsequent cargo-loading rebuild installed client/Server and matching PDBs
on 2026-12-02 at 18:55 Moscow time. All eight upright implementation source hashes
match that build's receipt, and all four installed binary/symbol hashes match
`out/cargo_loading/installed.json`. The user-generated rh_mnh INI now contains
the four upright entries. This task did not write that generated INI. The earlier
"not installed" status is superseded; no further runtime installation is needed.
Evidence is recorded in `upright/included_in_rebuild.json` beneath the topic path
above; redundant task build/probe binaries have been removed. No in-game visual
acceptance is claimed. Restart the session to discard old cached random poses.

## Current indexed decorations (2026-11-26)

The native model rollout now covers Pythonlancer's asteroid families, including
all nine super skins and static giant rocks. The inventory follows 68 registered
active systems and 234 distinct field files. In total, 85 shared models have 2–7
real levels; 18 previously uncovered static/mining/giant models were generated and
reviewed in this pass. Three small debris meshes retain their original single
level because candidate reductions broke their UVs or separate details. Mines,
Dyson architecture and the authored cargo-container wreck are excluded.

All 115 matching Solar definitions (including existing OM15 trial aliases) now
have one non-empty interval per actual mesh level. The seven-level reference is
`0, 1000, 2000, 4000, 6000, 8000, 10000, 15000`; fewer-level models resample that
curve, and each archetype scales it to its OWN original terminal distance.
Existing limits of 15000, 20000, 25000, 30000 and 100000 are preserved exactly.
The 22 super definitions keep their already-correct 15000 policy. These are literal
INI values; engine distance scaling is unchanged. Only 93 definitions needed edits.

Current installation/verification: `tools/nebula_control/install_native_asteroid_world.py`.
Inventory, installation record, configuration patch and additional GPU review are
under `out/graphics_settings/nebula_asteroid_mesh/lod/native/pythonlancer/`.
Original editing sources remain in the sibling `source_originals/`. This record
supersedes earlier whole-file solararch/model guards in `super_install/` and
`om15_trial/`. Installed staging/package/probe binaries were removed after checking.
Shared archetype/model paths are unchanged, so Pythonlancer placement templates
already refer to the updated assets; no world regeneration was run.

Validation reopens every export and checks exact LOD0 corners, UVs, normals,
materials, semantic owners, Cons, hardpoints and per-part levels. Every successive
level has fewer vertices. New assets were compared in 12 offline GPU views;
collapsed wedge/plate candidates were rejected and the accepted files re-exported
with fresh private salts. The old ice_crystal_base has a pre-existing unresolved
material CRC on 19 LOD0 triangles: only the offline review substitutes a labelled
white diagnostic surface; the game asset retains its original material reference.
This is not a game run or an FPS measurement.

Server bodies and static Solar objects use these native LOD ranges. The legacy
local DynamicAsteroids renderer still copies LOD0 at load (18 field files have
nonzero local populations); legacy Cube geometry likewise needs separate renderer
work to switch levels. Model installation alone does not change those draw paths.
The rollout does not change procedural decoration shaders, their indexed buffers,
field counts, dust, nebulae, SUR, physical handoff or physics.

The distant layer now requires an authored `[Band]` (`FCliAsteroid::FlagF8`), including
fields with an explicit `[FarRocks]`. A Band field without FarRocks receives the mesh
default; `far_rocks_auto` is no longer an additional gate. Explicit field counts,
scales and outer ranges remain authoritative. The master/quality/capability gates
still apply. The procedural near layer is a separate entry and does not require Band.
It is enabled in the original OM15 zone and all 13 Ku Tagaki asteroid fields. The
client/server registries now key recipes, snapshots, clocks, changes and native
handoff by zone; the server retains separate histories per system and zone. Native
object IDs resolve to a zone plus cell key. The physical cap (2048) and creation
budget (32 per update) are shared by the system. Normal random server population is
skipped in successfully opted-in fields. No DATA edits were needed for Ku Tagaki.
The current OM15 field has no Band, so this update does not enable a distant layer
there or invent new band parameters.

Both mesh layers use the reviewed native LOD chains embedded by
`tools/nebula_control/build_decor_lods.py`: 61 single-part models, 41 distinct geometry
chains, up to seven levels. Each chain shares its LOD0 origin/bounds, with the original
distant centering and authored instance scale preserved. Selection uses apparent
radius, FOV and 10% hysteresis. Exactly one LOD is submitted per instance. Unmatched
edited meshes retain their native geometry with indexed drawing.

All RP9 nonphysical asteroid paths now use real indices: instanced mesh decorations,
FarRocks quads (four vertices/six indices) and native flat asteroid sprites. Complete
vertex attributes are deduplicated, preserving UV/normal/colour seams. Static geometry
and immutable 32-bit indices retain CPU backing for device recreation; native sprite
batches use the existing 16-bit indexed renderer. Stable placement/LOD buckets do not
upload again while the camera and placement state remain unchanged. The new Ex slots
are appended and gated by the size-versioned `bIndexedDecorations` capability. Missing
capability or failed geometry leaves the authored rendering path available.

With a prepared near cache, the two layers exchange coverage over 4500–6000 metres:
near weight is `1-smoothstep(4500,6000,d)`, distant weight its complement. A stable
8x8 pixel threshold dissolves the silhouettes without shrinking their geometry or
alpha-blending overlapping rock faces. The distant layer retains coverage if the
near cache is not prepared. These are different populations/scales, not a morph of
one distant rock into one nearby body; matching coverage weights alone does not
guarantee constant perceived density. Actual in-game appearance still needs review.
Existing near-to-native-body handoff, collision, spin and physics distances are kept.
All asteroid exclusions are checked with the scaled model radius. Nebula assets and
volume shaders are unchanged.

Rock mesh decorations use `asteroid_simple.hlsl` (albedo and vertex lighting). The
physical procedural bodies now ramp their native relief from zero at 900 m to full
at 300 m (smoothstep), below both physical activation radii. Normals, cavity,
parallax and finish gain share this weight. The existing 0.75-second object age
envelope also smooths close arrivals. This addresses the abrupt appearance of
strong ridges when a cheap decoration becomes a native physical body, without
adding expensive relief to the distant decorations. Base shading/mesh LODs are
not morphed; this does not claim pixel-identical complete proxy/native materials.
Unmarked native rocks, debris and solars retain their original relief. The scope
uses bit 12 and bits 24..31 of `SetLocalShadowReceiver`, independent of spawn
opacity and fog flags; no interface slot was added. A separate depth-writing
dissolve pass is unnecessary for the simple shader.
`far_rocks_static_vb=0` no longer selects expanded upload drawing for these paths.

Relief transition validation uses actual RP9 and all three installed Ku Tagaki
meshes with the installed rock settings. Full strength matches the unscoped
native shader pixel-for-pixel; zero removes both normals and cavity. All 255
encoded intermediate steps retain opaque coverage, with mean adjacent colour
changes below 0.273/255 in the fixed fixture. CPU checks cover approach and
arrival envelopes; GPU checks cover scope reset and independent fog/opacity
flags. These are offline checks, not an in-flight visual acceptance. Tools and
installation record: `tools/nebula_control/*_asteroid_material.py` and
`out/graphics_settings/nebula_asteroid_mesh/handoff/material_transition/`.

Standalone checks cover indexed/expanded pixel equivalence, generated topology,
production LOD grouping, stationary uploads, complementary threshold math and the
actual RP9 draw/buffer API including device Reset. RTX 5080, 1280x720, 5429 visible
test decorations: expanded/native 0.1575 ms, indexed/native 0.1459 ms, indexed/LOD
0.0708 ms (GPU medians; not full-game frame times). The complementary-silhouette
fixture verifies coverage math, not the artistic density of differently scaled layers.

The subsequent Ku Tagaki expansion passed the production client/server lifecycle
fixtures with 13 interleaved field snapshots, same-key isolation, native draw and
dirty-queue ownership, pushing/death, unload/reload and world reset. A read-only
audit matched all 39 decorative/physical recipe pairs to the three installed models
and seven embedded LODs. Native physical meshes/materials/SUR remain unchanged.
Current client/Server installation and checks:
`D:\work\Freelancer-Decomp\out\graphics_settings\nebula_asteroid_mesh\handoff\ku_tgk`.
This supersedes the previous decor installation's client/Server guard hashes.

Installed to `D:\Games\FL_MOD`: RP9/client and their current symbols plus the two
asteroid shaders. No DATA edits, no cache flush and no game launch. Sources, checks,
previews and installation hashes are under
`D:\work\Freelancer-Decomp\out\graphics_settings\nebula_asteroid_mesh\lod\decor`.
Entry points: `build_decor.py`, `check_decor.py`, `install_decor.py` in
`D:\work\Freelancer-Decomp\tools\nebula_control`. The older three-level checker is
a historical fixture; use `check_decor.py` for the current seven-level batching code.

## Historical FarRocks baseline ([FarRocks], 2026-10-24, v3)

This section records the earlier renderer. Current gates, indexed buffers, mesh LODs
and paired-layer transitions are described above and supersede those details below.

Code: `Client/far_rocks.cpp`, shader `DATA_EXTRA/SHADERS/far_rocks.hlsl`, hooks in `cli_asteroid.cpp`
(parse, forget, band skip, `CliAsteroidGetFarInfo`), `space_scene_obj_draw.cpp` (draw), `render_ex.cpp`
(shutdown). A fixed per-field set of camera-facing quads fills the zone ellipsoid, clumpy. Each rock is drawn as a
lit lumpy sphere (outline from two sine harmonics, sphere normal with a bump) and wears the diffuse texture of one
of the field's dynamic asteroids, so from afar the rocks look like the ones that fly inside the field. Lit as a
whole field (sun N.L at the impostor normal plus system ambient), alpha blended and depth tested against the
scene. It fades in where the billboards end and out where the band fades out.

History: v1 was the procedural lumpy sphere (glints, spin, screen-door fade, depth write, no texture). v2 replaced
it with the billboards' texture on flat sprites (no flicker, cross-fade with the billboards) but the flat sprites
were rejected. v3 is v1's shape with v2's fixes: no `clip` / dither (outline and fades are alpha), no spin (a
static per-rock turn from the seed), per-field lighting, the dynamic asteroids' texture and tint. The current
renderer splits large, opaque rocks (alpha cutout and depth write) from small or fading rocks (alpha blend).

Switches (`bin/nomad_legacy_engine.ini [Render]`): `far_rocks = 1` (master), `far_rocks_auto = 0` (1 = every field with a
`[Band]` and no `[FarRocks]` gets a default one that replaces the band; for testing without data edits),
`far_rocks_max_total = 24000` (rocks drawn per frame, shared proportionally among visible fields),
`far_rocks_static_vb = 1` (each field's rocks in a static GPU vertex buffer, uploaded once; 0 = sent every frame
with `DrawExPrimitiveUp`). Also off with the Effects option off, the Asteroids option off, or Asteroid Ext
outside 1..2 (the band's own gates), and on RP8.

### Data

`[FarRocks]` in a field ini (any order against the other sections); every key is optional, the defaults come
from the field's other sections and are read when the rocks are built.

| key | default | meaning |
|---|---|---|
| `type` | rock | `mesh` (also `debris`, for compatibility) instances the actual geometry of up to four dynamic asteroid models from this field; missing geometry or unsupported GPU keeps the old layers |
| `count` | 8000 | rocks generated for the field (500..20000) |
| `size` | 15, 250 | min, max rock radius in metres (the quad's half size) |
| `model_scale` | 0 | debris only: positive value scales each authored model by this factor instead of choosing a radius from `size`; actual bounds feed exclusions, size classes and frustum culling |
| `size_power` | 2.6 | slope q of the radius pdf r^-q (q > 1): many small, few big |
| `edge_softness` | 1.5 | exponent e of the ellipsoid profile `(1 - \|q\|^2)^e` |
| `thickness` | max dynamic `band_thickness` (0 = none) | half-height of a slab about the zone's local XZ plane |
| `clump_size` | 0.35 * largest zone radius | the clump field's scale, metres |
| `clump_coverage`, `clump_softness`, `clump_amount` | 0.45, 0.15, 0.7 | weight `profile * ((1 - amount) + amount * clump)` |
| `start_dist` | billboards: `max(Float04, Float04 + Float00 - Float2C)` (below); no billboards: `max(1.1 * placement_radius, fill + 1.25 * cube, 1500)` | inner edge: rocks fade in from here |
| `start_fade` | 0.2 * start_dist | length of the fade-in beyond `start_dist` |
| `far_dist`, `far_fade` | band: `fade[3]`, `fade[3] - fade[2]` (fades times height; sig8 68 km, 8 km); no band: 70000, 10000 | outer edge: alpha fade |
| `color` | with textures: each dynamic asteroid's tinted diffuse; without: band color_shift (else billboard, else 0.55, 0.5, 0.45) times the field's diffuse tint | tint, r,g,b 0..255; multiplies the texture (replacing the dynamic asteroid's tint) or, with no texture, is the rock colour |
| `dynamic_texture` | 1 | 0 = do not look for the dynamic asteroids' textures: plain tint-coloured rocks |
| `texture_scale` | 1.0 | repeats of the texture over a rock's face (the texture wraps) |
| `lump` | 0.25 | how far the outline departs from a circle (0 = round) |
| `bump` | 0.5 | surface normal bumpiness |
| `brightness` | 1.0 | gain of the sun term |
| `ambient` | 1.0 | scale of the system ambient term |
| `min_pixels` | 1.5 | smallest drawn radius in pixels (smaller rocks keep it and lose alpha by area) |
| `solid_pixels` | 4 | radius in pixels above which fully faded-in sprites use the depth-writing cutout pass |
| `replace_band` | 1 | skip the retail band (and the field's exclusion bands) while the rocks draw |

Removed (ignored if present): `shape`, `color_b`, `spin`, `surge`, `sparkle`, `sparkle_strength`.

### The hand-over from the billboards

`BillboardDraw` (`asteroid_billboard.cpp`) keeps every rock inside `Float04 + Float00` of the camera, where
`Float00 = R` (the fade radius) and `Float04 = R + A` (the distance of the rock sphere's centre ahead,
`cli_asteroid.cpp` ~612, `FUN_0054de10`): the sphere mode puts rocks within `R` of a point `Float04` ahead (so no
farther than `Float04 + R`), the port's band mode (`BandFar = Float04 + Float00`, ~943) spreads them over the
annulus up to that distance. Alpha is 1 inside and falls to 0 at that edge over `Float2C = R * fade_dist_percent`
(band mode, ~1201: `FarRamp = (BandFar - dist) / Float2C`; sphere mode narrows the band with depth, ~1220).
The rocks therefore start at

    start_dist = max(Float04, Float04 + Float00 - Float2C)

(`far_rocks.cpp` `BuildField`, read through `CliAsteroidGetFarInfo`: `BillboardCentre`, `BillboardRadius`,
`BillboardFade`) and come in over `start_fade` = 20% of it, so the billboards' last `Float2C` metres and the
rocks' first 20% cross-fade with no gap. sig8: `Float04 = 3667`, `R` about 2570, `Float2C` about 770 gives
`start_dist` about 5460, full rocks at about 6550, billboards gone at about 6230. A field without billboards
keeps the old default (cubes and placement radius).

### Placement (once per field)

Built the first frame the field is known, all fields at once (`FarRocksDrawAll` walks the registry; the frame's
budget is 100 ms, the rest follow the next frame; a log line gives the count, classes, cells, start distance and
texture per field and the running total). The band stays until the field is built and its shader is ready;
`replace_band`, feature gates and the fog gate must also pass. Size classes `J = clamp(ceil(log2(max/min)), 1, 6)`
with geometric edges; each class gets its share of `count` from the power law. A class walks cells of its own size
`c = max(cbrt(1.5 / n), 2 * r_hi, box / 48)` in the zone-local frame, takes `floor(E + u)` rocks per cell from
the expected number (at most 12), places each at a hashed offset, keeps it with probability `w(p) / w_cell`
(the profile bound of the cell, the clump at its centre), gives it a radius by the class's inverse CDF and
rejects it inside any exclusion zone of the field (`InZone(pos, radius)`) or outside the ellipsoid. Per rock it
stores the offset from the zone centre, radius, a seed (0..1; the shader derives the turn of the lumps and the
texture, the lump hashes and the texture offset from it), a texture index (a hash pick among the field's dynamic
textures) and a brightness jitter byte. Rocks are sorted biggest class first (seed order inside a class) and
expanded to 6 vertices (FVF `XYZ | DIFFUSE | TEX1`, 24 bytes): diffuse A texture index * 85, R jitter (the shader
maps it to 0.85..1.1), G / B the corner; tex = radius, seed.

### The dynamic asteroids' texture

Retail path, followed in the port: `[DynamicAsteroids] asteroid = <nickname>` is parsed by
`CliDynamicAsteroidParseIni` (`cli_asteroid_dynamic.cpp`, FUN_00525800): `Archetype::GetDynamicAsteroid` ->
`Arch->load()`, then `QueryEngineComponent(Arch->EngineIndex, Iids::Mesh)` -> `IMesh::OpenFaceGroup(0, 1)` ->
`GetFaceGroupMaterial(&Dyn->Material)` (`FCliDynamicAsteroid::Material`, +0xA8). That `IMaterial` is what
`CliDynamicAsteroidDraw` binds (`Material->Bind`) for every rock. Its diffuse texture is the string parameter
`Dt_name` of the material (`Shading/Material.cpp`, e.g. the DcDt schema: `Dc` colour, `Dt_name` texture name);
`FSwappedMaterial::CaptureOriginal` (`swapped_material.cpp`) reads it the same way: `GetParameterCount`,
`GetParameterDescriptor(i).Name == "Dt_name"`, `GetParameterValue(i)` with `Type == 7` and the string in
`Payload0`. `CliAsteroidGetFarInfo` does this for every manager of the field (`MaterialDiffuseTexture`), drops
`(None)` and duplicates (at most 4) and hands out the name with the manager's `TintedDiffuse0..2` (the field's
diffuse tint times the manager's `color_shift`, clamped to 1). `BuildField` resolves each name with
`TextureRefLoad` (TextureLib `FindTextureByCrc` + a playback reference, the field holds it until forgotten or
shutdown) and every draw asks `TexShapeGetGpuHandle(ref, 0)` for the GPU handle (so a device reset needs nothing)
and binds it to sampler i (linear, linear mips, wrap). A rock picks its texture by a hash at build time.

Mapping (pixel shader, one fetch per pixel): `uv = rot(N.xy) * 0.5 * texture_scale + (h4, h5)`, N the bumped
impostor sphere normal, `rot` the rock's turn from its seed, `(h4, h5)` hashes of the seed; sampled with
`tex2Dgrad` (the pick differs between rocks, so the fetch is not in uniform flow), times the manager's tint,
times jitter. A texture that cannot be reached (no `Dt_name`, name not in the texture library, handle not bound)
leaves that rock on the tint colour (`Fallback`: band / billboard colour times the diffuse tint, or `color`); a
field without dynamic asteroids has no textures: the same tint-coloured rocks. The texture's average colour is
not computed (the texture is reached; no CPU lock of a mip).

### Lighting (once per field, not per rock)

`UpdateLighting` on the CPU: the unit sun direction from the zone's centre (`FindSystemSunSphere`), the sun's
colour there (`FindSunLightColour`), one planet-shadow factor at the centre (`SolarSunlitAt`), refreshed every 16
frames (the sun does not move, the planets barely), and the system ambient every frame
(`StarSysAmbientColor` / 255 times `ambient_intensity` times the field's ambient tint and `ambient`). Reading
the system colour directly avoids inheriting a previous object's fullbright `D3DRS_AMBIENT` state.
Per draw the CPU turns the sun direction into view space
(the view rotation rows) and sends it with the sun colour * sunlit * `brightness` and the ambient as pixel
constants. The pixel shader lights the impostor normal:

    lit    = 0.7 * mu0 + 0.3 * mu0 / (mu0 + mu + eps)        // mu0 = N.L, mu = N.z (limb darkening, Lommel-Seeliger)
    colour = albedo * jitter * (sun * lit * phase + ambient)
    phase  = 0.85 + 0.5 * pow(L.z, 6)                          // opposition surge

A rock under 2 px radius uses the sunlit share of a Lambert sphere at its phase angle instead of a normal. With no
sun the rocks are flat lit with a fill of 0.6. No per-rock shadow (v1 baked one per rock).

Mesh debris shares `AsteroidDiffuse` and `AsteroidPhase` with resolved asteroid impostors, using its real
rotated normals and the direction toward the camera. Thin panels orient their visible normal toward the viewer;
the sun term uses clamped N.L, not its absolute value, and there is no artificial minimum sun contribution.
Colour, direction, ambient and the field-level planet shadow still come from the same cached lighting data.
Instancing and draw count are unchanged. FXC reports 42 slots (one texture fetch) for `PSMesh`; this is a static
shader count, not a frame-time measurement.

### Per frame and draw order

`FarRocksDrawAll` runs right after the opaque bucket (`DrainBucket(Cam, 0, false)`) in both paths of
`DrainMeshAndAsteroids`, before the rings, the haze, the sprite layers and the near field. The band's bucket-2
pieces are drawn earlier in the frame, which is why the band skip (`FarRocksReplacesBand`, called by
`CliAsteroidDrawFarPiece`) is a predicate with no distance test.

Fields outside the camera frustum are rejected with a conservative bounding sphere before spending the
shared budget. For each field in reach (`|cam - centre| - largest radius <= far_dist`) the CPU picks the size
classes whose projected radius is at least a quarter of `min_pixels` (`r_hi * PxPerUnit / dNear`) and draws that
prefix, reduced proportionally if all visible fields exceed `far_rocks_max_total`. Each field is drawn twice,
once for solid sprites and once for soft sprites, from its static buffer (`far_rocks_static_vb`), or using
`DrawExPrimitiveUp` in batches of at most 8192 rocks. One Ex pass encloses the draws, scene depth kept,
`ZENABLE 1, ZFUNC LESSEQUAL`, alpha blend SRCALPHA / INVSRCALPHA, no
culling. The dynamic textures are bound on samplers 0..3 (`BindExPipelineTexture`, linear, linear mips, wrap) from
`TexShapeGetGpuHandle(ref, 0)`.

The shader (vs_3_0 / ps_3_0) makes the quad in view space (1.2 radii or `1.2 * min_pixels` wide), with alpha
`cover * nearFade * farFade` (cover = area ratio under `min_pixels`; the fades are smoothsteps of the distance)
times the pixel shader's outline coverage (`saturate((edge - r) / fwidth(r))`). Large, fully visible rocks use
an alpha cutout and write depth; small or fading ones blend without writing depth. There is no animated spin
or screen-door dissolve. Mesh debris uses its authored UVs, real normals and vertex depth, with a fixed seeded
quaternion rotation in world space. Fully visible meshes write depth; fading meshes blend without writing it.

### The depth decision

The rocks draw inside the scene with the scene depth buffer bound for the test (not a manual INTZ compare): an Ex
pass cannot sample INTZ and depth-test at once (`ExSelectTarget` unbinds the sampler when the depth surface is
kept), the scene's far plane in FL_MOD is mostly 50-100 km (`space_farclip`, sig8 = 60000) so most rocks lie
inside it, and real depth gives correct occlusion against stations, planets and ships. Solid sprites write
depth, so subsequent depth-aware volumes can see them; soft sprites only test depth. Rocks beyond the scene
far plane are not clipped: the vertex shader clamps their clip z to
`w * (1 - 2^-22)`, just in front of the cleared depth, so they draw over the sky only, behind everything the scene
drew. Far-bucket solars beyond the far plane write no depth and may be overdrawn by beyond-far rocks (accepted,
rare).

### Fog

A field with `contains_fog_zone`, or with a nebula at its zone centre (retail's lookup, `FCliAsteroid::ZeroD4`),
draws rocks only while `NebulaVolume::IsActiveFor(thatNebula)` (the volume fogs them by depth); otherwise it
keeps the band. Inside a field enclosure rocks draw only with `NebulaVolume::IsActive()`.

### The static vertex buffer (CPU cost)

`IRenderPipelineEx::CreateExVertexBuffer(bytes, data, &buffer)` / `DestroyExVertexBuffer` and
`IRPDrawEx::DrawExVertexBuffer(buffer, prim, fvf, stride, firstVertex, primitiveCount)` (appended at the end of
each interface; RP9Ex.cpp). A `D3DPOOL_MANAGED` buffer, so it survives a Reset; the bytes are kept and the GPU
buffer re-created after a device re-creation (the same as the managed volume textures). The draw goes through the
stream cache like `DrawExPrimitiveUp` (select the FVF, `FlushDrawState`, then stream 0 = the buffer, and none
again afterwards). It is on `IRPDrawEx` because it is a draw with the same preconditions as
`DrawExPrimitiveUp` (inside an Ex pass, a program bound). Fields upload once when built; a draw that fails falls
back to the upload path for that field.

### Costs

6 vertices (24 bytes each, 144 bytes) a rock, no index buffer: 8000 rocks are 48000 vertices, 1.15 MB, 24000
rocks 3.5 MB. With the static buffer that is uploaded once per field (when it is built or after a device
re-creation). Per field there are 9 vertex and 9 pixel constants, up to 4 texture binds and two draw calls; the
upload path (`far_rocks_static_vb = 0`) copies up to 1.15 MB per field per frame (about 0.1-0.2 ms CPU for 8000).
GPU timing for the current two-pass renderer and debris mode has not been measured. Lighting: three small
`FindSun*` / `SolarSunlitAt` calls per field every 16 frames. Memory 1.15 MB per built field in the client plus
the same in the pipeline's copy and the GPU buffer. Build once per field: about 14k coarse-grid weights plus about
60k cell bounds for an 8000-rock field, a few tens of ms (see the log line). The 100 ms synchronous build budget
can still cause a noticeable first-frame hitch. Mesh debris uses indexed hardware instancing, one 32-byte
vertex stream per model and a 36-byte placement record per object. Geometry is stored once per model per field;
up to four models need eight draws per field across solid/soft passes. Cambridge's four models have
712/226/204/534 triangles. The profile requests 1000 objects per field, so instancing saves draw calls and
geometry duplication but does not remove the GPU cost of those triangles. In-game timing is still unmeasured.

## Field dust ([FieldDust], 2026-10-24)

Far rocks give a field discrete, resolvable rocks; between them a real belt shows the unresolved small debris.
The field dust is that: a faint, clumpy lit haze filling the zone ellipsoid, brighter on its sun side, glowing
when you look toward the sun through it, cut by a planet's shadow. `field_dust.cpp`, `field_dust.hlsl`; nomad_legacy_engine.ini
`[Render] field_dust` (1), `field_dust_auto` (0: 1 = every field with a `[Band]` and no `[FieldDust]` gets the
defaults, for testing), `field_dust_resolution` (0.5, 0.25..1: scale of the march target).

### The model

One analytic base volume per field, with sampled density modulation. The view ray against the zone ellipsoid (the zone radii as
`nebula_volume.cpp` `ZoneRadii`, the ray in the zone's unit space by `NebulaZoneSpan`), clamped by the scene
depth (the INTZ depth, including solid far rocks). The density profile is `(1 - |q|^2)` (q = the point in
unit space) whose chord integral is closed form; taken about the chord midpoint `Tm` with half length `H` it is
`2 H (1 - |Pm|^2) - 2 A H^3 / 3` (A = |L|^2 the squared length of the direction in unit space; the odd terms drop
out, nothing cancels badly at long range). The exact optical depth is `tau = sigma * I * mean`, where `mean`
is a ratio estimator over `steps` stable segment-midpoint samples (`sum(p m) / sum(p)`, p the profile, m the
modulation: `p^(edge_softness - 1)`, the slab, the clump noise, the clear zone round the camera), so the
profile's exact shape stays smooth and the noise only modulates it. With steps = 0 (beyond `lod_distance` of the
zone surface) it is the closed form times the clear zone at the midpoint. `sigma` comes from `opacity`: the
1 - transmittance straight through the centre along the shortest axis (the chord integral of `1 - r^2` there is
`4/3 R`). Alpha per field is `min(1 - exp(-tau), max_opacity) * strength`, strength the far fade
(`far_dist` / `far_fade`, the band's fade[3] / fade[3] - fade[2] by default, as the far rocks).

Lighting is single scattering with the light constant along the ray, taken at the chord midpoint M: the sun's
colour at the zone centre (`FindSunLightColour`) times the Henyey-Greenstein phase (`forward`, blended with an
isotropic term by `forward_weight`) plus an opposition term `back * pow(saturate(-cos), 6)` (the sun behind the
camera), times `exp(-sigma * l * 0.5)` for the dust the sunlight crosses (l = the distance from M to the zone
edge toward the sun), times the planets' shadow, plus `ambient` of the sun colour as fill. The shadow is the
ring shader's `SphereShadow` (penumbra from the sun's size) for the two nearest casters of
`SolarShadowCasters`, which returns the planets `SolarSunlitAt` uses with the same reach (`shadow_max_length`,
the ring reach, the `planet_eclipses` reach); each is cut off beyond its reach exactly like `SolarSunlitAt`,
smoothed over the last 20% of it. So a field only sits in a planet's shadow where the ships would. The noise is the
space haze's shared 32^3 tileable volume (`SpaceHazeEnsureNoise`), world-anchored to the zone (the zone's
position decides its offset in the tile).

### Passes and cost

Pass 1 marches at `field_dust_resolution` into an own render target (FP16 when `bFloat16Target`, else
A8R8G8B8: premultiplied rgb, 1 - transmittance), pass 2 composites it depth-aware (four low-res texels, relative
depth threshold 0.1, the best match across a depth edge: `nebula_composite.hlsl`'s upsample) with ONE / INVSRCALPHA.
Both cover only the union of each batch's screen rectangles (the bounding sphere's exact perspective extent);
nothing on screen is no pass. All visible fields are packed into batches of at most four by `field_dust_batch.h`.
Within a batch the shader integrates nearest first; batches composite farthest first. The old four-field
visibility cap made neighbouring clouds blink when camera rotation admitted a closer field. There is now
an extra march/composite pair for every additional batch, so dense views cost more than the capped version.
Stable quadrature replaces screen-pixel IGN sample offsets, which produced a diagonal density lattice over
bright backgrounds without a temporal resolve. Sample counts and the spatial density texture remain the same.
Drawn in `SpaceObjDrawPass`
after the opaque scene and the far rocks, before `NebulaVolume::Draw`: the space haze and the sprite layers
(drawn earlier) lie under the dust, the nebula over it. Known limit: a nebula BEHIND a dust field on screen dims
the dust slightly (its march does not know the dust). Estimate at 1080p, one field covering the screen: march
0.52 Mpx x (1 depth read + 6 noise reads + ~120 ALU) about 0.08-0.15 ms, composite about 0.1 ms; a field seen
from afar covers a small rectangle (about 0.02 ms). 4 MB FP16 target. Shader: march ps_3_0 about 1530 slots
(10 texture), 14 temporaries (the fields unrolled, the steps a loop); composite 80 slots, 8 temporaries.

### Not drawn

A field with `contains_fog_zone` or a nebula at its zone centre (`StarSysFindNebula`, looked up once): the
nebula is the medium there (li_cal's fields). Everything while `G_FieldEnclosure == 2`. The effects option off,
asteroids off, no scene depth.

### Data

`[FieldDust]` in the field ini, all keys optional:

| key | default | meaning |
| --- | --- | --- |
| `opacity` | 0.22 | 1 - transmittance through the centre along the shortest axis (sets sigma) |
| `max_opacity` | 0.35 | cap of a field's alpha per pixel |
| `color` | band (else billboard) color_shift x field diffuse, else 0.6, 0.55, 0.5 | r, g, b 0..255 |
| `ambient` | 0.12 | share of the sun colour as fill |
| `brightness` | 0.8 | the sunlit part |
| `forward`, `forward_weight` | 0.55, 0.5 | HG g, blend of isotropic and HG |
| `back` | 0.25 | opposition term (sun behind the camera) |
| `noise_scale` | 4000 | metres of one tile of the noise |
| `coverage`, `softness`, `clump` | 0.45, 0.25, 0.7 | `f = (1 - clump) + clump * 2 * smoothstep(coverage - softness, coverage + softness, n)` |
| `edge_softness` | 1.5 | exponent of the edge profile (ratio estimator) |
| `thickness` | max dynamic `band_thickness` (0 = none) | slab about the zone's XZ plane |
| `clear_radius` | billboard Float04, else 2000 | density x `smoothstep(0.5 r, r, t)` along the ray |
| `steps` | 6 | noise samples per field per pixel (0..8) |
| `lod_distance` | 25000 | beyond this from the zone surface only the closed form |
| `exclude_zones` | 0 | mask up to four sphere/ellipsoid field exclusions; forces at least six samples, including at distant LOD |
| `far_dist`, `far_fade` | band fade[3], fade[3] - fade[2], else 70000, 10000 | the whole field's strength `saturate((far_dist - d) / far_fade)` |

### Ordinary asteroid mesh fields

`DATA_EXTRA/ASTEROIDS/dynamic_mesh_fields.ini` selects `type = mesh`, 1000 objects, authored scale 3,
and the accepted 5200..4500 m approach fade. Geometry, diffuse textures and tints are read from each field's
own `DynamicAsteroids`; the renderer does not select models by system nickname. Up to four models per field
are supported. Existing field dust, exclusions, physical objects and loot remain in the source INIs.

`python -B tools/install_asteroid_mesh_fields.py` prepares a package for existing generated `*_asteroids.ini`
fields that have both `FarRocks` and `DynamicAsteroids`. `--apply` installs only changed files after hash
validation, with backups under `FL_MOD/BACKUP/codex_asteroid_mesh_<timestamp>`; `--restore <backup>` reverses
an installation if its files have not changed afterward. The current dataset has 62 eligible fields across
16 systems, including all five `sig8_ast1..5` fields, which use `ast_tau29_normal_a/b/c`. Five om11 fields
without dynamic models retain the prior renderer. The 18 source models have 320..400 triangles each.

`tools/export_asteroid_render_check.py` exports those actual assets into ignored `src/obj` for validation by
`check_debris_render`. `tools/benchmark_field_mesh.cpp` measures the production shader and instancing helper
with D3D9 GPU timestamp queries, 16 warm-up frames and 64 samples, two passes, 1000 instances per field.
On RTX 5080 at 1920x1080 using the three Cambridge asteroid models (320 triangles each, scale 2 at measurement), isolated elapsed
times were 0.064 ms median / 0.065 ms p95 for one field, 0.261 / 0.267 ms for four. The fixed synthetic scene
does not include field dust, other objects, shadow rendering or postprocessing and is not an in-game FPS result.

### Ordinary-world Band rollout (2026-10-24)

`tools/install_band_mesh_fields.py` follows active `universe.ini` system references rather
than scanning every asteroid file. Both debris and ordinary fields require a `[Band]`,
an empty `[Cube]` and existing dynamic models. Resources used by special/mission/dungeon
systems are protected, including shared resources; `om11`, `tau44`/`m8_tau44`, and `sphere*`
are explicitly excluded. Filled Cube sections and fields without Band remain unchanged.

The current scope is 113 fields (52 debris, 61 ordinary). 48 debris fields and the legacy
`omicron1_corsair_field.ini` need new profiles; the other 64 are already configured.
Debris uses the Cambridge 1000-object, scale-2 profile and faint dust. Ordinary fields use
their own dynamic meshes at scale 3 and 1000 objects; their existing dust remains intact.
The 22 source models are single-material triangle lists, 204..712 triangles each.

The same package patches `Assets/Pythonlancer/universe/content/asteroid_definition.py`,
via the reproducible `tools/pythonlancer_band_patch.py` transformation. Profiles are embedded
in the generator, independent of this repository. Ordinary `SYSTEMS_MOD` definitions with
Band and dynamic asteroids get the new profiles unless Cube contains active directives;
story/special systems and explicit FarRocks/FieldDust opt-outs retain their prior output.
The generator patch is idempotent and validated against protected-field output, empty and
populated cubes, profiles, opt-outs and newline preservation. No full-world rebuild is run.

Prepare with `python -B tools/install_band_mesh_fields.py`, install with `--apply`, or
restore with `--restore <backup>`. The package contains field INIs and generator source only.
It checks active universe/system/field hashes before installation, backs up all changes,
verifies protected fields afterward, and preserves physical dynamic asteroids, loot,
exclusions and the fallback Band. Backups use `BACKUP/codex_band_mesh_<timestamp>`.

### Fixed asteroid LOD for Band (2026-11-28)

The distant mesh asteroid layer gated by `[Band]` now selects the second
model LOD (index 1; the original is index 0) once, before uploading geometry.
This replaces the earlier coarsest-LOD trial at the user's request. All its instances use that
indexed mesh and the existing shared placement buffer; camera movement no longer
regroups this layer into per-instance LOD batches. Source bounds, scale, UVs,
placement, exclusions, budgets and shader fades remain unchanged. Authored debris
and flat sprites retain their previous routes. Models without prepared LODs use
their original geometry. Check/build with `python -B tools/nebula_control/band_lod2.py`
and `check` / `build`. This client-only revision lives under the existing decor
topic's `band/lod2/` folder. `prepare` and `apply` install only the checked client
and symbols; no command launches the game.

Open-space fading now uses ordinary alpha blending rather than ordered coverage.
The per-instance colour alpha channel caches whether the rock's world position
is inside a real nebula (ring companion volumes are excluded). Positions are
classified when placements are built or moved, not every stationary frame.
Opaque/nebula-covered geometry draws before transparent fades; fading rocks do
not write depth and their rear faces are culled. The transparent field order is
reversed without sorting or reuploading individual Band instances. Nebula rocks
retain the existing coverage grid. Ordinary server asteroid spawn opacity uses
the same medium distinction through receiver bit 14 and restores blend/depth
states after each material draw. Procedural native handoff remains opaque.

The subsequent near-decoration revision also uses the shared placement stream:
one fixed `level2` mesh (index 2) per model, selected before upload. The nearest
available earlier level is retained for short/incomplete chains. It bypasses
`PrepareLocalLods`, so camera movement within a resident cell neither partitions
instances nor uploads LOD-placement groups. Cell/snapshot changes and actual pose
or native-visibility changes still update the existing shared stream. Zero-radius
slots are clipped by the shader, preserving death/native handoff and restoration.
Physical/server asteroid rendering is unchanged; distant Band remains at index 1.

Checks/build/install: `tools/nebula_control/near_asteroid_lod.py`; evidence under
`out/graphics_settings/nebula_asteroid_mesh/lod/decor/near_fixed/`. The standalone
RTX 5080 fixture (1280x720, 8136 resident slots) measured its opaque pass at
0.0700 ms with adaptive LODs versus 0.1034 ms at fixed level2. Fixed submission
is 1,418,435 vertices instead of 545,338: more distant geometry is processed,
including hidden resident slots. This removes CPU grouping/duplicate uploads;
it does not establish a GPU or whole-game FPS improvement.

### Asteroid runtime bookkeeping and placement compaction (2026-11-28)

The next optimization preserves Band index 1, near index 2, models, density,
range, physics, exclusions and the alpha/nebula-coverage shaders. Native visibility
and change queues now reuse vectors; object/live-pose/spatial lookups use hash
tables. The client does not convert poses for currently drawn native asteroids;
when culling restores a proxy, Resolve reads its current physical pose. Pending
changes are periodically deduplicated even for off-camera subscribed fields.

CPU slots remain stable for procedural keys, while the GPU stream contains only
positive-radius proxies. Removal swaps the last drawable slot into the hole and
fixes the reverse mapping. Death, exclusion and native handoff therefore remove
vertex processing, rather than relying only on zero-radius shader rejection.
Empty streams submit no instances. Cell rebuilds reuse overlapping map nodes;
keys absent from the new cell/snapshot are pruned. Change/extra/draw scratch lists
retain capacity instead of allocating every frame.

The existing managed placement buffer receives short coalesced patches for sparse
changes and one bounded span for mass changes (over 64 dirty positions or eight
separated runs). Buffer growth creates a replacement before releasing the old
buffer. Upload failure disables this field's shared renderer for native fallback.
RP9's API, device-reset backing and buffer lifetime contract are unchanged.

Evidence: `out/graphics_settings/nebula_asteroid_mesh/lod/decor/optimization/`;
runner: `python -X utf8 -B tools/nebula_control/optimize_asteroids.py`
with `check`, `build`, `prepare`, `apply`, `verify`. Installation status is recorded
in `installation.json`; only client EXE/PDB are installed.

Standalone measurements (RTX 5080, 1280x720; CPU STL debug level 1 matching client):
- Baseline 700 native bodies: 0.6632 ms and 1402 allocations/frame. Final check:
  0.1211 ms and zero steady-state allocations. Rotating proxies: baseline
  0.4206 ms / 702 allocations; final 0.3818 ms / zero (earlier runs ~0.30 ms).
- Two separated poses: 98352 bytes / one update becomes 72 bytes / two updates.
  Native managed-D3D9 Lock test with the same buffer submitted immediately before
  each case: 11.6 us span versus 7.1 us sparse. This is not a whole-RP9 profile;
  an earlier unequal-buffer experiment was discarded as an invalid comparison.
- With 742 hidden slots, the same opaque image is pixel-identical: submission
  drops from 1418435 to 1289076 vertices; GPU 0.1034 to 0.0936 ms. Savings depend
  on hidden population; this does not lower cost when every proxy is visible.
- Controlled adjacent-cell discard/reuse: 8174 versus 834 allocations/crossing,
  identical keys and instance data. This does not eliminate cell enumeration.

Checks include 13 interleaved fields, independent same-key state, live push/spin,
duplicate native submissions, hidden-body movement/restoration, destruction,
suspension, bounded off-camera queues, randomized dense-slot churn, empty/restore,
growth and upload failures. Both shader families retain open-space alpha and
nebula coverage. These are offline checks, not a claim of measured in-game FPS.

### Refused physical placement (29 November 2026, installed)

Read-only live capture in Ku Tagaki found a near proxy with no server record:
key `1407237444730870`, zone `2389040969` (`Zone_ku_tgk_ast1_asteroids`),
position `(-9878.100586, 1661.009155, -31714.537109)`, about 70 m from the player.
There were 160 active bodies, below the 2048 cap. Evidence is in
`D:/work/Freelancer-Decomp/out/graphics_settings/nebula_asteroid_mesh/lod/live/handoff.json`.
Loaded EXE/Server PE timestamps matched the symbol images; the process was only
read, never paused, injected into or launched.

This key lies 37.41 m outside the 3000 m sphere
`Zone_ku_tgk_63_ast_ast1_exclusion`. The proxy's vertex-derived radius is 36.40 m;
the installed model's VMeshRef extent plus center offset is 63.30 m. The client
therefore admitted the mesh, while the server's earlier candidate filter silently
rejected it. That left a permanently non-colliding decoration with the simple
proxy material. A physical overlap rejection had the same silent outcome.

The server now publishes an explicit `Blocked` entry for refused placement,
including exclusion rejection. The client removes that key from its visible
placement buffer. It is not a death record: the server retries physical creation
near players, or restores the distant proxy after the obstruction has cleared.
Repeated refusals produce no repeated state deltas. This fixes the authoritative
handoff; it does not change model bounds, the proxy material or asteroid physics.

Protocol version is now 3, with unchanged packet sizes. Client and Server were
built and installed together at the user's request. Both modules retain their
installed export ordinals (71 client / 542 Server), imports resolve against the
current game DLLs, and the embedded shader-startup animation was verified.
Installed EXE, DLL and both PDBs were hash-verified; 960.5 MiB of this build and
the superseded shadow staging binaries were removed. The game was not launched.
Receipt: `D:/work/Freelancer-Decomp/out/graphics_settings/nebula_asteroid_mesh/handoff/blocked/installation.json`.
Run `python -X utf8 -B tools/nebula_control/blocked_handoff.py check` for private-
desktop CPU fixtures compiled from the production server, replica and placement
code. These cover the captured key and exclusion boundary, blocked/clear retry,
full-cell rebuild, dense draw-buffer removal/restoration, push/spin/death and all
89 opted-in fields. Results are under
`D:/work/Freelancer-Decomp/out/graphics_settings/nebula_asteroid_mesh/handoff/blocked/`.
The rebuilt client also contains the previously implemented solar-shadow
registration changes. Their event/lifetime CPU fixtures passed before installation;
renderer DLL, shaders, DATA, INI and shader cache were not changed by this installation.

### High-quality physical asteroid relief (29 November 2026, installed)

On high space-relief quality only, procedural physical asteroids shift the entire
relief-tier chain outwards by one existing boundary. With the installed settings,
the thresholds move from 350/500/2500 to 500/2500/4500 m. The shader retains its
smoothstep transitions and radius scaling. The far fade (4500..5850 m), geometric
LODs and the 300..900 m proxy/native relief envelope are unchanged. Those later
shader thresholds do not extend physical-asteroid spawn or handoff distances.
Scope bit 4096
identifies these bodies; static/unmarked rocks and debris keep the old thresholds.
No HLSL, INI, meshes, client or server changes are required.

The RP9 build and actual D3D9 checks pass on three installed Ku meshes. Off/low/
medium, unmarked rocks and debris are pixel-identical to the baseline path;
high differs at 450 m while coverage/depth silhouettes remain unchanged. Checks
also cover all shifted tier constants, radius scaling, zero handoff, fog flags
and resetting the object scope.
This is an offline result, not an in-game FPS measurement. RP9.dll/PDB were
installed and hash-verified after the game closed; 46.9 MiB of temporary build
and probe binaries were cleaned. Other modules, shaders, settings and assets
were verified unchanged. No game launch. Receipt: install.json. Evidence and comparison
(top: original unpromoted path, bottom: high-quality full-chain promotion):
[D:\work\Freelancer-Decomp\out\graphics_settings\nebula_asteroid_mesh\handoff\material_transition\high_relief](D:/work/Freelancer-Decomp/out/graphics_settings/nebula_asteroid_mesh/handoff/material_transition/high_relief).
The earlier installation that promoted only 350 -> 500 m has its receipt and
evidence archived under `first_tier/`; it is superseded by the full-chain change.
Tool: `python -X utf8 -B tools/nebula_control/asteroid_relief_range.py` with
`build`, `check`, `prepare`, `install` and `verify`. Installation checks hashes
and running processes, preserves other modules/settings/shaders, and cleans its
build/probe binaries after verification. Never launch the game from the tool.

### Shared decoration/native relief and fog (2 December 2026, installed)

The fixed-LOD mesh decorations (both near proxies and the distant `[Band]` layer)
now use the physical stone's relief on high space-relief quality. The existing
512x512 procedural map is shared through `RP9_IRPRockNormals_v2`; the normal math
lives in `rock_relief.hlsli`. Constants are built by the same RP9 function. With
the installed INI, both paths use 500/2500/4500 m tier boundaries, smoothstep
crossfades and the existing radius scaling/far fade. Physics activation distances,
geometry, indexed buffers and asteroid counts are unchanged. Lower presets retain
the cheap decoration lighting. Ice, nomad and other excluded models are classified
by their actual archetype path and do not receive stone relief; debris keeps its
existing material.

This supersedes the high-quality normal envelope in the 29 November entry:
high procedural stones no longer reset their normals at the physics handoff or
lose them through the native distant-material shortcut. The physical finish/gloss
still has its original approach ramp. Nonprocedural rocks retain their old tiers.

The decoration shader previously ignored the supplied object-fog constants.
It now agrees with the physical model's transmission and 8x8 coverage mask,
including fog-colour shaping. The mask is evaluated before expensive relief.
Modern transmission no longer depends on whether a directional sun was found:
`FogShape.w` selects extinction independently of the light's colour-shaping strength.
The nebula's volume, haze and lighting data are unchanged.

Quality nuance: modern object-fog extinction is gated by nebula quality >= 2.
The existing decoration birth/range coverage also depends on being inside a
registered nebula, so that separate use of dithering still exists on low quality.
Open-space transitions retain alpha blending.

The hidden D3D9 fixture compares real installed Ku meshes on both render paths,
checks quality constants, fog-mask agreement, repeat frames, missing sunlight and
crossing 1001 -> 999 m. It also compiles the startup rock variants with the new
include. These tests isolate materials with identical geometry; they cannot certify
in-game handoff timing or eliminate silhouette differences between actual LODs.
No in-game FPS result is claimed. Evidence and the installation receipt are under
[D:\work\Freelancer-Decomp\out\graphics_settings\nebula_asteroid_mesh\handoff\material_transition\decorations](D:/work/Freelancer-Decomp/out/graphics_settings/nebula_asteroid_mesh/handoff/material_transition/decorations).
Tool: `python -X utf8 -B tools/nebula_control/asteroid_visual_transition.py`
with `build`, `check`, `prepare`, `install` and `verify`. It never launches the game.
All eight startup rock pixel variants compiled. The three models at fog ranges
1800/800/300 m had zero proxy/native coverage-mask mismatches; a two-metre approach
across the physical boundary changed only 38/19/29 pixels respectively. The old
quality/nonprocedural/debris checks also passed. Client and RP9 with their symbols
and three shader sources were installed and hash-verified; other installed
modules, settings and assets were preserved. 552.5 MiB of task build/probe binaries
were removed after verification. Flight validation and representative GPU cost
measurement remain with the next user test.

### Original Cambridge trial

`DATA_EXTRA/ASTEROIDS/br_cam_debris.ini` is an append-only profile for the four generated
`br_cam_deb1_debris.ini` through `br_cam_deb4_debris.ini` files in FL_MOD. It requests 1000 actual meshes per field,
using existing `dyn_debris_1.3db` through `dyn_debris_4.3db`, each at twice its authored dimensions
(`model_scale = 2`), 55 km reach and faint grey dust (`opacity = 0.06`, `max_opacity = 0.10`). Existing physical
near-field objects, loot and `debrisdust` particles stay in the data. Approaching a copy, it fades between
5200 and 4500 m from its centre, then disappears. Once its buffers and shader are ready, the mesh layer suppresses
the old debris billboards as well as the band. These distant meshes are visual objects without physics; close
dynamic objects still provide the existing gameplay. The four source models are single-material triangle lists,
matching the existing dynamic mesh loader. There is no distant billboard LOD: small geometry fades out.
Dust exclusions use sampled masks with a 10% outward feather, so narrow holes can be missed between samples.
Only sphere and ellipsoid exclusions are supported by this dust prototype; rock placement retains its existing
exclusion tests. Four fields use 112 pixel constant registers from c8, within ps_3_0 limits.

From the repository root, run `tools/install_br_cam_debris.ps1` to prepare ten files under `src/obj` without
changing the game. Run it with `-Apply` after closing Freelancer to install the client EXE/PDB, RP9 DLL/PDB, the two matching
shaders and the four field INIs. It checks source/destination hashes, backs up every replaced file beneath
`FL_MOD/BACKUP/codex_br_cam_debris_<timestamp>` and restores originals if installation fails. Use
`-RestoreBackup <backup-directory>` to undo the trial; restoration refuses to overwrite files edited afterward.

Validation: the RP9 client builds, FXC accepts the affected shader entries, and `tools/check_debris_render.cpp`
runs the actual shaders and production instancing helper on a hidden D3D9 device. Export test inputs with
`python -B tools/export_debris_render_check.py D:/games/FL_MOD`, then pass each exported `.bin` and `.texture`
pair to the check. It tests real geometry, two rotated instances, a nonzero instance offset, depth occlusion,
stream-frequency cleanup and all four dust slots with exclusions. Lighting checks reverse the sun, remove direct
light and change its colour on every real model. The old absolute-N.L shader fails the reversal check (identical
front/back brightness); the shared asteroid model passes. Dust checks also verify identical physical rays
give identical density regardless of screen pixel, and render 13 coloured volumes through the production
batching helper, comparing with one-field-per-draw composition (within A8R8G8B8 rounding). The old jittered
shader fails the identical-ray check. The checks do not establish in-game appearance or frame rate.
