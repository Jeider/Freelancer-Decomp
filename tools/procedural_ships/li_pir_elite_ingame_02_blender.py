"""Edit only the HUD wire and the three engine controls in a working copy of ingame_01."""
import json
from pathlib import Path
import sys
import bpy
import numpy as np
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import li_pir_elite_release_blender as base

out=base.WORK.parent/'ingame_02'
original=base.WORK.parent/'ingame_01/li_pir_elite_ingame_01.blend'
target=out/'li_pir_elite_ingame_02.blend'


def read(path):
    return json.loads(path.read_text('utf8'))


def load(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    blender_workspace.configure('ship_design')
    scene=bpy.context.scene
    gpu=blender_workspace.configure_cycles_gpu(scene)
    return scene,gpu


def run():
    report=read(out/'manifest.json')
    assert base.sha(original)==report['source_blend']
    assert base.sha(out/'levels.json')==report['levels']
    data=read(out/'levels.json')
    controls=read(out/'controls.json')
    changed=read(out/'verified.json')['changed']
    names=('controls.json','collision.json','manifest.json','verified.json')
    if not target.exists():
        scene,gpu=load(original)
        for key,row in changed.items():
            obj=scene.objects[key]
            assert (obj.location-base.native(row['before'])).length<.00001
            obj.location=base.native(row['after'])
        wire=bpy.data.collections['HUD wire']
        for obj in list(wire.objects):
            owner=obj.parent.name
            if 'wing' not in owner:
                continue
            me=obj.data
            if owner not in data['lines']:
                assert owner not in (base.PORT,base.STAR)
                bpy.data.objects.remove(obj,do_unlink=True)
                assert not me.users
                bpy.data.meshes.remove(me)
                continue
            assert owner in (base.PORT,base.STAR)
            pos,ids=np.unique(np.array(data['lines'][owner]).reshape(-1,3),axis=0,return_inverse=True)
            origin=base.native(data['origins'][owner])
            me.clear_geometry()
            me.from_pydata([base.native(p)-origin for p in pos],ids.reshape(-1,2).tolist(),[])
            me.update()
        for name in names:
            text=bpy.data.texts[name]
            text.clear()
            text.write((out/name).read_text('utf8'))
        base.configure(scene,'flight',0)
        scene.render.filepath=str(out/'flight.png')
        bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)

    scene,gpu=load(target)
    count=base.verify(scene,data)
    for name in names:
        assert json.loads(bpy.data.texts[name].as_string())==read(out/name)
    for h in controls['hardpoints']:
        obj=scene.objects[h['name']]
        assert obj.parent.name==h['owner'] and obj['Kind']==h['kind']
        assert np.allclose(obj['Orientation'],h['values']['Orientation'],atol=1.e-6)
        assert (obj.location-base.native(h['values']['Position'])).length<.00001
    wire=bpy.data.collections['HUD wire']
    wire.hide_viewport=False
    assert {obj.parent.name for obj in wire.objects}==set(data['lines'])
    spans=[]
    for frame in (1,39,76,151):
        scene.frame_set(frame)
        xs=[]
        for obj in wire.objects:
            owner=obj.parent.name
            if owner not in (base.PORT,base.STAR):
                continue
            actual=[obj.matrix_world@v.co for v in obj.data.vertices]
            xs.extend(p.x for p in actual)
            coords=np.array([base.native(p) for edge in data['lines'][owner] for p in edge])
            edges=np.array([[actual[i] for i in e.vertices] for e in obj.data.edges])
            assert np.allclose(edges.reshape(-1,3),coords,atol=.00001)
        spans.append(max(xs)-min(xs))
    assert np.allclose(spans,15.39)
    checked=dict(reopened=True,scene=base.sha(target),base=base.sha(original),gpu=gpu,
                 controls=base.sha(out/'controls.json'),hp_checked=len(controls['hardpoints']),
                 triangles_checked=count,cmp=report['animated']['sha256'],spans=spans,edges=report['wire'])
    (out/'blender.json').write_text(json.dumps(checked,indent=2)+'\n','utf8')
    print(checked)


if __name__=='__main__':
    run()
