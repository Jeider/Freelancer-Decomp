"""Centred TC03. The previous approved pair supplies the joints, HPs and original sectors."""
from pathlib import Path
import hashlib
import json
import math
import struct
import sys
import uuid

import numpy as np

import tradelane_audit as tl
from li_elite import crc
from preview import render
sys.path.insert(0,str(tl.ROOT/'tools/tradelane'))
import physical_model as native
from physical_model import utf, sur
from wireframe import feature_wire

PREVIOUS = tl.OUT.parent/'tc03_01'
OUT = tl.OUT.parent/'tc03_02'
DATA = OUT/'DATA'
MODEL = DATA/native.MODEL
VERTICAL_OUT = OUT.parent/'tc03_vertical_01'
VERTICAL_FILE = 'SOLAR/DOCKABLE/tlr_legal_lod5_vertical.cmp'
QUARTER_TURN = np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
DIST = math.hypot(225,125)
Z = 0.
HULL = 'STADTLS2_128'
GREEN = 'TLR_mat4'
DETAIL = 'STADTL2_256'
GLASS = 'STAWIN2_128'
SOURCE = 'f987b90fa71f531da05e85adbc70b205b34f5726a868980bebb057d4f2e329ab'
SOURCE_SUR = '4c00198f6607a80e735db8defb8829d0bd5eb235de94394f6a6204e4e2217d7f'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def quad_uv(l,t,r,b):
    return [(l,b),(r,b),(r,t),(l,t)]


class Mesh:
    def __init__(self):
        self.groups = {}

    def face(self,points,out,mat,uv):
        # Game XYZ, V down. Preserve the chart when reversing a mirrored face.
        p = np.asarray(points,dtype=float)
        group = self.groups.setdefault(mat,[])
        for k in range(1,len(p)-1):
            ids = [0,k,k+1]
            a,b,c = p[ids]
            normal = np.cross(b-a,c-a)
            assert np.linalg.norm(normal)>1e-6
            normal /= np.linalg.norm(normal)
            if np.dot(normal,out)<0:
                normal *= -1
                ids.reverse()
            assert np.dot(normal,out)>1e-5
            for i in ids:
                group.append(struct.pack('<8f',*p[i],*normal,*uv[i]))

    def blob(self):
        return native.pack(self.groups.values(),[(crc(m),len(v),0xcc) for m,v in self.groups.items()])

    def plate(self,xy,depth,bevel,mat,chart):
        # Small chamfers follow the edge. Side U is physical distance around the piece.
        xy = np.array(xy,dtype=float)
        mid = xy.mean(0)
        inner = xy-(xy-mid)*bevel/np.maximum(np.abs(xy-mid).max(0),.1)
        w = depth-bevel
        for sign in (-1,1):
            end = [(x,y,Z+depth*sign) for x,y in inner]
            self.face(end,[0,0,sign],mat,[chart(x,y) for x,y in inner])
        offset = 0
        for i,p in enumerate(xy):
            j = (i+1)%len(xy)
            q = xy[j]
            length = np.linalg.norm(q-p)
            out = [*((p+q)*.5-mid),0]
            a,b = offset/62,(offset+length)/62
            self.face([(*p,Z-w),(*q,Z-w),(*q,Z+w),(*p,Z+w)],out,mat,quad_uv(a,.3,b,.3+2*w/62))
            if bevel:
                for s in (-1,1):
                    self.face([(*p,Z+s*w),(*q,Z+s*w),(*inner[j],Z+s*depth),(*inner[i],Z+s*depth)],
                              [*out[:2],s],mat,quad_uv(a,.08,b,.08+bevel/55))
            offset += length

    def panel(self,x,y,w,h,depth,height,mat,uv):
        for s in (-1,1):
            xy = [(x-w,y-h),(x+w,y-h),(x+w,y+h),(x-w,y+h)]
            top = [(a,b,Z+s*(depth+height)) for a,b in xy]
            self.face(top,[0,0,s],mat,uv)
            if height:
                for i in range(4):
                    j=(i+1)%4
                    self.face([(*xy[i],Z+s*depth),(*xy[j],Z+s*depth),top[j],top[i]],
                              [xy[i][0]+xy[j][0]-2*x,xy[i][1]+xy[j][1]-2*y,0],HULL,
                              quad_uv(.03,.81,.19,.82))

    def cabin(self,lod):
        # Bowed centre, collars, dark belt and two rows of four lit panes per face.
        bands = [(-10,6.6),(-8,9.3),(-7,10.47),(-6.6,10.47),(-6.4,10.1),
                 (-3.4,10.1),(-3,9.85),(3,9.85),(3.4,10.1),(6.4,10.1),
                 (6.6,10.47),(7,10.47),(8,9.3),(10,6.6)]
        if lod:
            bands = [(-9,7),(-6.4,10),(-3.4,10),(3.4,10),(6.4,10),(9,7)]
        angles = np.radians([-62,-36,-18,0,18,36,62])
        for (y,r),(yy,rr) in zip(bands,bands[1:]):
            middle = abs((y+yy)/2)
            for i,(a,b) in enumerate(zip(angles,angles[1:])):
                mat=HULL
                uv=quad_uv(.04+i*.055,.75,.095+i*.055,.75+(yy-y)/62)
                if i in (0,5):
                    continue
                if middle==0:
                    mat=DETAIL
                    uv=quad_uv(.16+(i-1)*.003,.865,.16+i*.003,.875)
                elif abs(middle-4.9)<.1:
                    mat=GLASS
                    uv=quad_uv((i-1)/4,.605,i/4,.792)
                for side in (-1,1):
                    pts=[(radius*math.sin(t),h,Z+side*radius*math.cos(t))
                         for t,h,radius in [(a,y,r),(b,y,r),(b,yy,rr),(a,yy,rr)]]
                    self.face(pts,[0,0,side],mat,uv)


def body_rows(lod):
    # Dimensions match the approved TC03 scale_03 section drawing.
    rows=[(0,10,7.3),(12,10,7.3),(19,11,7),(37,15,7),(46,16,7),(60,6,5.6),(66,2.4,4)]
    if lod:
        rows=[rows[i] for i in (0,2,4,6)]
    for y,w,d in [(-y,w,d) for y,w,d in rows[:0:-1]]+rows:
        c=min(1.7,w*.34)
        yield np.array([(x,y,Z+z) for x,z in [(-w+c,d),(w-c,d),(w,d-c),(w,c-d),
                              (w-c,-d),(c-w,-d),(-w,c-d),(-w,d-c)]])


def core(lod):
    mesh=Mesh()
    rows=list(body_rows(lod))
    for a,b in zip(rows,rows[1:]):
        for i in range(8):
            j=(i+1)%8
            points=np.array([a[i],a[j],b[j],b[i]])
            x,y,z=points.mean(0)
            mat=HULL
            if i in (0,4):
                mat=DETAIL
                uv=[(.473+py*.0023,.125+px*.0023) for px,py,pz in points]
            else:
                width=np.linalg.norm(a[i]-a[j])
                uv=quad_uv(.054,.46-b[0,1]/80,.054+width/80,.46-a[0,1]/80)
            mesh.face(points,[x,0,z-Z],mat,uv)
    for end,row in [(-1,rows[0]),(1,rows[-1])]:
        mesh.face(row,[0,end,0],HULL,[(.44+x/76,.6+(z-Z)/76) for x,y,z in row])
    rail=[(10,6.3,21.8),(29,8.2,24.1),(46,14.4,29)]
    if lod==2:
        rail=[rail[0],rail[2]]
    lines=[(-y,a,b) for y,a,b in reversed(rail)]+rail
    for side in (-1,1):
        for n,((y,a,b),(yy,aa,bb)) in enumerate(zip(lines,lines[1:])):
            low=y+(3 if y==-46 else 0)
            high=yy-(3 if yy==46 else 0)
            xy=[(side*a,y),(side*b,low),(side*bb,high),(side*aa,yy)]
            mesh.plate(xy,10,.5 if lod==0 else 0,GREEN,
                       lambda x,h:(.32+abs(x)/68, .47-h/68))
    if lod<2:
        mesh.cabin(lod)
    if lod==0:
        for end in (-1,1):
            cover=[(x,end*y) for x,y in [(-4.4,22),(4.4,22),(9.3,39),(3,49),(-3,49),(-9.3,39)]]
            mesh.plate(cover,7.85,.56,DETAIL,lambda x,y:(.57+x*.005,.125+(36-end*y)*.005))
            mesh.panel(0,42*end,5.2,2.2,7.8,.29,DETAIL,quad_uv(.296,.293,.485,.38))
            mesh.panel(0,34.6*end,4.35,2.74,7.8,.26,DETAIL,quad_uv(.16,.865,.173,.874))
            for dy in (-1.6,0,1.6):
                mesh.panel(0,34.6*end+dy,4.05,.48,7.99,.54,HULL,quad_uv(.325,.39,.45,.405))
            for side in (-1,1):
                mesh.panel(17.6*side,42*end,2.04,2.08,9.94,.39,DETAIL,quad_uv(.30,.22,.355,.275))
    return mesh.blob()

def rotor_lods(blob):
    # Keep both the transit aperture and the pad positions. End each sector
    # at the last full hexagon, with a shallow bevel in place of the aerials.
    h,desc,groups=native.triangles(blob)
    assert h[2]==2 and desc[1][0]==crc('TLR_mat1')
    arms=np.frombuffer(b''.join(groups[0]),'<f4').reshape(-1,3,8)
    wings=arms[np.abs(arms[:,:,2]).max(1)<5]
    assert len(wings)==224
    pods=np.frombuffer(b''.join(groups[1]),'<f4').reshape(-1,3,8)
    r=np.linalg.norm(pods[:,:,:2],axis=2)
    body=pods[r.max(1)<230]
    rim=pods[(r>227)&(r<230),:3]
    levels=[]
    for level in range(3):
        cap=Mesh()
        for angle in np.radians([-15,75,165,255]):
            normal=np.array([math.cos(angle),math.sin(angle),0])
            tangent=np.array([-normal[1],normal[0],0])
            points=rim[rim@normal>220]
            keys=np.unique(points.round(2),axis=0,return_index=True)[1]
            points=points[keys]
            assert len(points)==6
            center=points.mean(0)
            rel=points-center
            ids=np.argsort(np.arctan2(rel[:,2],rel@tangent))
            ring=points[ids]
            if level<2:
                bevel=center+rel[ids]*.69+normal*1.12
                for i in range(6):
                    j=(i+1)%6
                    cap.face([ring[i],ring[j],bevel[j],bevel[i]],normal,'TLR_mat1',
                             quad_uv(.33,.32,.49,.375))
                ring=bevel
            cap.face(ring,normal,'TLR_mat1',[(.5+p@tangent/50,.5+p[2]/50) for p in ring-center])
        batches=[[v.tobytes() for v in group.reshape(-1,8)]
                 for group in (arms if level==0 else wings,body)]
        batches[1].extend(cap.groups['TLR_mat1'])
        levels.append(native.pack(batches,desc))
    return levels


def rotor_wire(blob):
    # Keep the existing HUD outline, shorten only its obsolete antenna ends.
    data=bytearray(blob)
    _,_,groups,count,fvf,vertices=struct.unpack_from('<II4H',data)
    assert fvf==0x112
    xyz=np.frombuffer(data,'<f4',vertices*8,16+12*groups+2*count).reshape(-1,8)[:,:3]
    radius=np.linalg.norm(xyz[:,:2],axis=1)
    ends=radius>230
    xyz[ends,:2]*=(229/radius[ends])[:,None]
    return bytes(data)


def put_mesh(lib,name,blob):
    node=utf.Node(name)
    node.children=[utf.Node('VMeshData',blob)]
    lib.children.append(node)


def ref(name,blob):
    h,desc,groups=native.triangles(blob)
    points=native.xyz(groups).reshape(-1,3)
    low=points.min(0)
    high=points.max(0)
    centre=(low+high)*.5
    radius=np.linalg.norm(points-centre,axis=1).max()
    return struct.pack('<II6H10f',60,crc(name),0,h[-1],0,h[3],0,h[2],
                       high[0],low[0],high[1],low[1],high[2],low[2],*centre,radius)




def collision_parts(rotor,vertical=False):
    hulls=[]
    rows=list(body_rows(0))
    for sign in (-1,1):
        ends=np.vstack([row for row in rows if row[0,1]*sign>=37])
        hulls.append(sur.make_hull(ends,crc('Root')))
    # Span the middle with one hull so a ray on y=0 can't miss a shared edge.
    belt=[(x,y,Z+s*10.47) for x in (-21.8,21.8) for y in (-10,10) for s in (-1,1)]
    hulls.append(sur.make_hull(belt,crc('Root')))
    for sign in (-1,1):
        edge=[(x,sign*y,Z+s*d) for y,w,d in [(9.9,21.8,10),(29,24.1,10),
              (43,29,10),(46,14.4,10)] for x in (-w,w) for s in (-1,1)]
        hulls.append(sur.make_hull(edge,crc('Root')))
    if vertical:
        for hull in hulls:
            hull.points=hull.points@QUARTER_TURN.T
    parts={'Root':hulls}
    pieces=native.components(native.xyz(native.triangles(rotor)[2]))
    assert len(pieces)==4
    for name in ('tlr1_lod1','tlr2_lod1'):
        parts[name]=[]
        for piece in pieces:
            parts[name].extend(sur.hulls_for(sur.Part(name,piece,{}),25))
    return parts


def build():
    source=PREVIOUS/'DATA'/native.MODEL
    assert digest(source)==SOURCE and digest(source.with_suffix('.sur'))==SOURCE_SUR
    header,nodes=utf.read_tree(source.read_bytes())
    root=nodes[0]
    lib=utf.child(root,'VMeshLibrary')
    compound=utf.child(root,'Cmpnd')
    previous=json.loads((PREVIOUS/'manifest.json').read_text())
    old_prefix='tlc_'+previous['salt']+'_'
    base=utf.child(root,old_prefix+'core.3db')
    parts={i:utf.child(root,old_prefix+f'tlr{i}_lod1.3db') for i in (1,2)}
    rotors=rotor_lods(utf.child(utf.child(lib,old_prefix+'rotor.lod0-112.vms'),'VMeshData').blob)
    wire=rotor_wire(utf.child(utf.child(lib,old_prefix+'rotor_wire.vms'),'VMeshData').blob)
    # Only the three HPs physically on the old core follow the 30 m shift.
    # HpMount is the emitter reference, already centred through SpConnect.
    for kind in utf.child(base,'Hardpoints').children:
        for hp in kind.children:
            if hp.name=='HpShield01' or kind.name=='Revolute':
                leaf=utf.child(hp,'Position')
                x,y,z=struct.unpack('<3f',leaf.blob)
                leaf.blob=struct.pack('<3f',x,y,z-30)

    # Export new private names, keeping the semantic joint names and all clips.
    salt=uuid.uuid4().hex[:10]
    prefix='tlc_'+salt+'_'
    mapping={}
    lib.children=[]
    for group,levels in [('core',[core(n) for n in range(3)]),('rotor',rotors)]:
        for level,blob in enumerate(levels):
            name=prefix+group+'.lod%d-112.vms'%level
            put_mesh(lib,name,blob)
            mapping[name]=list(struct.unpack_from('<II4H',blob)[2:])
            for part in ([base] if group=='core' else parts.values()):
                ml=utf.child(part,'MultiLevel')
                lod=utf.child(ml,'Level%d'%level)
                utf.child(utf.child(lod,'VMeshPart'),'VMeshRef').blob=ref(name,blob)
                if level==0:
                    vwire=utf.child(utf.child(part,'VMeshWire'),'VWireData')
                    if group=='core':
                        vwire.blob=feature_wire(levels[2],crc(prefix+'core.lod2-112.vms'),42)
                    else:
                        b=bytearray(vwire.blob)
                        struct.pack_into('<I',b,4,crc(prefix+'rotor_wire.vms'))
                        struct.pack_into('<H',b,14,struct.unpack_from('<H',wire,14)[0])
                        vwire.blob=bytes(b)
    put_mesh(lib,prefix+'rotor_wire.vms',wire)
    mapping[prefix+'rotor_wire.vms']='HUD only'
    for entry in compound.children:
        if entry.name=='Cons':
            continue
        file=utf.child(entry,'File name')
        old=file.blob.split(b'\0')[0].decode()
        part=utf.child(root,old)
        part.name=prefix+('core' if part==base else entry.name[5:])+'.3db'
        file.blob=part.name.encode()+b'\0'
        mapping[old]=part.name
        mapping[old.removeprefix(old_prefix)]=part.name
    MODEL.parent.mkdir(parents=True,exist_ok=True)
    dst=native.DataFolder(root=OUT)
    dst.sync_data_file(native.MODEL,utf.write_tree(header,nodes))
    dst.sync_data_file(native.MODEL.replace('.cmp','.sur'),native.encode_parts(collision_parts(rotors[0])))
    return dict(salt=salt,resources=mapping,source=SOURCE,source_sur=SOURCE_SUR,
                cmp=digest(MODEL),sur=digest(MODEL.with_suffix('.sur')))


def turn_core(blob):
    data=bytearray(blob)
    _,_,groups,count,fvf,vertices=struct.unpack_from('<II4H',data)
    assert fvf==0x112
    rows=np.frombuffer(data,'<f4',vertices*8,16+12*groups+count*2).reshape(-1,8)
    rows[:,:3]=rows[:,:3]@QUARTER_TURN.T
    rows[:,3:6]=rows[:,3:6]@QUARTER_TURN.T
    return bytes(data)


def build_vertical():
    # Work from the installed, centred version. Refuse to undo later manual edits.
    source=tl.CURRENT
    original=json.loads((OUT/'manifest.json').read_text())
    assert digest(source)==original['cmp'] and digest(source.with_suffix('.sur'))==original['sur']
    header,nodes=utf.read_tree(source.read_bytes())
    root=nodes[0]
    compound=utf.child(root,'Cmpnd')
    old_prefix='tlc_'+original['salt']+'_'
    salt=uuid.uuid4().hex[:10]
    prefix='tlv_'+salt+'_'
    resources={}
    mesh_ids={}
    meshes={}
    for entry in utf.child(root,'VMeshLibrary').children:
        old=entry.name
        assert old.startswith(old_prefix)
        name=prefix+old.removeprefix(old_prefix)
        entry.name=name
        data=utf.child(entry,'VMeshData')
        if name.startswith(prefix+'core.'):
            data.blob=turn_core(data.blob)
        meshes[name]=data.blob
        mesh_ids[crc(old)]=name
        resources[old]=name
    assert not set(mesh_ids).intersection(crc(name) for name in meshes)

    # Lights and collision pieces on the rotors are in local space. Rotate
    # only the two parent frames, keeping the native spin channels intact.
    rev=utf.child(utf.child(compound,'Cons'),'Rev')
    joints=bytearray(rev.blob)
    assert len(joints)==2*208
    for start in (0,208):
        origin=struct.unpack_from('<3f',joints,start+128)
        basis=np.frombuffer(joints,'<f4',9,start+152).reshape(3,3)
        struct.pack_into('<3f',joints,start+128,*(QUARTER_TURN@origin))
        basis[:]=QUARTER_TURN@basis
    rev.blob=bytes(joints)
    for entry in compound.children:
        if entry.name=='Cons':
            continue
        file=utf.child(entry,'File name')
        old=file.blob.split(b'\0')[0].decode()
        part=utf.child(root,old)
        assert old.startswith(old_prefix)
        part.name=prefix+old.removeprefix(old_prefix)
        resources[old]=part.name
        resources[old.removeprefix(old_prefix)]=part.name
        file.blob=part.name.encode()+b'\0'
        if entry.name=='Root':
            for kind in utf.child(part,'Hardpoints').children:
                for hp in kind.children:
                    pos=utf.child(hp,'Position')
                    pos.blob=struct.pack('<3f',*(QUARTER_TURN@struct.unpack('<3f',pos.blob)))
                    # Preserve ship up on lane, dock and jump approach frames.
                    if hp.name=='HpMount' or kind.name=='Revolute':
                        orient=utf.child(hp,'Orientation')
                        frame=np.frombuffer(orient.blob,'<f4').reshape(3,3)
                        orient.blob=(QUARTER_TURN@frame).astype('<f4').tobytes()
        for level in range(3):
            lod=utf.child(utf.child(part,'MultiLevel'),f'Level{level}')
            reference=utf.child(utf.child(lod,'VMeshPart'),'VMeshRef')
            name=mesh_ids[struct.unpack_from('<I',reference.blob,4)[0]]
            reference.blob=ref(name,meshes[name])
        wire=utf.child(utf.child(part,'VMeshWire'),'VWireData')
        payload=bytearray(wire.blob)
        name=mesh_ids[struct.unpack_from('<I',payload,4)[0]]
        struct.pack_into('<I',payload,4,crc(name))
        wire.blob=bytes(payload)
    rotor=meshes[prefix+'rotor.lod0-112.vms']
    assert native.encode_parts(collision_parts(rotor))==source.with_suffix('.sur').read_bytes()
    dst=native.DataFolder(root=VERTICAL_OUT)
    model=dst.sync_data_file(VERTICAL_FILE,utf.write_tree(header,nodes))
    surface=dst.sync_data_file(VERTICAL_FILE.replace('.cmp','.sur'),
                               native.encode_parts(collision_parts(rotor,vertical=True)))
    return dict(vertical=True,salt=salt,resources=resources,source=original['cmp'],
                source_sur=original['sur'],cmp=digest(model),sur=digest(surface))


def distance_to_core(triangles):
    # Each pivot is outside the projected triangles. Measure to their edges
    # directly: a single convex hull would bridge both waists of the core.
    xy=triangles[:,:,:2]
    points=xy.reshape(-1,2)
    assert np.abs(points[:,0]).max()<DIST
    edges=(np.roll(xy,-1,axis=1)-xy).reshape(-1,2)
    length2=(edges*edges).sum(1)
    distance=DIST
    for side in (-1,1):
        p=points-[side*DIST,0]
        u=(-(p*edges).sum(1)/np.maximum(length2,1e-14)).clip(0,1)
        distance=min(distance,np.linalg.norm(p+u[:,None]*edges,axis=1).min())
    return float(distance)


def inspect(report):
    vertical=report.get('vertical',False)
    target=VERTICAL_OUT if vertical else OUT
    model=target/'DATA'/VERTICAL_FILE if vertical else MODEL
    libs=[tl.src.DATA/f'SOLAR/solar_mat_{n}.mat' for n in ('tlr','misc01','tink')]
    mats=tl.src.material_table(libs)
    defs={k:[dict(name=v['name'],texture=v['texture'])] for k,v in mats.items()}
    tl.audit.DATA=target/'DATA'
    row,scene=tl.audit.read_model(model,{'aliases':{}},defs)
    (target/'audit.json').write_text(json.dumps(row,indent=2))
    assert len(row['hardpoints'])==27
    assert all(r['status']=='resolved' for r in row['reference_headers'])
    assert all(r['base_index_range_valid'] for r in row['wireframes'])
    assert all(mats[g['material']]['image'] for g in scene)
    print(row['warnings'],report['resources'])
    source=MODEL if vertical else PREVIOUS/'DATA'/native.MODEL
    old=dict(native.leaves(utf.read_tree(source.read_bytes())[1]))
    new=dict(native.leaves(utf.read_tree(model.read_bytes())[1]))
    for path,b in old.items():
        if '/Animation/' in path or ('/Cons/' in path and not vertical):
            assert new[path]==b
    if vertical:
        # Compare actual assembled geometry and UVs, not just joint metadata.
        tl.audit.DATA=DATA
        _,horizontal=tl.audit.read_model(MODEL,{'aliases':{}},defs)
        tl.audit.DATA=target/'DATA'
        assert len(horizontal)==len(scene)
        for before,after in zip(horizontal,scene):
            assert before['material']==after['material']
            a,b=before['corners'],after['corners']
            assert np.allclose(a[:,:,:3]@QUARTER_TURN.T,b[:,:,:3],atol=1e-4)
            assert np.allclose(a[:,:,3:6]@QUARTER_TURN.T,b[:,:,3:6],atol=1e-5)
            assert np.array_equal(a[:,:,6:],b[:,:,6:])
    body=[g for g in scene if 'core.3db' in g['part']]
    sweep=0
    limit=DIST
    for path,b in new.items():
        if not path.endswith('/VMeshData'):
            continue
        p=tl.src.decode(b)[0][:,:3]
        if 'core.lod' in path:
            assert np.allclose(p.min(0)+p.max(0),0,atol=.0001)
            tri=native.xyz(native.triangles(b)[2])
            limit=min(limit,distance_to_core(tri@QUARTER_TURN if vertical else tri))
        else:
            sweep=max(sweep,np.linalg.norm(p[:,:2],axis=1).max())
    rotor=next(b for p,b in new.items() if 'rotor.lod0-112.vms/VMeshData' in p)
    parts=collision_parts(rotor,vertical)
    assert native.encode_parts(parts)==model.with_suffix('.sur').read_bytes()
    for name,hulls in parts.items():
        for hull in hulls:
            if name=='Root':
                tri=hull.points[hull.faces]
                limit=min(limit,distance_to_core(tri@QUARTER_TURN if vertical else tri))
            else:
                sweep=max(sweep,np.linalg.norm(hull.points[:,:2],axis=1).max())
    gap=limit-sweep
    assert gap>2.5
    report['core_center']=[0,0,0]
    report['rotor_radius']=float(sweep)
    assert DIST-sweep>1.5
    report.update(gap=float(gap),rotor_gap=float(2*(DIST-sweep)),
                  triangles=[sum(r['indices']//3 for r in row['reference_headers'] if r['lod']==l) for l in range(3)])
    print(report['triangles'],gap)
    (target/'manifest.json').write_text(json.dumps(report,indent=2))
    for name,direction,radius,width,height in [('pair',(0,0,1),545,1860,1010),('oblique',(.48,.25,1),526,1600,970),
            ('centre',(0,0,1),71,456,850),('reverse',(-.55,.29,-1),80,570,850),
            ('side',(1,0,0),88,560,940)]:
        if vertical:
            width,height=height,width
            if name=='side':
                direction=(0,0.999,.045)
        detail=radius<100 and name!='side'
        p=np.array([0,0,Z]) if detail else np.zeros(3)
        size=max(width,height)
        img=render(body if detail else scene,mats,p,radius,direction,size*2,'texture')
        img=img.crop((size-width,size-height,size+width,size+height))
        img.resize((width,height),tl.Image.Resampling.LANCZOS).save(target/(name+'.png'))


def blender_source(directory,vertical=False):
    # Read back the shipped triangles, HP names and local coordinates. No
    # dependency on a second set of mesh parameters in the Blender script.
    target=VERTICAL_OUT if vertical else OUT
    model=target/'DATA'/VERTICAL_FILE if vertical else MODEL
    report=json.loads((target/'manifest.json').read_text())
    assert digest(model)==report['cmp']
    row=json.loads((target/'audit.json').read_text())
    leaves=dict(native.leaves(utf.read_tree(model.read_bytes())[1]))
    meshes={crc(p.split('/')[-2]):b for p,b in leaves.items() if p.endswith('/VMeshData')}
    decoded={k:tl.src.decode(blob) for k,blob in meshes.items()}
    libs=[tl.src.DATA/f'SOLAR/solar_mat_{n}.mat' for n in ('tlr','misc01','tink')]
    mats=tl.src.material_table(libs)
    names={report['resources'][part+'.3db']:part for part in ('tlr1_lod1','tlr2_lod1')}
    names[report['resources']['core.3db']]='Root'
    assets={}
    surfaces=[]
    for path,b in leaves.items():
        if not path.endswith('/VMeshRef'):
            continue
        part=names[path.split('/')[2]]
        lod=int(path.split('/')[-3][-1])
        groups={}
        for g in tl.src.extract(b,decoded):
            mat=mats[g['material']]
            key=mat['name']
            if key not in assets:
                mat['image'].save(directory/(key+'.png'))
                assets[key]=mat['texture']
            groups[key]=g['corners'].tolist()
        surfaces.append(dict(part=part,lod=lod,groups=groups))
        if part=='tlr1_lod1' and lod==0:
            parts=collision_parts(meshes[struct.unpack_from('<I',b,4)[0]],vertical)
    assert native.encode_parts(parts)==model.with_suffix('.sur').read_bytes()
    collision={name:[dict(points=h.points.tolist(),faces=h.faces.tolist()) for h in hulls]
               for name,hulls in parts.items()}
    hpnames={p.split('/')[-2].lower():p.split('/')[-2] for p in leaves if p.endswith('/Position')}
    for hp in row['hardpoints']:
        hp['name']=hpnames[hp['name']]
        hp['part']=names[hp['part']]
    data=dict(manifest=report,meshes=surfaces,materials=assets,joints=row['constructs'],
              hps=row['hardpoints'],tracks=row['channels'],sur=collision)
    (directory/'model.json').write_text(json.dumps(data))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vertical',action='store_true')
    parser.add_argument('--blend',action='store_true')
    args=parser.parse_args()
    if args.blend:
        import tempfile
        import subprocess
        script=Path(__file__).with_name('tradelane_tc03_blender.py').resolve()
        with tempfile.TemporaryDirectory(dir=VERTICAL_OUT if args.vertical else OUT) as directory:
            blender_source(Path(directory),args.vertical)
            subprocess.run([sys.executable,'-B',tl.ROOT/'tools/blender_workspace.py',
                            '--topic','ship_design','--script',script,'--',directory],check=True)
    else:
        inspect(build_vertical() if args.vertical else build())
