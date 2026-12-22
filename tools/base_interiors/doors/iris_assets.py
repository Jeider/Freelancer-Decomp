"""Audit the assembled aperture, then expose the actual staged LOD for Blender."""
import json
from io import BytesIO
import numpy as np
from PIL import Image
from iris import FILE, FOLDER, LEAVES, NAMES, STRIPS, CENTER, get_parts, sampler, model
from iris_mesh import SKEW, RADIUS
from assets import child, crc, read_tree, optional, text, digest, transform


def check_aperture(parts, motion):
    # A ray in the plane of the iris must meet a solid leaf from the edge
    # of the central hexagon to the original 14.9 m throat. Work on the
    # exported triangles, and merge actual radial intervals from each leaf.
    dirs=np.radians(np.arange(0,360,.5))
    rays=np.column_stack([np.cos(dirs),np.sin(dirs)])
    layers=[]
    outline=[]
    moving=[key for j,leaf in enumerate(LEAVES) for key in (leaf,*STRIPS[j*2:j*2+2])]
    outer=0.
    for key in moving:
        j=NAMES.index(key)
        tris=parts[key]['groups'][0]['corners']
        front=tris[(tris[:,0,5]>.999)&(abs(tris[:,0,2])<1e-6),:,:3]
        pose=motion[0,j]
        loop=transform(tris[:,:,:3],pose)
        layers.append([float(loop[:,:,2].min()),float(loop[:,:,2].max())])
        points=tris[:,:,:3].reshape(-1,3)
        path=points @ motion[:,j,:9].reshape(-1,3,3).transpose(0,2,1) + motion[:,j,None,9:]
        assert np.ptp(path[:,:,2].min(1))<.0002
        outer=max(outer,float(np.linalg.norm(path[:,:,:2]-CENTER[:2],axis=2).max()))
        edges={}
        for face in front:
            for a,b in zip(face,np.roll(face,-1,axis=0)):
                k=tuple(sorted((tuple(a),tuple(b))))
                if k in edges:
                    del edges[k]
                else:
                    edges[k]=(a,b)
        outline.append(np.array(list(edges.values())))
    assert all(a[0]>b[1] for a,b in zip(layers,layers[1:]))
    print('max radius inside 22.13 m',outer,flush=True)
    assert outer<22.13 and layers[0][1]<-28.131 and layers[-1][0]>-29.185
    samples=[]
    for i,pose in enumerate(motion):
        per_leaf=[]
        for j,edges in enumerate(outline):
            projected=transform(edges,pose[NAMES.index(moving[j])])[:,:,:2]-CENTER[:2]
            a,b=projected[:,0],projected[:,1]
            e=b-a
            det=rays[:,0,None]*e[:,1]-rays[:,1,None]*e[:,0]
            det[abs(det)<1e-12]=np.nan
            r=(a[:,0]*e[:,1]-a[:,1]*e[:,0])/det
            u=(a[:,0]*rays[:,1,None]-a[:,1]*rays[:,0,None])/det
            r[(u<0)|(u>1)] = np.nan
            # A full radial line through the centre can miss a leaf.
            lo=np.min(np.where(np.isfinite(r),r,np.inf),axis=1)
            hi=np.max(np.where(np.isfinite(r),r,-np.inf),axis=1)
            lo[hi<0]=np.inf
            per_leaf.append(np.column_stack([lo,hi]))
        bounds=np.stack(per_leaf,axis=1)
        idx=bounds[:,:,0].argsort(axis=1)
        ordered=np.take_along_axis(bounds,idx[:,:,None],axis=1)
        hole=np.clip(ordered[:,0,0],0,14.9)
        reach=ordered[:,0,1].copy()
        for edge in ordered[:,1:,:].transpose(1,0,2):
            overlaps=edge[:,0]<=reach+1e-4
            reach[overlaps]=np.maximum(reach[overlaps],edge[overlaps,1])
        turn=np.arctan2(-pose[0,3],pose[0,0])
        distance=RADIUS*(np.sin(SKEW+turn)-np.sin(SKEW))-.05
        delta=(dirs+turn-np.pi/2+np.pi/6)%(np.pi/3)-np.pi/6
        expected=np.clip(distance/np.cos(delta),0,14.9)
        error=float(abs(expected-hole).max())
        leaks=int(np.sum((reach<14.9)&(hole<14.9)))
        samples.append([float(hole.min()),float(hole.max()),error,leaks])
    stats=np.asarray(samples)
    print('hole radii every 25 frames',stats[::25,:2].round(3).tolist())
    print('max edge error',stats[:,2].max(),'leaks',stats[:,3].sum())
    assert stats[0,1]<.001 and stats[-1,0]>14.89
    assert np.diff(stats[:,0]).min()>-.001
    assert stats[:,2].max()<.004 and not stats[:,3].sum()
    return dict(layers_z=layers,outer_radius_m=outer,angle_step_deg=.5,throat_m=14.9,max_error_m=float(stats[:,2].max()),
                leaks=int(stats[:,3].sum()),radii_m=stats[:,:2].tolist())


def main():
    report=json.loads((FOLDER/'manifest.json').read_text())
    assert digest(FILE)==report['sha256']
    root=read_tree(FILE.read_bytes())[1][0]
    parts={p['name']:p for p in get_parts(root)}
    motion=np.load(FOLDER/'motion.npz')['poses']
    result=check_aperture(parts,motion)
    (FOLDER/'aperture.json').write_text(json.dumps(result,indent=2))
    folder=FOLDER/'textures'
    folder.mkdir(exist_ok=True)
    images={}
    for node in child(root,'Texture library').children:
        file=folder/(node.name.split('.')[0]+'.png')
        Image.open(BytesIO(child(node,'MIPS').blob)).save(file)
        images[node.name.lower()]=file.name
    mats={}
    for m in child(root,'Material library').children[1:]:
        texture=optional(m,'Dt_name')
        mats[crc(m.name)]={'name':m.name,'image':images[text(texture).lower()] if texture else ''}
    with sampler() as run:
        rest=model(run,FILE)[1][-1]
    archive={}
    info={}
    for name,p in parts.items():
        info[name]=dict(materials=[],pose=rest[name].tolist())
        for j,g in enumerate(p['groups']):
            archive[f'{name}_{j}']=g['corners'][:,:,:8]
            info[name]['materials'].append(mats[g['material']])
    np.savez_compressed(FOLDER/'mesh.npz',**archive)
    (FOLDER/'mesh.json').write_text(json.dumps(info,indent=2))


if __name__=='__main__':
    main()
