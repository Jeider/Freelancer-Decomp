"""Keep the accepted LF47/09 geometry and expose the revised HUD in a separate editable scene."""
import hashlib
import json
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
import blender_workspace

blender_workspace.configure('ship_design')
OUT = Path(__file__).resolve().parents[2] / 'out/ship_design/li_freighter/prototypes/lf47_09/wire_revision'
TARGET = OUT/'li_pir_freighter_wire.blend'
HUD = 'HUD   LF47 09   Wire 01'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def native(p):
    return Vector((p[0],-p[2],p[1]))


def original_meshes():
    result = {}
    for me in bpy.data.meshes:
        if me.name.startswith('HUD '):
            continue
        h = hashlib.sha256()
        for data, key, width, dtype in [(me.vertices,'co',3,'f4'),(me.edges,'vertices',2,'i4'),
                                       (me.loops,'vertex_index',1,'i4'),(me.polygons,'material_index',1,'i4'),
                                       (me.corner_normals,'vector',3,'f4')]:
            values = np.empty(width*len(data),dtype=dtype)
            data.foreach_get(key,values)
            h.update(values.tobytes())
        for layer in me.uv_layers:
            uv = np.empty(2*len(layer.data),dtype='f4')
            layer.data.foreach_get('uv',uv)
            h.update(uv.tobytes())
        result[me.name] = h.hexdigest()
    return result


def build():
    report = json.loads((OUT/'manifest.json').read_text('utf8'))
    wire = json.loads((OUT/'wire.json').read_text('utf8'))
    controls = json.loads((OUT/'controls.json').read_text('utf8'))
    source = Path(report['blend_source'])
    assert digest(source) == report['blend_source_sha256']
    assert digest(Path(report['path'])) == report['sha256'] == controls['source']['sha256']
    if TARGET.exists():
        raise FileExistsError(TARGET)
    bpy.ops.wm.open_mainfile(filepath=str(source))
    blender_workspace.configure('ship_design')
    main = bpy.context.scene
    main.frame_set(1)
    assert main['cmp_sha256'] == report['source_sha256']
    main['cmp_sha256'] = report['sha256']
    name = main.name
    before = original_meshes()
    original = {s.name:sorted(o.name for o in s.objects) for s in bpy.data.scenes}
    text = bpy.data.texts['LF47_controls.json']
    text.clear()
    text.write((OUT/'controls.json').read_text('utf8'))
    for filename in ['manifest.json','wire.json']:
        text = bpy.data.texts.new('HUD_'+filename)
        text.write((OUT/filename).read_text('utf8'))
        text.use_fake_user = True
    hud = bpy.data.scenes.new(HUD)
    hud['cmp_sha256'] = report['sha256']
    hud['native_cmp'] = report['path']
    hud.frame_end = 361
    hud.render.fps = 24
    for label,frame in [('Flight',1),('Dock',49),('Flight again',229),('Cargo closed',241),
                        ('Cargo open',289),('Cargo closing',313),('Closed',361)]:
        hud.timeline_markers.new(label,frame=frame)
    guides = {o['source_part']:o for o in main.objects
              if o.name in ('L Fan casting','R Fan casting','L Deck lid','R Deck lid')}
    assert len(guides) == 4
    for owner,lines in wire['parts'].items():
        origin = np.array(wire['origins'][owner])
        coords,indices = np.unique(np.array(lines).reshape(-1,3),axis=0,return_inverse=True)
        me = bpy.data.meshes.new('HUD '+owner)
        me.from_pydata([native(p+origin) for p in coords],indices.reshape(-1,2).tolist(),[])
        me.update()
        ob = bpy.data.objects.new(me.name,me)
        hud.collection.objects.link(ob)
        ob['source_part'] = owner
        ob.display_type = 'WIRE'
        ob.hide_render = True
        if owner in guides:
            reference = guides[owner]
            hud.collection.objects.link(reference.parent)
            ob.parent = reference.parent
            ob.matrix_parent_inverse = reference.matrix_parent_inverse.copy()
    hud.frame_set(1)
    bpy.context.window.scene = hud
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.overlay.show_relationship_lines = False
            space.overlay.show_extras = False
            space.overlay.show_floor = False
            space.overlay.show_axis_x = False
            space.overlay.show_axis_y = False
            space.region_3d.view_rotation = Vector((1,0,0)).to_track_quat('-Z','Y')
            space.region_3d.view_distance = 23
            space.region_3d.view_location = (0,0,.4)
            space.region_3d.view_perspective = 'ORTHO'
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(TARGET))
    blender_workspace.configure('ship_design')
    assert original_meshes() == before
    for key,names in original.items():
        assert sorted(o.name for o in bpy.data.scenes[key].objects) == names
    assert len(bpy.data.collections['11   Hardpoints'].objects) == 63
    assert json.loads(bpy.data.texts['LF47_controls.json'].as_string()) == controls
    assert bpy.data.scenes[name]['cmp_sha256'] == report['sha256']
    hud = bpy.data.scenes[HUD]
    bpy.context.window.scene = hud
    worst = 0.
    for frame in (1,49,229,241,289,361):
        hud.frame_set(frame)
        bpy.context.view_layer.update()
        for owner,lines in wire['parts'].items():
            ob = hud.objects['HUD '+owner]
            origin = np.array(wire['origins'][owner])
            coords,indices = np.unique(np.array(lines).reshape(-1,3),axis=0,return_inverse=True)
            assert np.array_equal(indices.reshape(-1,2),np.array([tuple(e.vertices) for e in ob.data.edges]))
            sign = -1 if origin[0]<0 else 1
            if 'sidepanel2' in owner and frame==49:
                origin += np.array([-.52*sign,.104,0])
            if owner.startswith('BayDoor') and frame==289:
                origin += np.array([1.233*sign,0,0])
            for v,local in zip(ob.data.vertices,coords,strict=True):
                error = (ob.matrix_world@v.co-native(local+origin)).length
                assert error<1.e-5,(owner,frame,error)
                worst = max(worst,error)
    checks = dict(path=str(TARGET),sha256=digest(TARGET),cmp=report['sha256'],reopened=True,
                  preserved_meshes=len(before),preserved_scenes=list(original),wire_objects=len(wire['parts']),
                  edges=report['edges'],frames=[1,49,229,241,289,361],max_vertex_error=worst,
                  packed_images=[im.name for im in bpy.data.images if im.packed_file])
    (OUT/'blender_check.json').write_text(json.dumps(checks,indent=2),encoding='utf8')
    print(checks,flush=True)


if __name__ == '__main__':
    build()
