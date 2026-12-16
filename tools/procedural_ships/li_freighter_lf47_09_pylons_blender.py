"""Edit the reviewed LF47/09 Blend. Temporary sample equipment is never saved."""
from pathlib import Path
import sys
import json

import bpy
import numpy as np
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from li_freighter_lf47_07_blender import lf, read
from li_freighter_lf47_09_hp_blender import (
    PRIOR, load, HUD, original_meshes, native, digest, orientation, render_views, place_samples)

OUT = PRIOR.parent/'nose_pylons'
BLEND = OUT/'li_pir_freighter_nose_pylons.blend'
VIEWS = [
    ('bow',(0,.45,-13.95),(.29,.30,-1),9.2),
    ('left',(-2.20,-.35,-14.53),(-1,.50,-.74),4.6),
    ('right',(2.20,-.35,-14.53),(1,.50,-.74),4.6),
    ('front',(0,.18,-14.1),(0,.065,-1),8.35),
    ('profile',(-.4,.15,-11.3),(-1,.28,-.48),14.7)]


def update(scene,report,controls,data):
    mats = {m.name:m for m in bpy.data.materials}
    views = [s for s in bpy.data.scenes if s.name.startswith('Loss   ')]
    assert len(views)==4
    for level,rows in enumerate(data['levels']):
        prefix = 'LOD'+str(level)+' ' if level else ''
        for row in rows:
            guard = scene.objects[prefix+row['label'][0]+' Prow guard']
            obj = lf.build_mesh(guard.users_collection[0],prefix+row['label'],row['faces'],mats)
            obj['source_part'] = 'Root'
            if level==0:
                for view in views:
                    view.collection.objects.link(obj)
    for hp in controls['hardpoints']:
        if hp['name'] in report['positions']:
            ob = scene.objects[hp['name']]
            ob.location = native(hp['values']['Position'])
            ob.rotation_quaternion = orientation(hp).to_quaternion()
    hud = bpy.data.scenes[HUD]
    wire = json.loads(bpy.data.texts['HUD_wire.json'].as_string())
    wire['parts']['Root'].extend(data['wire'])
    geom = hud.objects['HUD Root'].data
    points,indices = np.unique(np.array(wire['parts']['Root']).reshape(-1,3),axis=0,return_inverse=True)
    geom.clear_geometry()
    geom.from_pydata([native(p) for p in points],indices.reshape(-1,2).tolist(),[])
    geom.update()
    for name,payload in [('LF47_controls.json',controls),('HUD_manifest.json',report['animated']),
                         ('HUD_wire.json',wire)]:
        text = bpy.data.texts[name]
        text.clear()
        text.write(json.dumps(payload,indent=2))
    for s in [scene,hud]:
        s['cmp_sha256'] = report['animated']['sha256']
        s['native_cmp'] = report['animated']['path']
    scene['revision'] = 'LF47/09   Nose pylons'
    scene['source_blend_sha256'] = report['blend_source']['sha256']
    bpy.data.collections['12   HP review'].hide_viewport = True
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.region_3d.view_location = native((0,.15,-13.1))
            space.region_3d.view_rotation = (-native((.64,.35,-1))).to_track_quat('-Z','Y')
            space.region_3d.view_distance = 10
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)


def check(scene,report,controls,data,original,device):
    after = original_meshes()
    assert len(after)==len(original)+6
    assert all(after[k]==v for k,v in original.items())
    assert json.loads(bpy.data.texts['LF47_controls.json'].as_string())==controls
    assert json.loads(bpy.data.texts['HUD_manifest.json'].as_string())==report['animated']
    wire = json.loads(bpy.data.texts['HUD_wire.json'].as_string())
    hud = bpy.data.scenes[HUD]
    assert sum(len(o.data.edges) for o in hud.objects if o.type=='MESH')==682
    geom = hud.objects['HUD Root'].data
    lines = [[geom.vertices[i].co[:] for i in e.vertices] for e in geom.edges]
    assert np.allclose(lines,[[native(p) for p in edge] for edge in wire['parts']['Root']],rtol=0,atol=.00001)
    for level,rows in enumerate(data['levels']):
        prefix = 'LOD'+str(level)+' ' if level else ''
        for row in rows:
            obj = scene.objects[prefix+row['label']]
            geo = obj.data
            assert len(geo.polygons)==len(row['faces']) and obj['source_part']=='Root'
            for polygon,(material,face) in zip(geo.polygons,row['faces']):
                assert geo.materials[polygon.material_index].name==material
                for index,loop,corner in zip(polygon.vertices,polygon.loop_indices,face):
                    assert (geo.vertices[index].co-native(corner[:3])).length<1e-6
                    assert polygon.normal.dot(native(corner[3:6]))>.99999
                    uv = geo.uv_layers['Native'].data[loop].uv
                    assert abs(uv.x-corner[6])+abs(1-uv.y-corner[7])<.000001
            if level==0:
                assert sum(obj.name in s.objects for s in bpy.data.scenes if s.name.startswith('Loss   '))==4
    bpy.data.collections['11   Hardpoints'].hide_viewport = False
    bpy.context.view_layer.update()
    for hp in controls['hardpoints']:
        pos = native(hp['values']['Position'])+native(wire['origins'][hp['owner']])
        matrix = scene.objects[hp['name']].matrix_world
        assert (matrix.translation-pos).length<.00001
        if hp['name'] in report['positions']:
            assert np.allclose(matrix.to_3x3(),orientation(hp),atol=.00001,rtol=0)
    result = dict(path=str(BLEND),sha256=digest(BLEND),cmp=report['animated']['sha256'],
                  original_meshes=len(original),meshes=len(after),loss_scenes=4,wire=682,
                  checked_hp=len(controls['hardpoints']),reopened=True,device=device)
    (OUT/'blender_check.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(result,flush=True)


def main():
    report = read(OUT/'manifest.json')
    controls = read(OUT/'controls.json')
    data = read(OUT/'pylons.json')
    source = Path(report['blend_source']['path'])
    assert digest(source)==report['blend_source']['sha256']
    assert digest(Path(report['animated']['path']))==controls['source']['sha256']
    scene,device = load(source)
    original = original_meshes()
    if not BLEND.exists():
        update(scene,report,controls,data)
    scene,device = load(BLEND)
    check(scene,report,controls,data,original,device)
    render_views(scene,VIEWS,OUT)
    place_samples(scene,Path(sys.argv[-1]))
    render_views(scene,[('fit_'+name,focus,axis,width) for name,focus,axis,width in VIEWS],OUT)


if __name__=='__main__':
    main()
