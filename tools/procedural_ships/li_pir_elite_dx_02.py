"""Liberty Elite / Confederation 02. Swept neck, intersecting sheets and a full engine mantle."""
from collections import defaultdict
import math
import numpy as np

from li_pir_elite_dx import (OUT as FIRST, DEFENDER, MAT, ENV, ENGINES, DOORS, TAIL, GLASS,
    X,Y,Z,SIDES,FRONT,BACK,HINGE,DECK,groups,paint,audit,unit,face,band,
    read_controls,save)

OUT = FIRST.parent/'dx37_dx38_02'
paint.update({
    'alloy':('elite_256LB',482,668,133),
    'pearl':('elite_256',451,666,127),
    'haze':('liberty1_256LB',432,657,137),
    'recess':('liberty1_256B',432,657,138),
    'edge':('elite_256',836,900,144),
    'bright':('freighter1W',153,661,143)
})


def soft_edges(label,faces):
    # Average only the bends of the same rolled skin. Keep seams, metal
    # reveals and sharp facets independent. Imported normals are untouched.
    limits = {'Sweep':43,'Neck':49,'Pauldron':38,'Fin':39,'Foredeck':36,
              'Wing shoulder':36,'Engine mantle':37,'Ventral fairing':44,'Cheek':32,
              'Upper motor':27,'Lower motor':27,'Backbone':35}
    if label not in limits:
        return faces
    threshold = math.cos(math.radians(limits[label]))
    adjacent = defaultdict(list)
    normals = []
    for mat,points in faces:
        p = np.array(points)[:,:3]
        normal = unit(np.cross(p-p.mean(0),np.roll(p,-1,axis=0)-p.mean(0)).sum(0))
        normals.append(normal)
        for v in p:
            adjacent[tuple(v)].append(normal)
    result = []
    for (mat,points),normal in zip(faces,normals):
        row=[]
        for v in points:
            neighbours = [n for n in adjacent[tuple(v[:3])] if n@normal>threshold]
            n = unit(np.sum(neighbours,axis=0))
            row.append(v+n.tolist())
        result.append((mat,row))
    return result


def detail(key,q,normal,uv,material='elite_256'):
    # Pixel coordinates of the original engraved artwork.
    q = np.asarray(q)
    uv = np.array(uv)/1024
    if np.cross(q[1]-q[0],q[2]-q[0])@normal < 0:
        q,uv = q[::-1],uv[::-1]
    groups[key].append((material,np.column_stack((q,uv))))


def cabin():
    # Keep the glazed nose at original scale. Stop at the eight corners
    # behind the cockpit, before the first of Defender's three collars.
    scene,mats,_ = audit.load(dict(model=str(DEFENDER),materials=[str(MAT),str(ENV)]))
    angle=math.radians(5.2)
    c,s=math.cos(angle),math.sin(angle)
    rot=np.array([[1,0,0],[0,c,s],[0,-s,c]])
    pivot=np.array([0,0,-4.40])
    move=np.array([0,-.766,-1.23])
    edge=[]
    for group in scene:
        material=mats[group['material']]['name']
        if material=='L_glass':
            key=GLASS,'Defender glazing'
        elif group['part'].lower().startswith('li_elite_'):
            key='Root','Defender frame'
            if material=='metal03':
                material='freighter1D'
                key='Root','Cockpit liner'
        else:
            continue
        for t in group['corners']:
            if t[:,2].max()>(-2.40 if key[1]=='Cockpit liner' else -2.65):
                continue
            p=(t[:,:3]-pivot)@rot.T+pivot+move
            groups[key].append((material,np.column_stack((p,t[:,6:8],t[:,3:6]@rot.T))))
            if key[1]=='Defender frame' and material=='elite_256':
                edge.extend(p[t[:,2]>-2.68])
    assert len(groups[GLASS,'Defender glazing'])==105
    edge=np.unique(edge,axis=0)
    assert len(edge)==8
    return edge


# Height of deck, lower keel, half-width at the chine, upper/lower limits
# of the inclined frieze. The highest point of the shoulder moves outboard
# and back in again as the body rises from the narrow neck.
STATIONS=np.array([
    [-2.64, .825,-1.338,1.116, .38,-.565],
    [-2.14,1.132,-1.264,1.334, .619,-.486],
    [-1.47,1.344,-1.228,1.546, .814,-.399],
    [FRONT, DECK,-1.253,1.704, .992,-.294],
    [ .89,  DECK,-1.391,1.812,1.075,-.189],
    [BACK,  DECK,-1.543,1.826,1.147,-.079],
    [3.71, 1.623,-1.711,1.721,1.201, .007],
    [4.67, 1.647,-1.878,1.592,1.129,-.128],
    [5.82, 1.434,-1.930,1.364, .891,-.316],
    [6.62, 1.182,-1.985,1.042, .744,-.427],
])


def section(row):
    z,t,b,w,upper,lower=row
    # Rounded chines flank a broad, strongly raked band.
    side=w-.343*(upper-lower)
    roof=side*.815
    return np.array([[0,t,z],[min(HINGE,roof-.066),t,z],[roof,t-.047,z],
                     [side-.056,upper+.136,z],[side,upper,z],[w,lower,z],
                     [w-.074,lower-.273,z],[w*.685,b+.276,z],
                     [w*.343,b+.047,z],[0,b,z]])


def hull(edge):
    sections=[section(row) for row in STATIONS]
    for side in SIDES:
        key='Root','Neck'
        a=edge[edge[:,0]*side>0]
        a=a[np.argsort(-a[:,1])]
        # Sweep the join backwards under the cockpit, pinch in the waist,
        # then flare upwards into the sloped forward edge of the shoulder.
        r=np.array([[.349,.503,-3.731],[.801,-.023,-3.698],[.568,-1.195,-3.667],
                    [.367,-1.532,-3.688]])*[side,1,1]
        q=np.array([[.426,.510,-3.451],[.746,.038,-3.29],[.647,-.933,-3.111],
                    [.383,-1.395,-3.138]])*[side,1,1]
        for u,v in [(a,r),(r,q)]:
            for i,role in enumerate(['shell','ice','dark']):
                face(key,[u[i],u[i+1],v[i+1],v[i]],side*X,role,v[i]-u[i])
        if side>0:
            other=edge[edge[:,0]<0]
            other=other[np.argsort(-other[:,1])]
            for i,normal in [(0,Y),(-1,-Y)]:
                face(key,[a[i],other[i],r[i]*[-1,1,1],r[i]],normal,'pearl',X)
                face(key,[r[i],r[i]*[-1,1,1],q[i]*[-1,1,1],q[i]],normal,'shell',X)
        rows=[p*[side,1,1] for p in sections]
        b=rows[0]
        start=[q[0]*[0,1,1],*q,q[-1]*[0,1,1]]
        for k,(i,j) in enumerate([(0,2),(2,4),(4,6),(6,8),(8,9)]):
            u,v=start[k:k+2]
            role=['alloy','pearl','ice','steel','dark'][k]
            if j-i==1:
                face(key,[u,v,b[j],b[i]],-Y,role)
            else:
                for pts in ([u,v,b[i+1]],[u,b[i+1],b[i]],[v,b[j],b[i+1]]):
                    face(key,pts,[0,1,0] if k==0 else [side,0,0] if k<4 else [0,-1,0],role)
        key='Root','Sweep'
        for j,(a,b) in enumerate(zip(rows,rows[1:])):
            for i,role in enumerate(['shell','alloy','haze','edge','ice','indigo','steel','alloy','dark']):
                if i==0 and 3<=j<5:
                    continue
                panel=[a[i],a[i+1],b[i+1],b[i]]
                outward=[0,1,0] if i<2 else [side,0,0] if i<6 else [side,-1,0]
                face(key,panel,outward,role,b[i]-a[i])
        back=rows[-1]
        for i in range(len(back)-1):
            face(key,[[0,0,back[0,2]],back[i],back[i+1]],Z,'dark')
        # A pair of swept, open-ended yokes replaces the circular collars.
        # The inboard edges run underneath the skin at both ends.
        key='Root','Cheek'
        cheek=[]
        for z,x,y,w,h in [(-3.87,.746,-.165,.235,.184),(-3.39,.821,-.245,.258,.33),
                          (-2.83,1.13,-.049,.318,.477),(-2.141,1.316,.223,.43,.423),
                          (-1.57,1.45,.491,.51,.144)]:
            cheek.append(np.array([[x-w,y+h,z-.126],[x-.117,y+h*.81,z-.10206],
                 [x,y+.05*h,z-.0063],[x+.013,y-.44*h,z+.05544],[x-.175,y-h,z+.126],
                 [x-w,y-h,z+.126]])*[side,1,1])
        for a,b in zip(cheek,cheek[1:]):
            band(key,a,b,['shell','silver','haze','indigo','dark','slot'])
        face(key,cheek[0],-Z,'edge')
        face(key,cheek[-1],Z,'haze')


def bay():
    key='Root','Cargo bay'
    a,b=FRONT,BACK
    low=-.498
    for s,owner in zip(SIDES,DOORS):
        x=s*HINGE
        face(key,[[x,low,a],[x,low,b],[x,DECK,b],[x,DECK,a]],-s*X,'hold',Z)
        lid=np.array([[.005,DECK,a+.008],[HINGE-.009,DECK,a+.008],
                      [HINGE-.009,DECK,b-.008],[.005,DECK,b-.008]])*[s,1,1]
        bottom=lid-.071*Y
        face((owner,'Bay lid'),lid,Y,'shell',Z)
        band((owner,'Bay lid'),lid,bottom,'dark')
        face((owner,'Bay lid'),bottom,-Y,'liner',Z)
    for z,normal in [(a,Z),(b,-Z)]:
        face(key,[[-HINGE,low,z],[HINGE,low,z],[HINGE,DECK,z],[-HINGE,DECK,z]],normal,'hold',X)
    face(key,[[-HINGE,low,a],[HINGE,low,a],[HINGE,low,b],[-HINGE,low,b]],Y,'liner',Z)


def spine():
    rows=[
        (-3.26,.59,.229,.392),(-2.68,.928,.274,.646),(-1.89,1.459,.31,1.103),
        (-1.32,1.677,.34,1.314),(FRONT-.012,1.784,.325,1.45),
        (FRONT+.012,1.786,.325,1.45),(BACK-.012,2.025,.291,1.45),
        (BACK+.012,2.028,.304,1.438),(3.36,2.162,.333,1.46),
        (3.99,2.347,.318,1.54),(4.34,2.514,.308,1.59),
        (4.72,2.814,.28,1.633),(6.356,4.592,.195,1.636),
        (6.557,4.718,.176,1.615),(7.36,4.678,.14,1.571)]
    for s,door in zip(SIDES,DOORS):
        for start,end,owner,label in [(0,4,'Root','Foredeck'),(5,6,door,'Backbone'),(7,14,TAIL,'Fin')]:
            key=owner,label
            spans=[]
            for j in range(start,end+1):
                z,top,w,base=rows[j]
                sweep={12:.102,13:.246,14:1}.get(j,0)
                split=.005 if owner==door else 0
                foot=min(.351,w*1.163+.036*(top-base))
                spans.append(np.array([[split,top,z],[w*.61,top,z],[w*.91,top-.084,z-.608*sweep*.084/(top-base)],
                   [foot,base,z-.608*sweep],[split,base,z-.608*sweep]])*[s,1,1])
            face(key,spans[0],-Z,'slot',X)
            for a,b in zip(spans,spans[1:]):
                for i,(direction,role) in enumerate([(Y,'pearl'),(Y+s*X,'silver'),(s*X,'ice'),(-Y,'dark'),(-s*X,'slot')]):
                    if i==4 and owner!=door:
                        continue
                    if i==3 and owner=='Root':
                        continue
                    k=(i+1)%5
                    face(key,[a[i],a[k],b[k],b[i]],direction,role,b[i]-a[i])
            face(key,spans[-1],Z,'steel')
        # A short swept fillet and three tapered flutes echo the side
        # emblem. They sit clear of the mantle on the fin itself.
        key=TAIL,'Fin details'
        def ridge(shape):
            rim=np.array([[s*(.349-.047*(y-2.22)-.026*(z-4.81)),y,z] for z,y in shape])
            foot=rim-s*.117*X
            band(key,foot,rim,'steel')
            face(key,rim,s*X,'edge',Z)
        ridge([(4.996,2.911),(6.908,2.999),(6.93,3.065),(5.15,3.018)])
        for i in range(3):
            z=5.1+.262*i
            ridge([(z,2.864),(z+.119,2.868),(z+.011,2.428),(z-.046,2.378)])
        key='Root','Pauldron'
        rows2=[]
        for z,x,top,base,w in [(-2.52,.598,.969,.688,.11),(-1.96,.79,1.289,.81,.192),
                   (-1.229,.921,1.54,1.072,.231),(-.443,.995,1.652,1.268,.252),
                   (.932,1.073,1.732,1.303,.264),(2.488,1.106,1.826,1.334,.285),
                   (3.418,1.134,1.781,1.29,.274),(4.058,1.10,1.586,1.226,.191)]:
            rows2.append(np.array([[x-w,base,z],[x-.805*w,top-.066,z],[x-.54*w,top,z],
                [x+.358*w,top,z],[x+.776*w,top-.095,z],[x+w,base,z]])*[s,1,1])
        face(key,rows2[0],-Z,'shell')
        for a,b in zip(rows2,rows2[1:]):
            band(key,a,b,['indigo','edge','shell','bright','haze','dark'])
        face(key,rows2[-1],Z,'steel')



def wings():
    # The moving panels overlap as on or_elite. The outboard edge of each
    # panel is just a closed end face. No inner skins, sockets or cuffs.
    for s in SIDES:
        prefix='Li_port' if s<0 else 'Li_star'
        for i,(radii,half) in enumerate([([1.088,1.837,3.185],.246),
                                         ([2.968,4.811],.158),([4.592,7.194,7.619],.083)]):
            key=prefix+'_wing'+str(i+1)+'_lod1','Wing panel'
            sections=[]
            for r in radii:
                y=-.738-.43*(r-1.70)
                lead=-1.195+.922*(r-1.70)+.139*i
                trail=6.273-.146*(r-1.70)-.123*i
                if r<1.10:
                    lead=-2.244
                    trail=6.136
                if r>7.2:
                    y+=.466
                    lead+=.109
                    trail+=.124
                sections.append(np.array([[s*r,y+half,lead+.095],[s*r,y+half,trail],
                    [s*r,y-half,trail-.019],[s*r,y-half,lead+.048],[s*r,y,lead]]))
            face(key,sections[0],-s*X,'steel',Z)
            for a,b in zip(sections,sections[1:]):
                tip=b[0,1]>a[0,1]
                for j,role in enumerate(['haze' if tip else 'wing','edge','ice','indigo','bright']):
                    k=(j+1)%5
                    q=np.array([a[j],a[k],b[k],b[j]])
                    direction=q.mean(0)-.5*(a.mean(0)+b.mean(0))
                    face(key,q,direction,role,Z if j in (0,2) else b[j]-a[j])
            face(key,sections[-1],s*X,'steel',Z)


def frieze(s,z,height,offset):
    w=np.interp(z,STATIONS[:,0],STATIONS[:,3])
    lower=np.interp(z,STATIONS[:,0],STATIONS[:,5])
    return np.array([s*(w-.343*height+offset),lower+height,z])


def insignia():
    for s in SIDES:
        key='Root','Sunburst'
        z0=1.195
        def stamp(outline,finish,depth):
            base=np.array([frieze(s,z0+z,y,-.041) for z,y in outline])
            tip=np.array([frieze(s,z0+z,y,depth) for z,y in outline])
            tip+=.058*(tip.mean(0)-tip)
            band(key,base,tip,'steel')
            face(key,tip,s*X,finish,Z)
        for i in range(-3,4):
            angle=math.radians(i*20)
            d=np.array([math.sin(angle),math.cos(angle)])
            tangent=np.array([d[1],-d[0]])
            length=[.987,1.024,1.077,1.192][abs(i)]
            outline=[[0,.143]+h*d+q*tangent
                     for h,q in ((.258,-.021),(length,-.129),(length,.129),(.258,.021))]
            stamp(outline,'silver' if abs(i)<2 else 'edge',.078)
        stamp([(-.32,.031),(.32,.031),(.454,.214),(0,.311),(-.454,.214)],'indigo',.09)
        border=[]
        for i in range(10):
            t=math.pi*i/5
            size=.182 if i%2==0 else .088
            border.append(frieze(s,z0+size*math.sin(t),.189+size*math.cos(t),.078))
        for i in range(10):
            face(key,[frieze(s,z0,.189,.174),border[i-1],border[i]],s*X,'silver' if i%2 else 'edge')
        for d in SIDES:
            for i,(start,end) in enumerate([(.53,2.88),(.793,2.61),(1.095,2.33)]):
                y=.079+.137*i
                end-=.286 if d<0 else 0
                outline=[(d*z,h) for z,h in [(start,y),(end,y),(end-.174,y+.072),(start+.119,y+.072)]]
                stamp(outline,'silver',.102)


def motor(key,profile,rings,center):
    # The outer skin ends in one inward bevel. The backscreen is behind
    # this edge and the last section is shared by the lip and throat.
    edges=[]
    for z,scale,shift in rings:
        edges.append(np.array([[sign*x*scale,(y-center)*scale+center+shift,z]
                                for sign in [1,-1] for x,y in profile[::sign]]))
    face(key,edges[0],-Z,'dark')
    for a,b in zip(edges[:-3],edges[1:-2]):
        band(key,a,b,['pearl','indigo','recess','indigo','pearl','alloy'])
    band(key,edges[-3],edges[-2],'edge')
    band(key,edges[-2],edges[-1],'slot',inside=True)
    face(key,edges[-1],Z,'screen',X)


def stern():
    motor((ENGINES[0],'Upper motor'),[(.69,1.531),(1.168,-.048),(.343,-.794)],
          [(5.239,1.209,.067),(6.437,1.221,.082),(7.932,1.126,.025),
           (8.949,1.043,0),(9.244,.817,0),(8.752,.817,0)],.221)
    motor((ENGINES[1],'Lower motor'),[(.236,-.806),(.778,-1.301),(.466,-2.367)],
          [(4.527,1.014,.182),(5.87,1.188,.044),(7.08,1.117,.012),
           (7.948,1.055,0),(8.163,.81,0),(7.822,.81,0)],-1.476)
    # The keel sweeps continuously down into the lower engine.
    key='Root','Ventral fairing'
    keel=[]
    for z,top,low,w in [(-2.575,-1.063,-1.389,.283),(-1.628,-1.118,-1.494,.536),
            (-.106,-1.159,-1.749,.715),(1.884,-1.317,-1.939,.83),
            (3.427,-1.263,-2.008,.837),(4.235,-1.204,-2.146,.793),
            (5.741,-1.24,-2.458,.618),(6.493,-1.08,-2.288,.506)]:
        keel.append(np.array([[s*x,y,z] for s in SIDES for x,y in
               [(w,top),(.98*w,low+.224),(.713*w,low+.063),(.347*w,low)][::-s]]))
    for a,b in zip(keel,keel[1:]):
        band(key,a,b,['haze','edge','ice','indigo','ice','edge','haze','dark'],skip=(7,))
    face(key,keel[0],-Z,'steel')
    face(key,keel[-1],Z,'dark')
    # Smaller return under the overhanging shoulder, tied into both nacelles.
    for s in SIDES:
        key=ENGINES[1],'Lower shroud'
        cross=[]
        for z,x,y,b in [(4.407,1.06,-.936,-1.363),(5.548,1.36,-.628,-2.099),
                        (6.16,1.261,-.63,-1.949),(7.632,.871,-.791,-1.282)]:
            cross.append(np.array([[.24,y,z],[x-.17,y,z],[x,y-.128,z],
                          [x-.163,b+.063,z],[x-.262,b,z],[.226,b+.108,z]])*[s,1,1])
        for a,b in zip(cross,cross[1:]):
            band(key,a,b,['recess','edge','haze','edge','steel','dark'])
        face(key,cross[0],-Z,'steel')
        face(key,cross[-1],Z,'pearl')
        # The dark inlet sits in the lower shroud. The native artwork opens
        # toward the wide end. Follow the taper of the underlying plate.
        uv=[(581,271),(751,237),(823,237),(823,442),(581,401)]
        normal=unit(np.array([s,-.180,.24]))
        across=unit(np.array([s*.24,0,-1]))
        down=-s*unit(np.cross(normal,across))
        origin=np.array([s*1.177,-.922,6.99])
        grille=np.array([origin+.00412*((u-581)*across+(v-237)*down) for u,v in uv])
        back=grille-.223*normal
        key=ENGINES[1],'Streamlined grille'
        band(key,back,grille,'steel')
        detail(key,grille,normal,uv,'elite_256LB')



def mantle():
    # z, crown, chine, extrapolated width at y=0. The break in plan at
    # 5.85 separates two flat inlays. Below them the deep bevel folds under.
    rows=[(2.51,1.899,1.477,1.753),(3.29,2.008,.995,2.014),
          (4.209,2.101,.372,2.208),(5.336,2.129,-.291,2.265),
          (5.85,2.132,-.273,2.291),(7.303,2.044,.283,1.8551),
          (8.202,1.922,.671,1.5854),(8.542,1.768,.813,1.4834)]
    for s in SIDES:
        key=ENGINES[0],'Engine mantle'
        sections=[]
        for z,high,low,w in rows:
            h=min(.311,(high-low)*.322)
            bevel=min(.191,(high-low)*.214)
            x=w-.31*(high-h)
            knee=w-.31*(low+bevel)
            sections.append(np.array([[0,high,z],[x*.681,high,z],[x-.17,high-.231*h,z],
                [x-.055,high-.551*h,z],[x,high-h,z],[knee,low+bevel,z],
                [knee-.112,low+.033,z],[knee-.256,low,z],[0,low+.122,z]])*[s,1,1])
        face(key,sections[0],-Z,'edge',X)
        for a,b in zip(sections,sections[1:]):
            for i,role in enumerate(['shell','pearl','bright','haze','ice','edge','indigo','recess']):
                out=[Y,Y,Y+s*X,Y+s*X,s*X,s*X-Y,-Y,-Y][i]
                face(key,[a[i],a[i+1],b[i+1],b[i]],out,role,b[i]-a[i])
        face(key,sections[-1],Z,'steel',X)

        # Trace the steps of the original feathers. Cut the plate into
        # strips at the painted ribs so the breaks show in silhouette too.
        normal=unit(np.array([s,.31,-.0506]))
        along=unit(np.array([s*.0506,0,1]))
        down=unit(np.cross(normal,along))*s
        origin=np.array([s*(2.218-.31*1.783),1.783,4.413])
        def feather(u,v):
            return origin+.00795*((u-839)*along+(v-245)*down)
        item=ENGINES[0],'Stepped feathers'
        segments=[[(839,245),(1015,245),(1015,278),(1004,282),(864,331),(839,339)],
            [(864,331),(1004,282),(1004,313),(999,316),(884,387),(864,399)],
            [(884,387),(999,316),(999,344),(991,350),(917,403),(884,426)],
            [(917,403),(991,350),(991,374),(917,436)]]
        for strip in segments:
            art=np.array([feather(*p) for p in strip])
            tip=art+.057*normal
            for i in range(1,len(strip)-1):
                detail(item,tip[[0,i,i+1]],normal,[strip[0],strip[i],strip[i+1]])
            for i,a in enumerate(strip):
                b=strip[i-1]
                if any(a in row and b in row for row in segments if row is not strip):
                    continue
                panel=[tip[i-1],tip[i],art[i]-.033*normal,art[i-1]-.033*normal]
                face(item,panel,np.cross(tip[i]-tip[i-1],normal)*s,'steel')

        # Continue the flutes across the turn of the shoulder. Each
        # ridge runs into the metal of the cowl at both ends.
        key=ENGINES[0],'Mantle flutes'
        for y,start,end in [(1.572,5.846,8.34),(1.292,5.84,7.972),(.999,5.811,7.482)]:
            def bar(z,h,d):
                return np.array([s*(2.291-.3*(z-5.85)-.31*h+d),h,z])
            shape=[(start,y-.083),(end-.179,y-.056),(end,y+.024),(start+.052,y+.043)]
            back=np.array([bar(z,h,-.048) for z,h in shape])
            tip=np.array([bar(z,h,.078) for z,h in shape])
            tip+=.042*(tip.mean(0)-tip)
            band(key,back,tip,'steel')
            face(key,tip,s*X,'silver',Z)


def prepare():
    read_controls(OUT)
    hull(cabin())
    bay()
    spine()
    wings()
    insignia()
    stern()
    mantle()
    counts=defaultdict(int)
    for (owner,label),panels in groups.items():
        counts[label]+=sum(len(points)-2 for _,points in panels)
    save(OUT,soft_edges,revision=2,by_surface=counts)


if __name__=='__main__':
    prepare()
