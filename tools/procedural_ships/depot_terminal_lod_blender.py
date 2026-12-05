"""Author three explicit distance scenes; retain the complete working near model."""
import hashlib
import json
import math
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure
configure('ship_design')
import bpy
import bmesh
import numpy as np
from mathutils import Vector
import depot_terminal_dock_blender as working
from depot_terminal_dock_blender import C,native
import depot_terminal_dt16_convex as shape

TOPIC=HERE.parents[1]/'out/ship_design/depot_terminal'
SOURCE=TOPIC/'prototypes/dt16_cmp_02'
OUT=TOPIC/'prototypes/dt16_lod_01'
ATLAS='depot_terminal_lod'
ATLAS_CRC=520150616
PROJECTORS=json.loads((OUT/'projectors.json').read_text('utf8'))


def write(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def simplify(original,ratio=1,project=False,hull=False):
    obj=original.copy();obj.data=original.data.copy();obj.animation_data_clear()
    bpy.context.scene.collection.objects.link(obj)
    obj.data.transform(obj.matrix_world);obj.matrix_world.identity()
    bm=bmesh.new();bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.0001)
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.0001)
    if hull:
        result=bmesh.ops.convex_hull(bm,input=list(bm.verts),use_existing_faces=False)
        unused=set(result['geom_interior']+result['geom_unused'])
        bmesh.ops.delete(bm,geom=list(unused),context='VERTS')
    bmesh.ops.dissolve_limit(bm,angle_limit=.002,verts=list(bm.verts),edges=list(bm.edges),
        use_dissolve_boundaries=False,delimit=set() if project else {'UV','MATERIAL'})
    bm.to_mesh(obj.data);bm.free();obj.data.update()
    if ratio<1 and len(obj.data.polygons)>3:
        bpy.context.view_layer.objects.active=obj
        mod=obj.modifiers.new('Distance structure','DECIMATE');mod.ratio=ratio
        mod.use_collapse_triangulate=True;bpy.ops.object.modifier_apply(modifier=mod.name)
    bm=bmesh.new();bm.from_mesh(obj.data)
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.0001)
    bmesh.ops.triangulate(bm,faces=list(bm.faces),ngon_method='EAR_CLIP')
    bm.to_mesh(obj.data);bm.free();obj.data.update()
    for face in obj.data.polygons:face.use_smooth=False
    if project:projection(obj)
    return obj


def projection(obj):
    owner=obj['Native semantic owner']
    region=owner if owner in ('upper_tower','lower_tower') else 'hull'
    mat=native.NATIVE[ATLAS_CRC]
    obj.data.materials.clear();obj.data.materials.append(mat)
    uv=obj.data.uv_layers.active or obj.data.uv_layers.new(name='Distance colour projection')
    for face in obj.data.polygons:
        normal=C.transposed()@face.normal
        view=max(PROJECTORS[region],key=lambda v:normal.dot(Vector(v['normal'])))
        x,y,size=view['tile'];center=Vector(view['center']);u=Vector(view['u']);v=Vector(view['v'])
        face.material_index=0
        for li in face.loop_indices:
            p=C.transposed()@obj.data.vertices[obj.data.loops[li].vertex_index].co-center
            uv.data[li].uv=((x+size*(.5+p.dot(u)/view['scale']))/2048,
                1-(y+size*(.5-p.dot(v)/view['scale']))/2048)
    obj['LOD texture region']=region


def well_uv(obj):
    # Exterior camera projections cannot see down vertical well walls. Keep
    # their plain native tile instead of projecting the outer fascia onto them.
    obj.data.materials.append(native.NATIVE[4222307982]);uv=obj.data.uv_layers.active
    for face in obj.data.polygons:
        points=[C.transposed()@obj.data.vertices[i].co for i in face.vertices]
        n=C.transposed()@face.normal
        for bay in shape.part.PLAN['bays']:
            side=bay['side'];cx=side*(shape.part.CORE/2+shape.part.LENGTH/2);cz=bay['z_center']
            if not all(abs(p.x-cx)<=shape.part.LENGTH/2+.005 and abs(p.z-cz)<=shape.part.WIDTH/2+.005 for p in points):continue
            if abs(n.y)>.9 and not all(abs(p.y+18)<.005 for p in points):continue
            face.material_index=1
            seed=Vector((0,0,1)) if abs(n.x)>.6 or abs(n.y)>.6 else Vector((1,0,0))
            u=(seed-n*seed.dot(n)).normalized();v=n.cross(u)
            for li,p in zip(face.loop_indices,points):uv.data[li].uv=(p.dot(u)/14,p.dot(v)/14)
            break


def far_hull():
    # Four longitudinal stations and seven roof stations describe the silhouette.
    top=[(0,8),(25,6.7),(50,0),(shape.W,-9.2)]
    bottom=[(0,-27),(25,-26),(50,-22.5),(shape.W,-17.2)]
    xs=sorted({s*x for x,y in top for s in (-1,1)})
    profile=[(x,float(np.interp(abs(x),[p[0] for p in top],[p[1] for p in top]))) for x in xs]
    profile += [(x,float(np.interp(abs(x),[p[0] for p in bottom],[p[1] for p in bottom]))) for x in reversed(xs)]
    rings=[[(x*scale,y,z) for x,y in profile] for z,scale in [(-shape.D-6,.92),(-shape.D+4,1),(shape.D-4,1),(shape.D,.92)]]
    obj=native.loft('LOD3 | closed silhouette shell',rings,native.NATIVE[4041179134])
    obj['assembly']='Distance silhouette';obj['Native semantic owner']='Root'
    # Only the two animated flight entrances remain true openings at this range.
    for z,sign in ((shape.D,1),(-shape.D-6,-1)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=9.74,depth=30,
            location=C@Vector((0,-10,z-sign*12)),rotation=(math.pi/2,0,0))
        cutter=bpy.context.object
        bpy.context.view_layer.objects.active=obj
        mod=obj.modifiers.new('Flight entrance','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=cutter
        bpy.ops.object.modifier_apply(modifier=mod.name);bpy.data.objects.remove(cutter,do_unlink=True)
    bm=bmesh.new();bm.from_mesh(obj.data)
    bmesh.ops.dissolve_limit(bm,angle_limit=.002,verts=list(bm.verts),edges=list(bm.edges),delimit=set())
    bmesh.ops.triangulate(bm,faces=list(bm.faces),ngon_method='EAR_CLIP')
    bm.to_mesh(obj.data);bm.free();obj.data.update();projection(obj)
    return obj


def lower_native(original,level):
    source=json.loads((TOPIC/f'analysis/lod_reference/outpost_lod{level}.json').read_text('utf8'))['groups']
    groups=[]
    for g in source:
        ts=np.array(g['corners']);p=ts[:,:,:3]
        mask=np.all((p[:,:,1]<-38)&(abs(p[:,:,0])<70)&(abs(p[:,:,2])<60),axis=1)
        if mask.any():groups.append(dict(g,material=g['material'] if level==1 else ATLAS_CRC,corners=ts[mask].tolist()))
    obj=native.native_mesh(f'LOD{level} | native outpost lower module',groups)
    obj.matrix_world=original.matrix_world.copy()
    obj.data.transform(obj.matrix_world);obj.matrix_world.identity()
    obj['assembly']='Native distance lower module';obj['Native semantic owner']='lower_tower'
    if level>1:projection(obj)
    return obj


def far_ring(original):
    owner=original['Native semantic owner'];sign=1 if owner=='front_face' else -1
    points=np.array([C.transposed()@(original.matrix_world@v.co) for v in original.data.vertices])
    z=float((points[:,2]*sign).max()*sign)
    rings=[[(r*math.cos(a),-10+r*math.sin(a),depth) for a in np.arange(12)*math.pi/6]
        for r,depth in ((16.9,z),(9.717,z),(9.717,z-sign*27))]
    faces=[]
    for band in range(2):
        for i in range(12):
            a=band*12+i;b=band*12+(i+1)%12
            face=[a,b,b+12,a+12]
            if sign<0:face.reverse()
            faces.append(face)
    obj=native.mesh('LOD3 | plain dock ring '+owner,sum(rings,[]),faces,native.NATIVE[4041179134])
    obj['assembly']='Distance dock opening';obj['Native semantic owner']=owner
    projection(obj)
    return obj


def far_tower(objects):
    # Explicit closed sections retain the roof shape. Aggressive collapse can
    # turn this octagonal occupied head into a diagonal wedge.
    for name,heights,bevel in [('Tower | tapered occupied stem',[8,29],0),
            ('Tower | undercut cantilever',[27,37],0),
            ('Tower | two occupied command decks',[37,44,49],1.4)]:
        original=next(o for o in objects if o.name==name)
        points=np.array([C.transposed()@(original.matrix_world@v.co) for v in original.data.vertices])
        rings=[]
        for y in heights:
            p=points[abs(points[:,1]-y)<.002];x0,_,z0=p.min(0);x1,_,z1=p.max(0)
            if bevel:rings.append(native.octagon(x0,x1,z0,z1,bevel,y))
            else:rings.append([(x0,y,z0),(x1,y,z0),(x1,y,z1),(x0,y,z1)])
        obj=native.loft('LOD3 | '+name,rings,native.NATIVE[4041179134])
        obj['assembly']='Distance tower section';obj['Native semantic owner']='upper_tower';projection(obj)
    for original in objects:
        if not original.name.startswith('Tower | service collar'):continue
        p=np.array([C.transposed()@(original.matrix_world@v.co) for v in original.data.vertices])
        obj=native.box('LOD3 | '+original.name,p.min(0),p.max(0),native.NATIVE[4041179134])
        obj['assembly']='Distance tower collar';obj['Native semantic owner']='upper_tower';projection(obj)
    rings=[[(x,y,-46+z) for x,z in [(-r,-r),(r,-r),(r,r),(-r,r)]] for y,r in ((49,.6),(78,.08))]
    obj=native.loft('LOD3 | thin communications mast',rings,native.NATIVE[4041179134])
    obj['assembly']='Distance mast';obj['Native semantic owner']='upper_tower';projection(obj)


def main():
    manifest=json.loads((SOURCE/'manifest.json').read_text('utf8'));path=Path(manifest['source']['working_blend'])
    assert hashlib.sha256(path.read_bytes()).hexdigest()==manifest['source']['working_blend_sha256']
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False);configure('ship_design')
    near=bpy.context.scene;near.frame_set(1)
    original=working.export(near)
    objects=[o for o in near.objects if o.type=='MESH' and o.get('assembly')]
    for mat in bpy.data.materials:
        if mat.get('native_material_crc'):native.NATIVE[int(mat['native_material_crc'])]=mat
    mat=native.material(ATLAS,(1,1,1));mat['native_material_crc']=str(ATLAS_CRC)
    mat['native_texture']=ATLAS+'.tga';mat['external_library']='solar/solar_mat_dockable02.mat'
    tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(OUT/'textures'/f'{ATLAS}.png'));tex.image.pack()
    mat.node_tree.links.new(tex.outputs['Color'],mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
    native.NATIVE[ATLAS_CRC]=mat
    levels=[];stats=[]
    for level in (1,2,3):
        scene=bpy.data.scenes.new(f'DT16 LOD{level} | outpost distance structure')
        scene.world=near.world;bpy.context.window.scene=scene
        for o in near.objects:
            if o.type in ('LIGHT','CAMERA'):scene.collection.objects.link(o)
        scene.camera=near.camera;scene.frame_start=1;scene.frame_end=81;scene.render.fps=24
        if level==3:far_hull();far_tower(objects)
        for original_obj in objects:
            name=original_obj.name;owner=original_obj['Native semantic owner'];assembly=original_obj['assembly']
            if level==1:
                if 'recessed surround' in name or 'continuous sill' in name:continue
                if owner=='lower_tower':
                    obj=lower_native(original_obj,1)
                elif name.startswith('Frame | joined branches') or 'white gas_miner' in name:
                    # These welded junctions have many UV-clipping seams.
                    # Dissolving them produces a crossed ngon at one branch.
                    obj=original_obj.copy();obj.data=original_obj.data.copy()
                    obj.animation_data_clear();scene.collection.objects.link(obj)
                else:
                    ratio=.65 if owner=='lower_tower' else .8
                    if 'white gas_miner' in name or owner.startswith('dock_'):ratio=1
                    obj=simplify(original_obj,ratio)
            elif owner.startswith('dock_'):
                obj=simplify(original_obj,.5 if level==2 else .3)
            elif owner=='lower_tower':
                obj=lower_native(original_obj,level)
            elif name.startswith('Hull |'):
                if level==3:continue
                obj=simplify(original_obj,.4,project=True);well_uv(obj)
            elif owner=='upper_tower':
                if level==3:continue
                allowed=('Tower | tapered occupied stem','Tower | undercut cantilever','Tower | service collar',
                    'Tower | two occupied command decks','Mast | native smallstation','Mast | broad stepped')
                if level==2:allowed+=('Tower | sloping structural rib','Tower | load bearing spine')
                if not name.startswith(allowed):continue
                obj=simplify(original_obj,.25 if level==3 else 1,project=True,
                    hull=level==3 or not name.startswith('Mast | native'))
            elif 'white gas_miner' in name or 'continuous docking throat' in name:
                if level==3:
                    if 'continuous docking throat' in name:continue
                    obj=far_ring(original_obj)
                else:obj=simplify(original_obj,project='continuous docking throat' not in name)
            elif level==2 and assembly in ('Outpost rectangular roof relief','Outpost underside panels and steps'):
                if 'Bank bridge' in name:continue
                obj=simplify(original_obj,project=True)
            else:continue
            obj['LOD level']=level
            if owner.startswith('dock_'):
                side=-1 if owner.endswith('left') else 1
                obj.location=(0,0,0);obj.keyframe_insert(data_path='location',frame=1)
                obj.location=C@Vector((side*13,0,0));obj.keyframe_insert(data_path='location',frame=81)
        scene.frame_set(1);bpy.context.view_layer.update()
        geometry=working.export(scene);levels.append(geometry)
        stats.append(dict(level=level,triangles=geometry['triangles'],parts=geometry['triangles_by_part']))
        print('LOD',stats[-1],flush=True)
    bpy.context.window.scene=near;near.name='DT16 LOD0 | unchanged native detail'
    assert working.export(near)==original,'Near geometry or HP changed'
    write('lod_geometry.json',levels);write('lod_generation.json',dict(levels=stats,lod0_unchanged=True,
        source=str(path),source_sha256=manifest['source']['working_blend_sha256']))
    target=OUT/'depot_terminal_lods.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False,use_scripts=False);configure('ship_design')
    assert working.export(bpy.context.scene)==original
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    write('source_check.json',dict(working_blend=str(target),working_blend_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        source=str(path),source_sha256=manifest['source']['working_blend_sha256'],reopened=True,
        lod_scenes=4,packed_textures=True,lod0_geometry_hp_exact=True))


if __name__=='__main__':main()
