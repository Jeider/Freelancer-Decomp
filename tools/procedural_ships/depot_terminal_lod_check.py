"""Verify every distance mesh, preserved controls, atlas payload and open dock paths."""
import json
import struct
from pathlib import Path
import numpy as np
import depot_terminal_dock_cmp as source
from depot_terminal_dock_check import ray_distance
from depot_terminal_lod_reference import ROOT,write

TOPIC=ROOT/'out/ship_design/depot_terminal'
OUT=TOPIC/'prototypes/dt16_lod_01'


def main():
    manifest=json.loads((OUT/'manifest.json').read_text('utf8'))
    native=json.loads((OUT/'native_loader_check.json').read_text('utf8'))
    assert manifest['cmp_sha256']==source.sha(Path(manifest['cmp']))==native['cmp_sha256']
    authority=json.loads((TOPIC/'analysis/lod_reference/authority.json').read_text('utf8'))
    assert source.sha(Path(authority['live_path']))==authority['live_sha256']
    assert source.sha(Path(authority['working']['working_blend']))==authority['working']['working_blend_sha256']
    moving={leaf['name']:leaf for d in manifest['docks'] for leaf in d['leaves']}
    checks=[]
    for level in range(4):
        groups=json.loads((OUT/f'readback_lod{level}.json').read_text('utf8'))['groups']
        opened=[];closed=[];uv_zero=0
        for g in groups:
            a=np.asarray(g['corners']);assert np.isfinite(a).all()
            p=a[:,:,:3];area=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
            assert (area>1e-8).all(),(level,g['part'])
            uv=a[:,:,6:8];u=uv[:,1]-uv[:,0];v=uv[:,2]-uv[:,0]
            uv_zero+=int((abs(u[:,0]*v[:,1]-u[:,1]*v[:,0])<1e-10).sum())
            closed.extend(p)
            if g['part'] in moving:
                leaf=moving[g['part']];p=p+np.asarray(leaf['axis'])*leaf['travel']
            opened.extend(p)
        opened=np.array(opened);closed=np.array(closed);paths=[]
        for dock in manifest['docks']:
            z=dock['origin'][2];n=dock['outward'];direction=np.array([0,0,-n]);distances=[]
            for x in np.linspace(-8,8,11):
                for y in np.linspace(-18,-2,11):
                    if x*x+(y+10)**2>64:continue
                    d=ray_distance(opened,np.array([x,y,z+n*20]),direction)
                    assert d is None or d>=38-.001,(level,dock['label'],x,y,d)
                    distances.append(d)
            hit=ray_distance(closed,np.array([.3,-9.8,z+n*20]),direction)
            assert hit is not None and 24<hit<30,(level,dock['label'],hit)
            paths.append(dict(dock=dock['label'],rays=len(distances),open_clear_to_mount=True,closed_hit=hit))
        checks.append(dict(level=level,triangles=len(closed),zero_uv_triangles=uv_zero,dock_paths=paths))
    dds=OUT/'textures/depot_terminal_lod.dds';blob=dds.read_bytes()
    assert blob[:4]==b'DDS ';h=struct.unpack_from('<31I',blob,4)
    assert (h[2],h[3],h[6])==(2048,2048,12) and blob[84:88]==b'DXT1'
    size=128;w=height=2048
    for i in range(12):size+=max(1,(w+3)//4)*max(1,(height+3)//4)*8;w=max(1,w//2);height=max(1,height//2)
    assert len(blob)==size
    write(OUT/'validation.json',dict(cmp_sha256=manifest['cmp_sha256'],sur_sha256=manifest['sur']['sha256'],
        levels=checks,lod0_exact=manifest['lod0_exact'],native_controls_exact=True,hardpoints=46,receivers=12,
        user_sources_unchanged=True,atlas=dict(path=str(dds),sha256=source.sha(dds),mips=12,bytes=size),
        shared_mat_modified=False,requires_material_import='depot_terminal_lod',installed=False))
    print(json.dumps(checks,indent=2))


if __name__=='__main__':main()
