"""Make an editable three-level scene from the reviewed D07 placement."""
import hashlib
import json
from pathlib import Path
import struct
import sys

import bpy
import numpy as np
from mathutils import Vector, Matrix

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(TOOLS))
import blender_workspace

blender_workspace.configure('stations')
from generate_station_lods import read_tree, child

SUN = TOOLS.parent/'out/stations/sphere_dyson/sun'
SOURCE = SUN/'round_02/wall_sun_03.blend'
OUT = SUN/'emitter_01'
SCENE = OUT/'sph_sun_emitter.blend'
CORE = Path('D:/Games/FL_MOD/DATA/SOLAR/MISC/sphere_core.3db')
COBALT = 'detailmap_dyson_dtl2_128'
STONE = 'detailmap_dyson_skin05'
COLS = ['D07 · LOD '+str(i) for i in range(3)]
PIVOT = Vector((3750,-2000,0))
# Native instance has +90 degrees around Z. Transform from local D07 to Blender.
BASIS = Matrix(((0,-1,0),(0,0,-1),(1,0,0)))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def controls(scene):
    assert sha(CORE)=='a9f1ea159c5f4c560a6458dd4df35aaef25d09076e66a217a17f635b55b9323a'
    _,(root,) = read_tree(CORE.read_bytes())
    col = bpy.data.collections.new('D07 · Fixed HP')
    scene.collection.children.link(col)
    for hp in child(child(root,'Hardpoints'),'Fixed').children:
        pos = struct.unpack('<3f',child(hp,'Position').blob)
        ori = struct.unpack('<9f',child(hp,'Orientation').blob)
        ob = bpy.data.objects.new(hp.name,None)
        col.objects.link(ob)
        ob.empty_display_size = 70
        ob.empty_display_type = 'ARROWS'
        ob.location = PIVOT+BASIS@Vector(pos)
        ob['native_position'] = pos
        ob['native_orientation'] = ori
        ob.rotation_euler = (BASIS@Matrix([ori[0:3],ori[3:6],ori[6:9]]).transposed()).to_euler()
    assert len(col.objects)==5
    col.hide_viewport = True


def include(label,level):
    if level==0:
        return True
    if label in ('Seal','Ray','Return step','Shoulder backing','Flange'):
        return False
    if level==2 and label in ('Shoulder rim','Bright ridge','Black reveal','Rim facing',
                             'End ferrule','Pupil','Iris','Shoulder'):
        return False
    return True


def profile(ob,label,level):
    # The source mesh has a rear cap, equally sized loops and a front cap.
    # Preserve the cross section of each boss as well as the four light gaps.
    geo = ob.data
    ring = len(geo.polygons[0].vertices)
    rows = len(geo.vertices)//ring
    assert ring*rows==len(geo.vertices)
    stride = 1
    if ring>=24:
        stride = 2 if level==1 else ring//12
    if ring==32:
        stride = 2
    keep = list(range(rows))
    if level==2 and rows>2:
        keep = [0,rows-1]
        if label in ('Wall anchor','Rear bevel','Stepped rim','Shield'):
            keep = [0,rows-2,rows-1] if rows>3 else keep
    if stride==1 and len(keep)==rows:
        return geo.copy()
    cols = list(range(0,ring,stride))
    vertices = [geo.vertices[j*ring+i].co[:] for j in keep for i in cols]
    n = len(cols)
    faces = [list(reversed(range(n)))]
    slots = [0]
    for j in range(len(keep)-1):
        for i,k in enumerate(cols):
            a = j*n+i
            b = j*n+(i+1)%n
            faces.append([a,b,b+n,a+n])
            slots.append(geo.polygons[1+k].material_index)
    faces.append(list(range(len(vertices)-n,len(vertices))))
    slots.append(0)
    result = bpy.data.meshes.new(ob.name+' reduced')
    result.from_pydata(vertices,[],faces)
    for mat in geo.materials:
        result.materials.append(mat)
    for f,slot in zip(result.polygons,slots):
        f.material_index = slot
    result.update()
    return result


def map_faces(geo):
    # Tile the projection in metres. Blue slivers only use the cobalt strip of Dtl2.
    for i,mat in enumerate(geo.materials):
        if mat.name=='Azure inlay':
            geo.materials[i] = bpy.data.materials[COBALT]
        if mat.name=='Pale edge':
            geo.materials[i] = bpy.data.materials[STONE]
    uv = geo.uv_layers[0] if geo.uv_layers else geo.uv_layers.new(name='UVMap')
    detail = geo.uv_layers.new(name='Detail')
    for f in geo.polygons:
        axis = max(range(3),key=lambda j:abs(f.normal[j]))
        u,v = [(1,2),(0,2),(1,0)][axis]
        mat = geo.materials[f.material_index].name
        for j in f.loop_indices:
            p = geo.vertices[geo.loops[j].vertex_index].co
            a,b = p[u]/480,p[v]/480
            detail.data[j].uv = (a*3,1-(1-b)*3)
            if mat==COBALT:
                # The whole small facet must remain on the blue end of the ramp.
                a,b = p[u]/160,.095+p[v]/19000
            uv.data[j].uv = (a,b)
    geo.uv_layers.active_index = 0
    uv.active_render = True
    geo.update()


def setup():
    assert sha(SOURCE)=='27475a156ae2a808981eab047a2abfd858c336ee8c0f1b0d5c761e99a114267c'
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    blender_workspace.configure('stations')
    scene = bpy.context.scene
    original = bpy.data.collections['D · Solar emitter']
    assert len(original.objects)==121
    controls(scene)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for level,name in enumerate(COLS):
        col = bpy.data.collections.new(name)
        scene.collection.children.link(col)
        for ob in original.objects:
            label = ob.name[2:].split('.')[0]
            if not include(label,level):
                continue
            if level==0 and label in ('Obelisk','Collar','Shoulder','Chisel','End ferrule'):
                geo = bpy.data.meshes.new_from_object(ob.evaluated_get(depsgraph))
            elif level==0:
                geo = ob.data.copy()
            else:
                geo = profile(ob,label,level)
            assert not geo.validate(),ob.name
            map_faces(geo)
            obj = bpy.data.objects.new('L%d '%level+ob.name,geo)
            col.objects.link(obj)
            obj.matrix_world = ob.matrix_basis.copy()
            obj['part'] = label
        col.hide_viewport = col.hide_render = level!=0
    original.hide_viewport = original.hide_render = True
    scene['native_archetype'] = 'sph_sun_emitter'
    scene['native_pos'] = [-21000,0,2000]
    scene['native_rotation'] = [0,0,90]
    scene['study'] = 'Toggle one D07 LOD at a time. Lighting, plasma and environment are for review.'
    return scene


def read_back(scene, out=OUT, source=SOURCE, working=SCENE):
    assert (bpy.data.objects['HpFx02'].location-Vector((3250,-2000,0))).length<.001
    meshes = {}
    ranges = []
    for level,name in enumerate(COLS):
        rows = []
        for i,ob in enumerate(bpy.data.collections[name].objects):
            assert not ob.parent and not ob.modifiers
            geo = ob.data
            assert len(geo.uv_layers)==2
            geo.calc_loop_triangles()
            verts = np.array([BASIS.transposed()@(ob.matrix_basis@v.co-PIVOT) for v in geo.vertices])
            triangles = list(geo.loop_triangles)
            faces = np.array([t.vertices[:] for t in triangles])
            loops = np.array([t.loops[:] for t in triangles])
            points = verts[faces]
            norm = np.cross(points[:,1]-points[:,0],points[:,2]-points[:,0])
            lengths = np.linalg.norm(norm,axis=1)
            assert lengths.min()>.001,(ob.name,lengths.min())
            norm /= lengths[:,None]
            assert ((points[:,0]*norm).sum(axis=1)*lengths).sum()>0,ob.name
            uv = []
            for layer in geo.uv_layers:
                xy = np.array([p.uv[:] for p in layer.data])
                xy[:,1] = 1-xy[:,1]
                uv.append(xy[loops])
            key = 'level%d_part%d'%(level,i)
            meshes[key] = np.concatenate((points,np.repeat(norm[:,None],3,axis=1),*uv),axis=2).astype('<f4')
            slots = [m.name for m in geo.materials]
            for m in geo.materials:
                assert any(n.type=='TEX_IMAGE' and n.image.packed_file for n in m.node_tree.nodes),m.name
            rows.append(dict(key=key,name=ob.name,label=ob['part'],materials=slots,
                             ids=[t.material_index for t in triangles]))
        print('LOD',level,'parts',len(rows),'triangles',sum(len(r['ids']) for r in rows),flush=True)
        ranges.append(rows)
    np.savez(out/'authoring.npz',**meshes)
    report = dict(source=sha(source),working=sha(working) if working.exists() else None,
                  core=sha(CORE),geometry=sha(out/'authoring.npz'),levels=ranges)
    (out/'authoring.json').write_text(json.dumps(report,indent=2),encoding='utf8')


def review(scene, args, out=OUT):
    if not args:
        return
    gpu = blender_workspace.configure_cycles_gpu(scene)
    dest = out/'review'
    dest.mkdir(exist_ok=True)
    (dest/'device.json').write_text(json.dumps(gpu,indent=2))
    for arg in args:
        view,level = arg.split('_')
        for i,name in enumerate(COLS):
            col = bpy.data.collections[name]
            col.hide_viewport = col.hide_render = i!=int(level)
        scene.camera = bpy.data.objects['D07 · '+view]
        scene.render.filepath = str(dest/(arg+'.png'))
        bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    OUT.mkdir(exist_ok=True)
    if not SCENE.exists():
        scene = setup()
        read_back(scene)
        blender_workspace.configure_cycles_gpu(scene)
        bpy.ops.wm.save_as_mainfile(filepath=str(SCENE))
    bpy.ops.wm.open_mainfile(filepath=str(SCENE))
    scene = bpy.context.scene
    read_back(scene)
    review(scene,args)


if __name__=='__main__':
    main()
