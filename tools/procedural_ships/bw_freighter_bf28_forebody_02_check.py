"""Validate the local forebody boundary and exact preservation of UV06 elsewhere."""
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

import bw_freighter_bf28_forebody_02 as build


def tris(o):
    return np.concatenate([np.asarray(g['corners']) for g in o['groups']])


def boundaries(a):
    edges=Counter()
    directed=Counter()
    for tri in a[:,:,:3]:
        p=[tuple(v) for v in np.round(tri,6)]
        for i in range(3):
            edge=(p[i],p[(i+1)%3]);directed[edge]+=1
            edges[tuple(sorted(edge))]+=1
    assert all(n<=2 for n in edges.values()),'Nonmanifold primary skin'
    assert all(directed[(a,b)]==directed[(b,a)] for (a,b),n in edges.items() if n==2),'Inconsistent winding'
    return [e for e,n in edges.items() if n==1]


def main():
    old=json.loads((build.SOURCE/'geometry.json').read_text('utf8'))
    new=json.loads((build.OUT/'geometry.json').read_text('utf8'))
    lookup={o['name']:o for o in new['objects']}
    keep=[]
    for o in old['objects']:
        if o['name'] in (build.old.HULL,build.old.REAR_CABIN):continue
        assert lookup[o['name']]==o
        keep.append(o['name'])
    assert len(keep)==48
    frame=tris(next(o for o in new['objects'] if o['name'].startswith('Native window frame')))
    feet=np.unique(frame[:,:,:3].reshape(-1,3),axis=0)
    cheeks=tris(lookup['BF28 | Integrated cabin-side troughs'])[:,:,:3]
    frame_contacts=[]
    for point in feet[feet[:,1]<1.40]:
        heights=[]
        for t in cheeks:
            matrix=np.c_[t[1,[0,2]]-t[0,[0,2]],t[2,[0,2]]-t[0,[0,2]]]
            if abs(np.linalg.det(matrix))<1e-8:continue
            a,b=np.linalg.solve(matrix,point[[0,2]]-t[0,[0,2]])
            if a>=-1e-6 and b>=-1e-6 and a+b<=1+1e-6:
                heights.append(t[0,1]+a*(t[1,1]-t[0,1])+b*(t[2,1]-t[0,1]))
        overlap=max(heights)-point[1]
        assert 0<overlap<.03,(point,overlap)
        frame_contacts.append(dict(position=point.tolist(),embed_depth=float(overlap)))
    assert len(frame_contacts)==4
    shell=np.concatenate([tris(o) for o in new['objects'] if o['name'] in (
        'BF28 | Calm nose without rejected steps','BF28 | Integrated cabin-side troughs')])
    boundary=boundaries(shell)
    assert len(boundary)==20 and all(abs(p[2]-build.JOIN)<1e-6 for e in boundary for p in e)
    neck=next(o for o in new['objects'] if o['name']=='BF28 | Cabin rear cover matched to native frame')
    assert not boundaries(tris(neck))
    # Whole source triangles aft of the join keep all attributes verbatim.
    source=tris(next(o for o in old['objects'] if o['name']==build.old.HULL))
    aft=tris(lookup[build.old.HULL])
    expected=source[source[:,:,2].min(axis=1)>=build.JOIN-1e-7]
    assert np.array_equal(aft,expected)
    # Keel's highest point at every old root station is buried in the new hull.
    keel=tris(next(o for o in old['objects'] if o['name'].startswith('Forebody keel')))
    roots=[]
    for z in np.linspace(-16.34,-12.96,31):
        # Sample real face/plane intersections, not only UV-clipped vertices:
        # those include lower bevel points at unrelated intermediate stations.
        section=[]
        for t in keel[:,:,:3]:
            for a,b in zip(t,np.roll(t,-1,axis=0)):
                if abs(a[2]-b[2])>1e-8 and min(a[2],b[2])<=z<=max(a[2],b[2]):
                    section.append(a+(b-a)*(z-a[2])/(b[2]-a[2]))
        ys=np.array(section)[:,1]
        stations=build.NOSE+[(r[0],*r[-1]) for r in build.CHANNEL]+[build.JOIN_SECTION]
        floor=float(np.interp(z,[s[0] for s in stations],[s[-1] for s in stations]))
        assert ys.max()>floor,(z,ys.max(),floor)
        roots.append(dict(z=z,root_top=float(ys.max()),hull_bottom=floor))
    uv=json.loads((build.OUT/'uv_distortion.json').read_text('utf8'))
    assert uv['all_nonzero_uv'] and uv['area_over_4_ratio']==0
    assert (build.SOURCE/'authoring_controls.json').read_bytes()==(build.OUT/'authoring_controls.json').read_bytes()
    r=dict(geometry_sha256=build.digest(build.OUT/'geometry.json'),unchanged_objects=keep,
        native_frame_and_glass_exact=True,existing_materials_uvs_normals_exact=True,
        aft_hull_triangles_exact=len(expected),primary_skin_only_open_at_exact_aft_join=True,
        shared_ring_at_prow_receiver=True,neck_closed_and_consistently_wound=True,
        keel_roots_buried=roots,native_frame_feet_embedded=frame_contacts,
        all_uv_nonzero=True,uv_area_over_4_ratio=0,
        changed_uv_provisional=True,historical_controls_exact=True,rig_not_finalized=True)
    build.mesh.dump(build.OUT/'preservation_check.json',r)
    print(json.dumps(dict(exact_objects=len(keep),aft_triangles=len(expected),open_boundary='twenty edges at aft join only',checks='passed')))


if __name__=='__main__':main()
