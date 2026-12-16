"""Trace external views through the original Stingray glass with native material culling."""
from collections import Counter
import json

import numpy as np
from bh_freighter_regular import OUT as BASE, REFIT, read

OUT = BASE/'cockpit_01'
VIEWS = {'oblique':(.55,.28,-1), 'opposite':(-.55,.28,-1), 'front':(0,.15,-1),
         'side':(1,.05,0), 'quarter':(1,.17,-.55), 'high':(.5,1,-1), 'low':(.7,-.12,-1)}


def visibility(layer, camera, scale=96):
    # Three depth buffers, with identical projected coordinates for both culling modes.
    height,width = 3*scale,5*scale
    glass,far_glass,old,new = np.full((4,height,width),-np.inf)
    labels = np.zeros((height,width),int)
    face_names = []
    view = np.array(camera)/np.linalg.norm(camera)
    right = np.cross([0,1,0],view)
    right /= np.linalg.norm(right)
    basis = np.stack([right,np.cross(right,view),view],axis=1)
    origin = [0,1.3,-5.27]
    shift = [width/2,height/2,0]
    for obj in layer:
        glazing = obj['owner']=='glass_lod1'
        if not glazing and obj['owner']!='Root':
            continue
        coords = np.array([face for mat,face in obj['triangles']])[:,:,:3]
        if glazing:
            coords += [0,.41,-7.14]
        p = (coords-origin)@basis*scale+shift
        low = np.maximum(0,np.ceil(p.min(1)[:,:2]).astype(int))
        high = np.minimum([width,height],np.ceil(p.max(1)[:,:2]).astype(int))
        for i in np.flatnonzero((high>low).all(1)):
            a,b,c = p[i]
            u,v = b-a,c-a
            det = u[0]*v[1]-u[1]*v[0]
            if abs(det)<1.e-9:
                continue
            mat = obj['triangles'][i][0]
            front = det<0 or mat=='freighter1_2side'
            if not front and not glazing and obj['label']!='LI window frame':
                continue
            x0,y0 = low[i]
            x1,y1 = high[i]
            region = np.s_[y0:y1,x0:x1]
            x = np.arange(x0,x1)-a[0]
            y = np.arange(y0,y1)[:,None]-a[1]
            s = (x*v[1]-y*v[0])/det
            t = (y*u[0]-x*u[1])/det
            inside = (s>=-1.e-9)&(t>=-1.e-9)&(s+t<=1+1.e-9)
            depth = a[2]+s*u[2]+t*v[2]
            if glazing and not front:
                np.maximum(far_glass[region],depth,out=far_glass[region],where=inside)
            if front:
                target = glass[region] if glazing else old[region]
                np.maximum(target,depth,out=target,where=inside)
            if not glazing:
                hit = inside & (depth>new[region])
                new[region][hit] = depth[hit]
                face_names.append(obj['label']+' '+mat)
                labels[region][hit] = len(face_names)
    pane = glass>old
    visible = glass>new
    changed = visible & (new>old+.001)
    groups = Counter(face_names[index-1] for index in labels[changed])
    closed = ~np.isfinite(far_glass)
    return dict(pane=int(pane.sum()), exposed_before=int((pane & closed & ~np.isfinite(old)).sum()),
                exposed_after=int((visible & closed & ~np.isfinite(new)).sum()),
                opposite_pane=int((visible & ~closed & ~np.isfinite(new)).sum()),
                backfaces_visible=int(changed.sum()), materials=groups)


def main():
    report = {}
    for i,layer in enumerate([read(REFIT/'geometry.json')['objects'],read(REFIT/'medium.json')]):
        for view,direction in VIEWS.items():
            entry = visibility(layer,direction)
            print(i,view,entry)
            report[f'LOD{i}_{view}'] = entry
    OUT.mkdir(exist_ok=True)
    (OUT/'visibility.json').write_text(json.dumps(report,indent=2),encoding='utf8')


if __name__=='__main__':
    main()
