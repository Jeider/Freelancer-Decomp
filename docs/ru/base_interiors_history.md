# ??????? ????? ???????? ?????????? ???

???????????? ?????? ????????? ????? ??????????? ??????????? ?? ??????.
??????? ????????? ???? ? ???????, ?? ????? ?????????? ????????? ??.

## out/base_interiors/depot_family/README.txt / 06cc9cfa9717

????????: D:\work\Freelancer-Decomp\out\base_interiors\depot_family\README.txt

SHA256: 06cc9cfa97174cf4eefed57bef66b1c5d55238d303b216a8d2237ac9cfc36d9d

````text
Regional depot deck relief: Liberty, Bretonia, Kusari.
Start with index.html for comparisons and links to the editable blends.

Authoring: manually traced RH panels and doors, matched to the actual regional atlas layouts.
Mapping source: tools/base_interiors/depot_family_features.py. No generated texture replacement.
Meshing and native export preserve UV interpolation, materials, textures, semantic part names, mechanisms and joints.
BR cleanup removes only two verified overlapping native companion-panel triangles (130/95 and 131/62 in room_03).

Per-region files:
  original_geometry.npz, sources.json, surfaces.json: pinned native baseline and source identities.
  modeled/features.json: authored contours, depths and regional bindings.
  modeled/exported_geometry.npz: decoded final native geometry.
  modeled/<region>_depot_deck_relief.blend: editable geometry with packed current diffuse textures.
  modeled/*validation.json and visual_review.json: checks bound to the exported CMP hash.
  modeled/installed.json: installation receipt; staged CMP removed after successful installation.

Source tools: tools/base_interiors/depot_family_*.py.
Blender entry points must run through tools/blender_workspace.py --topic base_interiors.
Do not rerun the initial audit against installed upgraded geometry: it intentionally requires the untouched native mesh baseline.
The saved sources and blends are retained for further editing. Game lighting must be reviewed by the user in Freelancer.
````

## out/base_interiors/rheinland_batch/README.txt / 013bc3f13e3c

????????: D:\work\Freelancer-Decomp\out\base_interiors\rheinland_batch\README.txt

SHA256: 013bc3f13e3c1270188ad8ed08fb0337d4efa0ddbbeb13847e3deb3761010407

````text
Rheinland interior relief — first batch, 2026-11-17

Review: index.html. All images are offline Blender inspections, not in-game captures.
Status: installed and verified on 2026-11-17 in D:\Games\FL_MOD.
The previously accepted Bismarck bar is untouched. All 37 staged payload files
were removed after installation verification. See installed.json for hashes.

Scope (native CMP filenames):
  rh_battleship_bar
  rh_berlin_bar
  rh_bremen_station_bar
  rh_stuttgart_bar
  rh_bizmark_equip
  rh_berlin_equip
  rh_stuttgart_equip
  rh_depot_deck
  rh_battleship_deck
Excluded: rh_depot_deck_commercial, generic and non-Rheinland room models.
Active base/room usage is recorded in room_usage.json and each source_scene.json.
Depot geometry is shared by 28 active room definitions; battleship deck by two.
Depot: 7,267 -> 12,137 triangles. Battleship deck: 5,775 -> 9,293 triangles.
27 normal/roughness maps are recomputed for the batch. Five depot identities
keep their existing maps because the unused commercial model shares them.

Method:
  Author convex structural contours from current embedded material images.
  Select existing planar wall placements, preserving curved and horizontal surfaces.
  Replace intersected native triangles; do not leave the old face underneath the relief.
  Preserve both UV sets using barycentric transfer; keep source material identities.
  Compute consistent depth per connected planar UV patch, avoiding diagonal cracks.
  Retain every native material/texture blob, existing joint and animation record.
  Retain original VMesh libraries so native wireframe references remain valid.
  Use existing room shader; recalculate only sidecar maps from current diffuse.
  Preserve all profile coefficients and check global material-identity collisions.

Reproducible tools (run from repository root, with the original source files still installed):
  python tools/base_interiors/rheinland_audit.py
  python tools/base_interiors/rheinland_features.py
  python tools/base_interiors/rheinland_decks_features.py
  python tools/base_interiors/rheinland_build.py
  python tools/base_interiors/rheinland_materials.py
  python tools/blender_workspace.py --topic base_interiors --script tools/base_interiors/rheinland_preview.py
  python tools/blender_workspace.py --topic base_interiors --script tools/base_interiors/rheinland_inspect.py
  python tools/base_interiors/rheinland_check.py
  python tools/base_interiors/rheinland_gallery.py

Dry-run installer: python tools/base_interiors/install.py --rheinland
Install, when requested: python tools/base_interiors/install.py --rheinland --apply
Rollback: python tools/base_interiors/install.py --rheinland --restore <backup-directory>
The installer verifies current source hashes and dependencies and refuses to run
while Freelancer/FLServer is active. DATA writes, staging, backup and restore all
use DataFolder. No binary or preference changes are part of this package.
After verified installation the staged payload is deleted. Original model backups
are retained for editing/rollback; renders and reports remain available for review.

Limits:
  This is selective structural relief, not reconstruction of every painted mark.
  Normals derived from diffuse are estimates; baked light in diffuse remains.
  Blender approximates original illumination/material composition. External room
  props, skies and characters are absent. Diagnostic details isolate a material
  group, with identical lighting and exposure before/after. Full saved scenes
  retain all native groups, with replaced originals hidden in viewport and render.
  The batch has not been tested inside the running game.
````

## out/base_interiors/rheinland_batch/rh_depot_deck/rework/modeled/README.txt / 6c20c30409ba

????????: D:\work\Freelancer-Decomp\out\base_interiors\rheinland_batch\rh_depot_deck\rework\modeled\README.txt

SHA256: 6c20c30409ba4c825e6eae554751a6883b324d7004936dca4ec058579b6d0004

````text
RH depot deck — modeled wall relief

Status: INSTALLED AND VERIFIED: D:\games\FL_MOD\DATA\BASES\RHEINLAND\rh_depot_deck.cmp
Original geometry: FL_ND, 7267 triangles.
Result: 21083 triangles, 7 changed material groups.
Materials/textures: current FL_MOD, byte-preserved in native CMP.
Cranes, props, semantic part names and native joints unchanged.

Open index.html for actual before/after comparisons.
rh_depot_deck_relief.blend opens with the improved geometry visible.
Original replaced wall surfaces are in the disabled ARCHIVE collection.

Authoring: tools/base_interiors/depot_relief_features.py
Door profiles: tools/base_interiors/depot_door_features.py
Editable contour data: features.json (768px image coordinates).
To use manual edits to features.json, run the mesh step without regenerating features.
All depths are native world units. No existing relief mesh is reused.
Door comparisons use the preceding modeled walls, not the FL_ND baseline.
That compact reference is in door_detail/before_geometry.npz (two groups only).
Both original-wall and previous-door archives are disabled in viewport/render.

Rebuild from repository root:
python -B tools/base_interiors/depot_relief_features.py
python -B tools/blender_workspace.py --topic base_interiors --script tools/base_interiors/depot_relief_mesh.py
python -B tools/base_interiors/depot_relief_export.py
python -B tools/base_interiors/depot_relief_check.py
python -B tools/blender_workspace.py --topic base_interiors --script tools/base_interiors/depot_relief_preview.py
python -B tools/base_interiors/depot_relief_gallery.py

All DATA writes go through DataFolder. Installation is an explicit separate step.
After verification, the installed package CMP copy is removed; authoring files remain.
Export-private resources receive a fresh salt on every export.
See regional_transfer.json for original RH/KU/LI/BR inventory and transfer scope.
````
