#pragma once
bool FarRocksProceduralAvailable();

class INI_Reader;
struct FCliAsteroid;
struct ICamera;

// Port-only (RP9) far rocks: the distant look of an asteroid field as thousands of lit rock
// impostors instead of the retail [Band] ribbon. A fixed per-field set of camera-facing quads, each
// drawn as a lumpy sphere (outline, normal, bump) lit by the field's sun and the system ambient and
// coloured with the diffuse texture of one of the field's dynamic asteroids, fills the zone's
// ellipsoid (clumpy, size classes by a power law), is depth-tested against the scene, and fades in
// where the billboards end and out where the band fades out. Data: a [FarRocks] section of the
// field ini; DATA_EXTRA/SHADERS/far_rocks.hlsl and docs/re/asteroid_far_look.md.
// type = debris uses the actual dynamic asteroid meshes, with static world rotations and GPU
// instancing. This mode also replaces the field's billboard layer once it is ready.

// Reads the keys of a [FarRocks] section of Field's ini (the header already consumed). The defaults
// are filled in when the rocks are first built, from the field's other sections.
void FarRocksParseSection(FCliAsteroid* Field, INI_Reader& Reader);
// Drops the field's rocks and entry (field reload / destruct).
void FarRocksForget(FCliAsteroid const* Field);
// Whether the retail band of Field is skipped: its [FarRocks] has replace_band, the feature and its
// program are on, the field is built and it is not fog-blocked.
bool FarRocksReplacesBand(FCliAsteroid const* Field);
// Mesh debris spans the middle/far field and replaces its old billboard layer too.
bool FarRocksReplacesBillboards(FCliAsteroid const* Field);
#ifdef FREELANCER_RP9
// Shared by the native billboards and both mesh layers.
bool AsteroidFieldBehindVeil(FCliAsteroid const* Field);
#endif
// Draws solid and soft rocks of every visible field, with the scene depth bound. Far is the far plane the
// scene was drawn with, Enclosure the field enclosure state (0 none, 1 partial, 2 inside).
// Inside a nebula, local meshes belong after its depthless fog cover, alongside
// opaque objects. The default pass retains the distant/exterior field ordering.
enum class FarRocksPass { Background, LocalObjects };
void FarRocksDrawAll(ICamera* Cam, float Far, int Enclosure,
                    FarRocksPass Pass = FarRocksPass::Background);
// Build/upload known fields while the system's loading screen is active.
void FarRocksPrepareSystem();
// Releases the program and every field's rocks (RenderEx::Shutdown, before the pipeline goes).
void FarRocksShutdown();
