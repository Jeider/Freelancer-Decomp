"""Edit BHF20 Refit 02 in a separate Blender file. Use blender_workspace."""
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bh_freighter_bhf20_blender as study
from bh_freighter_release_blender import OUT as REFIT, C
from li_freighter_lf47_09_wire_blender import original_meshes, digest

OUT = REFIT.parents[1]/'bh_freighter'
BLEND = OUT/'bh_freighter.blend'


def read(name):
    return json.loads((OUT/name).read_text('utf8'))


def load(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    blender_workspace.configure('ship_design')
    scene = bpy.context.scene
    device = blender_workspace.configure_cycles_gpu(scene)
    scene.frame_set(1)
    return scene,device


def recolor(scene,report):
    if BLEND.exists():
        raise FileExistsError(BLEND)
    # The source contains unused study materials from the early concept.
    for mat in list(bpy.data.materials):
        if not mat.users and mat.name.startswith('Source '):
            bpy.data.materials.remove(mat)
    study.OUT = OUT
    for old,name in report['materials'].items():
        source = bpy.data.materials[old]
        source.name = 'Refit 02 '+old
        info = report['palette'][name]
        replacement = study.material(name,info)
        replacement.use_backface_culling = info['kind']!='DcDtTwo'
        source.user_remap(replacement)
        assert not source.users
        bpy.data.materials.remove(source)
    for image in list(bpy.data.images):
        if image.source=='FILE' and not image.users:
            bpy.data.images.remove(image)
    for image in bpy.data.images:
        if image.source=='FILE':
            image.name = Path(image.filepath).name
    for name in ['manifest.json','controls.json']:
        text = bpy.data.texts['BHF20_'+name]
        text.clear()
        text.write((OUT/name).read_text('utf8'))
    scene.name = 'bh_freighter   BHF20'
    scene['native_cmp'] = report['exports'][0]['path']
    scene['cmp_sha256'] = report['exports'][0]['sha256']
    scene['material_library'] = report['library']
    scene.camera = scene.objects['front']
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.shading.type = 'SOLID'
            space.shading.color_type = 'TEXTURE'
            space.region_3d.view_rotation = scene.camera.rotation_euler.to_quaternion()
            space.region_3d.view_location = study.native((0,0,0))
            space.region_3d.view_distance = 31
            space.region_3d.view_perspective = 'ORTHO'
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)


def check(scene,report,before,slots,device):
    assert before==original_meshes() and len(before)==171
    for name,expected in slots.items():
        assert [m.name for m in bpy.data.meshes[name].materials]==expected
    for name in ['manifest.json','controls.json']:
        assert json.loads(bpy.data.texts['BHF20_'+name].as_string())==read(name)
    assert {m.name for m in bpy.data.materials}==set(report['palette'])
    textures = {}
    for name,info in report['palette'].items():
        mat = bpy.data.materials[name]
        assert mat.use_backface_culling==(info['kind']!='DcDtTwo')
        assert np.allclose(mat.diffuse_color[:3],np.square(info['colour']))
        images = [n.image for n in mat.node_tree.nodes if n.type=='TEX_IMAGE']
        if not info['image']:
            assert not images and name=='L_glass'
            continue
        image, = images
        assert image.packed_file and image.name==Path(info['image']).name
        payload = hashlib.sha256(image.packed_file.data).hexdigest()
        assert payload==digest(OUT/info['image'])
        textures[image.name] = payload
    assert len(textures)==7
    assert set(textures)=={i.name for i in bpy.data.images if i.source=='FILE'}
    hp = read('controls.json')['hardpoints']
    assert len(hp)==63
    for h in hp:
        ob = scene.objects[h['name']]
        assert ob.parent.name==h['owner']
        assert (ob.location-study.native(h['values']['Position'])).length<.00001
        rot = C @ Matrix(np.reshape(h['values']['Orientation'],(3,3))) @ C.transposed()
        assert np.allclose(ob.rotation_euler.to_matrix(),rot,atol=.00001)
    basis = C.to_4x4()
    motion = json.loads((REFIT.parents[1]/'prototypes/bhf20_cmp_01/motion.json').read_text('utf8'))
    for frame in range(1,242):
        scene.frame_set(frame)
        for owner,poses in motion['transforms'].items():
            transform = basis.transposed() @ scene.objects[owner].matrix_world @ basis
            assert np.allclose(np.array(transform)[:3],poses[frame-1],atol=1.e-6)
    scene.frame_set(1)
    result = dict(path=str(BLEND),sha256=digest(BLEND),gpu=device,reopened=True,meshes=len(before),
                  markers=len(hp),frames=241,packed=textures,materials=len(report['palette']))
    (OUT/'scene.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print('REOPENED',result['sha256'],len(textures),'packed textures',flush=True)


def pictures(scene,report):
    scene.cycles.samples = 12
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 96
    scene.render.resolution_percentage = 100
    owners = list(report['exports'][0]['resources'])
    caps = list(report['caps'])
    for name,view,frame,lod,broken in [
            ('flight','front',1,0,[]),('aft','aft',1,0,[]),('side','side',1,0,[]),
            ('top','top',1,0,[]),('belly','belly',1,0,[]),('folded','front',49,0,[]),
            ('open','aft',169,0,[]),('damage','front',1,0,[caps[0],caps[2]]),
            ('port','aft',1,0,[caps[1],caps[3]]),('both','belly',1,0,caps),
            ('medium','front',1,1,[]),('far','front',1,2,[])]:
        scene.frame_set(frame)
        for owner in owners:
            bpy.data.collections[owner].hide_render = lod>0 or owner in broken
        for i in (1,2):
            bpy.data.collections['LOD'+str(i)].hide_render = lod!=i
        for owner in caps:
            bpy.data.collections['Damage '+owner+' L0'].hide_render = owner not in broken
        scene.camera = scene.objects[view]
        if view=='top':
            scene.camera.rotation_euler = (0,0,0)
            scene.camera.location.x = scene.camera.location.y = 0
        w,h = next((w,h) for k,d,w,h in study.VIEWS if k==view)
        scene.render.resolution_x = w
        scene.render.resolution_y = h
        scene.render.filepath = str(OUT/(name+'.jpg'))
        bpy.ops.render.render(write_still=True)


def main():
    report = read('manifest.json')
    source = Path(report['source_blend'])
    assert digest(source)==report['source_blend_sha256']
    assert digest(Path(report['exports'][0]['path']))==report['exports'][0]['sha256']
    scene,device = load(source)
    before = original_meshes()
    slots = {me.name:[report['materials'][m.name] for m in me.materials] for me in bpy.data.meshes}
    if not BLEND.exists():
        recolor(scene,report)
    scene,device = load(BLEND)
    check(scene,report,before,slots,device)
    pictures(scene,report)


if __name__=='__main__':
    main()
