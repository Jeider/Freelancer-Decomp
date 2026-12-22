"""Only offline comparisons. No new MAT and no change to the game export."""
from pathlib import Path
import sys
import json
import hashlib

import bpy
import blender_workspace

blender_workspace.configure('space_arch_chunks')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import cliff_1a_blender as cliff
from field_blender import digest
from bank_materials_blender import fingerprint
from ku_tgk_layers import ROCK,DARK,IRON,CROWN

OUT = cliff.BASE/'15_asteroid/ku_layers'
NATIVE = OUT/'arch_ast1_layers.blend'
WORK = OUT/'arch_ast1_texture_study.blend'
F = 'impact_breccia.png'
DUST = 'regolith.png'
HASHES = {F:'e0031efe80c535472387b251968cabf11763af008ebbc23c379cdc0238ccd640',
          DUST:'10ce2124af0da90ada3af7cfc1267fa2de714a509cbc65b931c0edb05fe9ac38'}


def sample(name, image, amount, size):
    mat = bpy.data.materials[name]
    tree = mat.node_tree
    link = tree.links.new
    shader = tree.nodes.get('Principled BSDF')
    shader.location.x = 630
    tree.nodes.get('Material Output').location.x = 960
    original = shader.inputs['Base Color'].links[0].from_socket
    uv = next(n for n in tree.nodes if n.type=='TEX_COORD')
    offset = tree.nodes.new('ShaderNodeVectorMath')
    offset.location = -1090,-500
    offset.operation = 'ADD'
    offset.inputs[1].default_value = (2000,2210,3980)
    link(uv.outputs['Object'],offset.inputs[0])
    scale = tree.nodes.new('ShaderNodeVectorMath')
    scale.location = -850,-500
    scale.operation = 'SCALE'
    scale.inputs['Scale'].default_value = 1/size
    link(offset.outputs[0],scale.inputs[0])
    tex = tree.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images[image]
    tex.location = -620,-500
    tex.projection = 'BOX'
    tex.projection_blend = .28
    tex.extension = 'MIRROR'
    link(scale.outputs[0],tex.inputs[0])
    mix = tree.nodes.new('ShaderNodeMixRGB')
    mix.location = 110,260
    mix.inputs[0].default_value = amount
    mix.label = 'Additional map'
    link(original,mix.inputs[1])
    link(tex.outputs[0],mix.inputs[2])
    link(mix.outputs[0],shader.inputs['Base Color'])
    bump = tree.nodes.new('ShaderNodeBump')
    bump.location = 175,-220
    bump.inputs['Strength'].default_value = .25
    bump.inputs['Distance'].default_value = 22.
    link(tex.outputs['Color'],bump.inputs['Height'])
    link(bump.outputs['Normal'],shader.inputs['Normal'])
    mat.name = 'Study • '+name


def shots(scene,prefix):
    scene.render.use_persistent_data = True
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 16
    for name,frame,view in [('angle',41,'angle'),('light',110,'angle'),('back',41,'back')]:
        scene.frame_set(frame)
        cliff.base.set_view(scene,view)
        scene.render.filepath = str(OUT/(prefix+name+'.png'))
        bpy.ops.render.render(write_still=True)
    scene.frame_set(41)
    cliff.base.set_view(scene,'angle')


def run():
    assert not WORK.exists()
    assert digest(NATIVE)=='ef03e2413a0c5d261b75caf40b0019e177c30e7d891103098a7c308a7c581719'
    bpy.ops.wm.open_mainfile(filepath=str(NATIVE))
    blender_workspace.configure('space_arch_chunks')
    scene = bpy.context.scene
    gpu = blender_workspace.configure_cycles_gpu(scene)
    signatures = {me.name:fingerprint(me) for me in bpy.data.meshes}
    for path in (OUT.parent/F,OUT/DUST):
        assert digest(path)==HASHES[path.name]
        image = bpy.data.images.load(str(path))
        image.pack()
    sample(ROCK,F,.85,4630)
    sample(CROWN,F,.91,3040)
    shots(scene,'fracture_')
    sample(DARK,DUST,.85,1260)
    scene.name = 'F + regolith • offline only'
    scene.render.filepath = '//study.png'
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(WORK))
    blender_workspace.configure('space_arch_chunks')
    scene = bpy.context.scene
    blender_workspace.configure_cycles_gpu(scene)
    assert {me.name:fingerprint(me) for me in bpy.data.meshes}==signatures
    for name,check in HASHES.items():
        assert hashlib.sha256(bpy.data.images[name].packed_file.data).hexdigest()==check
    assert bpy.data.materials[IRON]
    shots(scene,'study_')
    report = dict(blend=digest(WORK),source=digest(NATIVE),meshes=signatures,images=HASHES,gpu=gpu)
    (OUT/'study.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    run()

