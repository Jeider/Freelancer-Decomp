"""Rebind the packed release scene and render both paints with identical cameras."""
import json
from pathlib import Path
import sys
import bpy
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import li_pir_elite_release_blender as base

FIT=base.WORK.parent/'pir_fit_01'
SCENE=FIT/'li_pir_elite_pir_fit.blend'
REPORT=FIT/'blender.json'
EXTRA={
    'side':((-1,.07,-.01),(0,.48,1.52),20,1,()),
    'plan':((-.001,1,0),(0,0,1.52),29.1,1,()),
    'detail':((-1,.31,-.23),(-1.28,.6,1.66),10.75,1,()),
}
base.VIEWS.update(EXTRA)


def open_scene(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    blender_workspace.configure('ship_design')
    scene=bpy.context.scene
    gpu=blender_workspace.configure_cycles_gpu(scene)
    return scene,gpu


def render(scene,name,level,report,prefix=''):
    tag=prefix+name+str(level)
    path=FIT/(tag+'.png')
    if path.exists() and report['renders'].get(tag)==base.sha(path):
        return
    base.configure(scene,name,level)
    scene.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
    report['renders'][tag]=base.sha(path)
    REPORT.write_text(json.dumps(report,indent=2))


def main():
    fit=json.loads((FIT/'fit.json').read_text('utf8'))
    assert base.sha(base.SCENE)==fit['scene'] and base.sha(base.DATA)==fit['levels']
    for path,digest in fit['images'].items():
        assert base.sha(FIT/path)==digest
    data=json.loads(base.DATA.read_text('utf8'))
    palette=fit['materials']
    if not SCENE.exists():
        scene,gpu=open_scene(base.SCENE)
        base.verify(scene,data)
        report=dict(gpu=gpu,fit=base.sha(FIT/'fit.json'),renders={})
        for name in EXTRA:
            render(scene,name,0,report,'li_')
        for name in palette:
            bpy.data.materials[name].name='Liberty '+name
        new={}
        for name,row in palette.items():
            path=str(FIT/row['image']) if row['image'] else ''
            new['Liberty '+name]=base.material(row['name'],dict(row,image=path))
        for me in bpy.data.meshes:
            for i,mat in enumerate(me.materials):
                me.materials[i]=new[mat.name]
        for name in ('manifest.json','verified.json'):
            bpy.data.texts[name].name='release_03_'+name
        bpy.data.texts.new('fit.json').write((FIT/'fit.json').read_text('utf8'))
        base.configure(scene,'flight',0)
        scene.render.filepath=str(FIT/'flight0.png')
        bpy.ops.wm.save_as_mainfile(filepath=str(SCENE),compress=True)
        report['scene']=base.sha(SCENE)
        REPORT.write_text(json.dumps(report,indent=2))
    report=json.loads(REPORT.read_text())
    assert base.sha(SCENE)==report['scene'] and report['fit']==base.sha(FIT/'fit.json')
    scene,report['gpu']=open_scene(SCENE)
    for levels in [data['ship'],*data['caps'].values()]:
        for level in levels:
            for obj in level:
                for face in obj['faces']:
                    face[0]=palette[face[0]]['name']
    report['triangles_checked']=base.verify(scene,data)
    report['reopened']=True
    REPORT.write_text(json.dumps(report,indent=2))
    for name in base.VIEWS:
        for level in ([0,1,2] if name in ('flight','front','lost','all') else [0]):
            render(scene,name,level,report)


if __name__=='__main__':
    main()
