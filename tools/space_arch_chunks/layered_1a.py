"""Read the installed 1A, preserve its window and reassign a handful of crest vertices."""
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np
from scipy.ndimage import binary_fill_holes
from scipy.spatial import Delaunay

import inspect_chunk1a as source
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/procedural_asteroids'))
from debris_audit import DATA, native

TOPIC=ROOT/'out/space_arch_chunks'
BASE=TOPIC/'chunk1a/layered'
SOURCE_SHA='7fe499acf807c20f0808c9d6794e13dcff92712d186ff00b7997a3bf1d9aa598'
MAT=DATA/'solar/asteroids_mod/ku_tgk/ast_ku_tgk.mat'
LAYERS=('rock3c.tga','rock_dark.tga','asteroid_rock_01.tga','rock_detail.tga2')


def original():
    if hashlib.sha256(source.SOURCE.read_bytes()).hexdigest()!=SOURCE_SHA:
        raise ValueError('Recheck the installed 1A before using these vertex and face IDs')
    mesh,materials=source.mesh(source.SOURCE)
    corners=mesh[:,:,[0,2,1]]*[1,-1,1]
    vertices,idx=np.unique(corners.reshape(-1,3),axis=0,return_inverse=True)
    faces=idx.reshape(-1,3)
    _,roots=source.read_tree(source.SOURCE.read_bytes())
    blob=next(n.blob for path,n in native.mesh.walk(roots) if path.lower().endswith('/vmeshdata'))
    _,_,parts,indices,fmt,rows=struct.unpack_from('<II4H',blob)
    assert (parts,indices,fmt,rows)==(2,867,274,381)
    uv=mesh[:,:,6:8].copy()
    uv[:,:,1]=1-uv[:,:,1]
    normals=mesh[:,:,[3,5,4]]*[1,-1,1]
    return vertices,faces,uv,normals


def carve(vertices,triangles):
    # Three slivers touch the exterior at one/two edges only. The remaining
    # 286 faces are a coherent toroidal surface with one through window.
    faces=triangles.copy()
    faces[[6,7,159]]=-1
    # Merge short, shallow folds of the crown into existing neighbours.
    # All original coordinates retained below the rim stay bit-identical.
    for i,j in [(55,51),(49,51),(137,143),(32,44),(134,139),(78,75),(19,14),(28,27)]:
        adjacent=(faces==i).any(1)&(faces==j).any(1)
        assert adjacent.sum()==2
        faces[adjacent]=-1
        faces[faces==i]=j

    verts=list(vertices)
    details={}
    def relief(face_id, label, top_left,top_right,foot, controls):
        # Coordinates along and across the native face. Its three edges
        # stay fixed. Only the interior of the face is sculpted.
        ids=[top_left,top_right,foot]
        assert set(ids)==set(faces[face_id])
        orig=vertices[faces[face_id]]
        norm=np.cross(orig[1]-orig[0],orig[2]-orig[0])
        norm/=np.linalg.norm(norm)
        coords=[[0.,0.],[1.,0.],[0.,1.]]
        details[label]=[]
        for across,down,depth in controls:
            left=(1-down)*(1-across)
            right=(1-down)*across
            pos=vertices[top_left]*left+vertices[top_right]*right+vertices[foot]*down
            ids.append(len(verts))
            details[label].append(len(verts))
            coords.append([right,down])
            verts.append(pos+norm*depth)
        patches=np.array(ids)[Delaunay(coords).simplices]
        if ids[1]!=np.roll(faces[face_id],-list(faces[face_id]).index(ids[0]))[1]:
            patches=patches[:,::-1]
        faces[face_id]=-1
        return patches

    ledge=relief(123,'Left overhang',23,42,11,
                 [(.08,.27,2),(.91,.18,3),(.53,.34,-108)])
    broken=relief(132,'Steps over the window',42,61,11,
                  [(.13,.41,3),(.86,.27,79),(.62,.42,-98)])
    slab=relief(92,'Right buttress',69,126,107,
                [(.29,.21,-146),(.42,.24,1),(.51,.78,1)])
    faces=np.vstack([faces[faces[:,0]>=0],ledge,broken,slab])
    used,ids=np.unique(faces.ravel(),return_inverse=True)
    verts=np.array(verts)[used]
    groups={key:np.searchsorted(used,idx).tolist() for key,idx in details.items()}
    for key,ids0 in {'Arch sill':[34,43,47,64,81,97,103,109,114,79,72,73,70],
                     'Window':[61,48,41,68,82,83,86,90,107,99,112,106,115],
                     'Crown':[8,9,13,16,20,25,26,38,44,53,66,69,76,77,92,94,95,110]}.items():
        assert set(ids0)<=set(used)
        groups[key]=np.searchsorted(used,ids0).tolist()
    faces=ids.reshape(-1,3)
    assert len(verts)==144 and len(faces)==288
    assert np.array_equal(vertices.min(0),verts.min(0))
    assert np.array_equal(vertices.max(0),verts.max(0))
    # 74 belongs only to the two non-manifold slivers 6 and 7.
    lower=np.delete(vertices,74,axis=0)
    assert set(map(tuple,lower[lower[:,2]<-355]))<=set(map(tuple,verts))
    return verts,faces,groups


def project(pos, ray):
    ray = np.array(ray) / np.linalg.norm(ray)
    right = np.cross([0, 0, 1.], ray)
    right /= np.linalg.norm(right)
    return pos @ np.array([right, np.cross(ray, right)]).T


def coverage(pts, faces, size):
    # Sample the same 6 km frame at pixel centres, including the open window.
    points = pts * (size / 6000) + size / 2
    pixels = np.zeros((size, size), dtype=bool)
    for triangle in points[faces]:
        x0, y0 = np.maximum(0, np.floor(triangle.min(0)).astype(int))
        x1, y1 = np.minimum(size, np.ceil(triangle.max(0)).astype(int))
        if x0 >= x1 or y0 >= y1:
            continue
        x = np.arange(x0, x1) + .5
        y = np.arange(y0, y1)[:, None] + .5
        sides = []
        for a, b in zip(triangle, triangle[[1, 2, 0]]):
            sides.append((x - a[0]) * (b[1] - a[1]) - (y - a[1]) * (b[0] - a[0]))
        a, b, c = sides
        pixels[y0:y1, x0:x1] |= ((a >= 0) & (b >= 0) & (c >= 0)) | ((a <= 0) & (b <= 0) & (c <= 0))
    return pixels


VIEWS={'angle':(.52,-1,.31),'front':(0,-1,.08),'side':(1,-.03,.14),
        'back':(-.32,1,-.3),'top':(.1,-.06,1),'below':(-.15,.06,-1),
        'left':(-1,-.25,.25),'far':(.8,1,.12)}


def compare(v,ff,model,faces,size=1200,views=VIEWS):
    center=(v.min(0)+v.max(0))/2
    metrics={}
    for name,direction in views.items():
        before=coverage(project(v-center,direction),ff,size)
        after=coverage(project(model-center,direction),faces,size)
        intersection=(before & after).sum()
        union=(before | after).sum()
        metrics[name]=dict(iou=round(float(intersection/union),8),
                           delta_pixels=int(union-intersection))
        if name in ('angle','front','back'):
            old_hole=binary_fill_holes(before)^before
            new_hole=binary_fill_holes(after)^after
            metrics[name].update(original_window=int(old_hole.sum()),window=int(new_hole.sum()),
                                 window_delta=int((old_hole^new_hole).sum()))
    return metrics


def measure(folder):
    data=json.loads((folder/'authoring.json').read_text(encoding='utf-8'))
    report=json.loads((folder/'verification.json').read_text(encoding='utf-8'))
    assert report['blend_sha256']==hashlib.sha256((folder/'space_arch_chunk1a.blend').read_bytes()).hexdigest()
    v,ff,uv,normals=original()
    model=np.array(data['vertices'],dtype='f').astype(float)
    faces=np.array(data['faces'])
    assert len(faces)==report['triangles']
    directions=dict(VIEWS)
    for elevation in (-30,0,30):
        for azimuth in range(0,360,15):
            a,b=np.radians([azimuth,elevation])
            directions[f'az{azimuth}_el{elevation}']=(np.sin(a),-np.cos(a),np.tan(b))
    samples=compare(v,ff,model,faces,1200,directions)
    worst=min(samples,key=lambda k:samples[k]['iou'])
    results=dict(blend_sha256=report['blend_sha256'],source_sha256=report['source_sha256'],
                 resolution=1200,frame_m=6000,minimum_iou=samples[worst]['iou'],
                 worst=worst,samples=samples)
    (folder/'silhouettes.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    print('Lowest IoU',worst,samples[worst])
    for name in ('angle','front','back'):
        print(name,samples[name])


def extract():
    _,roots=native.mesh.read_tree(MAT.read_bytes())
    textures={}
    for key,node in native.mesh.walk(roots):
        path=key.lower().split('/')
        if path[-1]!='mips' or path[-2] not in LAYERS:
            continue
        name=path[-2]
        assert node.blob.startswith(b'DDS ')
        filename=name+'.dds'
        (BASE/filename).write_bytes(node.blob)
        textures[name]=dict(file=filename,sha256=hashlib.sha256(node.blob).hexdigest())
    assert len(textures)==len(LAYERS)
    return textures


def charts(pts,faces,limit):
    tris=pts[faces]
    normals=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
    normals/=np.linalg.norm(normals,axis=1)[:,None]
    pairs={}
    for i,tri in enumerate(faces):
        for a,b in zip(tri,np.roll(tri,1)):
            pairs.setdefault(tuple(sorted([int(a),int(b)])),[]).append(i)
    order=sorted([list(pair) for pair in pairs.values()],key=lambda pair:-normals[pair[0]]@normals[pair[1]])
    parts=[[i] for i in range(len(faces))]
    axes=normals.copy()
    for a,b in order:
        if parts[a] is parts[b]:continue
        attempt=parts[a]+parts[b]
        ns=normals[attempt]
        # Look for a common projection plane with limited stretching.
        direction=ns.mean(axis=0)
        direction/=np.linalg.norm(direction)
        for t in range(10):
            weights=ns@direction
            if weights.min()>=np.cos(np.radians(limit)):
                break
            direction=direction+ns[weights.argmin()]*(.45/(t+1))
            direction/=np.linalg.norm(direction)
        else:
            continue
        uv=project(pts,direction)
        uvtri=uv[faces[attempt]]
        if overlap(uvtri):continue
        for i in attempt:
            parts[i]=attempt
            axes[i]=direction
    groups=[part for i,part in enumerate(parts) if i==min(part)]
    coords=np.zeros((len(faces),3,2))
    for index,group in enumerate(groups):
        # Give each island a separate cell before the final pack in Blender.
        coords[group]=project(pts,axes[group[0]])[faces[group]]/6000 + [index%8,index//8]
    count=sum(len(np.unique(faces[group])) for group in groups)
    return coords,count,groups

def overlap(tri):
    i,j=np.triu_indices(len(tri),1)
    left,right=tri[i],tri[j]
    for reverse in (False,True):
        a,b=(right,left) if reverse else (left,right)
        for i in range(3):
            start=a[:,i]
            edge=a[:,(i+1)%3]-start
            p=b-start[:,None,:]
            side=p[:,:,1]*edge[:,None,0]-p[:,:,0]*edge[:,None,1]
            keep=side.max(1)>1.e-7
            left=left[keep]
            right=right[keep]
            a,b=a[keep],b[keep]
            if not len(a):return False
    return True


def main(folder):
    folder.mkdir(exist_ok=True,parents=True)
    if (folder/'space_arch_chunk1a.blend').exists():
        raise FileExistsError('Keep the controls of the previous model with its .blend')
    BASE.mkdir(parents=True,exist_ok=True)
    v,ff,uv,normals=original()
    model,faces,groups=carve(v,ff)
    metrics=compare(v,ff,model,faces)
    print(metrics,flush=True)
    data=dict(source=str(source.SOURCE),sha256=SOURCE_SHA,mat=str(MAT),textures=extract(),
              original=dict(vertices=v.tolist(),faces=ff.tolist(),uv=uv.tolist(),normals=normals.tolist()),
              vertices=model.tolist(),faces=faces.tolist(),groups=groups,
              views=VIEWS,silhouettes=metrics,uv={})
    for angle in (45,50,55,60,65):
        coords,count,groups=charts(model,faces,angle)
        data['uv'][angle]=coords.tolist()
    (folder/'authoring.json').write_text(json.dumps(data),encoding='utf-8')


if __name__=='__main__':
    if sys.argv[1:2]==['--measure']:
        measure(BASE/sys.argv[2])
    else:
        main(BASE/sys.argv[1])

