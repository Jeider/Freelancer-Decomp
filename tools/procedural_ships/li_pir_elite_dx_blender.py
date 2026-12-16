"""Build, reopen and inspect the editable DX37 + DX38 Blender prototype."""
from collections import defaultdict
from pathlib import Path
import json
import math
import sys
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from li_freighter_lf47_blender import material, native, sha

OUT = Path(__file__).resolve().parents[2]/'out/ship_design/li_elite/prototypes/dx37_dx38_01'
VERSION = next((v for v in (6,5,4,3,2) if f'--v{v}' in sys.argv),1)
OUT = OUT.parent/f'dx37_dx38_{VERSION:02}'
SCENE = OUT/f'li_pir_elite_{VERSION:02}.blend'
GEOMETRY = OUT/'geometry.json'
REPORT = OUT/'blender.json'
DOORS = ('baydoor01_lod1','baydoor02_lod1')
SIDES = (-1,1)
VIEWS = {
    'front': ((-1,.69,-1.23),1),
    'aft': ((1,.59,1.35),1),
    'side': ((-1,.012,-.001),1),
    'plan': ((-.001,1,0),1),
    'under': ((-.84,-.74,-1.12),1),
    'rear': ((0,.12,1),1),
    'nose': ((0,.15,-1),1),
    'fold': ((-1,.69,-1.23),76),
    'fold_top': ((-.001,1,0),76),
    'half': ((-.001,1,0),39),
    'hold': ((-1.11,1.34,-.53),146),
    'opening': ((-1.11,1.34,-.53),131),
    'roof': ((-.625,1.04,-1.2),1),
    'frieze': ((-1,.21,-.26),1),
    'nozzles': ((-.78,.39,1.1),1),
    'clay': ((-1,.69,-1.23),1),
}
DETAILS = {
    'hold': ((0,.78,1.02),10.85),
    'opening': ((0,.78,1.02),10.85),
    'roof': ((0,1.26,.84),14.7),
    'frieze': ((-1.56,.418,1.70),9.35),
    'nozzles': ((0,.58,7.26),12.8)
}


if VERSION>=2:
    VIEWS['mantle']=((-1,.21,.23),1)
    DETAILS['mantle']=((-1.71,.981,5.562),8.54)
    VIEWS['other']=((1,-.225,.494),1)
    DETAILS['other']=((1.46,.532,5.40),10.75)


if VERSION>=3:
    VIEWS['neck']=((-1,.32,-.53),1)
    DETAILS['neck']=((-1.02,.087,-2.433),8.83)
    VIEWS['tail']=((-.67,.88,1.14),1)
    DETAILS['tail']=((0,.445,6.20),12.8)
    VIEWS['rake']=((-.314,.176,-1),1)
    DETAILS['rake']=((-2.134,.249,-1.269),8.4)
    VIEWS['deck']=((-.01,1,-.28),1)
    DETAILS['deck']=((0,1.34,.006),11.5)


if VERSION>=4:
    VIEWS.update(square=((0,0,1),1),ridge=((.08,.7,1),1),keel=((-.676,-.504,.93),1),crown=((-1,0,0),1))
    DETAILS.update(square=((0,-.17,6.6),9.2),ridge=((0,.34,6.75),10.85),
                   keel=((0,-.745,5.63),10.33),crown=((-1,.485,6.1),10.4))


if VERSION==6:
    VIEWS.update(pads=((-1,.32,-.36),1),shield=((-.4,.59,-.70),1),
                 belly=((-.48,-1,.056),1),tip=((-.71,.52,-.47),1),
                 arrow=((-.55,.49,.79),1))
    DETAILS.update(pads=((-1.37,.91,4.611),6.87),shield=((0,1.76,3.795),6.13),
                   belly=((0,-1.658,5.934),7.52),tip=((-6.15,-2.698,4.213),4.58),
                   arrow=((0,1.771,8.678),5.87))


def make_part(name,col,origin,parent=None):
    item = bpy.data.objects.new(name,None)
    col.objects.link(item)
    item.empty_display_type = 'PLAIN_AXES'
    item.empty_display_size = .22
    item.parent = parent
    item.location = native(origin)
    return item


def geometry(scene,data):
    mats = {}
    for name,row in data['materials'].items():
        if row['image']:
            row['image']=str(OUT/row['image'])
        mats[name]=material(name,row)
    root = make_part('Root',scene.collection,(0,0,0))
    origins = {name:(0,0,0) for name in set(row['part'] for row in data['objects'])}
    for side,part in zip(SIDES,DOORS):
        origins[part] = (side*data['hinge'],data['deck'],0)
    origins['Li_Engine01_lod1'] = (0,.271,5.43)
    origins['Li_Engine02_lod1'] = (0,-1.401,5.43)
    origins['Li_Spoiler_lod1'] = (0,1.42,2.46)
    if VERSION>=3:
        origins['Li_Engine01_lod1'] = (0,.176,5.176)
        origins['Li_Engine02_lod1'] = (0,-1.328,5.176)
    cols = {}
    for name in sorted(origins):
        col = bpy.data.collections.new(name)
        cols[name] = col
        scene.collection.children.link(col)
        if name!='Root':
            parent = root
            for i in [2,3]:
                if 'wing'+str(i) in name:
                    parent = scene.objects[name.replace('wing'+str(i),'wing'+str(i-1))]
            make_part(name,col,origins[name],parent)
    for row in data['objects']:
        owner,label = row['part'],row['label']
        vertices,polys,indices,uv,custom = [],[],[],[],[]
        names,lookup = [],{}
        seen = set()
        data_mesh = bpy.data.meshes.new(label)
        for mat,points in row['faces']:
            if mat not in names:
                names.append(mat)
                data_mesh.materials.append(mats[mat])
            ids=[]
            for pt in points:
                p=tuple(native(pt[:3])-native(origins[owner]))
                if p not in lookup:
                    lookup[p]=len(vertices)
                    vertices.append(p)
                ids.append(lookup[p])
                uv.append((pt[3],1-pt[4]))
                if len(pt)==8:
                    custom.append(native(pt[5:]))
            # Defender uses coincident front and back faces on parts of
            # its frame. Keep the reverse winding and split its vertices.
            signature = tuple(sorted(ids))
            if signature in seen:
                vertices.extend([vertices[i] for i in ids])
                ids = list(range(len(vertices)-len(ids),len(vertices)))
            seen.add(signature)
            polys.append(ids)
            indices.append(names.index(mat))
        data_mesh.from_pydata(vertices,[],polys)
        assert not data_mesh.validate(), (owner,label)
        data_mesh.polygons.foreach_set('material_index',indices)
        data_mesh.uv_layers.new(name='NativeUV').data.foreach_set('uv',np.asarray(uv,dtype=np.float32).reshape(-1))
        if custom:
            data_mesh.polygons.foreach_set('use_smooth',[True]*len(polys))
            data_mesh.normals_split_custom_set(custom)
        obj = bpy.data.objects.new(label,data_mesh)
        cols[owner].objects.link(obj)
        obj.parent = scene.objects[owner]
        obj['Assembly'] = owner
        obj['Surface'] = label
    for name in ('model_sources','source_controls'):
        block = bpy.data.texts.new(name+'.json')
        text = json.dumps(data['source'],indent=2) if name=='model_sources' else (OUT/'source_controls.json').read_text()
        block.write(text)


def motion(scene):
    scene.render.fps=30
    scene.frame_start=1
    scene.frame_end=181
    for side,name in zip(SIDES,DOORS):
        prefix = 'Li_port' if side<0 else 'Li_star'
        for i,vector in [(2,(side,-.43,.30)),(3,(side*1.50,-.64,.30))]:
            control = scene.objects[prefix+'_wing'+str(i)+'_lod1']
            for f,amount in [(1,0),(76,1),(151,0)]:
                control.location=-native(vector)*amount
                control.keyframe_insert(data_path='location',frame=f)
        door = scene.objects[name]
        for f,angle in [(1,0),(107,0),(137,86),(151,86),(181,0)]:
            door.rotation_euler.y=side*math.radians(angle)
            door.keyframe_insert(data_path='rotation_euler',frame=f)
    for action in bpy.data.actions:
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        for k in curve.keyframe_points:
                            k.interpolation='LINEAR'
    for f,name in [(1,'Flight'),(76,'Base'),(107,'Bay start'),(137,'Bay open'),(151,'Flight / open'),(181,'Closed')]:
        scene.timeline_markers.new(name,frame=f)
    scene.frame_set(1)


def studio(scene):
    scene.world=bpy.data.worlds.new('Dock studio')
    scene.world.use_nodes=True
    nodes=scene.world.node_tree.nodes
    env=nodes.get('Background')
    env.inputs['Color'].default_value=(.69,.795,1,1)
    env.inputs['Strength'].default_value=.48
    path=nodes.new('ShaderNodeLightPath')
    mix=nodes.new('ShaderNodeMixShader')
    bg=nodes.new('ShaderNodeBackground')
    bg.inputs['Color'].default_value=(.014,.022,.042,1)
    links=scene.world.node_tree.links
    links.new(path.outputs['Is Camera Ray'],mix.inputs[0])
    links.new(env.outputs[0],mix.inputs[1])
    links.new(bg.outputs[0],mix.inputs[2])
    links.new(mix.outputs[0],nodes.get('World Output').inputs[0])
    col=bpy.data.collections.new('Studio')
    scene.collection.children.link(col)
    for name,direction,power,tint,angle in [('Key',(-.76,1.45,-.76),4.4,(1,.938,.833),.17),
        ('Fill',(1,.41,.42),2.52,(.68,.807,1),.26),('Edge',(-.22,.55,1.35),2.35,(1,.795,.563),.111),
        ('Bounce',(.4,-1.2,-.39),1.25,(.786,.865,1),.38)]:
        lamp=bpy.data.lights.new(name,'SUN')
        lamp.energy=power
        lamp.angle=angle
        lamp.color=tint
        ob=bpy.data.objects.new(name,lamp)
        ob.location=native(direction)*28
        ob.rotation_euler=(-ob.location).to_track_quat('-Z','Y').to_euler()
        col.objects.link(ob)
    scene.camera=bpy.data.objects.new('Review',bpy.data.cameras.new('Review'))
    col.objects.link(scene.camera)
    scene.camera.data.type='ORTHO'
    scene.render.resolution_x=1500
    scene.render.resolution_y=1000
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.cycles.samples=16
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    clay=bpy.data.materials.new('Form study')
    clay.use_fake_user=True
    clay.use_nodes=True
    clay.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.225,.25,.3,1)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            sv=area.spaces.active
            sv.overlay.show_overlays=False
            sv.shading.color_type='TEXTURE'
            sv.region_3d.view_distance=21
            sv.region_3d.view_rotation=(-native(VIEWS['front'][0])).to_track_quat('-Z','Y')


def camera(scene,name):
    direction,f=VIEWS[name]
    scene.frame_set(1)
    scene.camera.rotation_euler=(-native(direction)).to_track_quat('-Z','Y').to_euler()
    rot=scene.camera.rotation_euler.to_matrix()
    if name in DETAILS:
        point,span=DETAILS[name]
        focus=native(point)
    else:
        verts=[rot.transposed() @ (ob.matrix_world @ v.co) for ob in scene.objects if ob.type=='MESH'
               for v in ob.data.vertices]
        a=np.array(verts)
        focus=rot @ Vector((a.max(0)+a.min(0))/2)
        sx,sy,sz=np.ptp(a,axis=0)
        span=max(sx,sy*1.5)*1.107
    scene.camera.location=focus+native(direction).normalized()*45
    scene.camera.data.ortho_scale=span
    scene.frame_set(f)


def check_details(lookup):
    # Split the mouldings into connected pieces and check each reaches
    # another actual solid. The moving leaves have deliberate clearances.
    islands=[]
    for (owner,label),obj in lookup.items():
        if label.startswith(('Defender','Cockpit')):
            continue
        me=obj.data
        adj=defaultdict(set)
        for edge in me.edges:
            a,b=edge.vertices
            adj[a].add(b)
            adj[b].add(a)
        unused=set(adj)
        while unused:
            stack=[unused.pop()]
            group=set(stack)
            while stack:
                v=stack.pop()
                for other in adj[v]:
                    if other in unused:
                        unused.remove(other)
                        group.add(other)
                        stack.append(other)
            points=[obj.matrix_world @ me.vertices[i].co for i in sorted(group)]
            indices={k:i for i,k in enumerate(sorted(group))}
            tris=[[indices[v] for v in tri.vertices] for tri in me.loop_triangles if tri.vertices[0] in group]
            tree=BVHTree.FromPolygons(points,tris,all_triangles=True,epsilon=.00001)
            # A flush joint along a common boundary may have no intersecting
            # triangles. Require both endpoints of a full edge in world space.
            seams=set()
            if VERSION>=3:
                for tri in tris:
                    for i,j in zip(tri,tri[1:]+tri[:1]):
                        seams.add(tuple(sorted((tuple(points[i]),tuple(points[j])))))
            islands.append((tree,label,tuple(round(x,3) for x in np.mean(points,axis=0).tolist()),seams))
    loose=[]
    for tree,label,centre,seams in islands:
        if label in ('Wing sleeve','Outer panel'):
            continue
        if not any(other is not tree and (tree.overlap(other) or not seams.isdisjoint(edges))
                   for other,_,_,edges in islands):
            loose.append([label,centre])
    return loose


def check(scene,data):
    scene.frame_set(1)
    lookup={(obj['Assembly'],obj['Surface']):obj for obj in scene.objects if obj.type=='MESH'}
    assert len(lookup)==len(data['objects'])
    ratios=[]
    for row in data['objects']:
        obj=lookup[row['part'],row['label']]
        assert obj.parent.name==row['part']
        me=obj.data
        uv=me.uv_layers['NativeUV']
        assert len(me.polygons)==len(row['faces'])
        for polygon,(name,points) in zip(me.polygons,row['faces']):
            assert me.materials[polygon.material_index].name==name
            for vertex,loop,p in zip(polygon.vertices,polygon.loop_indices,points):
                assert (obj.matrix_world @ me.vertices[vertex].co-native(p[:3])).length<.00002
                assert (uv.data[loop].uv-Vector((p[3],1-p[4]))).length<.00001
        if not row['label'].startswith(('Defender','Cockpit')):
            for triangle in me.loop_triangles:
                p=np.array([me.vertices[v].co[:] for v in triangle.vertices])
                t=np.array([uv.data[i].uv[:] for i in triangle.loops])
                scale=np.linalg.svd(np.linalg.pinv(p[1:]-p[0])@(t[1:]-t[0]),compute_uv=False)
                assert scale[1]>1.e-6
                ratios.append((float(scale[0]/scale[1]),obj.name))
    assert all(im.packed_file for im in bpy.data.images if im.source=='FILE' and im.users)
    owners={obj.name:obj.parent.name for obj in lookup.values()}
    overlaps=defaultdict(set)
    collisions=defaultdict(set)
    bounds={}
    for f in range(1,182):
        scene.frame_set(f)
        groups=defaultdict(list)
        for obj in lookup.values():
            part=obj.parent.name
            if 'baydoor' not in part and 'wing2' not in part and 'wing3' not in part:
                part='fixed'
            groups[part].append(obj)
        trees=[]
        all_points=[]
        for owner,meshes in groups.items():
            vertices,triangles,labels=[],[],[]
            for ob in meshes:
                start=len(vertices)
                matrix=ob.matrix_world
                vertices.extend(matrix @ v.co for v in ob.data.vertices)
                for t in ob.data.loop_triangles:
                    triangles.append([start+v for v in t.vertices])
                    labels.append(ob.name)
            tree=BVHTree.FromPolygons(vertices,triangles,all_triangles=True)
            for other,names in trees:
                for a,b in tree.overlap(other):
                    left,right=owners[labels[a]],owners[names[b]]
                    if VERSION==6 and (labels[a].startswith('Wing seat') or names[b].startswith('Wing seat')):
                        collisions[labels[a]+' / '+names[b]].add(f)
                    elif VERSION>=2 and '_wing' in left and '_wing' in right and left.split('_wing')[0]==right.split('_wing')[0]:
                        overlaps[left+' / '+right].add(f)
                    else:
                        collisions[labels[a]+' / '+names[b]].add(f)
            trees.append((tree,labels))
            all_points.extend(vertices)
        if f in (1,76,151):
            bounds[f]=np.ptp(np.array(all_points),axis=0)[[0,2,1]].tolist()
        if f in (1,76):
            for side,prefix in zip(SIDES,('Li_port','Li_star')):
                p=scene.objects[prefix+'_wing3_lod1'].matrix_world.translation
                expected=native((-2.5*side,1.07,-.60)) if f==76 else Vector((0,0,0))
                assert (p-expected).length<.00001
    scene.frame_set(1)
    return dict(frames=181,bounds=bounds,loose=check_details(lookup),max_blender_uv_ratio=max(ratios),
                checked_triangles=len(ratios),
                panel_overlaps={k:[min(v),max(v),len(v)] for k,v in overlaps.items()},
                collisions={k:[min(v),max(v),len(v)] for k,v in collisions.items()})


def main():
    data=json.loads(GEOMETRY.read_text())
    for name,checksum in data['source'].items():
        assert sha(Path(name))==checksum
    if SCENE.exists():
        assert sha(SCENE)==json.loads(REPORT.read_text())['sha256']
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if '--reuse' not in args:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        blender_workspace.configure('ship_design')
        scene=bpy.context.scene
        blender_workspace.configure_cycles_gpu(scene)
        geometry(scene,data)
        motion(scene)
        studio(scene)
        camera(scene,'front')
        bpy.ops.wm.save_as_mainfile(filepath=str(SCENE),compress=True)
        REPORT.write_text(json.dumps(dict(sha256=sha(SCENE),geometry=sha(GEOMETRY))))
    bpy.ops.wm.open_mainfile(filepath=str(SCENE),load_ui=False,use_scripts=False)
    blender_workspace.configure('ship_design')
    scene=bpy.context.scene
    gpu=blender_workspace.configure_cycles_gpu(scene)
    report=json.loads(REPORT.read_text())
    assert report['geometry']==sha(GEOMETRY)
    if '--reuse' not in args:
        report.update(check(scene,data),gpu=gpu,reopened=True,triangles=data['triangles'],new_uv=data['new_uv'])
        REPORT.write_text(json.dumps(report,indent=2))
    print(report,flush=True)
    draft='--draft' in args
    if draft:
        scene.render.resolution_percentage=60
        scene.cycles.samples=6
    names=[v for v in args if v in VIEWS] or list(VIEWS)
    views={}
    for name in names:
        camera(scene,name)
        scene.view_settings.exposure=-.47 if name=='clay' else 0
        scene.view_layers[0].material_override = bpy.data.materials['Form study'] if name=='clay' else None
        scene.render.filepath=str(OUT/(('fit_' if draft else '')+name+'.png'))
        bpy.ops.render.render(write_still=True)
        views[name]=sha(Path(scene.render.filepath))
    if not draft:
        report['renders']=views
        if VERSION==2 and 'mantle' in views and 'other' in views:
            first=OUT.parent/'dx37_dx38_01'/'li_pir_elite_01.blend'
            assert sha(first)=='5235f08292638232cd0b4233d23dbf1c860fe33f659d0235cd566e4f33dcb348'
            bpy.ops.wm.open_mainfile(filepath=str(first),load_ui=False,use_scripts=False)
            blender_workspace.configure('ship_design')
            scene=bpy.context.scene
            blender_workspace.configure_cycles_gpu(scene)
            report['comparison']={'scene':sha(first)}
            for name in ('mantle','other'):
                camera(scene,name)
                scene.render.filepath=str(OUT/('01_'+name+'.png'))
                bpy.ops.render.render(write_still=True)
                report['comparison'][name]=sha(Path(scene.render.filepath))
        if VERSION==3 and 'neck' in views and 'tail' in views:
            previous=OUT.parent/'dx37_dx38_02'/'li_pir_elite_02.blend'
            assert sha(previous)=='739670f6f86372ec7a32eb993d5b842dff3bb09e335b4ebf5f1332416c3deebf'
            bpy.ops.wm.open_mainfile(filepath=str(previous),load_ui=False,use_scripts=False)
            blender_workspace.configure('ship_design')
            scene=bpy.context.scene
            blender_workspace.configure_cycles_gpu(scene)
            report['comparison']={'scene':sha(previous)}
            for name in ('neck','tail','rake','deck'):
                camera(scene,name)
                scene.render.filepath=str(OUT/('02_'+name+'.png'))
                bpy.ops.render.render(write_still=True)
                report['comparison'][name]=sha(Path(scene.render.filepath))
        if VERSION==6 and 'pads' in views:
            previous=OUT.parent/'dx37_dx38_05'/'li_pir_elite_05.blend'
            assert sha(previous)=='5fa71352f3e9ecb8081ecb8cc14f98529c6c242466fcf75c99cab8b545575b9d'
            bpy.ops.wm.open_mainfile(filepath=str(previous),load_ui=False,use_scripts=False)
            blender_workspace.configure('ship_design')
            scene=bpy.context.scene
            blender_workspace.configure_cycles_gpu(scene)
            report['comparison']={'scene':sha(previous)}
            for name in ('pads','shield','belly','tip','arrow'):
                camera(scene,name)
                scene.render.filepath=str(OUT/('05_'+name+'.png'))
                bpy.ops.render.render(write_still=True)
                report['comparison'][name]=sha(Path(scene.render.filepath))
        if VERSION==5:
            previous=OUT.parent/'dx37_dx38_04'/'li_pir_elite_04.blend'
            assert sha(previous)=='ffcc7ca8310a1d95dbb5c08610cdd4ce21168573d227414fd1b94974416893b1'
            report['comparison']={'scene':sha(previous)}
        if VERSION==4 and 'square' in views:
            previous=OUT.parent/'dx37_dx38_03'/'li_pir_elite_03.blend'
            assert sha(previous)=='3e8ff8f535a8a243ce1a28500a996afde6036d8a73574e93af40be1d0b7be6a4'
            bpy.ops.wm.open_mainfile(filepath=str(previous),load_ui=False,use_scripts=False)
            blender_workspace.configure('ship_design')
            scene=bpy.context.scene
            blender_workspace.configure_cycles_gpu(scene)
            report['comparison']={'scene':sha(previous)}
            for name in ('square','ridge','keel','crown'):
                camera(scene,name)
                scene.render.filepath=str(OUT/('03_'+name+'.png'))
                bpy.ops.render.render(write_still=True)
                report['comparison'][name]=sha(Path(scene.render.filepath))
        REPORT.write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
