"""BW B04 production LOD photography and authored survivor wounds; offline only."""
import sys,json,math,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design')
sys.path.insert(0,str(HERE))
import bpy,bmesh,numpy as np
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
from rh_concept_b_final_blender import mesh_object,groups_from_mesh,C
OUT=HERE.parents[1]/'out/ship_design/bw_family/elite/bw_pir_elite'
DATA=json.loads((OUT/'input.json').read_text(encoding='utf8'))
DM,EQ=DATA['damage_material'],DATA['equipment_material']
def dump(name,data):
    (OUT/name).write_text(json.dumps(data,indent=2,default=lambda x:x.tolist() if isinstance(x,np.ndarray) else float(x)),encoding='utf8')
def clear():
    for ob in list(bpy.data.objects):bpy.data.objects.remove(ob,do_unlink=True)
def groups(ob):
    return groups_from_mesh(ob.data,[int(m.name) for m in ob.data.materials],area_epsilon=1e-15)


def materials(emission=False):
    for key,m in DATA['materials'].items():
        mat=bpy.data.materials.get(key) or bpy.data.materials.new(key);mat.use_nodes=True;mat.use_backface_culling=True
        ns=mat.node_tree.nodes;ns.clear();links=mat.node_tree.links;out=ns.new('ShaderNodeOutputMaterial')
        sh=ns.new('ShaderNodeEmission') if emission else ns.new('ShaderNodeBsdfPrincipled')
        socket=sh.inputs['Color'] if emission else sh.inputs['Base Color']
        if not emission:sh.inputs['Roughness'].default_value=.82
        mix=ns.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1;mix.inputs[2].default_value=(*m['colour'],1)
        if m.get('image_path'):
            tex=ns.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(m['image_path'],check_existing=True);links.new(tex.outputs['Color'],mix.inputs[1])
        else:mix.inputs[1].default_value=(1,1,1,1)
        links.new(mix.outputs[0],socket);links.new(sh.outputs[0],out.inputs['Surface'])

def raw_mesh(name,pts,faces,mid):
    me=bpy.data.meshes.new(name);me.from_pydata([C@Vector(p) for p in pts],[],faces);me.update();me.uv_layers.new();me.materials.append(bpy.data.materials[str(mid)])
    ob=bpy.data.objects.new(name,me);bpy.context.scene.collection.objects.link(ob)
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free();return ob

def prism(name,poly,axis,lo,hi,mid):
    axes=[a for a in range(3) if a!=axis];pts=[];n=len(poly)
    for k in (lo,hi):
        for p in poly:
            co=np.zeros(3);co[axis]=k;co[axes]=p;pts.append(co)
    return raw_mesh(name,pts,[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],mid)

def boolean(ob,cutter):
    mids=list(dict.fromkeys([m.name for m in ob.data.materials]+[m.name for m in cutter.data.materials]))
    for o in (ob,cutter):
        old=[m.name for m in o.data.materials];idx=[mids.index(old[p.material_index]) for p in o.data.polygons];o.data.materials.clear()
        for m in mids:o.data.materials.append(bpy.data.materials[m])
        for p,i in zip(o.data.polygons,idx):p.material_index=i
    bpy.context.view_layer.objects.active=ob;mod=ob.modifiers.new('Torn current part','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='MANIFOLD';mod.object=cutter
    bpy.ops.object.modifier_apply(modifier=mod.name);bpy.data.objects.remove(cutter,do_unlink=True)

def topology(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=2e-5)
    # Native atlas patches split the red cheek floor midway along its wall.
    # Conform those UV-only T junctions before booleaning the closed skin.
    for _ in range(300):
        boundary = [e for e in bm.edges if e.is_boundary]
        candidates = {v for e in boundary for v in e.verts}; match = None
        for e in boundary:
            a, c = e.verts; d = c.co-a.co
            if d.length_squared < 1e-12:continue
            for v in candidates:
                if v in e.verts or any(v in p.verts for p in e.link_faces):continue
                t = (v.co-a.co).dot(d)/d.length_squared
                if 1e-5 < t < 1-1e-5 and (a.co+d*t-v.co).length < 3e-5:
                    match = e,a,v,t;break
            if match:break
        if match is None:break
        e,a,v,t = match; _,new = bmesh.utils.edge_split(e,a,t);new.co=v.co.copy()
        bmesh.ops.weld_verts(bm,targetmap={new:v})
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bmesh.ops.dissolve_degenerate(bm,dist=1e-5,edges=list(bm.edges))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    result = dict(vertices=len(bm.verts), faces=len(bm.faces), boundary_edges=sum(e.is_boundary for e in bm.edges),
                  nonmanifold_edges=sum(not e.is_manifold for e in bm.edges), volume=abs(bm.calc_volume(signed=True)))
    bm.to_mesh(ob.data); bm.free(); ob.data.update()
    assert result['nonmanifold_edges'] == 0 and result['volume'] > 1e-7, (ob.name, result)
    return result

def object_points(name, points, faces, mid):
    me = bpy.data.meshes.new(name); me.from_pydata([C@Vector(p) for p in points], [], faces); me.update()
    me.materials.append(bpy.data.materials[str(mid)]); me.uv_layers.new(name='NativeUV')
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); topology(ob)
    return ob

def tree(ob):return BVHTree.FromPolygons([v.co for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons])

def ribbon(name, host, rows, width_axis, thickness=.055):
    rows = np.array(rows, float); axis = np.array(width_axis, float)
    surface = tree(host); root = C@Vector(rows[0, :3]); loc, normal, _, dist = surface.find_nearest(root)
    assert loc is not None and dist < .6, (name, 'unattached proposed root', dist)
    rows[0, :3] = np.array(C.transposed()@(loc-normal*.025))
    centers, widths = rows[:, :3], rows[:, 3]; verts = []; uvs = []
    lengths = np.r_[0, np.cumsum(np.linalg.norm(np.diff(centers, axis=0), axis=1))]; lengths /= lengths[-1]
    for j, (center, width) in enumerate(zip(centers, widths)):
        tangent = centers[min(j+1, len(rows)-1)]-centers[max(j-1, 0)]
        w = axis-axis.dot(tangent)*tangent/tangent.dot(tangent); w /= np.linalg.norm(w)
        n = np.cross(w, tangent); n /= np.linalg.norm(n); angle = math.radians(rows[j, 4])
        w, n = w*math.cos(angle)+n*math.sin(angle), n*math.cos(angle)-w*math.sin(angle)
        for depth in (-1, 1):
            for edge in (-1, 1):
                verts.append(center+w*width*.5*edge+n*thickness*.5*depth)
                uvs.append((.08+(edge+1)*.32, .35+lengths[j]*.58))
    faces = []
    for j in range(len(rows)-1):
        a = j*4; c = a+4
        faces += [(a, a+1, c+1, c), (a+2, c+2, c+3, a+3), (a, c, c+2, a+2), (a+1, a+3, c+3, c+1)]
    faces += [(0, 2, 3, 1), (len(verts)-4, len(verts)-3, len(verts)-1, len(verts)-2)]
    ob = object_points(name, verts, faces, DM)
    for p in ob.data.polygons:
        for li in p.loop_indices:
            vi=ob.data.loops[li].vertex_index;u,v=uvs[vi]
            depth=(vi%4)//2;edge=vi%2
            if p.index >= (len(rows)-1)*4:
                u,v=.10+edge*.60,.70+depth*.25
            elif p.index%4 in (2,3):
                u,v=.12+depth*.10,.35+lengths[vi//4]*.58
            ob.data.uv_layers.active.data[li].uv = (u, 1-v)
    pairs = len(surface.overlap(tree(ob))); assert pairs > 0, (name, 'ribbon root floating')
    stats = topology(ob); stats.update(root_adjustment=dist, attached_triangle_pairs=pairs)
    return ob, stats

def projected_area(gs):
    total = 0
    for g in gs:
        a = np.array(g['corners'])[:, :, :3]
        n = np.cross(a[:, 1]-a[:, 0], a[:, 2]-a[:, 0])
        total += np.maximum(n[:, 1], 0).sum()/2
    return float(total)


def shape_audit():
    clear();materials();report={}
    for entry in DATA['objects']:
        if '_wingX' not in entry['owner'] and not entry['owner'].startswith('bw_eng'):continue
        ob,_=mesh_object(entry,entry['name']);bm=bmesh.new();bm.from_mesh(ob.data)
        report[entry['name']]=dict(boundary=sum(e.is_boundary for e in bm.edges),nonmanifold=sum(not e.is_manifold for e in bm.edges),volume=bm.calc_volume(),vertices=len(bm.verts),triangles=len(bm.faces))
        bm.free();bpy.data.objects.remove(ob,do_unlink=True)
    dump('topology_audit.json',report);print(report,flush=True)


def projection_owner(ob):
    if ob['name']=='Spear_nose_paired_intakes':return 'Nose'
    if ob['name']=='Detailed_native_profile_keel':return 'Keel'
    if ob['name']=='Compact_lower_gondola_without_oversized_base' or '_Lower_local_wing_land' in ob['name']:return 'LowerBlock'
    return ob['owner']


def lods():
    clear();materials(True);scene=bpy.context.scene;device=configure_cycles_gpu(scene)
    scene.cycles.samples=1;scene.cycles.use_denoising=False
    scene.render.film_transparent=True;scene.render.resolution_x=scene.render.resolution_y=512;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
    scene.view_settings.view_transform='Standard';scene.view_settings.look='None';scene.render.dither_intensity=0
    camera=bpy.data.objects.new('Projection camera',bpy.data.cameras.new('Projection lens'));scene.collection.objects.link(camera);scene.camera=camera;camera.data.type='ORTHO';camera.data.clip_end=200
    dirs=[((1,0,0),(0,0,-1),(0,1,0)),((-1,0,0),(0,0,1),(0,1,0)),((0,1,0),(1,0,0),(0,0,-1)),((0,-1,0),(1,0,0),(0,0,1)),((0,0,1),(1,0,0),(0,1,0)),((0,0,-1),(-1,0,0),(0,1,0))]
    (OUT/'photos').mkdir(exist_ok=True);projectors={};level={};tile=0;stats=[]
    cachefile=OUT/'projection_sources.json';cache=json.loads(cachefile.read_text()) if cachefile.exists() else {};newcache={}
    photo_parts={}
    for ob in DATA['objects']:
        name=projection_owner(ob);photo_parts.setdefault(name,[]).extend(ob['groups'])
    for name,gs in photo_parts.items():
        if name not in ('Root','Nose','Keel','LowerBlock') and '_wingX' not in name and not name.startswith('bw_eng'):
            level[name]=gs;continue
        ob,_=mesh_object(dict(groups=gs),name);companions=[];photo_entries=[gs]
        if name=='Root':
            for n,g in DATA['parts'].items():
                if n=='bw_glass_lod1' or n.startswith('baydoor'):
                    comp,_=mesh_object(dict(groups=g),n);companions.append(comp);photo_entries.append(g)
        fingerprint=hashlib.sha256(json.dumps(photo_entries,separators=(',',':')).encode()).hexdigest();newcache[name]=fingerprint
        p=np.array([C.transposed()@v.co for v in ob.data.vertices]);center=(p.min(0)+p.max(0))/2;projectors[name]=[]
        for normal,u,v in dirs:
            normal,u,v=map(np.array,(normal,u,v));scale=max(np.ptp(p@u),np.ptp(p@v))*1.045
            camera.location=C@Vector(center+normal*60);camera.rotation_euler=(C@Matrix(np.column_stack((u,v,normal)).tolist())).to_euler();camera.data.ortho_scale=float(scale)
            image=name+'_'+str(len(projectors[name]))+'.png';scene.render.filepath=str(OUT/'photos'/image)
            if not (OUT/'photos'/image).exists() or cache.get(name)!=fingerprint:bpy.ops.render.render(write_still=True)
            projectors[name].append(dict(center=center,u=u,v=v,normal=normal,scale=scale,tile=[tile%8,tile//8],image='photos/'+image));tile+=1
        for comp in companions:bpy.data.objects.remove(comp,do_unlink=True)
        bpy.data.objects.remove(ob,do_unlink=True);simplified=[]
        native=[]
        for entry in DATA['objects']:
            if projection_owner(entry)!=name:continue
            work,slots=mesh_object(entry,entry['name']);work.data.validate(verbose=False,clean_customdata=False)
            if entry['name']=='Native_cockpit_shell_and_frame':native+=entry['groups']
            else:
                mod=work.modifiers.new('Distance silhouette','DECIMATE');mod.ratio=.27 if name in ('Root','Nose','Keel','LowerBlock') else .55;mod.use_collapse_triangulate=True
                ev=work.evaluated_get(bpy.context.evaluated_depsgraph_get());me=ev.to_mesh()
                simplified+=groups_from_mesh(me,slots);ev.to_mesh_clear()
            bpy.data.objects.remove(work,do_unlink=True)
        mapped=[]
        for g in simplified:
            for t in np.array(g['corners'],float):
                n=np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]);ln=np.linalg.norm(n)
                if ln<1e-10:continue
                proj=max(projectors[name],key=lambda a:(n/ln)@a['normal']);co=t[:,:3]-proj['center'];tx,ty=proj['tile']
                t[:,6]=(tx+co@proj['u']/proj['scale']+.5)/8;t[:,7]=(ty+.5-co@proj['v']/proj['scale'])/8;mapped.append(t)
        target='Root' if name in ('Nose','Keel','LowerBlock') else name
        level.setdefault(target,[]).extend([dict(material=0,corners=np.array(mapped),unused=204)]+native);stats.append(dict(part=name,triangles=len(mapped)))
        print('LOD PHOTO READY',name,len(mapped),flush=True)
    dump('projectors.json',projectors);dump('medium_world.json',level);dump('lod_photo_check.json',dict(parts=stats,photos=tile,device=device))
    dump('projection_sources.json',newcache)


def burn(ob, selector=None):
    if str(DM) not in [m.name for m in ob.data.materials]:ob.data.materials.append(bpy.data.materials[str(DM)])
    slots=[int(m.name) for m in ob.data.materials];uv=ob.data.uv_layers.active
    for face in ob.data.polygons:
        co=np.array([C.transposed()@ob.data.vertices[ob.data.loops[i].vertex_index].co for i in face.loop_indices])
        if selector is None or selector(co.mean(0)):face.material_index=slots.index(DM)
        if slots[face.material_index]!=DM:continue
        normal=np.array(C.transposed()@face.normal);axes=np.argsort(abs(normal))[:2]
        # Coherent charred plating/machinery crops from the shared debris atlas.
        for i,p in zip(face.loop_indices,co):
            uv.data[i].uv=(.55+p[axes[0]]*.11,1-(.62+p[axes[1]]*.11))


def damage(zones=None):
    clear();materials();result={};parts={};checks={}
    for side,label in ((-1,'port'),(1,'star')):
        for number in ('01','02'):
            zone=label+'_wing'+number;owner='bw_'+label+'_wingX'+number+'_lod1'
            if zones is not None and zone not in zones:continue
            source=next(o for o in DATA['objects'] if o['owner']==owner and 'pylon' not in o['name'])
            ob,_=mesh_object(source,zone);topology(ob);full=projected_area(groups(ob))
            p=np.concatenate([np.array(g['corners'])[...,:3].reshape(-1,3) for g in source['groups']]);lo,hi=p.min(0),p.max(0)
            def clipped_area(bound):
                area=0
                for g in source['groups']:
                    for t in g['corners']:
                        q=np.array(t)[:,:3];n=np.cross(q[1]-q[0],q[2]-q[0])
                        if n[1]<=1e-8:continue
                        poly=q[:,[0,2]];poly[:,0]*=side;clipped=[]
                        for a,c in zip(poly,np.roll(poly,-1,axis=0)):
                            ia,ic=a[0]<=bound,c[0]<=bound
                            if ia:clipped.append(a)
                            if ia!=ic:clipped.append(a+(c-a)*(bound-a[0])/(c[0]-a[0]))
                        if len(clipped)>2:
                            a=np.array(clipped);area+=abs(np.sum(a[:,0]*np.roll(a[:,1],-1)-a[:,1]*np.roll(a[:,0],-1)))/2
                return area
            a,c=min(abs(p[:,0])),max(abs(p[:,0]))
            for _ in range(30):
                mid=(a+c)/2
                if clipped_area(mid)/full<(.33 if side<0 else .35):a=mid
                else:c=mid
            baseline=(a+c)/2;zs=lo[2]-.15+(hi[2]-lo[2]+.3)*np.array([0,.12,.17,.31,.35,.40,.56,.59,.71,.84,.88,.94,1.])
            offsets=np.array([.13,.13,-.24,-.19,.22,.1,-.16,.20,.24,-.28,-.05,.14,.09])*(1 if number=='01' else .7)
            if side>0:offsets=-offsets*.8
            cuts=baseline+offsets;poly=[[side*x,z] for x,z in zip(cuts,zs)]+[[side*12,zs[-1]],[side*12,zs[0]]]
            boolean(ob,prism('Ragged wing fracture',poly,1,lo[1]-2,hi[1]+2,DM));topology(ob)
            # Expose the actual upper/lower skin thickness at the tear, leaving
            # irregular inner spars. These cavities remove material from the
            # current blade; they are not a scaled foreign damage model.
            depth=hi[1]-lo[1]
            for z0,z1 in ((.19,.43),(.58,.86)):
                z0=lo[2]+(hi[2]-lo[2])*z0;z1=lo[2]+(hi[2]-lo[2])*z1
                inner=baseline-.52
                q=[[side*inner,z0],[side*(inner-.16),z0+.12],[side*(inner+.04),z1-.1],[side*(inner-.08),z1],[side*12,z1+.05],[side*12,z0-.05]]
                boolean(ob,prism('Exposed fractured skin and spar',q,1,lo[1]+depth*.22,hi[1]-depth*.25,DM));topology(ob)
            for v in ob.data.vertices:
                q=np.array(C.transposed()@v.co);edge=np.interp(q[2],zs,cuts);w=max(0,1-abs(abs(q[0])-edge)/.4)
                q[1]+=w*.14*math.sin(q[2]*6.7+side);v.co=C@Vector(q)
            core=topology(ob);burn(ob);body=groups(ob);fraction=projected_area(body)/full
            assert .20<fraction<.46,(zone,fraction)
            pieces=[body];ribs=[]
            for i,factor in enumerate((.28,.67)):
                z=lo[2]+(hi[2]-lo[2])*factor;x=np.interp(z,zs,cuts);y=(lo[1]+hi[1])/2;sign=1 if i else -1
                rows=[[side*(x-.12),y,z,.25,0],[side*(x+.18),y+sign*.17,z+.06,.26,20],[side*(x+.5),y+sign*.29,z-.08,.17,sign*50],[side*(x+.62),y+sign*.20,z-.15,.04,sign*65]]
                rib,stat=ribbon(zone+' peeled sheet '+str(i),ob,rows,(0,0,1),.045)
                pieces.append(groups(rib));ribs.append(stat);bpy.data.objects.remove(rib,do_unlink=True)
            parts[zone]=pieces;result[zone]=sum(pieces,[]);checks[zone]=dict(core=core,source_name=source['name'],intact_plan_area=full,retained_fraction_excluding_peeled_sheets=fraction,peeled_sheets=ribs)
            bpy.data.objects.remove(ob,do_unlink=True)
    for number in ('01','02'):
        zone='engine'+number
        if zones is not None and zone not in zones:continue
        source=next(o for o in DATA['objects'] if o['owner']=='bw_eng'+number+'_lod1')
        ob,_=mesh_object(source,zone);topology(ob)
        p=np.array([C.transposed()@v.co for v in ob.data.vertices]);lo,hi=p.min(0),p.max(0);cx,cy,cz=(lo+hi)/2
        zs=np.linspace(lo[2]+.13,hi[2]+.15,9);ys=cy+np.array([.24,-.02,.12,-.15,.06,-.13,.18,-.11,.03])
        poly=[[y,z] for y,z in zip(ys,zs)]+[[hi[1]+3,zs[-1]],[hi[1]+3,zs[0]]]
        boolean(ob,prism('Torn longitudinal nozzle shell',poly,0,lo[0]-2,hi[0]+2,DM));topology(ob)
        for v in ob.data.vertices:
            q=np.array(C.transposed()@v.co);edge=np.interp(q[2],zs,ys)
            w=max(0,1-abs(q[1]-edge)/.3)*max(0,min(1,(q[2]-lo[2]-.1)/.15))
            q[0]+=w*.08*math.sin(q[2]*17);q[1]+=w*.04*math.sin(q[0]*9);v.co=C@Vector(q)
        stat=topology(ob);burn(ob,lambda p:p[2]>lo[2]+.10);pieces=[groups(ob)];ribs=[]
        for i,side in enumerate((-1,1)):
            z=zs[2+i*3];x=side*(hi[0]-.20);y=np.interp(z,zs,ys)-.04
            rows=[[x,y,z,.20,0],[x+side*.13,y+.18,z+.08,.21,side*20],[x+side*.27,y+.3,z+.24,.14,side*50],[x+side*.21,y+.28,z+.35,.035,side*70]]
            rib,s=ribbon(zone+' broken rim sheet '+str(i),ob,rows,(0,0,1),.04);pieces.append(groups(rib));ribs.append(s);bpy.data.objects.remove(rib,do_unlink=True)
        parts[zone]=pieces;result[zone]=sum(pieces,[]);checks[zone]=dict(core=stat,source_name=source['name'],source_is_current_intact_geometry=True,peeled_sheets=ribs)
        bpy.data.objects.remove(ob,do_unlink=True)
    dump('damage_world.json',result);dump('damage_pieces.json',parts);dump('damage_geometry_check.json',checks)
    print('TORN SURVIVORS READY',{z:sum(len(g['corners']) for g in gs) for z,gs in result.items()},flush=True)


def damage_lods():
    clear();materials();parts=json.loads((OUT/'damage_pieces.json').read_text());result={};stats={}
    for zone,pieces in parts.items():
        result[zone]=[];stats[zone]=[]
        for level,ratio in ((1,.55),(2,.28)):
            out=[];rows=[]
            for i,gs in enumerate(pieces):
                ob,slots=mesh_object(dict(groups=gs),zone+str(i),position_decimals=6);topology(ob)
                mod=ob.modifiers.new('Distant broken shell','DECIMATE');mod.ratio=ratio;mod.use_collapse_triangulate=True
                bpy.context.view_layer.objects.active=ob;bpy.ops.object.modifier_apply(modifier=mod.name)
                rows.append(topology(ob));out+=groups(ob);bpy.data.objects.remove(ob,do_unlink=True)
            result[zone].append(out);stats[zone].append(dict(level=level,triangles=sum(len(g['corners']) for g in out),closed_pieces=rows))
    dump('damage_lods_world.json',result);dump('damage_lods_check.json',dict(source_damage_sha256=hashlib.sha256((OUT/'damage_world.json').read_bytes()).hexdigest(),levels=stats))
    print('DAMAGE LODS READY',flush=True)


if __name__=='__main__':
    if '--audit' in sys.argv:shape_audit()
    if '--lods' in sys.argv:lods()
    if '--damage' in sys.argv:damage()
    if '--damage-lods' in sys.argv:damage_lods()
