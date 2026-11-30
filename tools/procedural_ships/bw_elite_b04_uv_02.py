"""B04 UV/02: part-directed native BW layout, no world-grid atlas crops."""
import copy
import json
import shutil
from collections import defaultdict
import numpy as np
import bw_elite_b04 as b
import bw_elite_b04_03 as shape
import bw_elite_b04_uv_01 as previous

OUT=b.OUT.parent/'b04_uv_02'
OLD=b.OUT.parent/'b04_07'
P,D,E,A,G=previous.P,previous.D,previous.E,previous.A,previous.G
BLACK=b.f.mesh.crc('engine_128')

def project(t,axes):return t[:,axes]

def chart(t,axes,origin,scale):
    return project(t,axes)*np.array(scale)+np.array(origin)

def map_triangle(obj,material,t):
    name=obj['name'].lower();p=t[:,:3];x,y,z=p.T
    n=np.cross(p[1]-p[0],p[2]-p[0]);n/=np.linalg.norm(n)
    axis=int(np.argmax(abs(n)));ax=abs(x)
    c=p.mean(axis=0)
    # Dark, uniform native duct material. Keep it separate from hull paint.
    if material==D:
        uv=np.clip((t[:,6:8]-.12)/.76,0,1)
        return BLACK,np.c_[.035+.025*uv[:,0],.12+.70*uv[:,1]],'dark duct / native engine_128 valley'
    if material==G:return material,t[:,6:8].copy(),'native exhaust grille'
    if material==E:
        # Map the actual long axis of each vane, with the pale native edge strip.
        spans=np.ptp(p,axis=0);along=int(np.argmax(spans));other=[i for i in range(3) if i!=along and i!=axis]
        across=other[0] if other else (along+1)%3
        u=.45+(p[:,along]-np.floor(p[:,along].mean()/3.4)*3.4)*.145
        v=.90+(p[:,across]-p[:,across].mean())*.145
        return P,np.c_[u,v],'continuous pale vane strip'
    if 'wing' in name:
        lower='lower_wing' in name
        if axis==1:
            if lower:
                # Native lower-wing principle: one directional chart across skin,
                # with matching top/bottom orientation and a single orange band.
                uv=np.c_[.035+(z+2.6755)*.155,.015+(4.67-ax)*.145]
            else:
                # Native upper wing uses U along chord, V inward from tip.
                uv=np.c_[.0106+(z+2.98)*.118,.020+(7.10-ax)*.126]
            if material==A:uv[:,0]=.35+(z-z.min())*.018
            return P,uv,'native wing direction / complete panel motifs'
        # Edge chart keeps the painted seam parallel to the blade, not diagonal.
        along=z if axis==0 else ax
        uv=np.c_[.45+along*.13,.93+(y+.2 if not lower else y+4.9)*.13]
        return D,uv,'native dark wing edge strip'
    if 'spear_nose' in name:
        if axis==2:return P,np.c_[.56+x*.14,.90+y*.14],'nose end cap native plate'
        if c[2]<-7.67:
            if axis==1:uv=np.c_[.02+(z+11.8)*.145,.91+x*.080]
            else:uv=np.c_[.02+(z+11.8)*.145,.91+y*.14]
            return P,uv,'native spear longitudinal bottom-atlas strip'
        if axis==1:
            uv=np.c_[.82-x*.095,.5238-(z+7.67)*.165]
        else:uv=np.c_[.015+(z+7.67)*.20,.375+(y+.74)*.145]
        return P,uv,'native forward intake / side service panels'
    if 'pyramidal_keel' in name:
        if axis==0:
            uv=np.c_[.235+(z+1.36)*.125,.125+(-y-1.6)*.185]
        elif axis==1:uv=np.c_[.45+x*.14,.90+z*.09]
        else:uv=np.c_[.46+(-y-1.6)*.14,.90+x*.12]
        return P,uv,'native stand orange stripe and framed service field'
    if 'exhaust' in name:
        # Same aft band phase on upper and lower nacelles; curved shoulders use
        # continuous physical coordinates, never one atlas per small facet.
        zz=z+(1.1255 if 'lower' in name else 0)
        yy=y+(.507 if 'lower' in name else 0)
        if 'lower' in name:yy=yy+4.8
        if axis==2:
            uv=np.c_[.40+x*.12,.90+yy*.055]
            return D,uv,'dark nozzle rim with native pale edge'
        uv=np.c_[.34+(zz-5.70)*.22,.855+(x if axis==1 else yy)*.055]
        return P,uv,'native continuous orange engine collar'
    if 'baydoor' in name:
        uv=np.c_[.45+x*.19,.20+(z-.39)*.22]
        return P,uv,'paired service leaves / continuous roof panels'
    if 'gondola' in name:
        if axis==1:uv=np.c_[.06+(z+4.0)*.15,.40+x*.16]
        elif axis==2:uv=np.c_[.45+x*.14,.85+(y+5.5)*.13]
        else:uv=np.c_[.06+(z+4.0)*.15,.12+(y+5.5)*.16]
        return P,uv,'native lower gondola with transverse orange band'
    if 'crowned_shoulders' in name:
        # The original upper body's side is framed with complete small panels,
        # rather than random pale fragments across each profile facet.
        if axis==0:uv=np.c_[.015+(z+2.58)*.145,.12+(1.35-y)*.145]
        elif axis==1:uv=np.c_[.015+(z+2.58)*.145,.83+(ax-1.25)*.09]
        else:uv=np.c_[.45+(ax-1.25)*.14,.86+y*.10]
        return P,uv,'shoulder service row / continuous crown seam'
    if 'octagonal_upper' in name:
        if axis==1:
            # Roof split at the modeled deck station, not a checkerboard grid.
            if n[1]<0:uv=np.c_[.02+(z+1.45)*.14,.38+x*.14]
            elif c[2]<2.6:uv=np.c_[.45+x*.19,.20+(z-.39)*.22]
            else:uv=np.c_[.245+(z-2.60)*.15,.375+x*.14]
        elif axis==0:uv=np.c_[.015+(z+1.45)*.14,.11+(1.90-y)*.16]
        else:uv=np.c_[.45+x*.13,.85+y*.09]
        return P,uv,'native central roof panels / aft orange band'
    if axis==1:uv=np.c_[.46+x*.13,.86+z*.045]
    elif axis==0:uv=np.c_[.45+z*.13,.90+y*.13]
    else:uv=np.c_[.45+x*.13,.90+y*.13]
    return P,uv,'native continuous peripheral pale strip'

def main():
    assert shutil.disk_usage(b.ROOT).free>2*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    data=json.loads((OLD/'geometry.json').read_text(encoding='utf8'))
    manifest=json.loads((OLD/'manifest.json').read_text(encoding='utf8'))
    native=json.loads((previous.OUT/'geometry.json').read_text(encoding='utf8'))
    data['materials']=native['materials']
    # Read original CMP and retain its largest actual UV triangles as evidence.
    row=json.loads((b.reference.a.OUT/'ships/bw_elite_pir/source.json').read_text(encoding='utf8'))
    row['model']=shape.PINNED.as_posix()
    scene,mats,_=b.reference.a.source.load(row,pose=('Sc_extend wing',0))
    references=[]
    for g in scene:
        ts=np.array(g['corners']);ar=np.linalg.norm(np.cross(ts[:,1,:3]-ts[:,0,:3],ts[:,2,:3]-ts[:,0,:3]),axis=1)
        references.append(dict(part=g['part'],material=mats[g['material']]['name'],largest_native_triangles=ts[np.argsort(ar)[-4:]]))
    b.dump(OUT/'native_uv_reference.json',references)
    audit=[]
    for obj in data['objects']:
        if obj['category'] in ('Immutable original cabin','Native rig helpers'):continue
        groups=defaultdict(list);recipes=defaultdict(int)
        before=copy.deepcopy(obj['groups'])
        for g in before:
            for tri in np.array(g['corners']):
                mid,uv,recipe=map_triangle(obj,g['material'],tri)
                tri[:,6:8]=uv;groups[mid].append(tri);recipes[recipe]+=1
        obj['groups']=[dict(material=m,corners=np.array(ts)) for m,ts in groups.items()]
        audit.append(dict(name=obj['name'],recipes=recipes,triangles=sum(map(len,groups.values()))))
    data['motion']={};data['sources'][(OLD/'geometry.json').as_posix()]=b.f.digest(OLD/'geometry.json')
    world={}
    for obj in data['objects']:
        for g in obj['groups']:world.setdefault(obj['owner'],[]).append(dict(g,corners=np.array(g['corners'])))
    world={n:b.f.merge(gs) for n,gs in world.items()}
    header,nodes=b.f.mesh.read_tree(shape.PINNED.read_bytes())
    export=b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_review_open.cmp')
    manifest.update(revision='B04 UV/02',stage='Native BW elite inspired texture review',sources=data['sources'],export=export,
        total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),
        animation_status='None; static review only',uv_recipes=audit,
        authored_changes=['Native part-directed directional charts','Original wing UV direction and scale','Native orange bands','Dark duct interiors'])
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest)
    print(json.dumps({'out':str(OUT),'triangles':manifest['total_triangles']}))

if __name__=='__main__':main()
