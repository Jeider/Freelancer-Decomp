"""Half-size D07 head on a closed wall mount. The light stays at its native HP."""
from math import copysign
from pathlib import Path
import sys

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
import sphere_sun_lods as lods
from sphere_wall_sun import CENTER, disk, SHELL, TRIM, BASALT, SHADOW, STONE

OUT = lods.SUN/'emitter_02'
SCENE = OUT/'sph_sun_emitter.blend'
PRONGS = ('Collar','Shoulder','Flange','Obelisk','End ferrule','Chisel','Seal',
          'Outer armour','Bright ridge','Channel','Blue line','Shoulder backing',
          'Shoulder rim','Return step')


def wall_mount(col,level):
    # All sections overlap their neighbours. The last 215 m seat inside the wall
    # even at its deepest recess. Use the same eight crests as the front rim.
    def ring(name,profile,skin,rise=0):
        ob = disk(col,name,profile,skin,16,rise)
        ob.modifiers.clear()
        ob['part'] = name
        ob.name = 'L%d '%level+name
        lods.map_faces(ob.data)

    ring('Mount foot',[(2100,485),(1500,485),(1390,413)],BASALT,66)
    ring('Mount throat',[(1450,347),(1050,331)],SHADOW,42)
    ring('Mount collar',[(1230,365),(1165,412),(1100,421)],SHELL,48)
    if level<2:
        ring('Mount foot',[(1510,480),(1475,495),(1425,469),(1402,426)],TRIM,56)
        ring('Mount throat',[(1405,385),(1370,388),(1305,356)],SHELL,45)
        ring('Mount collar',[(1190,404),(1160,425),(1140,420)],STONE,50)
    if level==0:
        ring('Mount foot',[(1466,497),(1448,489)],STONE,58)
        ring('Mount throat',[(1308,365),(1288,367),(1276,354)],TRIM,45)


def light_guide():
    # Offline only. 20 m strip on the beam axis, ending inside the front plate.
    fx = bpy.data.collections['Sun · study']
    mat = bpy.data.materials.new('HpFx02 · stripe preview')
    mat.use_nodes = True
    bs = mat.node_tree.nodes['Principled BSDF']
    bs.inputs['Emission Color'].default_value = (.98,1.,.6,1.)
    bs.inputs['Emission Strength'].default_value = 10
    guide = disk(fx,'HpFx02 · beam preview',[(510,10),(0,10)],mat.name,12)
    guide.modifiers.clear()
    guide.visible_shadow = False


def setup():
    assert lods.sha(lods.SCENE)=='8f532f17111ebe1df5cc477c6ded21a58db838cd40e22e68de2199faf08e2876'
    bpy.ops.wm.open_mainfile(filepath=str(lods.SCENE))
    lods.blender_workspace.configure('stations')
    scene = bpy.context.scene
    for level,name in enumerate(lods.COLS):
        col = bpy.data.collections[name]
        for ob in col.objects:
            assert (ob.matrix_basis.translation-CENTER).length<.001
            assert ob.data.users==1
            for v in ob.data.vertices:
                p = v.co
                # Preserve the 180 m sun reserve and bring the iris to 453.5 m.
                p.x = .5*p.x+135
                if ob['part'] in PRONGS:
                    # Free the sightlines on both axes within the half-size rim.
                    p.y = .37*p.y+copysign(171,p.y)
                    p.z = .37*p.z+copysign(171,p.z)
                else:
                    p.y *= .5
                    p.z *= .5
            ob.data.update()
            ob.data.uv_layers.remove(ob.data.uv_layers[1])
            lods.map_faces(ob.data)
        wall_mount(col,level)
    light_guide()
    scene['study'] = 'D07 compact. Toggle one LOD. Sun, strip and lighting are preview only.'
    scene.camera = bpy.data.objects['D07 · ThreeQuarter']
    scene.camera.data.lens = 60
    bpy.data.objects['D07 · Side'].data.lens = 55
    bpy.data.objects['D07 · Front'].data.lens = 91
    return scene


def main():
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    OUT.mkdir(exist_ok=True)
    if not SCENE.exists():
        scene = setup()
        lods.blender_workspace.configure_cycles_gpu(scene)
        bpy.ops.wm.save_as_mainfile(filepath=str(SCENE))
    bpy.ops.wm.open_mainfile(filepath=str(SCENE))
    lods.blender_workspace.configure('stations')
    scene = bpy.context.scene
    lods.read_back(scene,OUT,lods.SCENE,SCENE)
    lods.review(scene,args,OUT)


if __name__=='__main__':
    main()
