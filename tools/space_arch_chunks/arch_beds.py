"""Layered Arch rocks. All authoring coordinates in metres, Blender Z up."""
from collections import Counter
import json
from pathlib import Path
import numpy as np
import field_shapes  # Load this topic's shapes before the procedural tools extend sys.path.
from bank_1a import split, triangles
from check_tekagi import SOLARS, ROOT, DATA, MODEL, lod_mesh, sha
from ku_tgk_1a import safe, MAT

OUT = ROOT/'out/space_arch_chunks/series/sill'
CHUNKS = ['1b','2a','2b','3a','3b','3c','3d','3e']
ARCH = 'space_arch_asteroid2'
PALACE = 'batch_kusari_palace_structure0'
TEKAGI = 'batch_tekagi_debris_structure0'
NAMES = {k:'space_arch_chunk'+k for k in CHUNKS}
NAMES.update(arch=ARCH, palace=PALACE, tekagi=TEKAGI)
FILES = {k:Path(SOLARS[name]['da_archetype']) for k,name in NAMES.items()}

# Dip, strike, main cross-fracture, then individual benches from keel to crown.
# Bed levels run from 0 to 1. Widths are thousandths of the shorter horizontal axis.
PROFILES = {
    '1b': (16,-23,.63,[(.18,19),(.334,37),(.45,11),(.573,54),(.65,17),(.759,43),(.865,21)]),
    '2a': (-19,21,.34,[(.24,29),(.42,49),(.51,16),(.637,35),(.78,18)]),
    '2b': (27,71,.52,[(.16,16),(.294,45),(.48,21),(.612,49),(.74,30),(.838,15)]),
    '3a': (14,-39,.67,[(.22,18),(.39,39),(.58,47),(.75,20)]),
    '3b': (33,86,.41,[(.29,30),(.405,51),(.61,26),(.77,45)]),
    '3c': (-32,42,.61,[(.25,36),(.44,16),(.54,47),(.72,27)]),
    '3d': (9,-9,.42,[(.26,22),(.47,53),(.61,19),(.736,42)]),
    '3e': (-23,-56,.31,[(.18,22),(.38,49),(.56,16),(.668,36),(.79,17)]),
    'arch': (10,15,.36,[(.15,13),(.295,32),(.39,15),(.536,38),(.652,18),(.762,31),(.835,11)]),
    'palace': (-8,-31,.65,[(.16,17),(.283,28),(.42,13),(.51,32),(.623,15),(.739,36),(.84,13)]),
    'spur': (-14,19,.49,[(.22,15),(.43,36),(.55,14),(.73,34)]),
}


def boundary(faces):
    edges = Counter((i,j) for f in faces for i,j in zip(f,f[1:]+f[:1]))
    assert max(edges.values())==1
    return [(i,j) for i,j in edges if (j,i) not in edges]


def close_arch_foot(points,faces):
    # The old buttress leaves a sloped four-sided socket. Build the rim directly
    # on the opening, going up the slope in two courses with a broken ridge.
    edges = [(i,j) for i,j in boundary(faces) if 450<points[i][0]<840 and points[i][2]>0]
    assert len(edges)==4
    nxt = dict(edges)
    a = min(nxt,key=lambda i:points[i][2]+points[i][1]*.2)
    b = nxt[a]
    c = nxt[b]
    d = nxt[c]
    assert nxt[d]==a
    rim = [a,b,c,d]
    p = np.array([points[i] for i in rim])
    center = p.mean(0)
    normal = np.cross(p[2]-p[0],p[1]-p[3])
    normal /= np.linalg.norm(normal)
    assert normal[2]>.45
    for scale,depth,offset in [(.79,[38,24,16,31],[-6,8,2]),(.51,[39,27,19,32],[-3,1,1]),
                               (.42,[72,55,43,59],[6,-8,4])]:
        inner = list(range(len(points),len(points)+4))
        points.extend(center+(p-center)*scale+np.outer(depth,normal)+offset)
        for i,j in enumerate([1,2,3,0]):
            faces.extend([[rim[j],rim[i],inner[i]],[inner[i],inner[j],rim[j]]])
        rim = inner
    faces.extend([[rim[0],rim[3],rim[2]],[rim[0],rim[2],rim[1]]])
    assert len(boundary(faces))==88


def rock_source(key,groups):
    if key=='arch':
        groups = [g for g in groups if g['part'].startswith('asteroid_')]
    if key=='palace':
        groups = [groups[i] for i in (1,2,4)]
    if key=='spur':
        groups = [groups[7]]
    v = np.concatenate([g['corners'] for g in groups])[:,:,:3]
    if key=='1b':
        v = np.delete(v,[36,66],axis=0)  # two non-manifold remnants on the old hull
    pts,idx = np.unique(v.reshape(-1,3),axis=0,return_inverse=True)
    pts = list(pts[:,[0,2,1]]*[1.,-1.,1.])
    faces = idx.reshape(-1,3).tolist()
    assert len(boundary(faces))==(92 if key in ['arch','palace'] else 0)
    if key=='palace':
        close_arch_foot(pts,faces)
    return np.array(pts),faces


def carve(key,source,topology,lod):
    dip,angle,seam,beds = PROFILES[key]
    a,d = np.deg2rad([angle,dip])
    axes = np.array([[np.cos(a),np.sin(a),0],[-np.sin(a),np.cos(a),0],[0.,0.,1.]])
    frame = np.array([[np.cos(d),0,np.sin(d)],[0.,1.,0.],[-np.sin(d),0,np.cos(d)]])@axes
    local = source @ frame.T
    low = local.min(0)
    size = np.ptp(local,axis=0)
    points = list((local-low)/size)
    faces = [f[:] for f in topology]
    small = key.startswith('3') or key=='spur'
    last = 3 if key=='1b' else 2
    # Leave enough space for a steep return and a broad face between two beds.
    section = [(0.,0.,0.)]
    for i,(h,width) in enumerate(beds):
        if lod and width<23 and not (key=='1b' and lod==1):
            continue
        if lod==last and width<40:
            continue
        amount = width*.001
        left = amount * [.46,1.08,.72,1.12,.41,.76,1.][i]
        right = amount * [.92,.52,1.13,.69,1.,1.15,.59][i]
        if lod<last:
            section.append((h-.026,-.53*left,-.62*right))
        section.append((h,left,right))
        if lod==0 or (key=='1b' and lod==1):
            section.append((h+.033,.94*left,.8*right))
        if lod==0 and width>32:
            section.append((h+.062,.14*left,.29*right))
    section.append((1.,0.,0.))
    for height,_,_ in section[1:-1]:
        faces = split(points,faces,[0.,0.,1.],height)
    joint = np.array([1.,0.,.115])
    offsets = np.array([-.31,-.23,-.19,-.072,-.018,.021,.05,.16,.29,.34,.39])+seam+.055
    if lod==0:
        for x in offsets:
            faces = split(points,faces,joint,x)
        if not small:
            for y in (.16,.64,.78,.825,.91):
                faces = split(points,faces,[0.,1.,0.],y)
    elif lod<last:
        for x in offsets[[1,3,4,6,9]]:
            faces = split(points,faces,joint,x)
    p = np.asarray(points)
    x,y,z = p.T
    s = p @ joint
    heights,west,east = np.array(section).T
    shelf = np.interp(z,heights,west)*(1-x)+np.interp(z,heights,east)*x
    # Terminate individual shelves at cracks. Offset opposite sides differently.
    shelf *= np.interp(s,offsets,[.76,1.13,.62,1.06,.22,.37,1.14,.91,.46,1.06,.81])
    cleft = np.interp(s,offsets,[0,.018,-.012,.013,-.052,-.047,.015,.006,-.013,.018,0])
    rise = np.interp(z,[0,.22,.42,.76,.9,1],[0,.12,.43,1,.71,.12])
    dy = (y-.5)*2*shelf + cleft*rise*(1-y)*[1,.76,.26,.08][lod]
    dx = (x-.5)*1.46*shelf + .33*cleft*rise*(y-.52)
    dz = np.interp(s,offsets,[0,.004,.006,.003,-.008,-.019,-.016,-.016,-.008,-.01,0])
    shift = np.stack([dx,dy,dz*rise],axis=1)*min(size[:2])
    if key in ('arch','palace'):
        # Keep every sample on a cut edge of the station exactly in place.
        fixed = {i for edge in boundary(faces) for i in edge}
        dist = np.full(len(p),1.e6)
        for i,j in boundary(topology):
            seg = (p[j]-p[i])*size
            delta = (p-p[i])*size
            u = np.clip((delta@seg)/(seg@seg),0,1)
            dist = np.minimum(dist,np.linalg.norm(delta-u[:,None]*seg,axis=1))
        shift *= np.clip(dist[:,None]/640,0,1)
        shift[list(fixed)] = 0.
    if key=='spur':
        # The old patch was a rounded stone. Flatten it into a leaning fin
        # along the tear in the main face, with its foot still buried.
        shift *= .8
    pos = (p*size+low+shift) @ frame
    if key not in ('arch','palace'):
        pos = source.min(0)+(pos-pos.min(0))*np.ptp(source,axis=0)/np.ptp(pos,axis=0)
    if key=='spur':
        center = np.array([667.,0.,312.])
        n = np.array([-.756,0,.654])
        side = np.array([.654,0,.756])
        length = (pos-center)@side
        width = pos[:,1].copy()
        height = np.interp(length,[-295,-176,-125,-20,90,160,260],[-48,15,51,65,41,12,-57])
        height -= np.interp(width,[-275,-124,-20,85,236],[61,12,0,9,75])
        pos += np.outer(height-(pos-center)@n*.34,n)
        pos += np.outer(length*.69+.27*width,side)
        pos[:,1] += .26*length+.12*width
    tri = triangles(pos,faces)
    tri = tri.astype(np.int32)
    pos = pos.astype(np.float32)
    assert len(tri)*3<65536
    points = pos[tri].astype(float)
    normals = np.cross(points[:,1]-points[:,0],points[:,2]-points[:,0])
    area = np.linalg.norm(normals,axis=1)
    assert area.min()>0
    up = normals@frame[2]/area
    h = z[tri].mean(1)
    fault = s[tri].mean(1)
    front = y[tri].mean(1)<.55
    # Broad exposed scarps, dusty returns, pale top, narrow iron intrusions.
    slots = np.zeros(len(tri),np.int32)
    slots[(up>.37)&(h>.44)] = 3
    slots[(up<-.33)|(h<.205)|((abs(fault-seam-.055)<.029)&front)] = 1
    for b,w in beds:
        slots[(h>b-.027)&(h<b)&(up<.04)] = 1
        if w>=35 and lod<last:
            start = .24 if b>.65 else .53 if b>.46 else .39
            length = .19 if w>40 else .126
            band = (h>b)&(h<b+.035)&front&(up>-.44)
            slots[band&(fault>start)&(fault<start+length)] = 2
    print(key,lod,len(tri),np.bincount(slots,minlength=4),np.round(np.bincount(slots,area)/area.sum()*100,1),
          'max offset',round(np.linalg.norm(shift,axis=1).max(),1),flush=True)
    return pos,tri,slots


def prepare():
    OUT.mkdir(parents=True,exist_ok=True)
    assert not (OUT/'rocks.blend').exists()
    inputs = {str(rel):sha(safe(DATA/rel).read_bytes()) for rel in FILES.values()}
    for path in [MAT,DATA/MODEL,DATA/'SOLAR/solar_mat_dockable01.mat']:
        inputs[str(path.relative_to(DATA))] = sha(safe(path).read_bytes())
    for rel in FILES.values():
        sur = rel.with_suffix('.sur')
        if (DATA/sur).exists():
            inputs[str(sur)] = sha(safe(DATA/sur).read_bytes())
    meta = dict(inputs=inputs,counts={},originals={})
    data = {}
    for key in [*CHUNKS,'arch','palace','spur']:
        path = DATA/FILES['palace' if key=='spur' else key]
        groups,_,warnings = lod_mesh(path)
        assert not warnings
        v,f = rock_source(key,groups)
        meta['originals'][key] = len(f)
        data[key+'_base'] = v[np.asarray(f)]
        meta['counts'][key] = []
        levels = 4 if key=='1b' else 3 if key not in ['palace','spur'] else 1
        for lod in range(levels):
            pos,tri,slots = carve(key,v,f,lod)
            stem = key+str(lod)
            data[stem+'_p'] = pos
            data[stem+'_f'] = tri
            data[stem+'_s'] = slots
            meta['counts'][key].append(len(tri))
        if key in ['arch','palace']:
            hardware = groups[3:] if key=='arch' else [groups[i] for i in (0,3,5,6,8,9)]
            data[key+'_hardware'] = np.vstack([g['corners'][:,:,[0,2,1]]*[1,-1,1] for g in hardware])
    np.savez_compressed(OUT/'beds.npz',**data)
    meta['beds'] = sha((OUT/'beds.npz').read_bytes())
    (OUT/'sources.json').write_text(json.dumps(meta,indent=2))


if __name__=='__main__':
    prepare()

