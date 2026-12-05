"""Keep the accepted model intact and add an editable exterior collision scene."""
import hashlib
import json
import shutil
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure
configure('ship_design')
import bpy
from mathutils import Vector
from depot_terminal_dock_blender import C,export

OUT=HERE.parents[1]/'out/ship_design/depot_terminal/prototypes/dt16_sur_01'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def scene_signatures(names):
    result={}
    for name in names:
        scene=bpy.data.scenes[name]
        bpy.context.window.scene=scene
        scene.frame_set(1)
        bpy.context.view_layer.update()
        data=export(scene)
        data['objects'].sort(key=lambda obj:obj['name'])
        data['hardpoints'].sort(key=lambda obj:obj['name'])
        hud=[]
        for obj in scene.objects:
            if obj.type=='MESH' and not obj.get('assembly'):
                hud.append(dict(name=obj.name,vertices=[list(v.co) for v in obj.data.vertices],
                                edges=[list(e.vertices) for e in obj.data.edges],matrix=[list(r) for r in obj.matrix_world]))
        hud.sort(key=lambda obj:obj['name'])
        result[name]=dict(model=digest(data),auxiliary_geometry=digest(hud),triangles=data['triangles'],
                          hardpoints=len(data['hardpoints']))
    return result


def action_signatures(names):
    result={}
    for name in names:
        action=bpy.data.actions[name]
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        keys=[dict(co=list(k.co),left=list(k.handle_left),right=list(k.handle_right),interpolation=k.interpolation)
                              for k in curve.keyframe_points]
                        curves.append(dict(path=curve.data_path,index=curve.array_index,keys=keys))
        result[name]=digest(curves)
    return result


def main():
    global OUT
    if '--' in sys.argv and len(sys.argv)>sys.argv.index('--')+1:
        OUT=Path(sys.argv[sys.argv.index('--')+1])
    manifest=json.loads((OUT/'manifest.json').read_text('utf8'))
    baseline=json.loads((Path(manifest['previous_revision'])/'manifest.json').read_text('utf8'))
    source=Path(baseline['source']['working_blend'])
    assert sha(source)==baseline['source']['working_blend_sha256']
    assert shutil.disk_usage(OUT).free>3*1024**3
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
    configure('ship_design')
    scene_names=sorted(s.name for s in bpy.data.scenes if not s.name.startswith('DT16 SUR |'))
    action_names=sorted(a.name for a in bpy.data.actions)
    before=scene_signatures(scene_names)
    actions_before=action_signatures(action_names)
    # Replace the previous collision-only scene in this new working copy.
    # The pinned source Blend on disk and all render/HUD scenes remain intact.
    for scene in list(bpy.data.scenes):
        if not scene.name.startswith('DT16 SUR |'):
            continue
        for obj in list(scene.objects):
            assert obj.get('Collision only') and not obj.get('assembly')
            bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.scenes.remove(scene)
    collision_name='DT16 SUR | open cargo wells, closed docks' if manifest['sur'].get('cargo_wells_open_to_floor') else 'DT16 SUR | exterior only, closed docks'
    if manifest['sur'].get('separate_hull_relief'):
        collision_name='DT16 SUR | hull relief and open cargo wells'
    collision=bpy.data.scenes.new(collision_name)
    bpy.context.window.scene=collision
    geometry=json.loads((OUT/'collision_geometry.json').read_text('utf8'))
    objects=[]
    for hull in geometry['hulls']:
        owner=hull['owner']
        origin=Vector(manifest['resource_mapping'][owner]['origin'])
        mesh=bpy.data.meshes.new(owner+' | '+hull['label'])
        mesh.from_pydata([C@(Vector(p)-origin) for p in hull['points']],[],hull['faces'])
        mesh.update()
        obj=bpy.data.objects.new(mesh.name,mesh)
        collision.collection.objects.link(obj)
        obj.location=C@origin
        obj.display_type='WIRE'
        obj.show_in_front=True
        obj.color=(1,.65,.1,1) if owner.startswith('dock_') else (.04,.7,.8,1)
        obj['Native semantic owner']=owner
        obj['Collision label']=hull['label']
        obj['Collision only']=True
        obj['Export source']=str(OUT/'collision_geometry.json')
        objects.append(dict(name=obj.name,owner=owner,vertices=len(mesh.vertices),triangles=len(mesh.polygons)))
    for label,file in [('NATIVE_SUR_geometry.json','collision_geometry.json'),
                       ('NATIVE_SUR_check.json','collision.json'),('NATIVE_LOD_manifest.json','manifest.json')]:
        block=bpy.data.texts.get(label) or bpy.data.texts.new(label)
        block.clear()
        block.write((OUT/file).read_text('utf8'))
    for scene in bpy.data.scenes:
        scene['Current offline SUR']=manifest['sur']['path']
        scene['Current offline SUR SHA256']=manifest['sur']['sha256']
    bpy.context.window.scene=next(s for s in bpy.data.scenes if s.name.startswith('DT16 LOD0'))
    target=OUT/'depot_terminal_collision.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False,use_scripts=False)
    configure('ship_design')
    after=scene_signatures(scene_names)
    assert before==after,'Original model, UV, normals, HP or HUD changed'
    assert actions_before==action_signatures(action_names),'Original animation changed'
    collision=bpy.data.scenes[collision_name]
    bpy.context.window.scene=collision
    bpy.context.view_layer.update()
    assert len(collision.objects)==len(geometry['hulls'])
    expected_hulls={(h['owner'],h['label']):h for h in geometry['hulls']}
    for obj in collision.objects:
        hull=expected_hulls[(obj['Native semantic owner'],obj['Collision label'])]
        assert not obj.get('assembly')
        assert obj['Native semantic owner']==hull['owner']
        for vertex,expected in zip(obj.data.vertices,hull['points']):
            actual=C.transposed()@(obj.matrix_world@vertex.co)
            assert (actual-Vector(expected)).length<.00003,(obj.name,list(actual),expected)
    report=dict(working_blend=str(target),working_blend_sha256=sha(target),source=str(source),
                source_sha256=sha(source),reopened=True,original_scenes_unchanged=after,
                original_actions_unchanged=actions_before,collision_objects=objects,
                cmp_sha256=manifest['cmp_sha256'],sur_sha256=manifest['sur']['sha256'],archive_created=False)
    (OUT/'source_check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    manifest['source']=report
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('Saved and reopened collision source; original LODs, UV, normals, HP, HUD and actions unchanged.',flush=True)


if __name__=='__main__':main()
