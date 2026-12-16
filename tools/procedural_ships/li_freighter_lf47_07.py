"""LF47/07. Rework only the upper side bays, preserve the checked /06 native surfaces."""
import hashlib
import json
from pathlib import Path
import numpy as np
from li_freighter_lf47 import NAME, DONOR, MAT, audit, crc, FIXED, SLIDES, ENGINES, DOORS, SIDES, GLASS
from li_freighter_lf47_06 import OUT as SRC, BLEND as ORIGINAL

OUT=SRC.parent/'lf47_07'
BLEND=OUT/(NAME+'_07.blend')
RELEASE=OUT/'release'
ASSETS=RELEASE/'assets'
SHIP=MAT.parent/'li_pir_playerships.mat'
CAP=MAT.parent/'li_pir_capships.mat'
SHA='d4c0e2830f14bf4f4550e92441a4a4ac61ca462d376826f525ea3d1e331f435d'
BASE='cf1c7e5ae3ca850f5313258bed0f2556472cfd66eb7ad4b83aaaa6e7988ca450'
ANGLE=np.deg2rad(105.)
ORIGINS={'Root':[0,0,0],GLASS:[0,0,-1.35],ENGINES[0]:[0,2.242,13.347],ENGINES[1]:[0,.518,13.347]}
for i,s in enumerate(SIDES):
    ORIGINS[FIXED[i]]=[s*2.15,.42,.90]
    ORIGINS[SLIDES[i]]=ORIGINS[FIXED[i]]
    ORIGINS[DOORS[i]]=[s*1.858,5.366,6.32]

RECEIVERS=dict(zip(FIXED+ENGINES,['DpPortsidepanel','DpStarboardsidepanel','DpEngine01','DpEngine02']))
SUFFIX=dict(zip(FIXED+ENGINES,['port_sidepanel','starboard_sidepanel','engine01','engine02']))
X,Y,Z=np.eye(3)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def write(path,data,indent=None):
    path.write_text(json.dumps(data,indent=indent,ensure_ascii=False),encoding='utf8')


def pirate(name):
    if name in ('engine_grill01','weaponplate2') or name.startswith('pir_'):
        return name
    return 'pir_'+name


def palette(names):
    players=audit.material_table([SHIP])
    caps=audit.material_table([CAP])
    specs={}
    materials=[]
    (OUT/'textures').mkdir(exist_ok=True,parents=True)
    for name in sorted(names):
        ident=crc(name)
        table,path=(players,SHIP) if ident in players else (caps,CAP)
        m=table[ident]
        assert name==m['name']
        tex=m['texture']
        image=None
        if tex:
            image='textures/'+Path(tex).stem+'.png'
            m['image'].save(OUT/image)
        specs[name]=dict(library=path.name,image=image,texture=tex,colour=m['colour'].tolist())
        materials.append(dict(name=name,crc=hex(ident),texture=tex,type=m['kind'],library=path.name,
            present_in_player=ident in players,texture_in_player=any(p['texture']==tex for p in players.values()),
            same_pixels=any(p['texture']==tex and (not tex or p['image'].tobytes()==m['image'].tobytes())
                            for p in players.values()),colour=specs[name]['colour']))
    write(OUT/'materials.json',materials,2)
    print('Only in capships',[r['name'] for r in materials if not r['present_in_player']])
    return specs


def unit(v):
    return v/np.linalg.norm(v)


def rectangle(a,b,c,d):
    return np.array([[a,b],[c,b],[c,d],[a,d]])/1024


def add(rows,pts,mat,uv=None,reverse=False):
    p=np.asarray(pts,dtype=float)
    if reverse:
        p=p[::-1]
        if uv is not None:
            uv=uv[::-1]
    normal=unit(np.cross(p[1]-p[0],p[2]-p[0]))
    if uv is None:
        edges=np.roll(p,-1,axis=0)-p
        u=unit(edges[np.linalg.norm(edges,axis=1).argmax()])
        st=p@np.array([u,np.cross(normal,u)]).T
        st-=(st.min(0)+st.max(0))/2
        scale=156/1024
        center=[.47,.65]
        if 'metal' in mat:
            scale=.38
            center=[.5,.5]
        if 'freighter' in mat:
            center=[.164,.66]
        if 'dmg' in mat:
            center=[.495,.465]
            scale=.32
        if 'Equip' in mat:
            center=[.255,.258]
            scale=.16
        uv=st*scale+center
    corners=np.column_stack([p,np.tile(normal,(len(p),1)),uv]).astype('<f4')
    assert np.isfinite(corners).all()
    rows.append([pirate(mat),corners.tolist()])


def bridge(rows,a,b,material,reverse=False):
    for i in range(len(a)):
        j=(i+1)%len(a)
        mat=material if isinstance(material,str) else material[i]
        add(rows,[a[i],a[j],b[j],b[i]],mat,reverse=reverse)


def reflect(rows):
    other=[]
    for mat,t in rows:
        t=np.array(t)[::-1].copy()
        t[:,[0,3]]*=-1
        other.append([mat,t.tolist()])
    return other


def box(center,half,axes,role,cap=None):
    p,u,v,w=np.array(center),*np.array(axes)*np.array(half)[:,None]
    assert np.dot(np.cross(u,v),w)>0
    a=np.array([p-u-v,p+u-v,p+u+v,p-u+v])
    faces=[]
    bridge(faces,a-w,a+w,role)
    add(faces,a-w,role,reverse=True)
    add(faces,a+w,cap or role)
    return faces


def bay(source):
    # The outer trapezoid stays with the hump. The inner return runs
    # uninterrupted from one hatch to the other, above the pressure hull.
    frame=source[:18]+source[49:53]+source[84:]
    outer=np.array([source[i][1][0][:3] for i in range(18,19)]+
                   [source[18][1][1][:3],source[19][1][0][:3],source[19][1][1][:3]])
    slope=(outer[0,0]-outer[3,0])/(outer[0,1]-outer[3,1])
    normal=unit(X-slope*Y)
    def panel(top,bottom,near,far):
        return np.array([[outer[0,0]+slope*(y-outer[0,1]),y,z] for y,z in
                         [(top,near),(top,far),(bottom,far),(bottom,near)]])
    edge=panel(5.408,3.519,4.031,8.63)
    side=[]
    bridge(side,outer,edge,'liberty1_256B')
    seat=edge-.26*X
    bridge(side,edge,seat,'freighter1D')
    reveal=seat.copy()
    reveal[:,1]=[5.287,5.287,3.634,3.634]
    reveal[:,2]=[4.145,8.516,8.516,4.145]
    bridge(side,seat,reveal,'elite_256LB')
    frame+=side+reflect(side)
    bridge(frame,reveal,reveal*[-1,1,1],['metal03D','metal03','metal03D','metal03'])
    # Each leaf carries the complete two painted insets from /06. The
    # narrow panel keeps the native triangular relief in its own chart.
    leaf=[]
    rim=panel(5.34,3.598,4.072,8.588)
    back=rim-.211*X
    bridge(leaf,rim,back,['freighter1W','freighter1D','freighter1W','freighter1D'],True)
    inner=panel(5.27,3.668,4.146,8.514)
    bridge(leaf,rim,inner,'liberty1_256B')
    a,b,c,d=inner
    split=7.186
    s=a.copy(); s[2]=split
    t=d.copy(); t[2]=split
    # Split the long rails as well, so every edge has a mate.
    for index,pt in [(4,s),(6,t)]:
        mat,quad=leaf[index]
        p,q=np.array(quad)[2:4]
        v=p+(q-p)*(pt[2]-p[2])/(q[2]-p[2])
        quad.insert(3,v.tolist())
    for q,i in [(np.array([a,s,t,d]),35),(np.array([s,b,c,t]),48)]:
        aperture=q.copy()
        aperture[:,2]=[max(q[0,2]+.057,4.215),q[1,2]-.057,q[1,2]-.057,max(q[0,2]+.057,4.215)]
        aperture[:2]-=(Y+slope*X)*.074
        aperture[2:]+=(Y+slope*X)*.074
        step=aperture.copy()
        step[:,2]+=[.044,-.044,-.044,.044]
        step[:2]-=(Y+slope*X)*.044
        step[2:]+=(Y+slope*X)*.044
        step-=normal*.032
        bed=step-normal*.106
        bridge(leaf,q,aperture,'liberty1_256B')
        bridge(leaf,aperture,step,'freighter1W')
        bridge(leaf,step,bed,'freighter1D')
        add(leaf,bed,'liberty3_256',np.array(source[i][1])[:,6:])
    inset=back.copy()
    inset[:,1]=[5.214,5.214,3.724,3.724]
    inset[:,2]=[4.215,8.445,8.445,4.215]
    inset+=.022*X
    bridge(leaf,back,inset,'metal03',True)
    add(leaf,inset,'metal03D',reverse=True)
    return frame,leaf


def wound(rows,base,centre,axis,width,depth,seed):
    # Subdivide along the existing polygon edges. Each splinter has a
    # returned lip, with a second, recessed surface behind the opening.
    rng=np.random.default_rng(seed)
    torn=[]
    bed=[]
    n=len(base)
    steps=4 if n==6 else 3
    for i,a in enumerate(base):
        b=base[(i+1)%n]
        for j in range(steps):
            t=j/steps
            p=a+(b-a)*t
            radial=p-centre
            line=depth*(.46+.33*np.cos(2*np.pi*(i+t)/n+seed)+rng.uniform(-.12,.18))
            if j==1:
                line+=depth*.32
            torn.append(p+axis*max(.143,line)+radial*rng.uniform(-.025,.009))
            bed.append(p-radial*width)
    for i,a in enumerate(base):
        b=base[(i+1)%n]
        for j in range(steps):
            k=i*steps+j
            u,v=torn[k],torn[(k+1)%len(torn)]
            mat='Li_dmg' if j==1 or i%3==0 else 'freighter1D'
            # Subdivide before the tear. A single triangle fan reaching
            # across more than one notch would overlap the return.
            lo=a+(b-a)*j/steps+axis*.063
            hi=a+(b-a)*(j+1)/steps+axis*.063
            add(rows,[a,lo,hi],'freighter1D')
            add(rows,[lo,u,v],mat)
            add(rows,[lo,v,hi],mat)
            if j==steps-1:
                add(rows,[a,hi,b],'freighter1D')
    torn=np.array(torn)
    bed=np.array(bed)+axis*.012
    sizes=(torn-centre)@axis
    lip=torn-(torn-centre-sizes[:,None]*axis)*.061-axis*.018
    # A warped quad is two independent charts. No flat UVs on thin end grain.
    for a,b,mat in [(torn,lip,'Li_dmg'),(lip,bed,'freighter1D')]:
        for i in range(len(a)):
            j=(i+1)%len(a)
            add(rows,[a[i],b[i],b[j]],mat)
            add(rows,[a[i],b[j],a[j]],mat)
    u=Z if axis[0] else X
    v=Y
    scale=.042 if axis[0] else .245
    for i in range(len(bed)):
        j=(i+1)%len(bed)
        p=np.array([centre+axis*.012,bed[j],bed[i]])
        uv=(p-centre)@np.array([u,v]).T*scale+[.262,.262]
        add(rows,p,'Li_Equip_gen',uv)


def broken_engine(source,i):
    # Reuse the buried socket, stem and first shoulder of this very nozzle.
    rows=source[:25]
    base=np.array([source[j][1][0][:3] for j in range(19,25)])
    centre=base.mean(0)
    wound(rows,base,centre,Z,.23,.65,19+i*12)
    return rows,centre


def broken_side(source,i):
    # Loft from the actual contact outline of the fan. End the large skin
    # early and follow it with a much darker, sharply uneven folded edge.
    rows=source[:1]
    root=np.array(rows[0][1])[:,:3]
    centre=np.array([2.904,.29,.90])
    neck=centre+(root-root[0]*X-[0,.36,.90])*[0,.74,.812]
    for j in range(len(root)):
        k=(j+1)%len(root)
        mat='liberty1_256B' if j>=9 else 'freighter1D'
        add(rows,[root[j],neck[j],neck[k]],mat)
        add(rows,[root[j],neck[k],root[k]],mat)
    wound(rows,neck,centre,X,.237,.695,7+2*i)
    return rows,centre


def build():
    if BLEND.exists():
        raise FileExistsError('Keep working source')
    review=read(SRC/'review_06.json')
    assert review['sha256']==sha(SRC/ORIGINAL)==SHA and sha(DONOR)==BASE
    assert sha(SRC/'geometry_06.json')==review['geometry']
    data=read(SRC/'geometry_06.json')
    parts={o['label']:o for o in data['objects']}
    for row in parts.values():
        for f in row['faces']:
            f[0]=pirate(f[0])
        if row['label'].endswith(' Roof spine'):
            row['owner']='Root'
    def add_part(label,owner,faces):
        parts[label]=dict(label=label,owner=owner,faces=faces)
    # End the hidden section behind the leading slope, clear of the cargo space.
    for label,stop in [('Turtleback',3.897),('Centre roof spine',3.952)]:
        for index,(m,t) in enumerate(parts[label]['faces']):
            for p in t:
                if p[2]>stop:
                    p[2]=stop
            if label=='Turtleback' and 33<=index<=40:
                # The last ring is inside the leading ramp of the hump.
                # Interpolate the old profile at the new termination.
                for j in (0,1):
                    q=np.array(t[3-j])
                    r=np.array(t[j])
                    fraction=(stop-q[2])/(5.016077-q[2])
                    r[:2]=q[:2]+(r[:2]-q[:2])*fraction
                    r[6:]=t[3-j][6:]+(r[6:]-t[3-j][6:])*fraction
                    t[j]=r.tolist()
        if label=='Turtleback':
            rows=parts[label]['faces']
            tail=[np.array(rows[i][1])[0,:3] for i in range(33,41)]
            m,_=rows.pop()
            add(rows,tail,m,reverse=True)
    house=parts['Power house']
    house['faces'],leaf=bay(house['faces'])
    for i,s in enumerate(SIDES):
        side='L' if s<0 else 'R'
        add_part(side+' Cargo hatch',DOORS[i],reflect(leaf) if s<0 else leaf)
        for j,z in enumerate([4.32,6.32,8.32]):
            add_part(side+' Hinge '+str(j),'Root',
                     box([s*1.854,5.51,z],[.079,.076,.157],[X,Y,Z],'freighter1D','elite_256LB'))
        for j,z in enumerate([4.24,8.421]):
            add_part(side+' Hold jamb '+str(j),'Root',
                     box([s*1.369,4.458,z],[.074,.859,.125],[X,Y,Z],'metal03D','metal03'))
    for i,x in enumerate([-.94,-.31,.31,.94]):
        add_part('Floor runner '+str(i),'Root',
                 box([x,3.643,6.33],[.064,.035,2.193],[X,Y,Z],'metal03D','metal03'))
    for i,z in enumerate([4.74,5.82,6.89,7.97]):
        add_part('Ceiling rib '+str(i),'Root',
                 box([0,5.248,z],[1.35,.055,.092],[X,Y,Z],'metal03D','metal03'))
    caps={}
    for i,s in enumerate(SIDES):
        engine=ENGINES[i]
        panel=FIXED[i]
        caps[engine]=[]
        caps[panel]=[]
        def cap(owner,label,faces):
            faces=[['pir_freighter1D' if m=='pir_liberty1_256D' else m,t] for m,t in faces]
            if owner==panel and s<0:
                faces=reflect(faces)
            caps[owner].append(dict(owner=owner,label=label,faces=faces))
        shell,centre=broken_engine(parts['Hex outlet '+str(i+1)]['faces'],i)
        cap(engine,'Torn bell',shell)
        for j in range(3):
            core=box(centre+[.269*(j-1),.061*(j-1),.055],
                [.107,.253-.042*j,.103+.041*((j+i)%3)],[X,Y,Z],'Li_dmg','Li_Equip_gen')
            for p,uv in zip(core[-1][1],rectangle(549,615,996,809)[[3,0,1,2]]):
                p[6:]=uv.tolist()
            cap(engine,'Broken core '+str(j),core)
        stub,centre=broken_side(parts['R Fan casting']['faces'],i)
        cap(panel,'Torn fan',stub)
        for j in range(5):
            z=-1.92+1.39*j
            loc=[2.986,.10+.13*np.sin(3*j+i),z]
            duct=box(loc,[.348,.495,.166+.08*((i+j)%3)],[Y,Z,X],'Li_dmg','Li_Equip_gen')
            crop=[(530,228,1006,515),(5,524,257,800),(536,8,1008,224)][j%3]
            for p,uv in zip(duct[-1][1],rectangle(*crop)[[3,0,1,2]]):
                p[6:]=uv.tolist()
            cap(panel,'Duct '+str(j),duct)
        for j,z in enumerate([-.96,.09,1.63,2.70]):
            cap(panel,'Rib '+str(j),box([3.036,.49,z],[.201,.682,.071],
                                         [X,Y,Z],'freighter1D','Li_dmg'))
        # A broken end of the horizontal rail runs back into the hull.
        for j,z in enumerate([-3.12,5.58]):
            a=(.135 if j else -.14)*(-1 if i else 1)
            u=unit(Z+a*Y)
            cap(panel,'Bent rail '+str(j),box([2.31,2.535,z],[.26,.158,1.42],
                                         [X,np.cross(u,X),u],'freighter1D','Li_dmg'))
    objects=list(parts.values())
    all_rows=objects+sum(caps.values(),[])
    mats=palette({m for row in all_rows for m,t in row['faces']})
    for row in sum(caps.values(),[]):
        assert all(mats[m]['library']==SHIP.name for m,t in row['faces'])
    for row in all_rows:
        for m,t in row['faces']:
            if 'metal' in (m+mats[m]['texture']).lower():
                assert row['label'].startswith(('Power house','Floor runner','Ceiling rib')) or any(
                    a in row['label'] for a in ('Hold jamb','Cargo hatch'))
    sources={str(p):sha(p) for p in (SRC/ORIGINAL,SRC/'geometry_06.json',DONOR,DONOR.with_suffix('.sur'),SHIP,CAP)}
    model=dict(objects=objects,caps=caps,origins=ORIGINS,materials=mats,sources=sources,
               angle=ANGLE,receivers=RECEIVERS)
    write(OUT/'geometry.json',model)
    print(len(objects),len(all_rows),'meshes',len(mats),'materials')


if __name__=='__main__':
    build()
