"""Cycles comparison at fixed lighting, with both sides using the project MAT."""
from pathlib import Path
import sys
import json
import bpy
import numpy as np
from mathutils import Matrix
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import li_pir_elite_release_blender as base

BASE=base.WORK.parent/'uv_02'
OUT=base.WORK.parent/'uv_03'
SCENE=OUT/'li_pir_elite_uv03.blend'
REPORT=OUT/'blender.json'
angle=((-1,.32,.88),(0,.22,4.23),11.4,1)
base.VIEWS.update({
    'wreck':(*angle,base.DAMAGED),
    'whole':(*angle,()),
    'pad':((-1,.32,.96),(-1.68,.78,4.44),4.98,1,()),
    'other':((1,.23,1.08),(1.68,.78,4.44),4.98,1,()),
    'wing':((-.46,1,.28),(-2.01,-.43,2.1),10.85,1,(base.PORT,)),
    'star':((.46,1,.28),(2.01,-.43,2.1),10.85,1,(base.STAR,)),
    'lost':((-.71,.57,1.24),(0,.98,6.12),8.65,1,(base.TAIL,)),
    'upper':((-.53,-.11,1.24),(0,-.08,7.27),6.65,1,(base.UPPER,)),
    'lower':((.65,-.66,1.14),(0,-1.02,6.89),6.25,1,(base.LOWER,)),
    'below':((.76,-.61,1),(0,-.64,4.72),11.5,1,base.DAMAGED),
    'stern':((.14,.11,1),(0,.30,6.55),9.54,1,base.DAMAGED),
})
VIEWS=['wreck','whole','pad','other','wing','star','lost','upper','lower','below','stern','flight']


def read(path):
    return json.loads(path.read_text('utf8'))


def render(scene,report,previous=False):
    renders=report['previous' if previous else 'renders']
    for name in VIEWS:
        for i in ([0,1,2] if name in ('wreck','wing','lost') else [0]):
            tag=name+str(i)
            path=OUT/('before' if previous else '.')/(tag+'.png')
            if path.exists() and base.sha(path)==renders.get(tag):
                continue
            base.configure(scene,name,i)
            scene.render.filepath=str(path)
            bpy.ops.render.render(write_still=True)
            renders[tag]=base.sha(path)
            REPORT.write_text(json.dumps(report,indent=2))


def start(data,folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure('ship_design')
    scene=bpy.context.scene
    gpu=blender_workspace.configure_cycles_gpu(scene)
    base.build(scene,data,folder)
    return scene,gpu


def main():
    if REPORT.exists():
        report=read(REPORT)
    else:
        report=dict(old=base.sha(BASE/'levels.json'),materials=base.sha(OUT/'materials.json'),renders={},previous={})
    assert report['materials']==base.sha(OUT/'materials.json')
    data=read(OUT/'levels.json')
    controls=read(OUT/'controls.json')
    if not SCENE.exists():
        scene,gpu=start(data,OUT)
        space=Matrix(((1,0,0),(0,0,-1),(0,1,0)))
        for h in controls['hardpoints']:
            ob=scene.objects[h['name']]
            rot=Matrix(np.asarray(h['values']['Orientation']).reshape(3,3))
            ob.rotation_mode='QUATERNION'
            ob.rotation_quaternion=(space@rot@space.transposed()).to_quaternion()
        base.configure(scene,'flight',0)
        scene.render.filepath=str(OUT/'flight0.png')
        bpy.ops.wm.save_as_mainfile(filepath=str(SCENE),compress=True)
        report.update(scene=base.sha(SCENE),levels=base.sha(OUT/'levels.json'),controls=base.sha(OUT/'controls.json'))
        REPORT.write_text(json.dumps(report,indent=2))
    assert report['scene']==base.sha(SCENE) and report['levels']==base.sha(OUT/'levels.json')
    bpy.ops.wm.open_mainfile(filepath=str(SCENE),load_ui=False,use_scripts=False)
    blender_workspace.configure('ship_design')
    scene=bpy.context.scene
    report['gpu']=blender_workspace.configure_cycles_gpu(scene)
    report['triangles_checked']=base.verify(scene,data)
    for h in controls['hardpoints']:
        ob=scene.objects[h['name']]
        assert ob.parent.name==h['owner']
        assert (ob.location-base.native(h['values']['Position'])).length<.00001
        assert np.allclose(ob['Orientation'],h['values']['Orientation'],atol=1.e-6)
        if h['name'] in ('HpWeapon01','HpWeapon02'):
            axis=ob.rotation_quaternion@base.native([0,1,0])
            assert (axis-base.native(np.array(h['values']['Orientation']).reshape(3,3)[:,1])).length<.00001
    report.update(reopened=True,hp_checked=len(controls['hardpoints']))
    REPORT.write_text(json.dumps(report,indent=2))
    render(scene,report)
    assert report['old']==base.sha(BASE/'levels.json')
    (OUT/'before').mkdir(exist_ok=True)
    old,gpu=start(read(BASE/'levels.json'),BASE)
    render(old,report,previous=True)


if __name__=='__main__':
    main()
