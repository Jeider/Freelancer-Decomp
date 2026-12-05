"""Three native LODs, five survivor caps, fresh resources and static HUD wire."""
import copy
import secrets
import struct
from collections import defaultdict
import numpy as np
from scipy.spatial import ConvexHull
import bw_freighter_final as d
import bw_elite_final_build as shared
import rh_concept_b_final_damage as damage
from rh_pir_elite_build import salt_tree

f = d.f


def native_parts(nodes):
    """EngBase enumerates Root and Part*, not arbitrary Cmpnd folders."""
    renamed = {}
    for entry in f.mesh.child(nodes[0], 'Cmpnd').children:
        if entry.name in ('Root', 'Cons') or entry.name.lower().startswith('part'):
            continue
        name = f.mesh.string(f.mesh.child(entry, 'Object name').blob)
        renamed[entry.name] = 'Part_' + name
        entry.name = 'Part_' + name
    return renamed


def local_geometry(nodes, level=0):
    ns = copy.deepcopy(nodes)
    cmpnd = f.mesh.child(ns[0], 'Cmpnd')
    cmpnd.children = [c for c in cmpnd.children if c.name == 'Cons' or
        not f.mesh.string(f.mesh.child(c, 'Object name').blob).endswith('_lift')]
    return f.local_geometry(ns, level)


def world(nodes, level=0):
    names = f.component_map(nodes); tr = d.runtime(nodes)
    return {names[file]: f.base.world(gs, *tr[names[file].lower()]) for file, gs in local_geometry(nodes, level).items()}


def wire_lines():
    lines = defaultdict(list)
    def poly(owner, pts, closed=False):
        if closed: pts = [*pts, pts[0]]
        lines[owner].extend([[a,b] for a,b in zip(pts,pts[1:])])
    # Main side silhouette includes the accepted two humps and cut belly.
    side = [(0,-.7,-17.1),(0,1.0,-11.4),(0,2.38,-9.0),(0,2.55,-4.25),
            (0,5.8,-1.17),(0,5.8,1.7),(0,5.0,2.5),(0,5.0,3.8),(0,5.8,5.0),
            (0,5.8,7.6),(0,3.0,11.85),(0,-2.4,11.85),(0,-4.15,9.0),
            (0,-4.15,7.0),(0,-3.3,6.0),(0,-3.3,4.7),(0,-4.15,4.0),
            (0,-4.15,2.0),(0,-3.3,1.2),(0,-3.3,-.3),(0,-4.15,-1.2),
            (0,-4.15,-2.7),(0,-.9,-6.0)]
    poly('Root', side, True)
    half = [(.15,0,-17.1),(2,0,-11.4),(3.35,0,-8),(3.94,0,-4.49),(3.94,0,8.5),(2.43,0,11.85)]
    poly('Root', [(-x,y,z) for x,y,z in half] + list(reversed(half)), True)
    for z,w,y0,y1 in [(-9,2.7,-1,2.3),(-1,3.7,-4.1,5.8),(7.5,3.6,-4.1,5.8)]:
        poly('Root',[(-w,y0,z),(-w,1,z),(-1.3,y1,z),(1.3,y1,z),(w,1,z),(w,y0,z)],True)
    objects = d.read('input.json')['objects']
    for zone, owner in d.PARTS.items():
        entries = [o for o in objects if d.physical(o['owner']) == owner]
        p = d.points(sum([o['groups'] for o in entries],[]))
        if 'wing' in zone:
            q = p[ConvexHull(p[:,[0,2]]).vertices]; y = float(np.median(p[:,1]))
            poly(owner, [(x,y,z) for x,_,z in q],True)
        else:
            q = p[ConvexHull(p[:,[0,1]]).vertices]; z0,z1 = p[:,2].min(),p[:,2].max()
            poly(owner,[(x,y,z1) for x,y,_ in q],True)
            for x,y,_ in q[::2]:poly(owner,[(x,y,z0),(x,y,z1)])
    return lines


def wire(nodes):
    library = f.mesh.child(nodes[0], 'VMeshLibrary'); tr=d.runtime(nodes); lines=wire_lines(); report={}
    for file,name in f.component_map(nodes).items():
        r,t=tr.get(name.lower(),(np.eye(3),np.zeros(3)))
        pts=np.array(lines.get(name,[]),float).reshape(-1,2,3)
        pts=(pts-t)@np.linalg.inv(r).T
        verts={}
        for p in pts.reshape(-1,3):verts.setdefault(tuple(p.round(5)),len(verts))
        tri=np.zeros((1,3,8));tri[0,:,:3]=[[0,0,0],[.001,0,0],[0,.001,0]];tri[:,:,5]=1
        blob,v=f.mesh.pack([dict(material=d.prototype.u.P,corners=tri,unused=204)])
        extra=np.zeros((len(verts),8),'<f4');extra[:,:3]=list(verts) if verts else np.empty((0,3));extra[:,4]=1
        raw=bytearray(blob);struct.pack_into('<H',raw,14,len(v)+len(extra));raw+=extra.tobytes()
        resource='bf28_wire_'+name+'.vms';library.children.append(f.folder(resource,f.mesh.Node('VMeshData',bytes(raw))))
        ids=[verts[tuple(p.round(5))] for p in pts.reshape(-1,3)]
        payload=struct.pack('<II4H',16,f.mesh.crc(resource),len(v),len(verts),len(ids),len(verts))+np.array(ids,'<u2').tobytes()
        part=f.mesh.child(nodes[0],file);part.children=[n for n in part.children if n.name!='VMeshWire']
        part.children.append(f.folder('VMeshWire',f.mesh.Node('VWireData',payload)))
        report[name]=len(ids)//2
    d.dump('wire.json',report)


def simple(zone, levels, pieces, header):
    salt=secrets.token_hex(6);library=f.folder('VMeshLibrary')
    multi=f.folder('MultiLevel',f.mesh.Node('Switch2',np.array(d.SWITCHES,'<f4').tobytes()))
    resources={};counts=[]
    for i,gs in enumerate(levels):
        name=d.NAME+'_damage_'+zone+'_lod'+str(i)+'_'+salt+'.vms'
        blob,v=f.mesh.pack(f.merge(gs));resources[name]=f.mesh.crc(name)
        library.children.append(f.folder(name,f.mesh.Node('VMeshData',blob)))
        multi.children.append(f.folder('Level'+str(i),f.folder('VMeshPart',f.mesh.Node('VMeshRef',f.fresh_ref(name,blob,v)))))
        counts.append(sum(len(g['corners']) for g in gs))
    root=f.folder('\\',library,multi,f.folder('Hardpoints',f.folder('Fixed',f.folder('DpConnect',
        f.mesh.Node('Position',np.zeros(3,'<f4').tobytes()),f.mesh.Node('Orientation',np.eye(3,dtype='<f4').tobytes())))))
    path=d.ASSETS/(d.NAME+'_dmg_'+zone+'.3db');path.write_bytes(f.mesh.write_tree(header,[root]))
    hulls=[]
    # Hulls per actual connected remnant, partitioned along the fracture.
    for gs in pieces:
        ts=np.concatenate([g['corners'][...,:3] for g in gs]);lo=ts.min((0,1));hi=ts.max((0,1))
        cuts=np.linspace(lo[2]-.001,hi[2]+.001,9)
        hulls+=damage.hull_regions(ts,0,[[(2,a,b)] for a,b in zip(cuts,cuts[1:])])
    blob,lo,hi=damage.sur.encode_surface(hulls)
    path.with_suffix('.sur').write_bytes(b'vers'+struct.pack('<fII',2,0,3)+b'!fxd'+b'exts'+struct.pack('<6f',*lo,*hi)+b'surf'+struct.pack('<I',len(blob))+blob)
    return dict(file=path.name,sha256=f.digest(path),sur_sha256=f.digest(path.with_suffix('.sur')),
                lod_triangles=counts,salt=salt,resources=resources)


def build():
    header,nodes=d.tree(d.OUT/'authoring_animated.cmp');names=f.component_map(nodes);tr=d.runtime(nodes)
    native_parts(nodes)
    levels=[local_geometry(nodes)]
    for objects in d.read('lod_objects.json'):
        parts=defaultdict(list)
        for o in objects:parts[o['owner']]+=d.packed(o['groups'])
        local={}
        for file,name in names.items():
            if name.endswith('_lift'):continue
            r,t=tr[name.lower()];inv=np.linalg.inv(r)
            local[file]=f.base.world(f.merge(parts[name]),inv,-inv@t)
        levels.append(local)
    cmpnd=f.mesh.child(nodes[0],'Cmpnd');children=cmpnd.children
    cmpnd.children=[c for c in children if c.name=='Cons' or not f.mesh.string(f.mesh.child(c,'Object name').blob).endswith('_lift')]
    f.write_geometry(nodes,levels);cmpnd.children=children
    for file,name in names.items():
        if name.endswith('_lift'):continue
        f.mesh.child(f.mesh.child(f.mesh.child(nodes[0],file),'MultiLevel'),'Switch2').blob=np.array(d.SWITCHES,'<f4').tobytes()
    hp=d.hardpoints(nodes);caps=[];damages=d.read('damage_world.json');lods=d.read('damage_lods_world.json');pieces=d.read('damage_pieces.json')
    for zone in d.PARTS:
        h=hp[d.ANCHORS[zone].lower()];r=np.array(h['orientation']);t=np.array(h['position']);inv=np.linalg.inv(r)
        local=[f.base.world(d.packed(gs),inv,-inv@t) for gs in [damages[zone],*lods[zone]]]
        pp=[f.base.world(d.packed(gs),inv,-inv@t) for gs in pieces[zone]]
        caps.append(dict(zone=zone,part=d.PARTS[zone],hardpoint=h['name'],archetype=d.NAME+'_dmg_'+zone+'_cap',**simple(zone,local,pp,header)))
    wire(nodes);salt=secrets.token_hex(6);mapping=salt_tree(nodes,salt)
    path=d.ASSETS/(d.NAME+'.cmp');path.write_bytes(f.mesh.write_tree(header,nodes))
    op=copy.deepcopy(nodes);fix=[]
    for file,name in f.component_map(op).items():
        if name=='Root':continue
        r,t=tr[name.lower()];fix.append(b'Root'.ljust(64,b'\0')+name.encode().ljust(64,b'\0')+np.r_[t,r.ravel()].astype('<f4').tobytes())
    f.mesh.child(f.mesh.child(op[0],'Cmpnd'),'Cons').children=[f.mesh.Node('Fix',b''.join(fix))]
    op[0].children=[n for n in op[0].children if n.name!='Animation']
    rsalt=secrets.token_hex(6);rmap=salt_tree(op,rsalt)
    review=d.OUT/(d.NAME+'_review_open.cmp');review.write_bytes(f.mesh.write_tree(header,op))
    d.dump('build.json',dict(cmp_sha256=f.digest(path),review_sha256=f.digest(review),salt=salt,resources=mapping,
        review_salt=rsalt,review_resources=rmap,damage=caps,hardpoints=len(hp),switches=d.SWITCHES,
        lod_triangles=[sum(len(g['corners']) for gs in lv.values() for g in gs) for lv in levels]))
    print('BUILT',d.read('build.json')['lod_triangles'],flush=True)


if __name__=='__main__':build()
