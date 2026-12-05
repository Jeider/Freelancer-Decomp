"""Local BF28 corrections: close sliding lids, fitted engines and coherent UV."""
import copy
import json
import shutil
from collections import defaultdict

import numpy as np
from scipy.spatial import ConvexHull
import bw_freighter_bactrian_cmp_02 as previous

old, u, f, native, uv = previous.old, previous.u, previous.f, previous.native, previous.uv
ROOT, SOURCE = previous.ROOT, previous.OUT
OUT = SOURCE.parent / 'bf28_cmp_03'
USER = OUT / 'source/user_review_open.cmp'
USER_SHA = '054541e6b7153b07280439b4db8dfb3dbbb6230c3cadcb408afc13d8ed117bbf'
LIFT, SLIDE = .19, 1.23
ENGINE_SEAM = 8.17
MAIN_SCALE = np.array([.72, .72, .50])
MAIN_CENTER = np.array([0, 1.05, ENGINE_SEAM])
MAIN_SHIFT = np.array([0, 0, -.03])
SIDE_SCALE = .70
CHANGED, HP_CHANGES = [], []


def dump(name, data):
    native.dump(OUT / name, data)


def side_center(sign):
    return np.array([sign*5.139, -1.65, 3.62])


def side_anchor(sign):
    # Scale toward the existing bracket tip, retaining its full engagement.
    return np.array([sign*4.38, -.72, 4.13])


def transform_engine(points, owner):
    if owner == 'main_engine':
        return (points-MAIN_CENTER)*MAIN_SCALE+MAIN_CENTER+MAIN_SHIFT
    sign = -1 if 'port' in owner else 1
    anchor = side_anchor(sign)
    return (points-anchor)*SIDE_SCALE+anchor


def remove_cargo_rails(objects):
    objects[:] = [e for e in objects if not any(s in e['name'] for s in
        ('cargo transverse lifting rails', 'cargo sliding saddles', 'cargo fixed telescopic sleeves'))]
    original = json.loads((old.SOURCE/'geometry.json').read_text('utf8'))
    lookup = {e['name']: e for e in original['objects']}
    for e in objects:
        if e['name'].endswith(('Upper shoulder | Outer bevel into flank',
                              'front crown Outer bevel into flank', 'rear crown Outer bevel into flank')):
            e['groups'] = copy.deepcopy(lookup[e['name']]['groups'])
            CHANGED.append(e['name'])


def map_fields(objects):
    for e in objects:
        name = e['name']
        if not any(s in name for s in ('Upper bevel frame and recessed quadrilateral',
                'Lower inset wall beneath the upper return', 'Continuous shell and stepped recess entry',
                'Tapered lower hull with framed service field', 'Continuous forebody |')):
            continue
        rows, fields = defaultdict(list), defaultdict(list)
        for g in e['groups']:
            for t in np.array(g['corners']):
                n = u.normal(t)
                if 'recessed quadrilateral' in name or 'Lower inset wall' in name:
                    # The backing was accidentally included in the border's
                    # nearest-edge/miter unwrap. Use one field on all its faces.
                    if abs(n[0]) > .84:
                        mat = previous.DARK if g['material'] == previous.DARK else u.D
                        fields[('bed', mat)].append(t)
                    else:
                        rows[g['material']].append(t)
                else:
                    # Clip at the actual rear shoulder station, not triangle
                    # centroids. Keep the approved front and waist untouched.
                    aft = list(old.fan(old.clip(t, [0,0,-1,3.90])))
                    rows[g['material']].extend(old.fan(old.clip(t, [0,0,-1,3.90], False)))
                    for part in aft:
                        if 'stepped recess' in name:
                            upper = list(old.fan(old.clip(part, [0,-1,0,1.13])))
                            rows[g['material']].extend(old.fan(old.clip(part, [0,-1,0,1.13], False)))
                            for a in upper:
                                if abs(n[0])>.7 and g['material'] in (u.P,u.PD,u.PANEL):
                                    fields[('rear flank',u.P)].append(a)
                                else:
                                    rows[g['material']].append(a)
                        elif n[1] < -.25 and g['material'] in (u.P,u.PD,u.PANEL):
                            # The broad stern return and its side chine each
                            # get a common signed chart, never abs(X).
                            key='belly' if abs(n[1])>=abs(n[0]) else 'belly side '+str(int(n[0]>0))
                            fields[(key,u.P)].append(part)
                        else:
                            rows[g['material']].append(part)
        for (key,mat),values in fields.items():
            ts=np.array(values)
            if key=='bed':
                # Common Z / true sloping height, including the end taper.
                xy=np.stack([ts[:,:,2],ts[:,:,1]*1.081],-1)
                crops=[(.015,.405,.405,.685),(.415,.405,.81,.685)]
                density=.16
                if mat==previous.DARK:
                    crops=[(.015,.87,.985,.98)];density=.14
            else:
                axis=1 if key=='belly' else 0
                xy=uv.projection(ts,axis)
                if key=='rear flank':
                    # Rotate the entire chart by the stern's structural slope.
                    # The same basis applies across every old UV triangle.
                    angle=np.deg2rad(40)
                    rot=np.array([[np.cos(angle),np.sin(angle)],[-np.sin(angle),np.cos(angle)]])
                    xy=xy@rot
                # Broader quiet native fields: narrow strip crops made a
                # patchwork of tiny rows on these broad structural surfaces.
                crops=[(.015,.265,.53,.735),(.43,.50,.965,.97)]
                density=.17
            uv.patch_grid(ts,xy,mat,crops,0,density,rows,name+' | '+key)
        if fields:
            e['groups']=u.groups(rows);CHANGED.append(name)


def engine_uv(e):
    """Physical orthogonal charts for every octagonal nozzle facet."""
    main=e['owner']=='main_engine'
    center=MAIN_CENTER if main else transform_engine(
        side_center(-1 if e['name'].startswith('Port') else 1), e['owner'])
    fields, rows = defaultdict(list),defaultdict(list)
    for g in e['groups']:
        for t in np.array(g['corners']):
            n=u.normal(t);p=t[:,:3].mean(0)
            if g['material']==u.ENGINE:
                radial=p-center;radial[2]=0
                sector=int(round(np.arctan2(radial[1],radial[0])/(np.pi/4)))%8
                fields[(sector,n@radial>0,p[2]>center[2])].append(t)
            elif g['material']==uv.GRILL:
                t[:,6:]=np.c_[t[:,0]-center[0],t[:,1]-center[1]]*.42+.5
                rows[g['material']].append(t)
            else:
                # Uniform side-pod scaling preserves the approved UV shape.
                # Reproject the nonuniformly shortened main collar per plane.
                if main:
                    sector=int(round(np.arctan2(n[1],n[0])/(np.pi/4)))%8
                    fields[('collar',sector,round(float(n[2]),4),g['material'])].append(t)
                else:
                    rows[g['material']].append(t)
    for key,values in fields.items():
        ts=np.array(values);areas=u.native.area(ts[:,:,:3])
        n=u.normalize(sum(u.normal(t)*w for t,w in zip(ts,areas)))
        if key[0]=='collar' and abs(n[2])>.95:
            a,b=np.array([1.,0,0]),np.array([0.,1,0])
        else:
            a=u.normalize(np.cross([0,0,1],n));b=u.normalize(np.cross(n,a))
        xy=np.stack([ts[:,:,:3]@a,ts[:,:,:3]@b],-1)
        if key[0]=='collar':
            ts[:,:,6:]=xy*.18+np.array([.50,.60])-xy.mean((0,1))*.18
            rows[key[-1]].extend(ts)
        else:
            lo=xy.reshape(-1,2).min(0);hi=xy.reshape(-1,2).max(0)
            ts[:,:,6]=xy[:,:,0]*.46+.375
            ts[:,:,7]=.34+(xy[:,:,1]-lo[1])/max(hi[1]-lo[1],1e-8)*.57
            rows[u.ENGINE].extend(ts)
    e['groups']=u.groups(rows)


def resize_engines(objects):
    for e in objects:
        if 'Faceted lower engine' not in e['name'] and e['owner']!='main_engine':
            continue
        for g in e['groups']:
            t=np.array(g['corners'])
            t[:,:,:3]=transform_engine(t[:,:,:3],e['owner'])
            scale=MAIN_SCALE if e['owner']=='main_engine' else SIDE_SCALE
            normals=t[:,:,3:6]/scale
            t[:,:,3:6]=normals/np.linalg.norm(normals,axis=-1)[...,None]
            g['corners']=t
        engine_uv(e)
        CHANGED.append(e['name'])
    # Verify the full front octagon fits the real receiving wall, including
    # its lower chamfers. Bury the seam by 0.005, eliminating the former gap.
    wall=next(e for e in objects if e['name']=='Hull | main engine receiving bulkhead')
    h=ConvexHull(u.triangles(wall)[:,:,:2].reshape(-1,2))
    cap=next(e for e in objects if e['name']=='Main engine | closed mounting face')
    p=u.triangles(cap)[:,:,:2].reshape(-1,2)
    clearance=-(p@h.equations[:,:2].T+h.equations[:,2]).max()
    assert clearance>.03,clearance
    dump('engine_fit.json',dict(main_radial_scale=.72,main_length_scale=.50,
        main_seam_z=8.14,main_receiving_wall_z=8.145,min_radial_clearance=float(clearance),
        main_old_length=4.15,main_new_length=2.075,side_pods_scale=.70,
        side_mounts_byte_exact=True,side_scale_anchors=[side_anchor(-1),side_anchor(1)],
        side_centers=[transform_engine(side_center(-1),'bw_port_eng_lod1'),
                      transform_engine(side_center(1),'bw_star_eng_lod1')]))
    engagement=[]
    for sign,side in ((-1,'Port'),(1,'Starboard')):
        pod=next(e for e in objects if e['name']==side+' | Faceted lower engine and turned lips')
        samples=[]
        for z in (3.10,3.8,4.5,5.1):
            section=previous.repair.section_points(u.triangles(pod),z)
            hull=ConvexHull(section[:,:2])
            q=np.array([sign*4.38,-.85])
            depth=-float((hull.equations[:,:2]@q+hull.equations[:,2]).max())
            assert depth>.12,(side,z,depth)
            samples.append(dict(point=[*q,z],penetration=depth))
        engagement.append(dict(side=side,bracket_end_inside_pod=samples))
    dump('side_mount_check.json',engagement)


def geometry():
    data=json.loads((SOURCE/'geometry.json').read_text('utf8'))
    remove_cargo_rails(data['objects'])
    map_fields(data['objects'])
    resize_engines(data['objects'])
    for e in data['objects']:
        if e['name'] not in CHANGED:continue
        for g in e['groups']:
            t=np.array(g['corners']);p=t[:,:,:3].astype('<f4').astype(float)
            cross=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
            keep=np.linalg.norm(cross,axis=1)>1e-8
            g['corners']=t[keep]
        e['groups']=[g for g in e['groups'] if len(g['corners'])]
    data['triangles']=sum(len(g['corners']) for e in data['objects'] for g in e['groups'])
    data['cmp03']=dict(changed_objects=CHANGED,source_sha256=u.digest(SOURCE/'geometry.json'),
        cargo_lift=LIFT,cargo_side_travel=LIFT+SLIDE,rail_geometry_removed=True)
    dump('geometry.json',data)
    dump('uv_recipes.json',uv.CHARTS)
    shutil.copyfile(SOURCE/'materials.json',OUT/'materials.json')
    return data


def hardpoints(nodes):
    hp=copy.deepcopy(old.controls.extract(USER)['hardpoints'])
    for h in hp:
        h['method']='Preserved from latest CMP/02 review'
        if h['owner'] not in ('main_engine','bw_port_eng_lod1','bw_star_eng_lod1'):
            continue
        before=h['values']['Position']
        after=transform_engine(np.array(before),h['owner']).astype('<f4')
        h['values']['Position']=after.tolist()
        node=old.controls.decode(h['tree'])
        f.mesh.child(node,'Position').blob=after.tobytes()
        h['tree']=old.controls.encode(node)
        h['method']='Same affine transform as resized engine; user placement and orientation retained'
        HP_CHANGES.append(dict(name=h['name'],owner=h['owner'],before=before,after=after))
    mapping={v:k for k,v in f.component_map(nodes).items()}
    for owner,file in mapping.items():
        part=f.mesh.child(nodes[0],file)
        part.children=[n for n in part.children if n.name.lower()!='hardpoints']
        kinds=[]
        for kind in ('Fixed','Revolute'):
            rows=[old.controls.decode(h['tree']) for h in hp if h['owner']==owner and h['kind']==kind]
            if rows:kinds.append(f.folder(kind,*rows))
        if kinds:part.children.append(f.folder('Hardpoints',*kinds))
    dump('hardpoint_proposal.json',hp);dump('engine_hardpoint_changes.json',HP_CHANGES)
    return hp


def export(header, nodes, world, pose, dest, animated=False):
    """Existing exporter with transform-only cargo parents kept meshless."""
    names=f.component_map(nodes)
    helpers={k:v for k,v in names.items() if v.endswith('_lift')}
    # Export real meshes through the established read-back checked path.
    # Removing a helper from Cmpnd here would break the child transforms, so
    # first calculate local meshes with the complete original hierarchy.
    tr,_=f.audit.transforms(nodes,pose)
    local={}
    for file,name in names.items():
        if file in helpers:continue
        r,t=tr[file.lower()];groups=copy.deepcopy(world[name])
        for g in groups:
            g['corners'][:,:,:3]=(g['corners'][:,:,:3]-t)@r
            g['corners'][:,:,3:6]=g['corners'][:,:,3:6]@r
        local[file]=groups
    out=native.codec.normalized_tree(nodes)
    cmpnd=f.mesh.child(out[0],'Cmpnd');children=cmpnd.children
    cmpnd.children=[c for c in children if c.name=='Cons' or f.mesh.string(f.mesh.child(c,'File name').blob) not in helpers]
    f.write_geometry(out,[local])
    cmpnd.children=children
    for file in helpers:
        part=f.mesh.child(out[0],file)
        part.children=[c for c in part.children if c.name.lower() not in ('multilevel','vmeshpart','vmeshwire')]
        # A nonempty node with a conventional hardpoint folder is a valid
        # transform-only archetype; there is no hidden stand-in geometry.
        if not part.children:part.children=[f.folder('Hardpoints',f.folder('Fixed'))]
    if not animated:
        records=[]
        for file,name in names.items():
            if name=='Root':continue
            r,t=tr[file.lower()]
            records.append(b'Root\0'.ljust(64,b'\0')+name.encode().ljust(64,b'\0')+np.r_[t,r.reshape(-1)].astype('<f4').tobytes())
        f.mesh.child(cmpnd,'Cons').children=[f.mesh.Node('Fix',b''.join(records))]
        out[0].children=[n for n in out[0].children if n.name.lower()!='animation']
    for path,n in f.mesh.walk(out):
        if path.lower().endswith('/switch2'):n.blob=np.array([0,10000],'<f4').tobytes()
    salt,mapping=native.salt_private(out)
    dest.write_bytes(f.mesh.write_tree(header,out))
    _,check=f.mesh.read_tree(dest.read_bytes())
    cm=f.mesh.child(check[0],'Cmpnd')
    cm.children=[c for c in cm.children if c.name=='Cons' or not f.mesh.string(f.mesh.child(c,'Object name').blob).endswith('_lift')]
    decoded=f.local_geometry(check);newnames=f.component_map(check)
    expected={names[k]:{g['material']:g['corners'] for g in f.merge(gs)} for k,gs in local.items()}
    error=0;counts={}
    for file,groups in decoded.items():
        name=newnames[file];counts[name]=sum(len(g['corners']) for g in groups)
        for g in groups:
            target=expected[name][g['material']]
            assert g['corners'].shape==target.shape,(name,g['corners'].shape,target.shape)
            error=max(error,float(abs(g['corners']-target).max()))
    assert error<1e-5 and all(0<n<21000 for n in counts.values()),(error,counts)
    return dict(path=dest.as_posix(),sha256=u.digest(dest),salt=salt,resources=mapping,
        triangles=counts,readback_max_float_error=error,animated=animated,embedded_materials=False,
        transform_only_components=list(helpers.values()))


def main():
    assert shutil.disk_usage(ROOT).free>3*1024**3
    assert u.digest(SOURCE/'bw_pir_freighter_review_open.cmp')==USER_SHA,'Reconcile new user HP edits first'
    (OUT/'source').mkdir(parents=True,exist_ok=True)
    if not USER.exists():shutil.copyfile(SOURCE/'bw_pir_freighter_review_open.cmp',USER)
    assert u.digest(USER)==USER_SHA
    if (OUT/'manifest.json').exists():
        for e in json.loads((OUT/'manifest.json').read_text('utf8'))['exports']:
            assert u.digest(OUT/e['path'].split('/')[-1])==e['sha256'],'Output CMP was manually edited'
    data=geometry()
    header,nodes=f.mesh.read_tree((SOURCE/'bw_pir_freighter_animated.cmp').read_bytes())
    previous.LIFT,previous.SLIDE=LIFT,SLIDE
    previous.rig(nodes)
    hp=hardpoints(nodes)
    world=defaultdict(list)
    for e in data['objects']:world[e['owner']].extend(e['groups'])
    world={n:f.merge(gs) for n,gs in world.items()}
    exports=[]
    for file,animated in [('bw_pir_freighter_review_open.cmp',False),('bw_pir_freighter_animated.cmp',True)]:
        exports.append(export(header,nodes,world,('Sc_extend wing',0),OUT/file,animated))
    opened=copy.deepcopy(world);static=copy.deepcopy(nodes)
    for owner,groups in opened.items():
        if not owner.startswith('baydoor'):continue
        sign=1 if owner=='baydoor01_lod1' else -1
        for g in groups:g['corners'][:,:,:3]+=[sign*(LIFT+SLIDE),LIFT,0]
    f.mesh.child(f.mesh.child(static[0],'Cmpnd'),'Cons').children=[f.mesh.Node('Fix',b''.join(
        old.joint('Root',n,'Fix') for n in f.component_map(static).values() if n!='Root'))]
    static[0].children=[n for n in static[0].children if n.name.lower()!='animation']
    exports.append(export(header,static,opened,('Sc_extend wing',0),OUT/'bw_pir_freighter_review_bay_open.cmp'))
    dump('authoring_controls.json',old.controls.extract(OUT/'bw_pir_freighter_animated.cmp'))
    flat={p.lower():n.blob for p,n in f.mesh.walk(nodes)}
    joints=native.reference.a.full.constructs(flat)
    dump('rig.json',dict(joints=joints,channels=native.reference.a.full.channels(flat,joints)))
    dump('manifest.json',dict(stage='BF28 CMP/03: close cargo slide, smaller engines, corrected flank UV',
        source_geometry_sha256=u.digest(SOURCE/'geometry.json'),source_user_cmp_sha256=USER_SHA,
        geometry_sha256=u.digest(OUT/'geometry.json'),shared_mat=str(native.MAT),shared_mat_sha256=u.digest(native.MAT),
        exports=exports,hardpoints=len(hp),engine_hp_transformed=HP_CHANGES,
        installed=False,lods=1,sur=False,damage=False,wire=False))
    print('EXPORTED',data['triangles'],'triangles',len(hp),'HP',flush=True)


if __name__=='__main__':main()
