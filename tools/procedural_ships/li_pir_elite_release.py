"""DX37/38 06, offline flight geometry and five survivor assemblies."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import numpy as np
from li_pir_elite_dx import (TOPIC, DONOR, MAT, ENV, TAIL, ENGINES, GLASS, DOORS,
                             BACK, FRONT, HINGE, DECK, audit, crc, sha)
from archive_authoring_controls import extract

NAME='li_pir_elite'
SRC=TOPIC/'prototypes/dx37_dx38_06'
WORK=TOPIC/NAME/'release_03'
ASSETS=WORK/'assets'
SHIP=ASSETS/(NAME+'.cmp')
REVIEW=WORK/(NAME+'_review_open.cmp')
SWITCH=(0,180,550,10000)
WINGS=('Li_port_wing_lod1','Li_star_wing_lod1')
DAMAGE=dict(zip((*WINGS,TAIL,*ENGINES),('Portwing','Starboardwing','Spoiler','Engine01','Engine02')))
SLIDES={}
ORIGINS={'Root':np.zeros(3),GLASS:np.zeros(3),TAIL:np.array([0.,1.42,5.325]),
         ENGINES[0]:np.array([0.,.176,6.604]),ENGINES[1]:np.array([0.,-1.328,6.604])}
for side,wing,door in zip((-1,1),WINGS,DOORS):
    ORIGINS[door]=np.array([side*HINGE,DECK,0.])
    ORIGINS[wing]=np.array([side*1.857,-.88,2.5])
    for n in ('_poly','1','2','3'):
        child=wing.replace('wing','wing'+n)
        ORIGINS[child]=ORIGINS[wing]
        if n=='2':
            SLIDES[child]=(wing.replace('wing','wing1'),[side,-.43,.30])
        if n=='3':
            SLIDES[child]=(wing.replace('wing','wing2'),[1.50*side,-.64,.30])


def read(path):
    return json.loads(path.read_text('utf8'))


def save(name,data,indent=None):
    (WORK/name).write_text(json.dumps(data,indent=indent)+'\n',encoding='utf8')


def cap_path(part):
    return ASSETS/(NAME+'_dmg_'+DAMAGE[part].lower()+'.3db')


def physical(part):
    for wing in WINGS:
        if part.startswith(wing.split('_wing')[0]+'_wing'):
            return wing
    return part if part in DAMAGE else 'Root'


def unit(v):
    assert np.linalg.norm(v)>1.e-10
    return v/np.linalg.norm(v)


def triangle(p,uv=None):
    p=np.asarray(p,float)
    normal=unit(np.cross(p[1]-p[0],p[2]-p[0]))
    if uv is None:
        u=unit(p[1]-p[0])
        v=np.cross(normal,u)
        uv=(p-p.mean(0))@np.array([u,v]).T*.125+[.47,.56]
    return np.column_stack([p,[normal]*3,uv])


# Partition along existing edges. The widened forefoot carries the shield
# on Root. The entire trailing blade, flutes and upper wing share one owner.
def owner(part,label,p):
    z=p[:,2].min()
    y=p[:,1].min()
    if label=='Fin' and p[:,2].max()<=4.162:
        return 'Root'
    if label=='Shoulder flutes':
        return TAIL
    if label=='Airframe' and ((z>=3.988 and y>=1.64) or
            (z>=5.324 and y>=-.208 and p[:,2].max()>=6.60)):
        return TAIL
    if label=='Fixed root':
        n=unit(np.cross(p[1]-p[0],p[2]-p[0]))
        if n[1]>.62:
            return part.replace('wing1','wing')
        if n[1]<-.62:
            return part.replace('wing1','wing_poly')
    return part


def intact(data):
    groups=defaultdict(list)
    for o in data['objects']:
        label=o['label']
        for mat,points in o['faces']:
            p=np.array(points)
            part=owner(o['part'],label,p[:,:3])
            if part==TAIL and label=='Airframe':
                key=(part,'Aft casing')
            elif part=='Root' and label=='Fin':
                key=(part,'Shield seat')
            else:
                key=(part,label)
            for i in range(1,len(p)-1):
                t=p[[0,i,i+1]]
                if t.shape[1]==8:
                    t=t[:,[0,1,2,5,6,7,3,4]]
                else:
                    t=triangle(t[:,:3],t[:,3:])
                groups[key].append((mat,t))
    # The upper drive and the casing meet along an arc. Turn it into
    # a real joint with an upper deck on the drive and a lower return on
    # the casing. Either side must still look solid if the other is gone.
    edges=skin_edges(groups)
    for (a,b),part in edges.items():
        if part!=TAIL or edges.get((b,a))!=ENGINES[0]:
            continue
        for parent,seq,h in [(TAIL,[b,a],.666),(ENGINES[0],[a,b],.619)]:
            p=[*seq,(0,h,7.143)]
            groups[parent,'Mating skin'].append(('freighter1D',triangle(p)))
    for parent,z,h in [(TAIL,1,.666),(ENGINES[0],-1,.619)]:
        pts=[a for (a,b),part in edges.items() if part==TAIL and
             edges.get((b,a))==ENGINES[0] and abs(a[2]-6.604)<1.e-5]
        x=abs(pts[0][0])
        p=[(-x*z,pts[0][1],6.604),(x*z,pts[0][1],6.604),(0,h,7.143)]
        groups[parent,'Mating skin'].append(('freighter1D',triangle(p)))
    return groups


def skin_edges(groups):
    edges={}
    for (owner,label),rows in groups.items():
        if label.startswith(('Defender','Cockpit')):
            continue
        for mat,t in rows:
            p=t[:,:3]
            for a,b in zip(p,np.roll(p,-1,axis=0)):
                key=tuple(a),tuple(b)
                assert key not in edges,(key,owner,label)
                edges[key]=physical(owner)
    return edges


def contours(groups):
    rings={}
    for part in DAMAGE:
        edges=skin_edges({k:v for k,v in groups.items() if physical(k[0])==part})
        links={a:b for (a,b),who in edges.items() if who==part and edges.get((b,a))!=part}
        a=next(iter(links))
        loop=[]
        while a in links:
            loop.append(a)
            a=links.pop(a)
        assert not links and a==loop[0]
        rings[part]=np.array(loop)
    return rings

def cabin(groups,level):
    # The donor has separate front and back faces at the canopy. Build
    # lighter rings from its silhouette, matching the ten original corners.
    edges=skin_edges({k:v for k,v in groups.items() if k[0]=='Root'})
    ring=np.array([a for a,b in edges if a[2]<-3.5 and (b,a) not in edges])
    assert len(ring)==10
    angle=np.arctan2(ring[:,0],ring[:,1]+.3)%(2*np.pi)
    ring=ring[np.argsort(angle)]
    rings=[ring]
    for z,top,level_y,low,w in [(-4.75,.998,-.03,-1.47,1.016),
                                  (-5.85,.528,-.08,-1.611,.988),
                                  (-6.77,.091,-.36,-1.287,.856),
                                  (-7.58,-.402,-.646,-1.179,.416)]:
        if level==2 and z==-6.77:
            continue
        half=[[0,top,z],[w*.54,top-.125,z],[w,level_y,z],
              [w*.814,low+.326,z],[w*.524,low,z],[0,low,z]]
        rings.append(np.array(half+[[-x,y,z] for x,y,z in half[-2:0:-1]]))
    rings[-1][0,2]=-7.68472
    for j,(a,b) in enumerate(zip(rings,rings[1:])):
        for i in range(10):
            k=(i+1)%10
            panel=('Root','Canopy frame')
            mat='liberty1_256LB'
            if j and i in (0,1,2,7,8,9):
                panel=(GLASS,'Canopy glass')
                mat='L_glass'
            for q in ([a[i],a[k],b[k]],[a[i],b[k],b[i]]):
                t=triangle(q)
                if mat!='L_glass':
                    t[:,6:]=t[:,6:]*.426+[.624,.162]
                groups[panel].append((mat,t))
    rim=rings[-1]
    for i in range(10):
        groups[GLASS,'Canopy glass'].append(('L_glass',triangle([rim[i],rim[(i+1)%10],rim.mean(0)])))


def reduce_skin(rows,target):
    # Only collapse internal edges. Keep interfaces, symmetry plane and
    # apexes. Batch mutually disjoint one-rings to avoid adjacent folds.
    corners=np.array([t for m,t in rows])
    p,ids=np.unique(corners[:,:,:3].reshape(-1,3),axis=0,return_inverse=True)
    ids=ids.reshape(-1,3)
    # Keep both the printed bird and the entry artwork intact at distance.
    painted=set()
    for i,(name,t) in enumerate(rows):
        if name=='elite_256' and t[:,7].max()<.51:
            painted.update(ids[i])
        if name=='elite_256LB' and t[:,7].max()<.46:
            painted.update(ids[i])
    source=np.arange(len(ids))
    while len(ids)>target:
        ts=p[ids]
        cross=np.cross(ts[:,1]-ts[:,0],ts[:,2]-ts[:,0])
        norm=cross/np.linalg.norm(cross,axis=1)[:,None]
        edges=np.column_stack([ids.ravel(),np.roll(ids,-1,axis=1).ravel()])
        edges,count=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
        fixed=painted|set(edges[count!=2].ravel())|set(np.where(abs(p[:,0])<1.e-6)[0])
        fixed.update(ids[np.argmax(ts.reshape(-1,3),axis=0)//3].ravel())
        fixed.update(ids[np.argmin(ts.reshape(-1,3),axis=0)//3].ravel())
        incident=defaultdict(list)
        near=defaultdict(set)
        for i,face in enumerate(ids):
            for x in face:
                incident[x].append(i)
                near[x].update(face)
        q=np.zeros((len(p),3,3))
        for i in range(3):
            np.add.at(q,ids[:,i],norm[:,:,None]*norm[:,None,:])
        options=np.vstack([edges,edges[:,::-1]])
        delta=p[options[:,1]]-p[options[:,0]]
        cost=np.einsum('bi,bij,bj->b',delta,q[options[:,0]],delta)+.018*(delta**2).sum(1)
        busy=set()
        changed=0
        for a,b in options[np.argsort(cost)]:
            if a in fixed or a in busy or b in busy:
                continue
            if len(near[a]&near[b])!=4 or p[a,0]*p[b,0]<0:
                continue
            keep=[i for i in incident[a] if b not in ids[i]]
            if not keep:
                continue
            new=p[np.where(ids[keep]==a,b,ids[keep])]
            n=np.cross(new[:,1]-new[:,0],new[:,2]-new[:,0])
            lengths=np.linalg.norm(n,axis=1)
            if np.min(lengths)<.00001 or np.min((n*norm[keep]).sum(1)/lengths)<.38:
                continue
            ids[ids==a]=b
            busy.update(near[a]|near[b])
            changed+=1
            if len(ids)-changed*2<=target:
                break
        if not changed:
            break
        valid=np.all(ids!=np.roll(ids,-1,axis=1),axis=1)
        source,ids=source[valid],ids[valid]
    result=[]
    for i,xyz in zip(source,p[ids]):
        name,old=rows[i]
        if np.array_equal(old[:,:3],xyz):
            result.append((name,old))
            continue
        uv=old[:,6:8]
        t=triangle(xyz,uv)
        # Refit a distorted chart around its original panel centre.
        sizes=np.linalg.svd(np.linalg.pinv(xyz[1:]-xyz[0])@(uv[1:]-uv[0]),compute_uv=False)
        if sizes[1]<.04 or sizes[0]>sizes[1]*2.1:
            uv=triangle(xyz)[:,6:8]
            t[:,6:]=np.clip((uv-uv.mean(0))*.61+old[:,6:].mean(0),.002,.998)
            if abs(np.linalg.det(t[1:,6:]-t[:1,6:]))<1.e-9:
                t[:,6:]=uv
        result.append((name,t))
    return result


def distant_drive(part,rows,level):
    # Skip the dark middle step, retaining the actual six grille triangles
    # and the outer rim's swept profile. Coarsest level skips both steps.
    if part==ENGINES[0]:
        cy=.124
        end=np.array([[0,.922,10.116],[.454,.922,10.116],[.932,.115,10.617],
                      [.437,-.657,9.864],[0,-.657,9.864]])
    else:
        cy=-1.372
        end=np.array([[0,-.841,8.723],[.307,-.841,8.723],[.663,-1.356,9.16],
                      [.35,-1.928,8.556],[0,-1.928,8.556]])
    center=[0,cy]
    rim=end.copy()
    rim[:,:2]=center+(end[:,:2]-center)*.912
    rim[:,2]+=.047
    wall=rim.copy()
    wall[:,:2]=center+(rim[:,:2]-center)*.905
    wall[:,2]-=.065
    inner=wall.copy()
    inner[:,:2]=center+(wall[:,:2]-center)*.962
    inner[:,2]=end[:,2].min()-.161
    omit=wall if level==1 else np.vstack([wall,rim])
    removed={tuple(p) for p in omit}
    outer=rim if level==1 else end
    shell=[]
    for mat,t in rows:
        if not any((abs(x),y,z) in removed for x,y,z in t[:,:3]):
            shell.append((mat,t))
    for side in (-1,1):
        for i in range(4):
            q=np.array([outer[i],inner[i],inner[i+1],outer[i+1]])*[side,1,1]
            for t in (q[[0,1,2]],q[[0,2,3]]):
                shell.append(('freighter1D',triangle(t[::side])))
    return shell


def distance_model(original,level):
    targets={'Airframe':(350,204),'Aft casing':(84,46),'Fin':(46,34),
             'Sliding panel':(34,22)}
    groups=defaultdict(list)
    for (part,label),rows in original.items():
        if label.startswith(('Defender','Cockpit')) or label in ('Fin relief','Shoulder flutes'):
            continue
        if level==2 and label in ('Prow ridge','Dorsal ridge','Shoulder rib'):
            continue
        if label in ('Upper drive','Lower drive'):
            rows=distant_drive(part,rows,level)
        if label in targets:
            rows=reduce_skin(rows,targets[label][level-1])
        groups[part,label]=rows
    cabin(groups,level)
    return groups

def fracture(part,rim,level):
    # Reuse every edge of the actual attachment. Densify only the broken
    # edge, leaving the undamaged seam and its UV neighbours unchanged.
    seed=list(DAMAGE).index(part)
    rng=np.random.default_rng(216+seed)
    wing=part in WINGS
    side=-1 if part==WINGS[0] else 1
    if wing:
        axis=unit(np.array([side,-.43,0]))
        across=np.array([0,0,1.])
        depth=1.53
    elif part==TAIL:
        axis=unit(np.array([0,.72,1.]))
        across=np.array([1.,0,0])
        depth=.764
    else:
        axis=np.array([0.,0,1])
        across=np.array([1.,0,0])
        depth=.88 if part==ENGINES[0] else .694
    up=np.cross(axis,across)
    origin=(rim.max(0)+rim.min(0))/2
    if part==TAIL:
        origin=np.array([0.,.86,5.54])
    rows=defaultdict(list)

    def put(label,mat,p):
        t=triangle(p)
        if mat=='Li_dmg':
            # Use a common chart on the interior, edge-length charts on
            # torn sidewalls where axial projection would compress to zero.
            if label=='Fracture core':
                d=t[:,:3]-origin
                uv=np.stack([d@across,d@up],axis=1)
                t[:,6:]=uv/([8.2,2.] if wing else [4.,5.])+[.5,.58]
            else:
                d=t[:,:3]-origin
                if wing and label=='Scorch':
                    t[:,6]=.49+(d@across)*.109
                    t[:,7]=.256+.32*(d@axis-.70-.126*(d@across))
                else:
                    t[:,6]=.49+.098*(d@across)+.079*(d@up)
                    t[:,7]=.388+.106*(d@axis)-.043*(d@up)
                if abs(np.linalg.det(t[1:,6:]-t[:1,6:]))<1.e-7:
                    t[:,6:]=triangle(t[:,:3])[:,6:]*.63+[.32,.128]
        else:
            t[:,6:]=(t[:,6:]-.48)*.476+[.435,.626]
        rows[part,label].append((mat,t))

    raw=[]
    offsets=[]
    for a,b in zip(rim,np.roll(rim,-1,axis=0)):
        offsets.append(len(raw))
        steps=max(1,int(np.ceil(np.linalg.norm(b-a)/(.41 if wing else .27))))
        for j in range(steps):
            raw.append(a+(b-a)*j/steps)
    src=np.array(raw)
    length=depth*(.98+rng.uniform(-.234,.29,len(src)))
    length[::5]*=.61
    if wing:
        length=.28+length*.66+.17*(np.roll(length,1)+np.roll(length,-1))
        outer=src+length[:,None]*axis
        progress=(src[:,2]+1.178)/7.47
        outer[:,2]+=1.62*(.726-.856*progress)
        outer[:,1]-=.25*((src-origin)@up)*up[1]
    elif part==TAIL:
        outer=src+length[:,None]*axis
        outer[:,0]*=.883
        outer[:,1]-=.29*(src[:,1]-1.5)
        outer[:,2]+=.36*(src[:,1]-1.25)
    else:
        outer=origin+(src-origin)*[.85,.90,1]+length[:,None]*axis
    # Sample the very same tear line for the distant meshes.
    keep=list(range(len(src))) if level==0 else sorted(set(offsets)|set(range(0,len(src),3))) if level==1 else offsets
    outer=outer[keep]
    starts=[keep.index(k) for k in offsets]+[len(keep)]
    row=outer
    if wing and level<2:
        row=src[keep]+axis*.71
        row[:,2]+=.64*(.726-.856*progress[keep])
        for i,a in enumerate(row):
            j=(i+1)%len(row)
            put('Scorch','Li_dmg',[a,row[j],outer[j]])
            put('Scorch','Li_dmg',[a,outer[j],outer[i]])
    for i,a in enumerate(rim):
        j=(i+1)%len(rim)
        start,end=starts[i:i+2]
        mat='liberty1_256LB' if i%3 else 'elite_256LB'
        put('Torn skin',mat,[a,rim[j],row[end%len(row)]])
        for k in range(start,end):
            put('Torn skin',mat,[a,row[(k+1)%len(row)],row[k]])
    base=origin+axis*depth*.45
    if wing:
        base=origin+axis*1.17
        base[2]+=.37
    if part==TAIL:
        base=origin+axis*.375
    current=outer
    for radius,recess in ([(.85,.085),(.72,.213)] if level==0 else [(.79,.147)] if level==1 else []):
        ring=base+(outer-base)*radius-axis*recess
        if radius<.84:
            # Several rim points share a planar scorched backing. Avoid
            # stretching the irregular surface into a single radial spike.
            ring-=np.outer((ring-base)@axis,axis)
        for i,a in enumerate(current):
            j=(i+1)%len(current)
            put('Ripped edge','Li_dmg',[a,current[j],ring[j]])
            put('Ripped edge','Li_dmg',[a,ring[j],ring[i]])
        current=ring
    for a,b in zip(current,np.roll(current,-1,axis=0)):
        put('Fracture core','Li_dmg',[a,b,base])
    return rows
