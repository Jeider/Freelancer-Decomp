"""LF47/05. Tail only, from the checked /04 flight pose. Native X, Y up, Z aft."""
import json
from pathlib import Path
import numpy as np
from li_freighter_lf47_04 import (OUT as SOURCE, BLEND as ORIGINAL, X, Y, Z, unit,
    ART, objects, face, inner, rectangle, sha, F, L, C, D)

OUT=SOURCE.parent/'lf47_05'
WORK=OUT/'li_pir_freighter_05.blend'
SHA='8a02d832a585f4f20e57e6c84e63cef4bcd76f220aef3d94e42b00c49099417c'
GEOMETRY='1f93e9656f91b227b701b196c8deb6e7c1357313f564f8ab99d0732483180738'
HULL='Root','Main pressure hull'
HOUSE='Root','Power house'
REPLACED={'R Yoke','L Yoke','Upper bridge','Lower bridge','R Aft vent','L Aft vent'}
CENTRE=1.38
OFFSET=.862
END=13.78
ART.update({
    'cowling':(L+'LB',0,0,1024,1024),
    'crown':(L,0,0,1024,1024),
    'graphite':(L+'D',0,0,1024,1024),
    'throat':(C+'D',0,0,1024,1024),
    'core':('engine_grill01',0,0,1024,1024),
    'double vent':(F+'W',244,804,657,873),
    'slot':(C+'D',553,33,642,249),
    'signal':(F,221,42,397,226),
    'duct':(C,282,571,738,786),
})
# Each UV is a sample from the shared library, expressed in unscaled pixels.
# Deck, bevels and the wide side fields follow the physical length of the run.
def plate(key,p,art,axis=None,reverse=False):
    p=np.asarray(p)
    n=unit(np.cross(p-p.mean(0),np.roll(p,-1,axis=0)-p.mean(0)).sum(0))
    if axis is None:
        edges=np.roll(p,-1,axis=0)-p
        axis=edges[np.linalg.norm(edges,axis=1).argmax()]
    u=unit(axis-n*(n@axis))
    uv=p@np.array([u,np.cross(n,u)]).T
    uv-=(uv.min(0)+uv.max(0))/2
    centre=[425,663]
    density=147
    if art in ('throat','plates'):
        centre=[515,915]
    elif art in ('cream','blue','cast'):
        centre=[171,660]
        if np.ptp(uv[:,0])>1.91 or np.ptp(uv[:,1])>1.41:
            art={'cream':'crown','blue':'cowling','cast':'graphite'}[art]
            centre=[509,669]
    elif art=='band':
        centre=[518,708]
    face(key,p,art,uv*density+centre,reverse)


def join(key,a,b,art,reverse=False,skip=()):
    for i in range(len(a)):
        if i not in skip:
            j=(i+1)%len(a)
            role=art if isinstance(art,str) else art[i]
            plate(key,[a[i],a[j],b[j],b[i]],role,reverse=reverse)


def recess(key,q,mouth,art,depth,frame='indigo',trim='cream',turn=0):
    # Constant-width reveal on a rectangular aperture in its own local plane.
    a,b,c,d=mouth
    normal=unit(np.cross(b-d,c-a))
    w,h=np.linalg.norm(b-a),np.linalg.norm(d-a)
    r=min(.048,.102*min(w,h))
    shoulder=inner(mouth,1-2*r/w,1-2*r/h)-r*.81*normal
    base=shoulder-normal*(depth-r*.81)
    join(key,q,mouth,frame)
    join(key,mouth,shoulder,trim)
    join(key,shoulder,base,'cast')
    face(key,base,art,np.roll(rectangle(art),turn,axis=0))


def section(z,width,top,bottom,chamfer):
    x=width-chamfer
    return np.array([[-x,top,z],[x,top,z],[width,top-chamfer,z],
        [width,bottom+chamfer,z],[x,bottom,z],[-x,bottom,z],
        [-width,bottom+chamfer,z],[-width,top-chamfer,z]])


def deck(rows,first,mid,last):
    # Fold the complete /04 service group onto the new incline as a rigid unit.
    # Preserve the three sockets, their floors, the windows and all their UVs.
    a,b=np.array(rows[84][1])[:2,:3]
    c,d=np.array(rows[85][1])[:2,:3]
    for i,(name,t) in enumerate(rows):
        if i==84:
            plate(HOUSE,[a,b,c,d],'cowling',X)
        elif i<84 or i>=144:
            objects[HOUSE].append((name,np.array(t)))
    origin=np.array(rows[88][1])[:2,:3].mean(0)
    old=unit(c-b-X*((c-b)@X))
    along=unit(last[:2].mean(0)-first[:2].mean(0))
    start=first[:2].mean(0)+.526*along
    rotation=np.outer(X,X)+np.outer(along,old)+np.outer(np.cross(along,X),np.cross(old,X))
    moved=[]
    for name,points in rows[88:144]:
        t=np.array(points)
        t[:,:3]=(t[:,:3]-origin)@rotation.T+start
        t[:,3:6]=t[:,3:6]@rotation.T
        objects[HULL].append((name,t))
        moved.append(t[:,:3])
    # Original side chains include the joint between the vents and the windows.
    p,q=moved[0][:2]
    s,r=moved[45][:2]
    mid_left,mid_right=moved[1][:2]
    left,right=first[:2]
    end_l,end_r=last[:2]
    def field(points,role):
        points=np.array(points)
        uv=np.column_stack(((points-start)@along*144+102,520+points[:,0]*144))
        face(HULL,points,role,uv,True)
    field([left,right,p,q],'cowling')
    field([left,q,mid_left,mid[0]],'cowling')
    field([mid[0],mid_left,s,end_l],'cowling')
    field([p,right,mid[1],mid_right],'cowling')
    field([mid_right,mid[1],end_r,r],'cowling')
    # A shallow cover across the lower part of the slope. The complete
    # painted grille follows its long edge. Avoid cropping a door here.
    hatch=np.array([r,s,end_l,end_r])
    opening=inner(hatch,1,.349)
    opening[:,0]=np.sign(opening[:,0])*1.248
    recess(HULL,hatch,opening,'double vent',.121,'indigo','cast')


def hexagon(z,cy,r,h):
    return np.array([[r,cy,z],[r*.5,cy-h,z],[-r*.5,cy-h,z],
                     [-r,cy,z],[-r*.5,cy+h,z],[r*.5,cy+h,z]])


def transom(ring):
    # Two real hexagonal wells in one returned edge. The vertical side
    # panels share all their boundary vertices with the two hexagon frames.
    a,b,c,d,e,f,g,h=ring
    z=ring[0,2]
    outer=ring[2,0]
    for sign in (1,-1):
        cy=CENTRE+sign*OFFSET
        lip=hexagon(z,cy,1.065,.801)
        step=hexagon(z-.066,cy,.994,.754)
        bed=hexagon(z-.258,cy,.984,.749)
        box=hexagon(z,cy,1.157,OFFSET)
        box[:,0]=np.sign(box[:,0])*1.157
        join(HULL,box,lip,['cowling','cream','cowling','cowling','cream','cowling'],True)
        join(HULL,lip,step,'cream',True)
        join(HULL,step,bed,'cast',True)
        plate(HULL,bed,'graphite',X,True)
    for sign in (1,-1):
        mid=np.array([[sign*1.157,CENTRE+i*OFFSET,z] for i in [2,1,0,-1,-2]])
        outside=np.array([[sign*outer,CENTRE+i*OFFSET,z] for i in [1,0,-1]])
        # Mirroring reverses the order of the four corners.
        edge=[c,*outside,d] if sign>0 else [h,*outside,g]
        for j in range(4):
            q=np.array([edge[j],mid[j],mid[j+1],edge[j+1]])
            if sign<0:
                q=q[[1,0,3,2]]
            t=inner(q,.79,.80)
            if j in (0,3):
                t[:,1]=CENTRE+np.array([1.278,1.278,.942,.942] if j==0 else
                                         [-.942,-.942,-1.278,-1.278])
                recess(HULL,q,t,'signal',.079,'indigo','cast')
            else:
                recess(HULL,q,t,'slot',.083,'cowling','cast')
    p0=np.array([1.157,CENTRE+2*OFFSET,z])
    p1=np.array([1.157,CENTRE-2*OFFSET,z])
    plate(HULL,[c,b,p0],'crown')
    plate(HULL,[p0*[-1,1,1],a,h],'crown')
    plate(HULL,[e,d,p1],'crown')
    plate(HULL,[g,f,p1*[-1,1,1]],'crown')
    plate(HULL,[b,a,p0*[-1,1,1],p0],'blue')
    plate(HULL,[f,e,p1,p1*[-1,1,1]],'blue')


def flank(outer):
    # The rail ends at the forward edge of this panel. Run the inset in
    # the plane of the tapered side, with a square seat for the cooler.
    a,b,c,d=outer
    along=unit((b+c-a-d)*[1,0,1])
    origin=(a+d)*.5
    width=(b-a)@along
    def point(u,v):
        return origin+u*width*along+v*Y
    # The two diagonal edges follow the cowl; two recessed instruments
    # share the same inner field under the upper return.
    mouth=inner(outer,.895,.808)
    normal=unit(np.cross(along,-Y))
    wall=inner(mouth,.94,.938)-normal*.073
    join(HULL,outer,mouth,'cowling')
    join(HULL,mouth,wall,'cream')
    # Frame the actual vent graphic with straight jambs and level sills.
    inset=np.array([point(.181,1.05),point(.819,1.05),
                    point(.819,-1.05),point(.181,-1.05)])-.073*normal
    a,b,c,d=inset
    p=a*.535+d*.465
    q=b*.535+c*.465
    join(HULL,wall,inset,'indigo',skip=(1,3))
    plate(HULL,[wall[1],wall[2],c,q,b],'indigo')
    plate(HULL,[wall[3],wall[0],a,p,d],'indigo')
    first=[a,b,q,p]
    second=[p,q,c,d]
    # One physical join between the two apertures, without a T-junction.
    return first,second


def side_bay(outer):
    start=len(objects[HULL])
    first,second=flank(outer)
    recess(HULL,first,inner(first,.928,.868),'duct',.14,'graphite','cream')
    recess(HULL,second,inner(second,.894,.611),'rear plate',.074,'cowling','cast')
    for name,t in objects[HULL][start:].copy():
        other=t[::-1].copy()
        other[:,[0,3]]*=-1
        objects[HULL].append((name,other))


def hull(rows,house):
    for name,t in rows[:157]:
        objects[HULL].append((name,np.array(t)))
    # Last ring immediately behind the glass and rotary lock on /04.
    base=np.array([rows[i][1][-1][:3] for i in range(157,165)])
    z=base[0,2]
    rise=5.157
    run=13.17-z
    def ramp(v,w,ch):
        t=(v-z)/run
        return section(v,w,rise+t*(3.548-rise),base[4,1]+t*(-.76-base[4,1]),ch)
    first=ramp(z,1.929,.351)
    mid=ramp(10.49,2.222,.546)
    last=ramp(13.17,1.931,.445)
    # The extension over the old top ring stays behind the steep break
    # of the deckhouse. Its outside shoulders merge into the fairing.
    plate(HULL,[base[2],base[1],base[0],base[7],first[7],first[0],first[1],first[2]],
          'graphite',X)
    deck(house,first,mid,last)
    start=len(objects[HULL])
    a,b=first,mid
    plate(HULL,[a[1],b[1],b[2],a[2]],'crown')
    plate(HULL,[a[2],b[2],base[2]],'indigo')
    plate(HULL,[base[2],b[2],b[3],base[3]],'indigo')
    plate(HULL,[base[3],b[3],b[4],base[4]],'cowling')
    plate(HULL,[mid[1],last[1],last[2],mid[2]],'crown')
    plate(HULL,[mid[3],last[3],last[4],mid[4]],'cowling')
    for name,t in objects[HULL][start:].copy():
        other=t[::-1].copy()
        other[:,[0,3]]*=-1
        objects[HULL].append((name,other))
    side_bay(np.array([mid[2],last[2],last[3],mid[3]]))
    down=unit(last[[4,5]].mean(0)-base[[4,5]].mean(0))
    for a,b in [(base,mid),(mid,last)]:
        points=np.array([a[4],b[4],b[5],a[5]])
        uv=np.column_stack(((points-base[4])@down*151+42,points[:,0]*151+538))
        face(HULL,points,'graphite',uv)
    # One uninterrupted ring around both engines. The outer width and
    # height decrease monotonically. A reveal separates the lip from the skin.
    edge=[last]
    for v,w,h,c in [(13.298,1.89,2.101,.433),(13.37,1.853,2.052,.423),
                    (13.441,1.846,2.039,.42),(13.505,1.837,2.024,.414),
                    (13.69,1.806,1.956,.394),(END,1.738,1.877,.348),
                    (END,1.666,1.812,.332),(13.70,1.621,1.775,.311),
                    (13.605,1.621,1.775,.311)]:
        edge.append(section(v,w,CENTRE+h,CENTRE-h,c))
    for a,b,art in zip(edge,edge[1:],('indigo','cast','cast','cream','indigo',
                                       'crown','cream','cowling')):
        join(HULL,a,b,art,True)
    a,b=edge[-2:]
    join(HULL,a,b,'cast',True,skip=(2,6))
    for j in (2,6):
        x,y,z=b[j]
        direction=1 if j==2 else -1
        cuts=[[x,CENTRE+direction*t,z] for t in (OFFSET,0,-OFFSET)]
        plate(HULL,[a[j],b[j],*cuts,b[j+1],a[j+1]],'cast',Y)
    transom(edge[-1])


def bell(owner,label,cy,long):
    key=owner,label
    # The skin of the projecting bell and its inner throat share one
    # terminal edge. Keep clearance between the bells even at the flare.
    tip=END+(1.33 if long else .82)
    length=tip-END
    r,h=(.972,.665) if long else (.917,.701)
    rings=[]
    for z,x,y in [(13.28,.872,.643),(13.595,.883,.657),
                  (13.724,.912,.687),(13.826,.921,.68),
                  (END+length*.138,1.117,.823),(END+length*.218,1.136,.839),
                  (END+length*.318,1.121,.826),(END+length*.638,r+.099,h+.087),
                  (END+length*.745,r+.068,h+.059),(tip-.072,r+.04,h+.028),
                  (tip,r,h),(tip,r-.129,h-.098),(tip-.052,r-.168,h-.128),
                  (tip-.19,r-.193,h-.149),(tip-.398,r-.208,h-.164),
                  (tip-.442,r-.263,h-.205),(tip-.484,r-.265,h-.206)]:
        rings.append(hexagon(z,cy,x,y))
    plate(key,rings[0],'cast',X)
    roles=['graphite','cream','cast','graphite','steel','indigo','crown',
           'band','graphite','cream','crown','graphite','cast','throat','cream','cast']
    for i,(a,b,art) in enumerate(zip(rings,rings[1:],roles)):
        join(key,a,b,art,True)
    p=rings[-1]
    uv=(p[:,:2]-[0,cy])*[603,-603]+512
    face(key,p,'core',uv,True)


def prepare(long):
    if WORK.exists():
        raise FileExistsError('Working file exists. Inspect it before another revision.')
    source=SOURCE/'geometry_04.json'
    assert sha(SOURCE/ORIGINAL)==SHA and sha(source)==GEOMETRY
    doc=json.loads(source.read_text())
    rows={r['label']:r for r in doc['objects']}
    objects.clear()
    hull(rows[HULL[1]]['faces'],rows[HOUSE[1]]['faces'])
    for i,sign in enumerate((1,-1),1):
        label='Hex outlet '+str(i)
        bell(rows[label]['owner'],label,CENTRE+sign*OFFSET,long)
    parts=[]
    for row in doc['objects']:
        if row['label'] in REPLACED:
            continue
        key=row['owner'],row['label']
        if key in objects:
            row['faces']=[(name,t.astype('<f4').tolist()) for name,t in objects[key]]
        parts.append(row)
    assert set(doc['materials'])=={m for part in parts for m,t in part['faces']}
    assert all(sha(Path(file))==digest for file,digest in doc['sources'].items())
    doc.update(objects=parts,source=SHA,extension=1.33 if long else .82)
    OUT.mkdir(exist_ok=True,parents=True)
    file='geometry_05.json' if long else 'short.json'
    (OUT/file).write_text(json.dumps(doc))
    print(file,len(parts),sum(len(p['faces']) for p in parts))


if __name__=='__main__':
    prepare(False)
    prepare(True)
