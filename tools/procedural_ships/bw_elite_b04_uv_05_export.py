import json,numpy as np
import bw_elite_b04_uv_05 as u
b=u.b;f=u.f;OUT=u.OUT
data=json.loads((OUT/'geometry.json').read_text(encoding='utf8'));manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
b.OBJECTS.clear()
for side in [-1,1]:u.socket(side,True);u.socket(side,False)
for obj in b.OBJECTS:u.map_piece(obj)
data['objects']=[o for o in data['objects'] if 'Upper_slide_surround' not in o['name'] and 'Lower_pivot_cradle' not in o['name']]+b.OBJECTS
world={}
for o in data['objects']:
    if 'Angular_integrated' in o['name'] or 'Octagonal' in o['name']:
        cleaned=[]
        for g in o['groups']:
            a=np.array(g['corners']);a[:,:,:3]=a[:,:,:3].round(5)
            area=np.linalg.norm(np.cross(a[:,1,:3]-a[:,0,:3],a[:,2,:3]-a[:,0,:3]),axis=1)
            a=a[area>1e-9]
            if len(a):cleaned.append(dict(g,corners=a))
        o['groups']=b.fix_tjunctions(cleaned)[0]
    for g in o['groups']:world.setdefault(o['owner'],[]).append(dict(g,corners=np.array(g['corners'])))
world={k:f.merge(v) for k,v in world.items()};header,nodes=f.mesh.read_tree(u.old.shape.PINNED.read_bytes())
manifest.update(total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),
    export=b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_review_open.cmp'),animated_export=u.rig(header,nodes,world))
b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest)
print('EXPORTED',manifest['total_triangles'])
