"""Confederation 03. Stepped forebody, folded side plates and long hexagonal exhausts."""
from collections import defaultdict
import math
import numpy as np

from li_pir_elite_dx import (OUT as FIRST, DEFENDER, MAT, ENV, ENGINES, DOORS, TAIL, GLASS,
    X,Y,Z,SIDES,FRONT,BACK,HINGE,DECK,groups,paint,audit,unit,face,band,read_controls,save)


OUT = FIRST.parent/'dx37_dx38_03'
paint.update({
    'skin':('elite_256',458,693,108),
    'shade':('elite_256LB',744,896,108),
    'rail':('elite_256',462,726,123),
    'seam':('freighter1D',183,733,121),
    'accent':('freighter1W',162,666,147),
    'lip':('elite_256',361,639,149),
    'shell':('elite_256',474,699,117),
    'ice':('elite_256LB',493,687,116),
    'screen':('engine_grill01',512,512,434)
})


def chart(key,points,normal,material,uv):
    p=np.asarray(points)
    tex=np.asarray(uv)/1024
    if np.cross(p[1]-p[0],p[2]-p[0])@normal<0:
        p=p[::-1]
        tex=tex[::-1]
    groups[key].append((material,np.column_stack((p,tex))))


def roof(key,points,normal=Y,material='elite_256LB'):
    # Signed X, shared across the two closed doors, centre rib, fore and aft decks.
    uv=[[518+(z-.403)*110,712+x*111] for x,y,z in points]
    chart(key,points,normal,material,uv)


def cabin():
    # Keep the native frame, its normals and all glass. In the concept
    # the metal over the cockpit continues directly into the side armour.
    scene,mats,_=audit.load(dict(model=str(DEFENDER),materials=[str(MAT),str(ENV)]))
    angle=math.radians(3.35)
    c,s=math.cos(angle),math.sin(angle)
    rot=np.array([[1,0,0],[0,c,s],[0,-s,c]])
    pivot=np.array([0,0,-4.40])
    move=np.array([0,-.496,-1.23])
    edge=[]
    for group in scene:
        material=mats[group['material']]['name']
        if material=='L_glass':
            key=GLASS,'Defender glazing'
        elif group['part'].lower().startswith('li_elite_'):
            key='Root','Cockpit liner' if material=='metal03' else 'Defender frame'
        else:
            continue
        for t in group['corners']:
            if t[:,2].max()>(-2.40 if key[1]=='Cockpit liner' else -2.65):
                continue
            p=(t[:,:3]-pivot)@rot.T+pivot+move
            n=t[:,3:6]@rot.T
            uv=t[:,6:8]
            if key[1]=='Defender frame':
                if material=='elite_256':
                    edge.extend(p[t[:,2]>-2.68])
                # Map the metal and inset faces into the same pale panel
                # field. Keep the original UV seam directions on the frame.
                finish='elite_256'
                if material=='weaponplate2':
                    if np.ptp(uv[:,0])>.41 and np.ptp(uv[:,1])>.41:
                        finish=material
                    else:
                        uv=(np.array([329,615])+uv*108)/1024
                elif material not in ('elite_256','elite_256LB'):
                    raise ValueError(material)
            else:
                finish='freighter1D' if material=='metal03' else material
            groups[key].append((finish,np.column_stack((p,uv,n))))
    assert len(groups[GLASS,'Defender glazing'])==105
    edge=np.unique(edge,axis=0)
    assert len(edge)==8
    return edge


# A long, slightly inclined side face carries the seven rays. Its upper
# and lower edges keep a continuous rake through the bay and wing roots.
def flank(z,h):
    return [1.804+.018*z-.224*h,-.248+.044*z+h,z]


def shoulder(z,t,b,w,upper,lower):
    return np.array([[0,t,z],[HINGE,t,z],[w-.518,t,z],
         [w-.224*(upper-lower),upper,z],[w,lower,z],
         [w-.163,lower-.388,z],[w*.453,b,z],[0,b,z]])


def hull(edge):
    stations=[shoulder(-2.356,1.063,-1.561,1.526,.674,-.461)]
    for z,deck,bottom in [(-1.492,1.303,-1.473),(FRONT,DECK,-1.421),
                           (BACK,DECK,-1.575),(3.81,1.534,-1.724)]:
        w,lower,_=flank(z,0)
        stations.append(shoulder(z,deck,bottom,w,lower+1.322,lower))
    stations.extend([shoulder(5.129,1.46,-1.828,1.674,1.022,-.266),
                     shoulder(6.175,1.201,-1.809,1.361,.821,-.372)])
    for s in SIDES:
        key='Root','Stepped yoke'
        # Fold the actual eight-corner cockpit seam out to a wide Z-shaped
        # cheek. The offsets form two mitred steps in the continuous hull.
        a=edge[edge[:,0]*s>0]
        a=a[np.argsort(-a[:,1])]*[s,1,1]
        join=np.array([[0,a[0,1],a[0,2]],*a,[0,a[-1,1],a[-1,2]]])
        rows=[join]
        for z,w,top,base,lean in [
            (-3.881,1.145,.903,-1.538,.304),
            (-3.604,1.209,.945,-1.562,.313),
            (-3.531,1.142,.893,-1.482,.316),(-3.375,1.299,1.031,-1.609,.335),
            (-3.059,1.381,1.094,-1.647,.36),(-2.989,1.327,1.018,-1.551,.356)]:
            rows.append(np.array([[0,top,z],[w*.626,top,z],[w,-.199,z+lean],
                   [w*.724,base+.176,z+.124],[w*.567,base,z+.099],[0,base,z+.099]]))
        for j,(a,b) in enumerate(zip(rows,rows[1:])):
            role=['rail','skin','seam','shade','skin','shade'][j]
            for i,n in enumerate((Y,X+Y,X,X-Y,-Y)):
                if i in (0,4) and 0<j<5:
                    if s<0:
                        continue
                    v=1 if i==0 else 4
                    panel=np.array([a[v]*[-1,1,1],a[v],b[v],b[v]*[-1,1,1]])
                else:
                    panel=np.array([a[i],a[i+1],b[i+1],b[i]])*[s,1,1]
                finish='shade' if role=='skin' and i>=3 else role
                if j==0:
                    # Use the same physical diagonal in both views of the
                    # steep first crease, and unwrap both halves separately.
                    for tri in (panel[[0,1,2]],panel[[0,2,3]]):
                        face(key,tri,n*[s,1,1],finish)
                else:
                    face(key,panel,n*[s,1,1],finish,panel[1]-panel[0])
        key='Root','Side armour'
        join=rows[-1]*[s,1,1]
        rows=[p*[s,1,1] for p in stations]
        a=rows[0]
        # Two extra corners emerge from the shoulder and carry through
        # to the deck and lower wing root.
        for points,normal,role in [
            ([join[0],join[1],a[1],a[0]],Y,'skin'),
            ([join[1],a[2],a[1]],Y,'skin'),
            ([join[1],join[2],a[3],a[2]],Y+s*X,'skin'),
            ([join[2],a[4],a[3]],s*X,'skin'),
            ([join[2],join[3],a[5],a[4]],s*X,'shade'),
            ([join[3],join[4],a[6],a[5]],s*X-Y,'seam'),
            ([join[4],join[5],a[7],a[6]],-Y,'skin')]:
            face(key,points,normal,role)
        for j,(a,b) in enumerate(zip(rows,rows[1:])):
            for i,role in enumerate(['shell','skin','skin','ice','shade','skin','shade']):
                if i==0 and j==2:
                    continue
                if i==6 or i==0 and j<4:
                    if s<0:
                        continue
                    v=1 if i==0 else 6
                    panel=[a[v]*[-1,1,1],a[v],b[v],b[v]*[-1,1,1]]
                else:
                    panel=[a[i],a[i+1],b[i+1],b[i]]
                outward=[Y,Y,Y+s*X,s*X,s*X-Y,s*X-Y,-Y][i]
                if i<2 and j<4:
                    roof(key,panel,outward)
                elif i==3 and 1<=j<=3:
                    uv=[[374+(z+.45)*115,589+(y+.248-.044*z)*118] for x,y,z in panel]
                    chart(key,panel,outward,'elite_256',uv)
                elif i==6:
                    uv=[[52+105*(z+2.356),697+105*x] for x,y,z in panel]
                    chart(key,panel,outward,'elite_256LB',uv)
                elif i==5:
                    uv=[[51+105*(z+2.356),603+105*(.72*s*x+.695*(y+1.57))] for x,y,z in panel]
                    chart(key,panel,outward,'elite_256',uv)
                else:
                    face(key,panel,outward,role,b[i]-a[i])
        face(key,rows[-1][[0,2,3,4,5,6,7]],Z,'skin',X)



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
        roof((owner,'Bay lid'),lid)
        band((owner,'Bay lid'),lid,bottom,'dark')
        face((owner,'Bay lid'),bottom,-Y,'liner',Z)
    for z,normal in [(a,Z),(b,-Z)]:
        face(key,[[-HINGE,low,z],[HINGE,low,z],[HINGE,DECK,z],[-HINGE,DECK,z]],normal,'hold',X)
    face(key,[[-HINGE,low,a],[HINGE,low,a],[HINGE,low,b],[-HINGE,low,b]],Y,'liner',Z)


def deck():
    # The narrow centre strip splits along the bay. The two outboard
    # strips never form the roof edge. The shelf outside them is separate.
    for s,door in zip(SIDES,DOORS):
        for owner,label,rows in [
            ('Root','Centre ramp',[(-2.968,1.001,.893),(-1.607,1.542,1.161),
                                    (FRONT-.012,1.665,1.46)]),
            (door,'Centre rib',[(FRONT+.012,1.666,1.46),(BACK-.012,1.831,1.46)]),
            (TAIL,'Dorsal blade',[(BACK+.012,1.834,1.472),(4.247,1.99,1.368),
                 (4.729,2.171,1.336),(6.753,4.489,1.197),(7.667,4.489,1.122)])]:
            key=owner,label
            spans=[]
            for z,t,b in rows:
                inner=.005 if owner==door else 0
                sweep=.321 if z>7 else .136 if z>6 else 0
                width=.146 if z>6 else .207
                spans.append(np.array([[inner,t,z],[width,t,z],
                    [.247,b,z-sweep],[inner,b,z-sweep]])*[s,1,1])
            for a,b in zip(spans,spans[1:]):
                p=[a[0],a[1],b[1],b[0]]
                uv=[[301+79*(z+max(z-4.729,0)*.518-max(z-6.753,0)*.518),933+x*79] for x,y,z in p]
                chart(key,p,Y,'elite_256',uv)
                p=[a[1],a[2],b[2],b[1]]
                chart(key,p,s*X,'elite_256LB',[[332+82*z,960-82*(y-1.32)] for x,y,z in p])
                if owner==door:
                    face(key,[a[0],a[3],b[3],b[0]],-s*X,'shade',Z)
                if owner==TAIL and a[0,2]>3:
                    face(key,[a[2],a[3],b[3],b[2]],-Y,'shade',Z)
            face(key,spans[0],-Z,'shade')
            face(key,spans[-1],Z,'skin')

        # One unbroken ledge at the outside corner, with a swept start.
        key='Root','Deck edge'
        rows=[]
        for z,x,y,w in [(-2.715,1.077,.85,.206),(-1.394,1.583,1.165,.337),
                        (2.513,1.649,1.346,.382),(3.262,1.448,1.198,.319)]:
            rows.append(np.array([[x-w,y+.146,z],[x,y,z],[x-.025,y-.087,z],
                                  [x-w-.084,y-.163,z]])*[s,1,1])
        for a,b in zip(rows,rows[1:]):
            p=[a[0],a[1],b[1],b[0]]
            chart(key,p,Y,'elite_256',[[427+133*z,908+133*(.91*s*x-.414*y-.77)] for x,y,z in p])
            face(key,[a[1],a[2],b[2],b[1]],s*X,'shade',b[1]-a[1])
            face(key,[a[2],a[3],b[3],b[2]],-Y,'seam',b[2]-a[2])
        face(key,rows[0],-Z,'skin')
        face(key,rows[-1],Z,'shade')
        key='Root','Side rib'
        rows=[]
        for z,x,top,bottom in [(-1.91,.774,1.148,1.022),(-.49,.97,1.669,1.344),
                      (2.281,1.004,1.73,1.357),(3.141,1.125,1.493,1.296)]:
            rows.append(np.array([[x-.171,bottom,z],[x-.108,top,z],
                [x+.104,top,z],[x+.174,bottom,z]])*[s,1,1])
        for a,b in zip(rows,rows[1:]):
            face(key,[a[0],a[1],b[1],b[0]],-s*X,'seam',b[1]-a[1])
            p=[a[1],a[2],b[2],b[1]]
            chart(key,p,Y,'elite_256',[[409+138*z,685+135*(s*x-.96)] for x,y,z in p])
            face(key,[a[2],a[3],b[3],b[2]],s*X,'shade',b[2]-a[2])


def wing_uv(r,z,underside):
    # One common sheet per side, in the deployed coordinate system. Ignore
    # thickness steps, but unfold the raised tip by its real edge length.
    run=(min(r,7.194)-1.116)*math.hypot(1,.43)
    run+=max(0,r-7.194)*math.hypot(1,.466/.425-.43)
    # Align the leading edge with the long axis of the lower elite panel.
    a,b=.738,.675
    fore=z+1.79
    u=65+82*(a*run+b*fore)
    v=534+79*(a*fore-b*run)
    return [1024-u if underside else u,v]


def wings():
    # The three sections are simple closed wedges, sliding with overlap.
    # Four corners at each end, plus one fold at the outermost tip.
    for s in SIDES:
        prefix='Li_port' if s<0 else 'Li_star'
        for i,(radii,half) in enumerate([([1.116,3.185],.218),
                ([2.968,4.811],.142),([4.592,7.194,7.619],.079)]):
            key=prefix+'_wing'+str(i+1)+'_lod1','Wing panel'
            rows=[]
            for r in radii:
                y=-.738-.43*(r-1.70)
                lead=-1.195+.922*(r-1.70)+.139*i
                trail=6.273-.146*(r-1.70)-.123*i
                if r>7.2:
                    y+=.466
                    lead+=.109
                    trail+=.124
                rows.append(np.array([[s*r,y+half,lead+.095],[s*r,y+half,trail],
                    [s*r,y-half,trail-.055],[s*r,y-half,lead]]))
            cap=rows[0]
            uv=[[76+113*(z+1.79),669+113*(y-cap[0,1])] for x,y,z in cap]
            chart(key,cap,-s*X,'elite_256LB',uv)
            for a,b in zip(rows,rows[1:]):
                for j in range(4):
                    k=(j+1)%4
                    q=np.array([a[j],a[k],b[k],b[j]])
                    out=q.mean(0)-.5*(a.mean(0)+b.mean(0))
                    if j in (0,2):
                        uv=[wing_uv(s*x,z,j==2) for x,y,z in q]
                        chart(key,q,out,'elite_256LB' if j==0 else 'elite_256',uv)
                    else:
                        # Unroll the narrow trim on its own plane. Align U
                        # to the fold between sections, preserving edge length.
                        up=unit(a[0]-a[3] if j==3 else a[1]-a[2])
                        run=unit(b[j]-a[j])
                        run=unit(run-up*(run@up))
                        u=31+(a[0,0]*s-1.116)*(132 if j==3 else 107)
                        v=897 if j==3 else 713
                        uv=[[u+96*((p-a[j])@run),v+96*((p-a[j])@up)] for p in q]
                        chart(key,q,out,'elite_256',uv)
            face(key,rows[-1],s*X,'skin',Z)


def exhaust(index,cy,length,radius):
    # The long six flats of 01 continue right up to a narrow chamfer.
    # The lip sits inside that envelope, with no external collar.
    key=ENGINES[index],'Upper motor' if index==0 else 'Lower motor'
    def ring(z,k):
        angle=np.deg2rad(np.arange(6)*60)
        return np.column_stack((radius*k*np.cos(angle),cy+radius*k*np.sin(angle),np.full(6,z)))
    root=ring(5.176,1.116)
    outer=ring(length-.058,.957)
    lip=ring(length,.883)
    inner=ring(length-.32,.851)
    face(key,root,-Z,'shade',X)
    for i in range(6):
        j=(i+1)%6
        p=[root[i],root[j],outer[j],outer[i]]
        n=(root[i]+root[j])*.5-[0,cy,root[i,2]]
        v=unit(root[j]-root[i])
        start=[63,40,58,214,306,235][i]
        level=[542,832,607,582,867,661][i]
        uv=[[start+119*(q[2]-5.176),level+119*((q-root[i])@v)] for q in p]
        chart(key,p,n,'elite_256' if i<3 else 'elite_256LB',uv)
    band(key,outer,lip,'lip')
    band(key,lip,inner,'dark',inside=True)
    face(key,inner,Z,'screen',X)


def stern():
    exhaust(0,.176,10.113,1.002)
    exhaust(1,-1.328,8.739,.665)
    # A thin saddle below the dorsal blade. The deep side is a folded
    # plate. Keep daylight between its back and the taper of the motor.
    for s in SIDES:
        key='Root','Aft deck'
        for a,b in [
            ((4.918,1.456,.82,.836),(6.105,1.349,.746,.854)),
            ((6.105,1.349,.746,.854),(7.935,1.133,.466,.85))]:
            rows=[]
            for z,y,w,bottom in [a,b]:
                rows.append(np.array([[0,y,z],[w,y,z],[w+.241,bottom,z],[0,bottom,z]])*[s,1,1])
            band(key,*rows,['skin','shade','shade','shade'],skip=(3,))
        face(key,rows[-1],Z,'shade')
        key='Root','Lower fairing'
        rows=[]
        for z,w,top,low in [(4.18,1.087,-.677,-1.369),(5.391,1.269,-.554,-1.859),
                            (7.268,.712,-.662,-.987)]:
            rows.append(np.array([[.246,top,z],[w,top,z],[w-.186,low,z],[.247,low,z]])*[s,1,1])
        for a,b in zip(rows,rows[1:]):
            band(key,a,b,['rail','ice','shade','dark'])
        face(key,rows[0],-Z,'shade')
        face(key,rows[-1],Z,'shade')


def mantle_x(z,y):
    return 1.988-.213*y+(.069 if z<5.325 else -.238)*(z-5.325)


def mantle():
    for s in SIDES:
        key='Root','Folded cowl'
        rows=[]
        for z,y,b,w in [(2.532,1.637,1.415,1.111),(5.325,1.708,-.218,.693),(8.365,1.366,1.02,.684)]:
            x=mantle_x(z,y)
            knee=mantle_x(z,b)
            rows.append(np.array([[w,y,z],[x,y,z],[knee,b,z],
                [knee-.083,b+.013,z],[x-.062,y-.105,z],[w,y-.105,z]])*[s,1,1])
        for a,b in zip(rows,rows[1:]):
            # Hard fold under a thin top return, no rounded bevel rings.
            for i,role,n in [(0,'skin',Y),(1,'ice',s*X),(2,'rail',-Y),
                            (3,'shade',-s*X),(4,'shade',-Y),(5,'seam',-s*X)]:
                j=(i+1)%6
                panel=[a[i],a[j],b[j],b[i]]
                if i==0:
                    chart(key,panel,n,'elite_256',[[78+123*(z-2.5),688+121*(s*x-.83)] for x,y,z in panel])
                elif i==1:
                    chart(key,panel,n,'elite_256LB',[[122+127*(z-2.5),545+130*(1.71-y)] for x,y,z in panel])
                else:
                    face(key,panel,n,role,b[i]-a[i])
        for ring,n in [(rows[0],-Z),(rows[-1],Z)]:
            face(key,ring[[0,1,4,5]],n,'rail',X)
            face(key,ring[[1,2,3,4]],n,'skin',X)



def crest(key,side,outline,finish='rail',depth=.052):
    # A shallow stamped quadrilateral. Its ridge is part of the silhouette.
    # Bury the perimeter in its supporting plane, leaving no back wall.
    q=np.array(outline)
    p=q.mean(0)+side*depth*X
    for i in range(len(q)):
        face(key,[q[i-1],q[i],p],side*X,finish if i%2 else 'rail')


def relief():
    for s in SIDES:
        key='Root','Dixie relief'
        def at(z,h):
            x,y,z=flank(z+1.013,h)
            return np.array([s*(x-.006),y,z])
        # Each of the seven rays has two facets meeting on a raised spine.
        for i in range(-3,4):
            t=math.radians(20*i)
            d=np.array([math.sin(t),math.cos(t)])
            v=np.array([d[1],-d[0]])
            length=[1.007,1.052,1.12,1.257][abs(i)]
            q=[at(*([0,.122]+u*d+w*v)) for u,w in
               [(.268,-.019),(length,-.141),(length,.141),(.268,.019)]]
            crest(key,s,q,'accent' if abs(i)==1 else 'shade',.103)
        for direction in SIDES:
            for j,(start,end) in enumerate([(.54,2.526),(.765,2.278),(1.084,1.993)]):
                h=.088+.141*j
                q=[at(direction*z,y) for z,y in
                    [(start,h),(end,h),(end-.182,h+.082),(start+.134,h+.082)]]
                crest(key,s,q,'shade',.066)
        # A small relief star with its points seated directly in the flank.
        centre=at(0,.224)+s*.117*X
        star=[]
        for i in range(10):
            t=math.pi*i/5
            size=.208 if i%2==0 else .094
            star.append(at(size*math.sin(t),.224+size*math.cos(t)))
        for i in range(10):
            face(key,[star[i-1],star[i],centre],s*X,'accent' if i%2 else 'seam')
        # Three short flutes below the fin's sharp shoulder line.
        key=TAIL,'Fin relief'
        def on_fin(z,y):
            return [s*(.247-.032*(y-1.25)-.008),y,z]
        q=[on_fin(z,y) for z,y in [(5.419,2.774),(7.415,2.774),(7.41,2.882),(5.542,2.882)]]
        crest(key,s,q,'accent',.064)
        for z in [5.497,5.759,6.021]:
            crest(key,s,[on_fin(z,2.693),on_fin(z+.156,2.693),on_fin(z-.056,2.166)],'lip',.064)
        # The cowl flutes follow its rear plane, ending at the diagonal.
        key='Root','Cowl relief'
        for i,(start,end) in enumerate([(5.462,8.107),(5.527,7.598),(5.592,6.958)]):
            q=[]
            for z,h in [(start,0),(end-.176,0),(end,.124),(start+.09,.124)]:
                y=1.366-.257*i-.101*(z-5.325)+h
                q.append([s*(mantle_x(z,y)-.005),y,z])
            crest(key,s,q,'accent',.096)
        # A smaller pair over the second motor.
        key='Root','Lower relief'
        for i in range(2):
            q=[]
            for z,h in [(5.508,0),(7.026-.389*i,0),(6.912-.389*i,.096),(5.601,.096)]:
                t=(z-5.391)/(7.268-5.391)
                y=-.934-.216*i+h
                x=1.269-.557*t-.186*(-.554-.108*t-y)/(1.305-.98*t)
                q.append([s*(x-.013),y,z])
            crest(key,s,q,'lip',.082)


def prepare():
    read_controls(OUT)
    hull(cabin())
    bay()
    deck()
    wings()
    stern()
    mantle()
    relief()
    counts=defaultdict(int)
    for (owner,label),panels in groups.items():
        counts[label]+=sum(len(points)-2 for _,points in panels)
    save(OUT,revision=3,by_surface=counts)


if __name__=='__main__':
    prepare()
