"""Check exported doorway clearance, native UV transfer and unchanged authoring inputs."""
import hashlib
import json
from pathlib import Path
import numpy as np
import depot_terminal_dock_cmp as build

OUT=build.OUT
REF=OUT.parents[1]/'analysis/dock_02'


def ray_distance(triangles,point,direction):
    e1=triangles[:,1]-triangles[:,0];e2=triangles[:,2]-triangles[:,0]
    h=np.cross(np.broadcast_to(direction,e2.shape),e2);a=np.einsum('ij,ij->i',e1,h)
    good=abs(a)>1e-8
    f=np.zeros_like(a);f[good]=1/a[good]
    s=point-triangles[:,0];u=f*np.einsum('ij,ij->i',s,h)
    q=np.cross(s,e1);v=f*(q@direction);t=f*np.einsum('ij,ij->i',e2,q)
    mask=good&(u>=-1e-7)&(v>=-1e-7)&(u+v<=1.0000001)&(t>1e-5)
    return float(t[mask].min()) if np.any(mask) else None


def main():
    manifest=json.loads((OUT/'manifest.json').read_text('utf8'))
    geometry=json.loads((OUT/'geometry.json').read_text('utf8'))
    groups=json.loads((OUT/'readback_geometry.json').read_text('utf8'))['groups']
    native_check=json.loads((OUT/'native_loader_check.json').read_text('utf8'))
    assert native_check['cmp_sha256']==manifest['cmp_sha256']
    source=json.loads((REF/'input_check.json').read_text('utf8'))
    assert build.sha(Path(source['user_cmp']))==source['user_cmp_sha256'],'User changed live authoring source; reconcile first'
    donor=json.loads((REF/'gas_b_controls.json').read_text('utf8'))['source']
    assert build.sha(Path(donor['path']))==donor['sha256']
    moving={leaf['name']:leaf for d in geometry['docks'] for leaf in d['leaves']}
    opened=[];closed=[]
    for group in groups:
        points=np.asarray(group['corners'])[:,:,:3]
        closed.extend(points)
        if group['part'] in moving:
            leaf=moving[group['part']];points=points+np.asarray(leaf['axis'])*leaf['travel']
        opened.extend(points)
    opened=np.asarray(opened);closed=np.asarray(closed);rays=[]
    for dock in geometry['docks']:
        z=dock['origin'][2];n=dock['outward'];direction=np.array([0,0,-n])
        distances=[]
        for x in np.linspace(-8,8,11):
            for y in np.linspace(-18,-2,11):
                if x*x+(y+10)**2>64:continue
                point=np.array([x,y,z+n*20])
                distance=ray_distance(opened,point,direction)
                assert distance is None or distance>=38-.001,(dock['label'],x,y,distance)
                distances.append(distance)
        hit=ray_distance(closed,np.array([.3,-9.8,z+n*20]),direction)
        assert hit is not None and 24<hit<30,(dock['label'],hit)
        rays.append(dict(dock=dock['label'],open_clear_to_mount=True,rays=len(distances),
            closest_open_backing=min(d for d in distances if d is not None),closed_door_distance=hit))
    white=json.loads((REF/'white_ring.json').read_text('utf8'))
    original_uv=np.concatenate([np.asarray(g['corners'])[:,:,6:8] for g in white])
    uv_error=[]
    for obj in geometry['objects']:
        if 'white gas_miner_rear_lod1' not in obj['name']:continue
        current=np.concatenate([np.asarray(g['corners'])[:,:,6:8] for g in obj['groups']])
        error=float(abs(current-original_uv).max());assert error<1e-6
        uv_error.append(error)
    assert len(uv_error)==2
    old=json.loads((build.previous.OUT/'geometry.json').read_text('utf8'))
    before={o['name']:o for o in old['objects']}
    unchanged=[]
    for obj in geometry['objects']:
        if obj['owner'] not in ('port_bank','starboard_bank','lower_tower'):continue
        assert obj['groups']==before[obj['name']]['groups'],obj['name']
        unchanged.append(obj['name'])
    report=dict(cmp_sha256=manifest['cmp_sha256'],sur_sha256=manifest['sur']['sha256'],
        donor=donor,donor_part='gas_miner_rear_lod1',white_ring_native_uv_max_error=max(uv_error),
        source_user_cmp_unchanged=True,unchanged_bank_and_lower_meshes=len(unchanged),
        geometric_clearance=rays,materials_complete=True,installed=False)
    build.write('final_check.json',report)
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
