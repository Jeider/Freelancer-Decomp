"""B01-inspired lower wings and measured native BW elite keel placement."""
import copy
import json
import shutil
from pathlib import Path
import numpy as np
import bw_elite_b04 as b
import bw_elite_b04_03 as shape

f=b.f
OUT=b.TOPIC/'elite/prototypes/b04_06'
OLD=OUT.parent/'b04_05'
NATIVE=Path('D:/Games/FL_MOD/DATA/ships/border_world/bw_elite/bw_elite.cmp')
ART=b.TOPIC/'concepts/round_01/bw_family_B01_sheet.png'
SHIFT=np.array([0,-.507,-1.1255])


def source_profile():
    _,nodes=f.mesh.read_tree(NATIVE.read_bytes())
    transforms,_=f.audit.transforms(nodes,('Sc_extend wing',0))
    libs={f.mesh.crc(p.split('/')[-2]):f.audit.decode(n.blob) for p,n in f.mesh.walk(nodes) if p.lower().endswith('/vmeshdata')}
    file=next(k for k,v in f.component_map(nodes).items() if v=='Root')
    refs=[n for _,n in f.mesh.walk([f.mesh.child(nodes[0],file)]) if n.name.lower()=='vmeshref']
    r,t=transforms[file.lower()]
    triangles=np.concatenate([g['corners'][...,:3]@r.T+t for g in f.audit.extract(refs[0].blob,libs)])
    points=triangles.reshape(-1,3)
    for target in [[-.497,-1.624,-1.359],[-.497,-1.625,2.162],[-.222,-4.287,-1.337],[-.221,-4.288,.076]]:
        assert np.linalg.norm(points-np.array(target),axis=1).min()<.002
    return triangles


def stand():
    mesh=b.B()
    def ring(y,w,z0,z1,c):
        return np.array([[-w+c,y,z0],[w-c,y,z0],[w,y,z0+c],[w,y,z1-c],
                         [w-c,y,z1],[-w+c,y,z1],[-w,y,z1-c],[-w,y,z0+c]])
    rings=[ring(-.49,.94,-2.263,2.521,.16),ring(-1.624,.65,-1.359,2.162,.12),ring(-4.287,.42,-1.337,.076,.10)]
    for a,c in zip(rings,rings[1:]):
        for i in range(8):
            j=(i+1)%8
            q=shape.orient([a[i],a[j],c[j],c[i]],(a[i]+a[j]+c[i]+c[j])/4-(a.mean(0)+c.mean(0))/2)
            if i in (2,6):shape.face_with_pockets(mesh,q,[[[.15,.13],[.85,.13],[.85,.85],[.15,.85]]],.045,b.P,b.P,b.D)
            else:mesh.face(q,b.P)
    mesh.face(rings[0],b.P,normal=[0,1,0]);mesh.face(rings[-1],b.P,normal=[0,-1,0])
    b.add('Native_profile_positioned_pyramidal_keel',mesh,category='Lower support / native BW profile')


def wings():
    mesh=b.B()
    outline=np.array([[1.05,-1.14],[1.55,-1.55],[4.20,-.20],[4.67,.63],
                      [4.35,.80],[4.40,.47],[3.75,.36],[1.05,.98]])
    top=lambda q:np.c_[q[:,0],-4.39-.065*(q[:,0]-1.05),q[:,1]]
    normal=[.065,1,0]
    vent=np.array([[1.62,-.92],[2.30,-.69],[2.30,.45],[1.62,.62]])
    panel=np.array([[2.53,-.53],[3.99,-.04],[4.19,.28],[3.73,.18],[2.53,.45]])
    loops=b.panel(mesh,outline,top,normal,[vent,panel])
    b.recess(mesh,loops[1],top,normal,.14,b.D,b.D)
    b.recess(mesh,loops[2],top,normal,.035,b.P,b.D)
    for z in np.linspace(-.50,.32,6):
        strip=np.array([[1.70,z],[2.22,z+.035],[2.22,z+.085],[1.70,z+.05]])
        shape.geom.closed_plate(mesh,strip,lambda q:top(q)-np.array([0,.09,0]),normal,.045,b.E)
    outer=top(loops[0]);bottom=outer.copy();bottom[:,1]-=.25
    b.ribbon(mesh,outer,bottom,b.P);mesh.face(bottom,b.P,normal=[0,-1,0])
    for side,label,owner in [(-1,'Port','bw_port_wingX02_lod1'),(1,'Starboard','bw_star_wingX02_lod1')]:
        gs=b.mirror(mesh.groups(),side)
        for g in gs:g['corners'][...,:3]+=SHIFT
        b.add(label+'_B01_upper_wing_inspired_lower_blade',gs,owner,'Lower wings / B01 upper-wing reference')


def main():
    free=shutil.disk_usage(b.ROOT).free;assert free>2*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    native=source_profile()
    data=json.loads((OLD/'geometry.json').read_text(encoding='utf8'))
    manifest=json.loads((OLD/'manifest.json').read_text(encoding='utf8'))
    old=copy.deepcopy(data['objects']);b.OBJECTS.clear();stand();wings()
    changed={'Narrow_truncated_pyramid_keel','Port_short_lower_wing','Starboard_short_lower_wing',
             'Compact_lower_gondola_without_oversized_base','Lower_tapered_exhaust_soft_corner_rim'}
    data['objects']=[o for o in data['objects'] if o['name'] not in changed]
    for o in old:
        if o['name'] in {'Compact_lower_gondola_without_oversized_base','Lower_tapered_exhaust_soft_corner_rim'}:
            o=copy.deepcopy(o)
            for g in o['groups']:
                g['corners']=np.array(g['corners']);g['corners'][...,:3]+=SHIFT
            data['objects'].append(o)
    data['objects'].extend(b.OBJECTS)
    assert [o for o in old if o['name'] not in changed]==[o for o in data['objects'] if o['name'] not in changed and o['name'] not in {n['name'] for n in b.OBJECTS}]
    data['sources'].update({p.as_posix():f.digest(p) for p in [NATIVE,ART,OLD/'geometry.json']})
    world={}
    for o in data['objects']:
        for g in o['groups']:world.setdefault(o['owner'],[]).append(dict(g,corners=np.array(g['corners'])))
    world={n:f.merge(gs) for n,gs in world.items()}
    header,nodes=f.mesh.read_tree(shape.PINNED.read_bytes())
    export=b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_review_open.cmp')
    vertices=np.concatenate([g['corners'][...,:3].reshape(-1,3) for gs in world.values() for g in gs])
    manifest.pop('preservation_checks',None)
    manifest.update(revision='B04/06',stage='static B01 lower-wing and native keel-position prototype',sources=data['sources'],
        export=export,free_disk_before_bytes=free,total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),
        dimensions=np.ptp(vertices,axis=0),authored_changes=['B01 upper wing interpreted on lower pair','Native stand profile and foot position','Lower gondola and nozzle follow foot'],
        upper_body_and_upper_wings_unchanged=True,lower_assembly_translation=SHIFT,
        native_profile_landmarks=dict(top_y=-1.624,top_z=[-1.359,2.162],foot_y=-4.287,foot_z=[-1.337,.076]),
        hardpoints_status='Native prototype references retained, not fitted to new lower assembly')
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest)
    paths=[]
    for tris,color in [(native,'#aaaaaa'),(np.concatenate([np.array(g['corners'])[...,:3] for o in data['objects'] if 'keel' in o['name'].lower() for g in o['groups']]),'#237fd0')]:
        for t in tris:
            points=' '.join(f'{(v[2]+5)*65:.2f},{(3-v[1])*65:.2f}' for v in [*t,t[0]])
            paths.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="0.6"/>')
    (OUT/'native_profile_comparison.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 680"><rect width="720" height="680" fill="white"/>'+''.join(paths)+'<text x="20" y="665">Grey: native bw_elite Root. Blue: new support. Same coordinates.</text></svg>',encoding='utf8')
    print(json.dumps(dict(output=str(OUT),triangles=manifest['total_triangles'])))


if __name__=='__main__':main()
