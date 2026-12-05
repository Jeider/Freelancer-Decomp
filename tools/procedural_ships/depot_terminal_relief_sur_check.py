"""Compare top/bottom SUR contact heights with the unchanged native hull mesh."""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.spatial import ConvexHull
import depot_terminal_outer_sur as build
from depot_terminal_outer_sur_review import surfaces,draw_panel

OUT=build.current.wire.TOPIC/'prototypes/dt16_sur_03'
source=build.source
BODY_OWNERS=('Root','port_bank','starboard_bank')


def surface_heights(triangles,points):
    p=triangles[:,0]
    a=triangles[:,1]-p
    b=triangles[:,2]-p
    determinant=a[:,0]*b[:,2]-a[:,2]*b[:,0]
    keep=abs(determinant)>1e-8
    p,a,b,determinant=p[keep],a[keep],b[keep],determinant[keep]
    top=[];bottom=[]
    for x,z in points:
        u=((x-p[:,0])*b[:,2]-(z-p[:,2])*b[:,0])/determinant
        v=(a[:,0]*(z-p[:,2])-a[:,2]*(x-p[:,0]))/determinant
        inside=(u>=-1e-7)&(v>=-1e-7)&(u+v<=1.0000001)
        y=p[:,1]+u*a[:,1]+v*b[:,1]
        top.append(y[inside].max() if inside.any() else np.nan)
        bottom.append(y[inside].min() if inside.any() else np.nan)
    return np.array(top),np.array(bottom)


def collision_heights(hulls,points):
    upper=[];lower=[]
    for hull in hulls:
        low=np.full(len(points),-np.inf)
        high=np.full(len(points),np.inf)
        valid=np.ones(len(points),bool)
        for nx,ny,nz,d in ConvexHull(hull['points']).equations:
            side=nx*points[:,0]+nz*points[:,1]+d
            if abs(ny)<1e-9:
                valid&=side<.00001
            elif ny>0:
                high=np.minimum(high,-side/ny)
            else:
                low=np.maximum(low,-side/ny)
        valid&=low<=high
        upper.append(np.where(valid,high,-np.inf))
        lower.append(np.where(valid,low,np.inf))
    return np.max(upper,axis=0),np.min(lower,axis=0)


def main():
    manifest=json.loads((OUT/'manifest.json').read_text('utf8'))
    path=Path(manifest['sur']['path'])
    assert source.sha(path)==manifest['sur']['sha256']
    data=json.loads(Path(manifest['geometry']).read_text('utf8'))
    triangles=np.array([[c[:3] for c in tri] for obj in data['objects'] if obj['owner'] in BODY_OWNERS
                        for group in obj['groups'] for tri in group['corners']])
    body_ids={source.mesh.crc(name) for name in BODY_OWNERS}
    current=[h for h in surfaces(path)[source.mesh.crc('Root')] if h['id'] in body_ids]
    previous=[h for h in surfaces(Path(manifest['sur']['previous_path']))[source.mesh.crc('Root')] if h['id'] in body_ids]
    samples=np.array([(x,z) for x in np.linspace(-83.7,83.7,43) for z in np.linspace(-72.3,70.1,39)])
    mesh_top,mesh_bottom=surface_heights(triangles,samples)
    old_top,old_bottom=collision_heights(previous,samples)
    new_top,new_bottom=collision_heights(current,samples)
    measurements=[]
    for label,actual,before,after,sign in [('top',mesh_top,old_top,new_top,1),('bottom',mesh_bottom,old_bottom,new_bottom,-1)]:
        valid=np.isfinite(actual)&np.isfinite(before)&np.isfinite(after)
        old_error=(before[valid]-actual[valid])*sign
        new_error=(after[valid]-actual[valid])*sign
        measurements.append(dict(side=label,samples=int(valid.sum()),
            mean_before=float(abs(old_error).mean()),mean_after=float(abs(new_error).mean()),
            p95_before=float(np.percentile(abs(old_error),95)),p95_after=float(np.percentile(abs(new_error),95)),
            max_outside_before=float(old_error.max()),max_outside_after=float(new_error.max()),
            max_inside_after=float(max(0,-new_error.min()))))
        assert abs(new_error).mean()<abs(old_error).mean()*.3,(label,measurements[-1])
    geometry=json.loads((OUT/'collision_geometry.json').read_text('utf8'))
    relief=[]
    for hull in geometry['hulls']:
        if not hull['label'].startswith('hull relief | '):
            continue
        name=hull['label'].split(' | ',1)[1]
        obj=next(o for o in data['objects'] if o['name']==name)
        points=np.array([c[:3] for g in obj['groups'] for t in g['corners'] for c in t])
        eq=ConvexHull(hull['points']).equations
        error=float(np.max(points@eq[:,:3].T+eq[:,3]))
        assert error<.002,(name,error)
        assert len(hull['points'])==12 and len(hull['faces'])==20
        relief.append(dict(name=name,owner=hull['owner'],triangles=20,max_vertex_outside=max(0,error)))
    assert len(relief)==34
    canvas=Image.new('RGB',(2000,1560),(19,25,32))
    for row,(label,direction) in enumerate([('верх',(.45,1.3,1)),('низ',(.45,-1.3,1))]):
        for column,(hulls,title) in enumerate([(previous,'SUR02'),(current,'SUR03')]):
            panel=draw_panel(hulls,1000,780,direction,np.array([0,-14,0]),275,title+' — '+label,filled=True)
            canvas.paste(panel,(1000*column,780*row))
    canvas.save(OUT/'hull_relief_comparison.png')
    report=dict(cmp_sha256=manifest['cmp_sha256'],sur_sha256=source.sha(path),
                measurements=measurements,relief=relief,top_housings=16,bottom_housings=18,
                isolated_hulls_follow_native_bevels=True,game_launched=False,installed=False)
    build.write(OUT/'hull_relief_check.json',report)
    print(json.dumps(measurements,indent=2))
    print('PASS: 34 separate native-shape housings, 12 vertices / 20 triangles each.')


if __name__=='__main__':main()
