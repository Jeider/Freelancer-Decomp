"""Offline DT16 dock export: native sliding joints, readable controls and open SUR."""
import json
import math
import struct
import uuid
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull
import depot_terminal_dt16_cmp as previous
from depot_terminal_dt16_cmp import mesh,audit,full,controls,sur,sur_check,folder,textnode,reference,sha

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/ship_design/depot_terminal/prototypes/dt16_cmp_02'
ASSETS=OUT/'assets'
DATA=previous.DATA


def write(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,
        default=lambda x:x.tolist())+'\n',encoding='utf8')


def export(data):
    origins=dict(previous.ORIGINS)
    moving={leaf['name']:leaf for dock in data['docks'] for leaf in dock['leaves']}
    origins.update({name:leaf['origin'] for name,leaf in moving.items()})
    parts={name:defaultdict(list) for name in origins}
    for obj in data['objects']:
        for g in obj['groups']:parts[obj['owner']][g['material']].extend(g['corners'])
    libraries=[DATA/'solar/solar_mat_dockable02.mat',DATA/'solar/solar_mat_misc01.mat',DATA/'fx/envmapbasic.mat']
    materials=audit.material_table(libraries)
    used={m for groups in parts.values() for m in groups}
    assert used<=materials.keys()
    assert all(materials[mid]['image'] is not None for mid in used)
    assert all('metal' not in (materials[mid]['name']+' '+materials[mid]['texture']).lower() for mid in used)
    write('material_dependencies.json',dict(libraries=[dict(path=str(p),sha256=sha(p)) for p in libraries],
        materials={mid:{k:v for k,v in materials[mid].items() if k!='image'} for mid in sorted(used)},
        external=True,created_mat=False,all_used_materials_and_pixels_resolved=True))
    salt=uuid.uuid4().hex[:12];lib=folder('VMeshLibrary');cmpnd=folder('Cmpnd')
    root=folder('\\',lib,cmpnd);fixed=bytearray();pris=bytearray();mapping={};stats=[];expected={}
    for index,(name,origin) in enumerate(origins.items()):
        stem='dt16_'+name.lower()+'_'+salt;file=stem+'.3db';vms=stem+'.vms'
        origin=np.asarray(origin,float);groups=[]
        for material,tris in sorted(parts[name].items()):
            corners=np.array(tris,float);corners[:,:,:3]-=origin
            native_points=corners[:,:,:3].astype('<f4')
            areas=np.linalg.norm(np.cross(native_points[:,1]-native_points[:,0],native_points[:,2]-native_points[:,0]),axis=1)
            assert np.all(areas>1e-8),(name,'collapsed float32 triangle')
            groups.append(dict(material=material,unused=0,corners=corners))
        blob,vertices=mesh.pack(groups)
        triangles=sum(len(g['corners']) for g in groups)
        assert len(vertices)<16384 and triangles<4096,name
        lib.children.append(folder(vms,mesh.Node('VMeshData',blob)))
        node=folder(file,folder('MultiLevel',mesh.Node('Switch2',struct.pack('<2f',0,100000)),
            folder('Level0',folder('VMeshPart',mesh.Node('VMeshRef',reference(vms,blob,vertices))))))
        cmpnd.children.append(folder('Root' if index==0 else f'Part{index:04d}',
            textnode('File name',file),textnode('Object name',name),mesh.Node('Index',struct.pack('<I',index))))
        prefix=b'Root'.ljust(64,b'\0')+name.encode().ljust(64,b'\0')
        if name in moving:
            leaf=moving[name]
            pris+=prefix+np.array([*origin,0,0,0,*np.eye(3).flatten(),*leaf['axis'],0,leaf['travel']],'<f4').tobytes()
        elif index:fixed+=prefix+np.array([*origin,*np.eye(3).flatten()],'<f4').tobytes()
        hp=[h for h in data['hardpoints'] if h['owner']==name]
        if hp:
            node.children.append(folder('Hardpoints',folder('Fixed',*[
                folder(h['name'],mesh.Node('Position',np.array(h['position'],'<f4').tobytes()),
                    mesh.Node('Orientation',np.array(h['orientation'],'<f4').tobytes())) for h in hp])))
        root.children.append(node)
        expected[name]=groups;mapping[name]=dict(file=file,mesh=vms,origin=origin.tolist())
        _,_,ng,ni,_,nv=struct.unpack_from('<II4H',blob)
        stats.append(dict(name=name,triangles=ni//3,vertices=nv,indices=ni,materials=ng))
    cmpnd.children.append(folder('Cons',mesh.Node('Fix',bytes(fixed)),mesh.Node('Pris',bytes(pris))))
    scripts=[]
    for dock in data['docks']:
        channels=[]
        for i,leaf in enumerate(dock['leaves']):
            channels.append(folder(f'Joint map {i}',textnode('Parent name','Root'),textnode('Child name',leaf['name']),
                folder('Channel',mesh.Node('Header',struct.pack('<IfI',2,-1,1)),
                    mesh.Node('Frames',struct.pack('<4f',0,0,dock['duration'],leaf['travel'])))))
        scripts.append(folder(dock['script'],*channels))
    root.children.append(folder('Animation',folder('Script',*scripts)))
    header=mesh.read_tree((DATA/'solar/dockable/gas_miner_b_lod.cmp').read_bytes())[0]
    target=ASSETS/'depot_terminal.cmp';target.write_bytes(mesh.write_tree(header,[root]))
    _,nodes=mesh.read_tree(target.read_bytes());root2=nodes[0]
    libs={mesh.crc(n.name):audit.decode(mesh.child(n,'VMeshData').blob) for n in mesh.child(root2,'VMeshLibrary').children}
    flat={p.lower():n.blob for p,n in mesh.walk(nodes)};joints=full.constructs(flat);transforms=full.matrices(joints)
    channels=full.channels(flat,joints);assert len(channels)==4
    assert all(c['bound_joint'] and c['native_size_valid'] and c['joint_kind']=='pris' for c in channels)
    world=[];part_geometry={}
    for name in origins:
        part_node=mesh.child(root2,mapping[name]['file'])
        ref=mesh.child(mesh.child(mesh.child(mesh.child(part_node,'MultiLevel'),'Level0'),'VMeshPart'),'VMeshRef').blob
        groups=audit.extract(ref,libs)
        r,t=transforms.get(name.lower(),(np.eye(3),np.zeros(3)))
        assert np.allclose(t,origins[name],atol=5e-6) and np.array_equal(r,np.eye(3))
        for expected_group,group in zip(expected[name],groups):
            assert expected_group['material']==group['material']
            assert np.array_equal(expected_group['corners'].astype('<f4'),group['corners'])
        triangles=np.concatenate([g['corners'][:,:,:3] for g in groups])
        part_geometry[name]=sur.Part(name,triangles,{},None if name=='Root' else 'Root',r,t)
        for group in groups:
            group['corners'][:,:,:3]=group['corners'][:,:,:3]@r.T+t
            world.append(dict(group,part=name))
    hp=controls.extract(target);actual={h['name']:h for h in hp['hardpoints']}
    assert len(actual)==46
    for h in data['hardpoints']:
        a=actual[h['name']]['values']
        assert np.allclose(a['Position'],h['position'],atol=5e-6,rtol=0)
        assert np.allclose(np.array(a['Orientation']).reshape(3,3),h['orientation'],atol=1e-6,rtol=0)
    old=controls.extract(previous.ASSETS/'depot_terminal.cmp')
    for h in old['hardpoints']:assert actual[h['name']]['values']==h['values'],h['name']
    write('authoring_controls.json',hp);write('readback_geometry.json',dict(groups=world))
    write('animation.json',dict(joints=joints,channels=channels,docks=data['docks']))
    result=dict(cmp=str(target),cmp_sha256=sha(target),salt=salt,resource_mapping=mapping,parts=stats,
        triangles=sum(p['triangles'] for p in stats),lods=1,hardpoints=46,receivers=12,
        original_hardpoints_unchanged=36,external_materials=len(used),installed=False,animation=True)
    return result,part_geometry


def clip_plane(poly,normal,bound,greater):
    result=[]
    for a,b in zip(poly,np.roll(poly,-1,axis=0)):
        da,db=a@normal-bound,b@normal-bound
        ia=da>=-1e-8 if greater else da<=1e-8
        ib=db>=-1e-8 if greater else db<=1e-8
        if ia:result.append(a)
        if ia!=ib:result.append(a+(b-a)*da/(da-db))
    return np.asarray(result)


def facade_hull(points,hull_id):
    """Coarse planar supports avoid skinny native triangles in IVP hulls."""
    points=np.asarray(points)
    angles=np.arange(12)*math.pi/6
    normals=np.c_[np.cos(angles),np.sin(angles)]
    distances=np.ceil((points[:,:2]@normals.T).max(0)*100)/100+.015
    corners=[]
    for i,j in combinations(range(12),2):
        pair=normals[[i,j]]
        if abs(np.linalg.det(pair))<1e-6:continue
        p=np.linalg.solve(pair,distances[[i,j]])
        if np.all(normals@p<=distances+1e-7):corners.append(p)
    polygon=np.unique(np.round(corners,5),axis=0)
    polygon=polygon[ConvexHull(polygon).vertices]
    vertices=[[x,y,z] for z in (points[:,2].min()-.015,points[:,2].max()+.015) for x,y in polygon]
    return sur.make_hull(vertices,hull_id)


def collision(parts,docks):
    own={};moving={leaf['name'] for dock in docks for leaf in dock['leaves']}
    for name,p in parts.items():
        if name in ('Root','front_face','rear_face'):
            # Support planes around the twelve-sided opening. Each convex piece
            # remains outside its plane; their union cannot seal the passage.
            own[name]=[]
            center=np.array([0,-10,0])-p.translation
            for angle in np.arange(12)*math.pi/6:
                normal=np.array([math.cos(angle),math.sin(angle),0])
                bound=center@normal+8.9
                points=[]
                for triangle in p.triangles:
                    points.extend(clip_plane(triangle,normal,bound,True))
                own[name].append(facade_hull(points,mesh.crc(name)))
            if name=='Root':
                regions=[[(2,docks[1]['origin'][2]+27,docks[0]['origin'][2]-27)]]
                for hull in sur.hulls_for(p,100,regions):
                    own[name].append(previous.coarse_hull(hull.points,mesh.crc(name)))
        elif name in moving:
            own[name]=[sur.make_hull(p.triangles.reshape(-1,3),mesh.crc(name))]
        else:
            count=4 if name=='upper_tower' else (3 if name=='lower_tower' else 1)
            if count==1:own[name]=[previous.coarse_hull(p.triangles.reshape(-1,3),mesh.crc(name))]
            else:
                lo,hi=p.triangles[:,:,1].min(),p.triangles[:,:,1].max()
                cuts=np.linspace(lo-.001,hi+.001,count+1)
                own[name]=[previous.coarse_hull(h.points,mesh.crc(name)) for h in
                    sur.hulls_for(p,100,[[(1,float(a),float(b))] for a,b in zip(cuts,cuts[1:])])]
    # The static Root must never aggregate the closed moving leaves.
    static={name:p for name,p in parts.items() if name not in moving}
    raw=bytearray(b'vers'+struct.pack('<f',2));report=[]
    for name in parts:
        hulls=own[name] if name in moving else sur.transformed_hulls(name,static,own)
        blob,lo,hi=sur.encode_surface(hulls)
        raw+=struct.pack('<II',mesh.crc(name),3 if name=='Root' else 2)
        if name=='Root':raw+=b'!fxd'
        raw+=b'exts'+struct.pack('<6f',*lo,*hi)+b'surf'+struct.pack('<I',len(blob))+blob
        report.append(dict(name=name,own_hulls=len(own[name]),surface_hulls=len(hulls),bounds=[lo,hi]))
    path=ASSETS/'depot_terminal.sur';path.write_bytes(raw)
    result=sur_check.validate(path,parts,independent_parts=moving)
    # A sampled circular flight corridor, to HpDockMount and two metres beyond.
    root_hulls=sur.transformed_hulls('Root',static,own)
    planes=[ConvexHull(h.points).equations for h in root_hulls]
    for dock in docks:
        z=dock['origin'][2];n=dock['outward']
        points=np.array([[x,y,z+n*d] for x in np.linspace(-8.8,8.8,13) for y in np.linspace(-18.8,-1.2,13)
            if x*x+(y+10)**2<8.8**2 for d in np.linspace(-18,20,45)])
        for plane in planes:
            assert not np.any(np.all(points@plane[:,:3].T+plane[:,3]<-1e-5,axis=1)),dock['label']
    write('collision.json',dict(path=str(path),sha256=sha(path),parts=report,validation=result,
        open_passage_checked=True,static_root_excludes_moving_leaves=True,
        cargo_wells_coarse=True,shield_or_equipment_hulls=False))
    return dict(path=str(path),sha256=sha(path),**result)


def main():
    ASSETS.mkdir(parents=True,exist_ok=True)
    data=json.loads((OUT/'geometry.json').read_text('utf8'))
    source=json.loads((OUT/'source_check.json').read_text('utf8'))
    assert sha(Path(source['working_blend']))==source['working_blend_sha256']
    result,parts=export(data)
    result['sur']=collision(parts,data['docks']);result['source']=source
    result['repairs']=data['repairs'];result['docks']=data['docks']
    write('manifest.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('repairs','resource_mapping','docks')},indent=2))


if __name__=='__main__':main()
