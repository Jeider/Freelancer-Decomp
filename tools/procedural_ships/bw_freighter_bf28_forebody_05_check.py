"""Check retained assembly, fitted native panes and complete new forebody skin."""
import json
from collections import Counter
import numpy as np
import bw_freighter_bf28_forebody_05 as build


def boundary(triangles):
    count=Counter();direction=Counter()
    for t in triangles:
        points=[tuple(p) for p in np.round(t[:,:3],6)]
        for a,b in zip(points,points[1:]+points[:1]):
            count[tuple(sorted((a,b)))]+=1;direction[a,b]+=1
    assert max(count.values())<=2,'Nonmanifold edge'
    assert all(direction[a,b]==direction[b,a] for (a,b),n in count.items() if n==2),'Flipped triangle'
    return [e for e,n in count.items() if n==1]


def main():
    source=json.loads((build.SOURCE/'geometry.json').read_text('utf8'))
    data=json.loads((build.OUT/'geometry.json').read_text('utf8'))
    old={o['name']:o for o in source['objects']};new={o['name']:o for o in data['objects']}
    for name in data['unchanged_objects']:assert old[name]==new[name]
    assert len(data['unchanged_objects'])==46
    a=build.triangles(old[build.HULL]);aft=build.triangles(new[build.HULL])
    assert np.array_equal(a[a[:,:,2].min(axis=1)>=build.JOIN-1e-7],aft)
    skin=np.concatenate([build.triangles(new[name]) for name in (
        'BF28 | Broad flat prow with side bevels','BF28 | Wide cabin terraces and outer chines')])
    edges=boundary(skin)
    assert len(edges)==14 and all(abs(p[2]-build.JOIN)<1e-6 for e in edges for p in e)
    assert not boundary(build.triangles(new['BF28 | Short flat deck behind cabin']))
    assert not boundary(build.triangles(new['BF28 | Short upper prow over lower blade']))
    guide=json.loads((build.OUT/'art_form.json').read_text('utf8'))['objects'][-1]
    guide_tri=build.triangles(guide)
    assert not boundary(guide_tri)
    guide_volume=np.sum(np.einsum('ij,ij->i',guide_tri[:,0,:3],np.cross(guide_tri[:,1,:3],guide_tri[:,2,:3])))/6
    assert guide_volume>0
    fit=json.loads((build.OUT/'cockpit_fit.json').read_text('utf8'))
    scale=np.array(fit['scale']);shift=np.array(fit['translation'])
    checks=[]
    for key in ('frame','glass'):
        native=next(o for o in source['objects'] if o['name'].startswith('Native window '+key))
        fitted=next(o for o in data['objects'] if o['name'].startswith('Fitted Dromedary '+key))
        n=build.triangles(native);f=build.triangles(fitted)
        assert n.shape==f.shape
        assert np.max(np.abs((f[:,:,:3]-shift)/scale-n[:,:,:3]))<1e-12
        assert np.array_equal(n[:,:,6:],f[:,:,6:])
        assert [g['material'] for g in native['groups']]==[g['material'] for g in fitted['groups']]
        checks.append(dict(part=key,triangles=len(f),uv_material_topology_exact=True,only_envelope_transform=True))
    # Every original lower frame corner sits inside the new broad floor.
    f=build.triangles(next(o for o in data['objects'] if o['name'].startswith('Fitted Dromedary frame')))
    points=np.unique(f[:,:,:3].reshape(-1,3),axis=0)
    contacts=[]
    for p in points[points[:,1]<1.08]:
        z=[r[0] for r in build.SECTIONS];y=[r[1][0][1] for r in build.SECTIONS]
        width=[r[1][0][0] for r in build.SECTIONS]
        depth=float(np.interp(p[2],z,y)-p[1]);clearance=float(np.interp(p[2],z,width)-abs(p[0]))
        assert 0<depth<.03 and clearance>.12,(p,depth,clearance)
        contacts.append(dict(point=p.tolist(),embed_depth=depth,side_clearance=clearance))
    assert len(contacts)==4
    uv=json.loads((build.OUT/'uv_distortion.json').read_text('utf8'))
    assert uv['all_nonzero_uv'] and uv['area_over_4_ratio']==0
    assert (build.SOURCE/'authoring_controls.json').read_bytes()==(build.OUT/'authoring_controls.json').read_bytes()
    report=dict(geometry_sha256=build.digest(build.OUT/'geometry.json'),unchanged_objects=46,
        aft_hull_triangles_exact=len(aft),primary_skin_only_open_at_aft_join=True,
        deck_closed_and_consistently_wound=True,native_glazing_frame_fit=checks,
        art_canopy_guide_closed_and_outward=True,
        frame_foot_contacts=contacts,all_uv_nonzero=True,changed_uv_provisional=True,
        historical_controls_exact=True,controls_need_refit_before_game_export=True)
    build.mesh.dump(build.OUT/'preservation_check.json',report)
    print(json.dumps(report))


if __name__=='__main__':main()
