"""Write and read back an offline seven-part DT16 CMP and coarse SUR."""
import hashlib
import json
import struct
import sys
import uuid
from collections import defaultdict
from pathlib import Path
from itertools import combinations

import numpy as np
from scipy.spatial import ConvexHull
import li_elite as mesh
import style_audit as audit
import full_ship_audit as full
import archive_authoring_controls as controls
from ship_collision_audit import sur_parts, surface

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from train_sur import build as sur
sys.path.insert(0,str(ROOT/'tools/train_sur'))
from train_sur import validate as sur_check

OUT=ROOT/'out/ship_design/depot_terminal/prototypes/dt16_cmp_01'
ASSETS=OUT/'assets'
DATA=Path('D:/Games/FL_MOD/DATA')
PARTS=['Root','port_bank','starboard_bank','front_face','rear_face','upper_tower','lower_tower']
ORIGINS=dict(Root=[0,0,0],port_bank=[-45,0,0],starboard_bank=[45,0,0],
    front_face=[0,-10,61.87712478637695],rear_face=[0,-10,-67.87712478637695],
    upper_tower=[0,8,-51],lower_tower=[0,-19.9,0])


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def write(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,
        default=lambda x:x.tolist() if isinstance(x,np.ndarray) else float(x))+'\n',encoding='utf8')


def folder(name,*children):
    result=mesh.Node(name);result.children=list(children);return result


def textnode(name,value):return mesh.Node(name,value.encode('ascii')+b'\0')


def reference(name,blob,vertices):
    _,_,ng,ni,_,nv=struct.unpack_from('<II4H',blob)
    lo,hi=vertices[:,:3].min(0),vertices[:,:3].max(0);center=(lo+hi)/2
    radius=float(np.linalg.norm(vertices[:,:3]-center,axis=1).max())
    return struct.pack('<II6H10f',60,mesh.crc(name),0,nv,0,ni,0,ng,
        hi[0],lo[0],hi[1],lo[1],hi[2],lo[2],*center,radius)


def build_cmp(data):
    parts={name:defaultdict(list) for name in PARTS}
    for obj in data['objects']:
        for g in obj['groups']:parts[obj['owner']][g['material']].extend(g['corners'])
    libraries=[DATA/'solar/solar_mat_dockable02.mat',DATA/'solar/solar_mat_misc01.mat',DATA/'fx/envmapbasic.mat']
    materials=audit.material_table(libraries)
    used={m for groups in parts.values() for m in groups}
    assert used<=materials.keys(),used-materials.keys()
    assert all(materials[mid]['image'] is not None for mid in used)
    assert all('metal' not in (materials[mid]['name']+' '+materials[mid]['texture']).lower() for mid in used)
    write('material_dependencies.json',dict(libraries=[dict(path=str(p),sha256=sha(p)) for p in libraries],
        materials={mid:{k:v for k,v in materials[mid].items() if k!='image'} for mid in sorted(used)},
        external=True,created_mat=False))
    salt=uuid.uuid4().hex[:12];lib=folder('VMeshLibrary');cmpnd=folder('Cmpnd')
    root=folder('\\',lib,cmpnd);fixed=bytearray();mapping={};stats=[];expected={}
    for index,name in enumerate(PARTS):
        stem='dt16_'+name.lower()+'_'+salt;file=stem+'.3db';vms=stem+'.vms'
        origin=np.asarray(ORIGINS[name],float)
        groups=[]
        for material,ts in sorted(parts[name].items()):
            corners=np.array(ts,float);corners[:,:,:3]-=origin
            groups.append(dict(material=material,unused=0,corners=corners))
        blob,vertices=mesh.pack(groups)
        assert len(vertices)<16384 and sum(len(g['corners']) for g in groups)<4096,name
        lib.children.append(folder(vms,mesh.Node('VMeshData',blob)))
        part=folder(file,folder('MultiLevel',mesh.Node('Switch2',struct.pack('<2f',0,100000)),
            folder('Level0',folder('VMeshPart',mesh.Node('VMeshRef',reference(vms,blob,vertices))))))
        # Root/Part* are the native loader's enumerated compound entries.
        cmpnd.children.append(folder('Root' if index==0 else f'Part{index:04d}',
            textnode('File name',file),textnode('Object name',name),mesh.Node('Index',struct.pack('<I',index))))
        if index:
            fixed+=b'Root'.ljust(64,b'\0')+name.encode().ljust(64,b'\0')
            fixed+=np.array([*origin,*np.eye(3).flatten()],'<f4').tobytes()
        hp=[h for h in data['hardpoints'] if h['owner']==name]
        if hp:
            points=[folder(h['name'],mesh.Node('Position',np.array(h['position'],'<f4').tobytes()),
                mesh.Node('Orientation',np.array(h['orientation'],'<f4').tobytes())) for h in hp]
            part.children.append(folder('Hardpoints',folder('Fixed',*points)))
        root.children.append(part)
        expected[name]=groups;mapping[name]=dict(file=file,mesh=vms,origin=origin.tolist())
        _,_,ng,ni,_,nv=struct.unpack_from('<II4H',blob)
        stats.append(dict(name=name,triangles=ni//3,vertices=nv,indices=ni,materials=ng))
    cmpnd.children.append(folder('Cons',mesh.Node('Fix',bytes(fixed))))
    header=mesh.read_tree((DATA/'solar/dockable/gas_miner_lod.cmp').read_bytes())[0]
    target=ASSETS/'depot_terminal.cmp';target.write_bytes(mesh.write_tree(header,[root]))
    _,nodes=mesh.read_tree(target.read_bytes())
    root2=nodes[0];libs={mesh.crc(n.name):audit.decode(mesh.child(n,'VMeshData').blob) for n in mesh.child(root2,'VMeshLibrary').children}
    flat={p.lower():n.blob for p,n in mesh.walk(nodes)};transforms=full.matrices(full.constructs(flat))
    world=[];errors=[]
    for name in PARTS:
        part=mesh.child(root2,mapping[name]['file'])
        ref=mesh.child(mesh.child(mesh.child(mesh.child(part,'MultiLevel'),'Level0'),'VMeshPart'),'VMeshRef').blob
        groups=audit.extract(ref,libs)
        r,t=transforms.get(name.lower(),(np.eye(3),np.zeros(3)))
        assert np.allclose(t,ORIGINS[name],atol=5e-6) and np.array_equal(r,np.eye(3))
        for a,b in zip(expected[name],groups):
            assert a['material']==b['material'] and np.array_equal(a['corners'].astype('<f4'),b['corners'])
            errors.append(float(np.max(abs(a['corners']-b['corners']))))
            b['corners'][:,:,:3]=b['corners'][:,:,:3]@r.T+t
            world.append(dict(b,part=name))
    hp=controls.extract(target)
    actual={h['name']:h for h in hp['hardpoints']}
    assert len(actual)==36
    for h in data['hardpoints']:
        a=actual[h['name']]['values']
        assert np.allclose(a['Position'],h['position'],atol=5e-6,rtol=0)
        assert np.allclose(np.array(a['Orientation']).reshape(3,3),h['orientation'],atol=1e-6,rtol=0)
    write('authoring_controls.json',hp)
    write('readback_geometry.json',dict(groups=world))
    return dict(cmp=str(target),cmp_sha256=sha(target),salt=salt,resource_mapping=mapping,
        parts=stats,triangles=sum(p['triangles'] for p in stats),lods=1,
        hardpoints=36,receivers=12,readback_float_error=max(errors),
        external_materials=len(used),installed=False,animation=False),world,materials


def coarse_hull(points,hull_id):
    """Eight plan-view support planes extruded vertically, with a 2 cm margin."""
    points=np.asarray(points);xz=points[:,[0,2]]
    angles=np.arange(8)*np.pi/4
    directions=np.c_[np.cos(angles),np.sin(angles)]
    distances=(xz@directions.T).max(0)+.02
    corners=[]
    for i,j in combinations(range(8),2):
        pair=directions[[i,j]]
        if abs(np.linalg.det(pair))<1e-8:continue
        p=np.linalg.solve(pair,distances[[i,j]])
        if np.all(directions@p<=distances+1e-8):corners.append(p)
    polygon=np.unique(np.round(corners,6),axis=0)
    polygon=polygon[ConvexHull(polygon).vertices]
    vertices=[[x,y,z] for y in (points[:,1].min()-.02,points[:,1].max()+.02) for x,z in polygon]
    return sur.make_hull(vertices,hull_id)


def collision(path):
    parts=sur.read_cmp(path);own={}
    for name,part in parts.items():
        # Coarse closed volumes only. Cargo well/pocket concavity is intentionally filled.
        # Divide tall towers to avoid a hull joining their antenna to the entire body.
        count=4 if name=='upper_tower' else (3 if name=='lower_tower' else 1)
        if count==1:
            own[name]=[coarse_hull(part.triangles.reshape(-1,3),mesh.crc(name))]
        else:
            lo,hi=part.triangles[:,:,1].min(),part.triangles[:,:,1].max()
            cuts=np.linspace(lo-.001,hi+.001,count+1)
            own[name]=[]
            for a,b in zip(cuts,cuts[1:]):
                points=[]
                for tri in part.triangles:
                    poly=sur.clip(tri,1,float(a),True)
                    if len(poly):poly=sur.clip(poly,1,float(b),False)
                    points.extend(poly)
                own[name].append(coarse_hull(points,mesh.crc(name)))
    raw=bytearray(b'vers'+struct.pack('<f',2));report=[]
    for name in PARTS:
        hulls=sur.transformed_hulls(name,parts,own)
        blob,lo,hi=sur.encode_surface(hulls)
        raw+=struct.pack('<II',mesh.crc(name),3 if name=='Root' else 2)
        if name=='Root':raw+=b'!fxd'
        raw+=b'exts'+struct.pack('<6f',*lo,*hi)+b'surf'+struct.pack('<I',len(blob))+blob
        report.append(dict(name=name,own_hulls=len(own[name]),surface_hulls=len(hulls),bounds=[lo,hi]))
    target=path.with_suffix('.sur');target.write_bytes(raw)
    for pid,chunks in sur_parts(bytes(raw)):
        assert (b'!fxd' in dict(chunks))==(pid==mesh.crc('Root'))
        surface(dict(chunks)[b'surf'])
    checked=sur_check.validate(target)
    sur.preview('depot_terminal',parts,own,'Root',OUT)
    write('collision.json',dict(sha256=sha(target),parts=report,validation=checked,
        approximation='Convex body/banks/end faces, four upper and three lower tower slabs. Wells intentionally filled.',
        no_equipment_or_shield_envelope=True,receiver_collision_during_capture='Runtime must handle captured cargo as in ge_miner; not implemented here.'))
    return dict(path=str(target),sha256=sha(target),own_hulls=sum(len(h) for h in own.values()),**checked)


def main():
    ASSETS.mkdir(parents=True,exist_ok=True)
    data=json.loads((OUT/'geometry.json').read_text('utf8'))
    source=json.loads((OUT/'source_check.json').read_text('utf8'))
    assert sha(Path(data['source']))==data['source_sha256']
    assert sha(Path(source['working_blend']))==source['working_blend_sha256']
    manifest,world,materials=build_cmp(data)
    manifest['sur']=collision(Path(manifest['cmp']))
    manifest['source']=source
    manifest['missing_uv_repaired']=data['missing_uv_repaired']
    write('manifest.json',manifest)
    write('receiver_hardpoints.json',dict(receivers=data['receivers'],
        convention='Receiver centers, not cargo equipment attachment HpConnect. Local +Y up, +Z into core.',
        numbering='01..06 port, 07..12 starboard; within each bank from front +Z toward rear -Z',
        existing_draft_hardpoints_preserved=24,runtime_implemented=False))
    print(json.dumps(manifest,indent=2),flush=True)


if __name__=='__main__':main()
