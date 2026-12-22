"""Blender working scene and changing sun study for the station rock."""
import hashlib
import json
from pathlib import Path
import sys
from math import radians, sin, cos

import bpy
import bmesh
import numpy as np
from mathutils import Vector
import blender_workspace

blender_workspace.configure('space_arch_chunks')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import layered_1a_blender as base
from cliff_beds import bedding
from field_blender import reset, arm, check, bounds, reduce_mesh, fit_native, digest

BASE = base.BASE
BASELINE = BASE/'04'
DATA = json.loads((BASELINE/'authoring.json').read_text(encoding='utf-8'))
base.DATA = DATA
NAME = 'space_arch_chunk1a'
SUN = Vector((.52, -1, .31)).to_track_quat('Z', 'Y')
NATIVE = np.asarray(DATA['original']['vertices'])
BOX = dict(low=NATIVE.min(0).tolist(), high=NATIVE.max(0).tolist())
TARGETS = [16300, 3800, 1150, 440]


def form(folder):
    assert digest(Path(DATA['source'])) == DATA['sha256']
    raw = np.load(folder/'sculpt.npz')
    assert str(raw['source']) == DATA['sha256']
    me = bpy.data.meshes.new('Cliff')
    me.from_pydata(raw['vertices'].tolist(), [], raw['faces'].tolist())
    me.update()
    ob = bpy.data.objects.new(NAME, me)
    bpy.context.scene.collection.objects.link(ob)
    arm(ob)
    if 'height' in raw:
        # Already triangulated along the bedding planes. Keep the cut edges.
        height = me.attributes.new('Bed height', 'FLOAT', 'POINT')
        height.data.foreach_set('value', raw['height'].astype('f'))
        ob['Planar beds'] = True
        # Collapse redundant cuts within a plane, keeping hard normals.
        mod = ob.modifiers.new('Coplanar cuts','DECIMATE')
        mod.ratio = min(1.,7400/len(me.polygons))
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=mod.name)
        settle(ob)
    else:
        reduce_mesh(ob, TARGETS[0], 1)
        settle(ob)
    low, high = bounds(ob.data)
    ob['Pre-fit min'] = low
    ob['Pre-fit max'] = high
    fit_native(ob, BOX)
    print('Shape', check(ob), flush=True)
    if not ob.get('Planar beds'):
        for poly in me.polygons:
            poly.use_smooth = True
        me.set_sharp_from_angle(angle=radians(15))
    return ob


def rock_material(ob, folder):
    maps = base.load_maps()
    me = ob.data
    low, high = np.array(ob['Pre-fit min']), np.array(ob['Pre-fit max'])
    p = np.array([v.co[:] for v in me.vertices])
    p = low + (p - BOX['low']) * (high - low) / (np.array(BOX['high']) - BOX['low'])
    x, y, z = (p @ np.load(folder/'sculpt.npz')['basis'].T).T
    if ob.get('Planar beds'):
        from bank_surface import bank_material
        me.materials.append(bank_material(maps))
        heights = np.array([a.value for a in me.attributes['Bed height'].data])
        for label, floor, ceiling in [
                ('Upper cap', -234, -12), ('Upper pale bed', -957, -503),
                ('Lower pale bed', -1805, -1410), ('Low shelf', -2150, -2025)]:
            ids = np.flatnonzero((heights >= floor) & (heights <= ceiling))
            ob.vertex_groups.new(name=label).add(ids.tolist(),1.,'REPLACE')
    else:
        me.materials.append(base.surface.layered(maps, 'Bed height'))
        attr = me.attributes.new('Bed height', 'FLOAT', 'POINT')
        level = (bedding(x,y,z)+3030)/4450
        attr.data.foreach_set('value', level.astype('f'))
    for label, region in [
            ('West shelves', (x < -400) & (y < 0) & (z > -1700)),
            ('Central split', (abs(x) < 400) & (z > -1800)),
            ('East pillars', (x > 400) & (y < -1000) & (z > -2030)),
            ('Window walls', (z < -1700) & (z > -2920)),
            ('Sill and keel', z <= -2920), ('Far side', y > 320), ('Crown', z > 0)]:
        ob.vertex_groups.new(name=label).add(np.flatnonzero(region).tolist(),1.,'REPLACE')


def sunlight(degrees):
    key = bpy.data.objects['Key']
    a = radians(degrees)
    direction = SUN @ Vector((sin(a), .69, .88*cos(a)))
    key.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
    key.data.energy = 7.6
    key.data.angle = .044
    bpy.data.lights['Bounce'].energy = 2.45
    bpy.data.lights['Soft front'].energy = 1.12
    bpy.data.lights['Below'].energy = 1.42
    bpy.data.lights['Rim'].energy = 5.8


def clay():
    material = bpy.data.materials.new('Porcelain • form only')
    shader = material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (.21,.245,.29,1)
    shader.inputs['Roughness'].default_value = .86
    return material


def preview(folder):
    scene = reset()
    ob = form(folder)
    ob.data.materials.append(clay())
    base.make_studio(scene)
    sunlight(-48)
    scene.cycles.samples = 6
    scene.render.resolution_percentage = 76
    base.render(folder,'angle','shape')
    if ob.get('Planar beds'):
        base.render(folder,'side','profile')
    ob.data.materials.clear()
    rock_material(ob, folder)
    scene.view_settings.exposure = .42 if ob.get('Planar beds') else .61
    scene.cycles.samples = 12
    base.render(folder,'angle','rock')
    sunlight(55)
    base.render(folder,'angle','east')


def settle(ob):
    # A collapse can move thin lips into each other. Relax only the ends
    # involved in a contact, leaving the rest of each stratum in place.
    from mathutils.bvhtree import BVHTree
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    for _ in range(12):
        tree = BVHTree.FromBMesh(bm)
        tips = set()
        for a,b in tree.overlap(tree):
            if a < b and not set(bm.faces[a].verts).intersection(bm.faces[b].verts):
                tips.update(bm.faces[a].verts)
                tips.update(bm.faces[b].verts)
        if not tips:
            break
        print('Separate contacting faces', ob.name, len(tips), flush=True)
        if ob.get('Planar beds'):
            print('Contact centres', [tuple(round(c) for c in v.co) for v in tips][:10], flush=True)
        bmesh.ops.smooth_vert(bm, verts=list(tips), factor=.42,
                              use_axis_x=True, use_axis_y=True, use_axis_z=True)
    else:
        raise ValueError('Rework thin projection on '+ob.name)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()


def uv_check(me, conflicts=None):
    # Check all potentially overlapping triangles in a 2D grid. Treat
    # positive area intersections as errors, and allow shared UV edges.
    uv = np.empty(len(me.loops)*2, dtype='f')
    me.uv_layers.active.data.foreach_get('uv', uv)
    tris = uv.reshape((-1,3,2)).astype(float)
    assert tris.min() >= -.0001 and tris.max() <= 1.0001
    ab = tris[:,1] - tris[:,0]
    ac = tris[:,2] - tris[:,0]
    area = np.abs(ab[:,0]*ac[:,1] - ab[:,1]*ac[:,0])*.5
    assert area.min() > 0
    cells = {}
    pairs = []
    lo = (tris.min(axis=1)*80).astype(int)
    hi = (tris.max(axis=1)*80).astype(int)
    for i, ((x0,y0),(x1,y1)) in enumerate(zip(lo,hi)):
        previous = set()
        for x in range(x0, x1+1):
            for y in range(y0, y1+1):
                group = cells.setdefault((x,y), [])
                previous.update(group)
                group.append(i)
        pairs.extend((i,j) for j in previous)
    left, right = np.array(pairs).T
    for _ in range(2):
        for j in range(3):
            start = tris[left,j]
            edge = tris[left,(j+1)%3] - start
            a = tris[left] - start[:,None]
            b = tris[right] - start[:,None]
            u = edge[:,0,None]*a[:,:,1] - edge[:,1,None]*a[:,:,0]
            v = edge[:,0,None]*b[:,:,1] - edge[:,1,None]*b[:,:,0]
            keep = (u.max(1)>v.min(1)) & (v.max(1)>u.min(1))
            left, right = left[keep], right[keep]
        left, right = right, left
    if conflicts is not None:
        conflicts.extend(int(i) for i in np.unique(left))
    return dict(coverage=round(float(area.sum()), 5), min_area=float(area.min()), overlaps=len(left))


def unwrap(ob):
    me = ob.data
    me.uv_layers.new(name='Surface')
    for angle in (48, 41, 32):
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=radians(angle), island_margin=.001, area_weight=.23)
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.pack_islands(rotate=True, rotate_method='ANY', margin_method='FRACTION',
                                margin=.0006, shape_method='AABB')
        bpy.ops.object.mode_set(mode='OBJECT')
        conflicts = []
        report = uv_check(me, conflicts)
        if conflicts:
            # Keep large charts intact. Reproject only the faces covering a
            # neighbour, then give Blender distinct islands to pack.
            area = sum(p.area for p in me.polygons)
            scale = (report['coverage']/area)**.5
            for index in conflicts:
                face = me.polygons[index]
                a,b,c = [me.vertices[i].co for i in face.vertices]
                u = (b-a).normalized()
                v = face.normal.cross(u)
                for loop, point in zip(face.loop_indices, (a,b,c)):
                    p = (point-a)*scale
                    me.uv_layers.active.data[loop].uv = (2+index%80+p.dot(u), 2+index//80+p.dot(v))
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.select_all(action='SELECT')
            bpy.ops.uv.pack_islands(rotate=True, rotate_method='ANY', margin_method='FRACTION',
                                    margin=.0006, shape_method='AABB')
            bpy.ops.object.mode_set(mode='OBJECT')
            report = uv_check(me)
        print('UV', ob.name, angle, report, flush=True)
        if not report['overlaps']:
            break
    else:
        raise ValueError('UV intersections on '+ob.name)
    bm = bmesh.new()
    bm.from_mesh(me)
    uv = bm.loops.layers.uv.active
    for edge in bm.edges:
        a,b = edge.link_loops
        edge.seam = (a[uv].uv != b.link_loop_next[uv].uv or
                     b[uv].uv != a.link_loop_next[uv].uv)
    bm.to_mesh(me)
    bm.free()
    me.update()


def choose_lod(level):
    bpy.ops.object.select_all(action='DESELECT')
    for i in range(len(TARGETS)):
        ob = bpy.data.objects[NAME+'_LOD'+str(i)]
        ob.hide_set(i != level)
        ob.hide_render = i != level
        if i == level:
            arm(ob)
    return bpy.context.view_layer.objects.active


def build(folder, sculpt=None):
    folder.mkdir(exist_ok=True, parents=True)
    path = folder/(NAME+'.blend')
    if path.exists():
        raise FileExistsError(path)
    scene = reset()
    scene.name = 'Space Arch • Chunk 1A'
    if sculpt is None:
        sculpt = folder
    high = form(sculpt)
    rock_material(high, sculpt)
    high['Sculpt source'] = str(sculpt/'sculpt.npz')
    objects = [high]
    for level, target in enumerate(TARGETS):
        bpy.ops.object.select_all(action='DESELECT')
        collection = bpy.data.collections.new('LOD '+str(level))
        scene.collection.children.link(collection)
        if not level:
            ob = high
            scene.collection.objects.unlink(ob)
            collection.objects.link(ob)
        else:
            ob = high.copy()
            ob.data = high.data.copy()
            collection.objects.link(ob)
            objects.append(ob)
        arm(ob)
        ob.name = NAME+'_LOD'+str(level)
        ob.data.name = ob.name
        ob['Game source'] = DATA['source']
        ob['Source SHA256'] = DATA['sha256']
        ob['Axes'] = 'Blender XYZ = FL X, -Z, Y'
        if level:
            mod = ob.modifiers.new('Distance reduction', 'DECIMATE')
            mod.ratio = target/len(high.data.polygons)
            mod.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=mod.name)
            settle(ob)
            fit_native(ob, BOX)
            if not ob.get('Planar beds'):
                ob.data.set_sharp_from_angle(angle=radians(18 + level*5))
        print(ob.name, check(ob), flush=True)
    for ob in objects:
        bpy.ops.object.select_all(action='DESELECT')
        arm(ob)
        unwrap(ob)
    choose_lod(0)
    base.make_studio(scene)
    scene.view_settings.exposure = .42
    scene.cycles.preview_samples = 12
    scene.render.filepath = '//angle.png'
    scene.cycles.samples = 32
    # Animate the studio key only. No rotating geometry or baked-in shading.
    scene.frame_start = 1
    scene.frame_end = 145
    lamp = bpy.data.objects['Key']
    previous = None
    for frame in range(1,146):
        sunlight((frame-73)*1.5)
        rotation = lamp.rotation_euler.copy()
        if previous is not None:
            rotation.make_compatible(previous)
            lamp.rotation_euler = rotation
        lamp.keyframe_insert(data_path='rotation_euler', frame=frame)
        previous = rotation
    scene.frame_set(41)
    scene.timeline_markers.new('West', frame=41)
    scene.timeline_markers.new('Overhead', frame=73)
    scene.timeline_markers.new('East', frame=110)
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)


def verify(folder):
    path = folder/(NAME+'.blend')
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
    blender_workspace.configure('space_arch_chunks')
    scene = bpy.context.scene
    gpu = blender_workspace.configure_cycles_gpu(scene)
    assert not bpy.data.libraries and len(bpy.data.meshes) == 4
    assert digest(Path(DATA['source'])) == DATA['sha256']
    for name,item in DATA['textures'].items():
        image = bpy.data.images[name]
        assert image.packed_file and tuple(image.size) == (2048,2048)
        assert hashlib.sha256(image.packed_file.data).hexdigest() == item['sha256']
    results = []
    arrays = {}
    for i, target in enumerate(TARGETS):
        ob = bpy.data.objects[NAME+'_LOD'+str(i)]
        assert ob.hide_get() == ob.hide_render == (i>0)
        assert not ob.modifiers and not ob.animation_data
        assert list(ob.scale) == [1,1,1] and ob.location.length == 0
        me = ob.data
        assert len(me.materials) == 1 and 'Bed height' in me.attributes
        report = check(ob)
        report.update(rows=base.rows(me), uv=uv_check(me), indices=len(me.loops))
        low, high = bounds(me)
        report.update(low=list(low), high=list(high))
        print('Checked',i,report,flush=True)
        assert report['triangles'] <= target and len(me.loops) == len(me.polygons)*3
        assert not report['bad_edges'] and not report['bad_vertices'] and not report['intersections']
        assert report['euler'] == 0 and report['min_area']>0 and report['volume']>0
        assert not report['uv']['overlaps']
        assert np.allclose(low,BOX['low'],rtol=0,atol=.002)
        assert np.allclose(high,BOX['high'],rtol=0,atol=.002)
        results.append(report)
        arrays['v'+str(i)] = np.array([v.co[:] for v in me.vertices])
        arrays['f'+str(i)] = np.array([face.vertices[:] for face in me.polygons])
    assert sum(r['indices'] for r in results)<=65535
    assert sum(r['rows'] for r in results)<=65535
    summary = dict(source=DATA['source'],source_sha256=DATA['sha256'],blend_sha256=digest(path),
                   textures=DATA['textures'],lods=results,renderer=gpu,blender=bpy.app.version_string)
    (folder/'verification.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    np.savez_compressed(folder/'checked_geometry.npz', **arrays)
    return scene


def gallery(folder):
    scene = verify(folder)
    scene.cycles.use_adaptive_sampling = False
    scene.render.use_persistent_data = True
    scene.render.resolution_percentage = 125
    scene.frame_set(41)
    scene.cycles.samples = 22
    base.render(folder,'angle','angle')
    scene.frame_set(110)
    base.render(folder,'angle','opposite')
    scene.frame_set(41)
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 14
    for view in ('front', 'left', 'side', 'top', 'back', 'below'):
        base.render(folder,view,view)
    # Detail view of the split and the cantilevered end of the left strata.
    q, center, span = base.set_view(scene, 'angle')
    scene.camera.data.ortho_scale = span*.55
    scene.camera.location += q @ Vector((-405, 740, 0))
    scene.render.filepath = str(folder/'cornice.png')
    bpy.ops.render.render(write_still=True)

    neutral = clay()
    scene.view_layers[0].material_override = neutral
    scene.view_settings.exposure = 0
    scene.cycles.samples = 10
    for level in range(4):
        choose_lod(level)
        base.render(folder, 'angle', 'lod'+str(level))
    ob = choose_lod(0)
    for view in ('front','back','side'):
        base.render(folder, view, 'clay_'+view)
    ob.hide_render = True
    ref = base.make_mesh(raw=True)
    ref.data.materials.append(neutral)
    base.render(folder,'angle','original')
    ref.hide_render = True
    comparison = BASE/'10' if ob.get('Planar beds') else BASELINE
    old_name = NAME+'_LOD0' if ob.get('Planar beds') else NAME
    previous = json.loads((comparison/'verification.json').read_text(encoding='utf-8'))
    assert previous['blend_sha256'] == digest(comparison/(NAME+'.blend'))
    with bpy.data.libraries.load(str(comparison/(NAME+'.blend')),link=False) as (_, items):
        items.objects = [old_name]
    old = items.objects[0]
    scene.collection.objects.link(old)
    assert len(old.data.polygons) == (16298 if ob.get('Planar beds') else 288)
    base.render(folder,'angle','previous')
    old.hide_render = True
    ob.hide_render = False

    scene.render.resolution_percentage = 70
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 94
    base.set_view(scene,'angle')
    for prefix, material, exposure, samples in [('clay',neutral,0,6), ('stone',None,.42,9)]:
        scene.view_layers[0].material_override = material
        scene.view_settings.exposure = exposure
        scene.cycles.samples = samples
        for index in range(25):
            scene.frame_set(1+6*index)
            scene.render.filepath = str(folder/f'{prefix}_{index:02}.jpg')
            bpy.ops.render.render(write_still=True)
    files = {p.name:digest(p) for p in sorted(folder.iterdir()) if p.suffix in ('.png','.jpg','.blend')}
    (folder/'renders.json').write_text(json.dumps(files,indent=2),encoding='utf-8')


def shadow_check(folder):
    """Trace direct light on the visible surface without materials or normal maps."""
    from mathutils.bvhtree import BVHTree
    path = folder/(NAME+'.blend')
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
    blender_workspace.configure('space_arch_chunks')
    scene = bpy.context.scene
    rotation, center, width = base.set_view(scene, 'angle')
    light = bpy.data.objects['Key']
    keys = []
    for frame in (17,41,73,109,129):
        scene.frame_set(frame)
        keys.append((frame,light.matrix_world.to_quaternion() @ Vector((0,0,1))))
    grid = 280
    direction = rotation @ Vector((0,0,-1))
    rays = [center + rotation @ Vector((width*((i+.5)/grid-.5),width*((j+.5)/grid-.5),11000))
            for i in range(grid) for j in range(grid)]
    result = dict(blend_sha256=digest(path), grid=grid, views={})
    for level in range(4):
        ob = choose_lod(level)
        mesh = ob.data
        tree = BVHTree.FromPolygons([v.co for v in mesh.vertices],
                                    [p.vertices[:] for p in mesh.polygons], all_triangles=True)
        samples = []
        for eye in rays:
            point, normal, index, _ = tree.ray_cast(eye, direction)
            if point is not None:
                samples.append((point, normal, index))
        coverage = {}
        masks = []
        for frame, sun in keys:
            facing, blocked = set(), set()
            for i,(point,normal,index) in enumerate(samples):
                if normal.dot(sun) <= .01:
                    continue
                facing.add(i)
                other = tree.ray_cast(point + normal*.05, sun)[2]
                if other is not None and other != index:
                    blocked.add(i)
            coverage[frame] = dict(facing=len(facing), blocked=len(blocked))
            assert blocked and len(blocked)<len(facing)
            masks.append((facing,blocked))
        both = masks[1][0] & masks[3][0]
        changed = both & (masks[1][1] ^ masks[3][1])
        assert changed
        result['views'][level] = dict(visible=len(samples), light=coverage, both_facing=len(both),
                                        shadow_switches=len(changed))
        print('Ray check', level, result['views'][level], flush=True)
    (folder/'shadows.json').write_text(json.dumps(result,indent=2),encoding='utf-8')


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    folder = BASE/args[0]
    if 'preview' in args:
        preview(folder)
    if 'make' in args:
        sculpt = BASE/args[args.index('from')+1] if 'from' in args else folder
        build(folder, sculpt)
    if 'verify' in args:
        verify(folder)
    if 'render' in args:
        gallery(folder)
    if 'shadows' in args:
        shadow_check(folder)

