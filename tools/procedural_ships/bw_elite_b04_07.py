"""Fill the rear half of each lower wing symmetrically; keep B04/06 assembly."""
import copy
import json
import shutil
import numpy as np
import bw_elite_b04 as b
import bw_elite_b04_03 as shape
import bw_elite_b04_06 as previous

f=b.f
OUT=previous.OUT.parent/'b04_07'
OLD=previous.OUT
OWNERS={'bw_port_wingX02_lod1','bw_star_wingX02_lod1'}


def wings():
    mesh=b.B()
    axis=.63
    front=np.array([[1.05,-1.14],[1.55,-1.55],[4.20,-.20],[4.67,axis]])
    back=front[-2::-1].copy();back[:,1]=2*axis-back[:,1]
    outline=np.concatenate([front,back])
    top=lambda q:np.c_[q[:,0],-4.39-.065*(q[:,0]-1.05),q[:,1]]
    normal=[.065,1,0]
    vent=np.array([[1.62,-.92],[2.30,-.69],[2.30,1.95],[1.62,2.18]])
    panel=np.array([[2.53,-.53],[3.99,-.04],[4.35,axis],[3.99,1.30],[2.53,1.79]])
    loops=b.panel(mesh,outline,top,normal,[vent,panel])
    b.recess(mesh,loops[1],top,normal,.14,b.D,b.D)
    b.recess(mesh,loops[2],top,normal,.035,b.P,b.D)
    for z in np.linspace(-.52,1.78,12):
        strip=np.array([[1.70,z-.025],[2.22,z-.025],[2.22,z+.025],[1.70,z+.025]])
        shape.geom.closed_plate(mesh,strip,lambda q:top(q)-np.array([0,.09,0]),normal,.045,b.E)
    outer=top(loops[0]);bottom=outer.copy();bottom[:,1]-=.25
    b.ribbon(mesh,outer,bottom,b.P);mesh.face(bottom,b.P,normal=[0,-1,0])
    for side,label,owner in [(-1,'Port','bw_port_wingX02_lod1'),(1,'Starboard','bw_star_wingX02_lod1')]:
        groups=b.mirror(mesh.groups(),side)
        for g in groups:g['corners'][...,:3]+=previous.SHIFT
        b.add(label+'_symmetric_B01_lower_wing',groups,owner,'Lower wings / symmetric filled B01 form')
    return dict(axis_z=axis+previous.SHIFT[2],outline_xz=outline,
                preserved_forward_outline=front,reflection_verified=bool(np.allclose(back[:,1],2*axis-front[-2::-1,1])))


def main():
    free=shutil.disk_usage(b.ROOT).free;assert free>2*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    data=json.loads((OLD/'geometry.json').read_text(encoding='utf8'))
    manifest=json.loads((OLD/'manifest.json').read_text(encoding='utf8'))
    old=copy.deepcopy(data['objects']);b.OBJECTS.clear();symmetry=wings()
    data['objects']=[o for o in old if o['owner'] not in OWNERS]+b.OBJECTS
    assert [o for o in old if o['owner'] not in OWNERS]==[o for o in data['objects'] if o['owner'] not in OWNERS]
    data['sources'][(OLD/'geometry.json').as_posix()]=f.digest(OLD/'geometry.json')
    world={}
    for o in data['objects']:
        for g in o['groups']:world.setdefault(o['owner'],[]).append(dict(g,corners=np.array(g['corners'])))
    world={n:f.merge(gs) for n,gs in world.items()}
    header,nodes=f.mesh.read_tree(shape.PINNED.read_bytes())
    export=b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_review_open.cmp')
    manifest.update(revision='B04/07',stage='symmetric lower wings; separate proposed motion study',sources=data['sources'],export=export,
        total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),free_disk_before_bytes=free,
        authored_changes=['Rear lower-wing half filled by reflection of forward contour'],symmetry=symmetry,
        all_non_lower_wing_objects_unchanged=True,animation_status='Static CMP; separate Blender motion proposal, not production rig')
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest)
    print(json.dumps(dict(output=str(OUT),triangles=manifest['total_triangles'])))


if __name__=='__main__':main()
