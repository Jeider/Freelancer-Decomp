"""LF47/04. Refit the approved /03 shell, in Freelancer coordinates."""
import json
from pathlib import Path
import numpy as np
from li_freighter_lf47_03 import (OUT as SOURCE, WORK, ART, at, face, band, inner,
    mirror, pad, socket, section, side, objects, X, Y, Z, F, C, D, L, E, sha,
    SLIDES, unit, rectangle, audit, MAT, CAP, crc)

OUT = SOURCE.parent/'lf47_04'
BLEND = 'li_pir_freighter_04.blend'
SHA = '56f3a0a13da8859186009d27d78ed185fdcaefa59cce262cc62e8e11682b34eb'
CABIN = {'Rhino frame','Rhino glazing','Window liner'}
ART.update({
    'three': (F,213,35,800,233),
    'two': (F,415,35,805,233),
    'indicator': (F,619,35,806,232),
    'bank': (D,32,925,994,1000),
    'freight port': (F+'D',36,329,218,509),
    'lit port': (F+'W',40,330,210,499),
    'mechanism': (L+'D',809,30,990,212),
    'radial bay': (F,403,352,1014,722),
    'intake': (F+'W',243,805,654,873),
    'cowl': (L,185,532,667,792),
    'coolant': (C+'D',546,27,649,252),
    'grille': (C+'D',279,568,741,786),
    'gland': (C+'D',47,568,255,673),
    'technical': (C+'D',21,9,483,293),
    'clamp': (C+'D',781,136,983,283),
    'rear plate': (L+'D',172,308,675,512),
    'white': (D,356,627,673,670),
    'worklight': (D,372,309,611,360),
    'pin': (F+'D',39,355,210,484),
    'night': (L+'D',689,526,991,798),
})


def perimeter(rows,i):
    return np.array([rows[i+j][1][0][:3] for j in range(4)])


def opening(key,outer,aperture,role,depth=.12,frame='blue',lip='cream',turn=0):
    # A true square return, with an equal width rebate on all four sides.
    p=np.asarray(aperture)
    n=unit(np.cross(p[1]-p[3],p[2]-p[0]))
    w,h=np.linalg.norm(p[1]-p[0]),np.linalg.norm(p[3]-p[0])
    offset=min(.051,.099*min(w,h))
    band(key,outer,p,frame)
    step=inner(p,1-2*offset/w,1-2*offset/h)-n*offset*.73
    bed=step-n*(depth-offset*.73)
    band(key,p,step,lip)
    band(key,step,bed,'cast')
    pad(key,bed,role,turn)


def panel(x,a,b,v,t):
    return side(x,[(a,v),(b,v),(b,t),(a,t)])


def forecastle(rows):
    key='Root','Forecastle'
    for i,(name,verts) in enumerate(rows):
        if 123<=i<246:
            continue
        if i==60:
            # One rectangular reveal above a square rotary hatch. The two
            # jambs are continuous in elevation on each side of the cabin.
            opening(key,perimeter(rows,i),panel(2.18,1080,1104,836,850.5),
                    'two',.15,'indigo','steel')
        elif i==73:
            opening(key,perimeter(rows,i),panel(2.18,1080,1104,858.4,885),
                    'mechanism',.095,'indigo','edge')
        elif 60<=i<86:
            continue
        elif i==93:
            # The neighbouring face also borders the two recesses. Keep
            # its mid-height vertex and run a second bank under the bridge.
            a,b,c,d=perimeter(rows,i)
            d=np.array(rows[95][1][1][:3])
            top=panel(2.18,1109.3,1132.25,835.75,850.75)
            bottom=panel(2.18,1110,1131,858,877.35)
            middle=np.array(rows[96][1][2][:3])
            face(key,[a,b,top[1],top[0]],'blue')
            face(key,[b,c,bottom[2],bottom[1],top[2],top[1]],'blue')
            face(key,[c,d,bottom[3],bottom[2]],'blue')
            face(key,[a,top[0],top[3],bottom[0],bottom[3],d,middle],'blue',axis=Z)
            face(key,[*top[2:],bottom[0],bottom[1]],'blue',reverse=True)
            opening(key,top,inner(top,.975,.966),'pair',.15,'indigo','steel')
            opening(key,bottom,inner(bottom,.94,.87),'clamp',.091,'blue','cast')
        elif 93<i<=105:
            continue
        else:
            objects[key].append((name,np.array(verts)))
        if i==122:
            for mat,t in objects[key].copy():
                other=t[::-1].copy()
                other[:,[0,3]]*=-1
                objects[key].append((mat,other))


def keel(rows):
    key='Root','Transverse belly'
    for i,(name,verts) in enumerate(rows):
        t=np.array(verts)
        if i!=316:
            objects[key].append((name,t))
            continue
        # A glazed transverse band and a second inspection hatch on the
        # slope. Rectangles in its true plane, including their short walls.
        a,b,c,d=t[:,:3]
        top=(a+b)/2
        down=unit(c+d-a-b)
        def slot(w,first,last):
            return np.array([top+dy*down+dx*X for dx,dy in
                             [(-w,first),(w,first),(w,last),(-w,last)]])
        windows=slot(1.33,.183,.828)
        hatch=slot(.871,1.023,2.777)
        face(key,[a,b,windows[1],windows[0]],'blue')
        face(key,[b,c,hatch[2],hatch[1],windows[2],windows[1]],'sky')
        face(key,[c,d,hatch[3],hatch[2]],'blue')
        face(key,[d,a,windows[0],windows[3],hatch[0],hatch[3]],'sky')
        face(key,[windows[3],windows[2],hatch[1],hatch[0]],'indigo')
        opening(key,windows,inner(windows,.948,.937),'windows',.128,'blue','cast')
        opening(key,hatch,inner(hatch,.899,.91),'freight port',.169,'indigo','cream')


def hull(rows):
    key='Root','Main pressure hull'
    for i,(name,verts) in enumerate(rows[:123]):
        t=np.array(verts)
        if i in (59,63):
            # Upper ribbon behind the wing where it clears the roof of
            # the moving casting. The lower field retains the body chart.
            p=np.roll(t[:,:3],1 if i==59 else -1,axis=0)
            s=1 if i==59 else -1
            q=panel(s*2.29,1320,1360,821.4,826.6)
            if s<0:
                q=q[[1,0,3,2]]
            opening(key,p,q,'bank',.067,'blue','edge')
        elif i in (67,84):
            s=1 if i==67 else -1
            a,b,c,d=perimeter(rows,i)
            top=panel(2.29*s,1366,1395,824,836.2)
            bot=panel(2.29*s,1366,1395,839,878.7)
            if s<0:
                top=top[[1,0,3,2]]
                bot=bot[[1,0,3,2]]
            face(key,[a,b,top[1],top[0]],'sky')
            face(key,[b,c,bot[2],bot[1],top[2],top[1]],'blue')
            face(key,[c,d,bot[3],bot[2]],'cast')
            face(key,[d,a,top[0],top[3],bot[0],bot[3]],'blue')
            face(key,[top[3],top[2],bot[1],bot[0]],'indigo')
            opening(key,top,inner(top,.956,.93),'three',.135,'indigo','cream')
            opening(key,bot,inner(bot,.912,.944),'rotor',.186,'indigo','steel')
        elif 67<i<=80 or 84<i<=97:
            continue
        elif i in (117,121):
            # Flush vents in the last flank panel, forward of the yoke.
            q=t[[3,0,1,2],:3] if i==117 else t[[1,2,3,0],:3]
            a,b,c,d=q
            hi=np.array([a+(d-a)*.236,b+(c-b)*.236])
            lo=np.array([a+(d-a)*.72,b+(c-b)*.72])
            hi[:,1]=at(0,0,825)[1]
            lo[:,1]=at(0,0,856)[1]
            opening(key,q,inner([*hi,*lo[::-1]],.682,1),'coolant',.135,'blue','edge')
        else:
            objects[key].append((name,t))
    return section(1441,2.16,810,873)


def fan(rows):
    key=SLIDES[1],'R Fan casting'
    for i,(name,verts) in enumerate(rows):
        t=np.array(verts)
        if i in (67,83,98):
            # The blue frame, tie bar, axial stripe and both brown fields
            # belong to a single native Rhino motif. Project once per well,
            # including both triangles of either oblique well.
            a,b,c=t[:3,:3]
            d=np.array(rows[68 if i==67 else 99][1][-1][:3]) if i!=83 else t[3,:3]
            origin=(c+d)/2
            u=unit((a+b)/2-origin)
            v=unit(b-a-u*np.dot(b-a,u))
            scale=[229,174] if i==83 else [167,217]
            p=np.array([a,b,c,d])
            uv=(p-origin)@np.array([u,v]).T*scale+[425,536]
            face(key,p,'radial bay',uv)
        elif i in (68,99):
            continue
        else:
            objects[key].append((name,t))
    mirror('R Fan casting',SLIDES[0],SLIDES[1])


def power_house(rows):
    key='Root','Power house'
    for i,(name,verts) in enumerate(rows):
        if i in (23,37,59,72):
            p=perimeter(rows,i)
            # Straighten the jambs in the plane of the raked side, keeping
            # the silhouette of the raised casting and the angled pier.
            q=inner(p,1,.909)
            start,stop=(1315.4,1361.45) if i in (23,72) else (1369.8,1384.8)
            limits=np.array([start,stop,stop,start])
            if i>=59:
                limits=limits[[1,0,3,2]]
            q[:,2]=(limits-1252)/15.55
            if i in (23,72):
                opening(key,p,q,'cooler',.175,'indigo','cast')
            else:
                opening(key,p,inner(q,1,.86),'hazard',.15,'indigo','cast',1)
        elif 23<i<=49 or 59<i<=85:
            continue
        elif i==90:
            # Three actual compartments. Preserve the two outer edges of
            # the old aperture. Return the centre socket farther into the deck.
            a,b,c,d=perimeter(rows,i)
            top=np.array([a,a*.714+b*.286,a*.286+b*.714,b])
            low=np.array([d,d*.714+c*.286,d*.286+c*.714,c])
            high=.96*top+.04*low
            base=.96*low+.04*top
            high[[0,3],0]+=[-.053,.053]
            base[[0,3],0]+=[-.053,.053]
            face(key,[a,b,*high[::-1]],'steel')
            face(key,[c,d,*base],'steel')
            face(key,[d,a,high[0],base[0]],'steel')
            face(key,[b,c,base[-1],high[-1]],'steel')
            for j in range(3):
                q=np.array([high[j],high[j+1],base[j+1],base[j]])
                if j==1:
                    opening(key,q,inner(q,.92,.905),'freight port',.254,'blue','cream')
                else:
                    opening(key,q,inner(q,.809,.855),'coolant',.159,'indigo','cast')
        elif 90<i<=102:
            continue
        elif i==138:
            # Two independent roof hatches, with the original deep rim.
            t=np.array(verts)
            a,b,c,d=t[:,:3]
            left=a*.53+b*.47
            right=d*.53+c*.47
            aft=a*.47+b*.53
            aft_r=d*.47+c*.53
            # Subdivide the floor, retaining the single edge at either side.
            first=np.array([a,left,right,d])
            last=np.array([aft,b,c,aft_r])
            p=inner(first,.86,.889)
            q=inner(last,.86,.889)
            face(key,[a,b,q[1],q[0],p[1],p[0]],'blue')
            face(key,[b,c,q[2],q[1]],'blue')
            face(key,[c,d,p[3],p[2],q[3],q[2]],'blue')
            face(key,[d,a,p[0],p[3]],'blue')
            face(key,[p[1],q[0],q[3],p[2]],'steel')
            opening(key,p,inner(p,.94,.96),'technical',.081,'cast','steel',1)
            opening(key,q,inner(q,.94,.96),'clamp',.081,'cast','steel',1)
        else:
            objects[key].append((name,np.array(verts)))


CENTRE=.819
PITCH=1.026


def rim(z,w,h,c):
    return np.array([[-w+c,h,z],[w-c,h,z],[w,h-c,z],[w,c-h,z],
                     [w-c,-h,z],[c-w,-h,z],[-w,c-h,z],[-w,h-c,z]])+CENTRE*Y


def stern(aft):
    # The pressure hull opens out into a raised shoulder. Its return and
    # the bottom of the engine well are part of the same watertight mesh.
    key='Root','Main pressure hull'
    ribs=[aft,rim(12.49,2.24,2.20,.452),rim(12.76,2.29,2.27,.484),
          rim(13.13,2.24,2.265,.488),rim(13.237,2.142,2.204,.448),
          rim(13.237,1.92,2.011,.392),rim(13.14,1.837,1.942,.361),
          rim(12.95,1.82,1.935,.36)]
    for j,(a,b,art) in enumerate(zip(ribs,ribs[1:],
            ['indigo','sky','blue','cream','cowl','night','cast'])):
        band(key,a,b,art,True)
    face(key,ribs[-1],'cast',reverse=True,axis=X)

    # A continuous crosshead above each bell, with a returned leading edge
    # and a dark inspection recess let into the aft lip.
    for sign,label in [(1,'Upper bridge'),(-1,'Lower bridge')]:
        key='Root',label
        rows=[]
        for z,w,h,b,c in [(11.43,1.78,1.70,2.043,.12),(12.48,1.68,1.69,2.44,.185),
                           (13.19,1.52,1.74,2.57,.196),(13.75,1.26,1.85,2.52,.164),
                           (14.02,1.075,1.925,2.391,.109)]:
            p=np.array([[-w+c,b,z],[w-c,b,z],[w,b-c,z],[w,h+c,z],
                        [w-c,h,z],[-w+c,h,z],[-w,h+c,z],[-w,b-c,z]])
            p[:,1]=CENTRE+sign*p[:,1]
            rows.append(p if sign>0 else p[[5,4,3,2,1,0,7,6]])
        face(key,rows[0],'cast')
        for k,(a,b) in enumerate(zip(rows,rows[1:])):
            arts=['cowl','cream','blue','edge','cast','edge','blue','cream']
            if sign<0:
                arts=['cast','edge','blue','cream','cowl','cream','blue','edge']
            if k==2:
                arts[2]=arts[6]='band'
            if k==3:
                arts[0 if sign>0 else 4]='blue'
            skip=(0 if sign>0 else 4,) if k==1 else ()
            band(key,a,b,arts,True,skip=skip)
            if skip:
                j=skip[0]
                q=np.array([b[j],b[j+1],a[j+1],a[j]])
                aperture=inner(q,.712,.731)
                aperture[:,0]=np.sign(aperture[:,0])*.961
                opening(key,q,aperture,'vent',.076,'cowl','cast')
        p=rows[-1]
        face(key,p[[0,7,6,5]],'cream')
        face(key,p[[1,4,3,2]],'cream')
        q=p[[1,0,5,4]]
        opening(key,q,inner(q,.817,.662),'intake',.114,'indigo','steel')

    # Main side uprights fold around each bell in rear elevation. They run
    # into the crossheads, and meet the hull deep within the aft recess.
    key='Root','R Yoke'
    bows=[]
    for y,x,w,z in [(-2.11,.903,.256,13.566),(-1.826,1.102,.263,13.827),
                     (-1.038,1.495,.207,14.088),(-.42,1.167,.215,14.034),
                     (-.196,1.007,.218,14.093),(.196,1.007,.218,14.093),
                     (.42,1.167,.215,14.034),(1.038,1.495,.207,14.088),
                     (1.826,1.102,.263,13.827),(2.11,.903,.256,13.566)]:
        h=CENTRE+y
        a,b=x-w,x+w
        bows.append(np.array([[a,h,12.824],[a,h,z-.112],[a+.08,h,z],
                              [b-.08,h,z],[b,h,z-.112],[b,h,12.824]]))
    # In XZ the order is clockwise. Their cross product points up.
    face(key,bows[0],'cast',reverse=True)
    for k,(a,b) in enumerate(zip(bows,bows[1:])):
        roles=['cast','steel','cowl','cream','indigo','cast']
        if k in (0,8):
            roles=['cast','sky','blue','sky','indigo','cast']
        if k in (3,5):
            roles=['cast','steel','band','cream','blue','cast']
        if k==4:
            roles=['cast','steel','cream','cream','sky','cast']
        band(key,a,b,roles)
    face(key,bows[-1],'cast')
    mirror('R Yoke','Root','Root')

    # Two tall recessed louvres and a pair of white markers sit outboard.
    key='Root','R Aft vent'
    shells=[]
    for z,x,w,h,c in [(12.69,1.931,.381,1.827,.155),(13.214,1.938,.347,1.76,.154),
                        (13.522,1.986,.285,1.56,.122),(13.604,1.984,.240,1.496,.104)]:
        shells.append(rim(z,w,h,c)+x*X)
    face(key,shells[0],'cast')
    for a,b,art in zip(shells,shells[1:],('indigo','sky','cream')):
        band(key,a,b,art,True)
    p=shells[-1]
    a,b,c,d=p[[2,7,6,3]]
    left=np.array([a,a-.986*Y,a-1.355*Y,a-1.724*Y,d])
    right=np.array([b,b-.986*Y,b-1.355*Y,b-1.724*Y,c])
    u=left-.024*X
    v=right+.024*X
    face(key,[p[0],b,v[0],u[0],a,p[1]],'indigo')
    face(key,[p[4],d,u[-1],v[-1],c,p[5]],'indigo')
    face(key,[a,d,*u[::-1]],'blue',reverse=True)
    face(key,[c,b,*v],'blue',reverse=True)
    for k in range(4):
        q=[u[k],v[k],v[k+1],u[k+1]]
        opening(key,q,inner(q,.899,.925),('coolant','indicator','lit port','coolant')[k],
                .13,'blue','cast')
    mirror('R Aft vent','Root','Root')


def engines(old):
    for i,sign in enumerate([1,-1],1):
        label='Hex outlet '+str(i)
        key=old[label]['owner'],label
        theta=np.arange(6)*np.pi/3
        offsets=np.column_stack((np.cos(theta),-np.sin(theta)))
        seq=[(12.824,1.036),(13.281,1.146),(13.39,1.144),(13.513,1.022),
             (13.778,1.016),(13.901,1.064),(14.105,1.054),(14.338,.978),
             (14.41,.917),(14.41,.765),(14.294,.714),(14.039,.669),
             (13.986,.593),(13.962,.561)]
        rings=[np.column_stack((offsets*r,np.full(6,z)))+(CENTRE+sign*PITCH)*Y for z,r in seq]
        face(key,rings[0],'cast')
        for a,b,art in zip(rings,rings[1:],('night','steel','sky','cast','cream','blue',
                'band','cream','cowl','steel','cast','night','cream')):
            band(key,a,b,art,True)
        face(key,rings[-1],'screen',512+offsets*[471,-471],True)


def project(p,u):
    n=unit(np.cross(p-p.mean(0),np.roll(p,-1,axis=0)-p.mean(0)).sum(0))
    u=unit(u-n*(u@n))
    return p@np.array([u,np.cross(n,u)]).T


def retile(label,i,mat,t):
    p=t[:,:3]
    x,y,z=t[0,3:6]
    xyz=p.copy()
    if label.startswith('L '):
        xyz[:,0]*=-1
        x=-x
    # Position is signed across the centreline. Repeating the sheet along
    # the rail avoids both a restart and a change of scale at each station.
    if label.endswith(('Roof spine','roof spine')) and i>=2:
        u=unit(Z+.212*Y)
        along=xyz@u
        height=xyz@np.cross(u,X)
        lateral=xyz[:,0]-(0 if label.startswith('Centre') else 1.535)
        if i<=7:
            if label.startswith('Centre'):
                return L+'R',np.column_stack((along*152+247,662+lateral*152))
            return F+'W',np.column_stack((along*130+519,910+lateral*130))
        if abs(x)>.91:
            return L+'LB',np.column_stack((along*143+165,height*-143+1190))
        if abs(y)>.94:
            return C+'D',np.column_stack((along*137+56,909+lateral*137))
        if abs(y)>.3:
            return L,np.column_stack((along*144+247,653+(lateral*y-(height-4.248)*x)*144))
    if label.endswith('Shoulder sill') and i>=2:
        v=xyz[:,0]-1.86
        if abs(x)>.9:
            v=p[:,1]-2.66
        elif abs(x)>.1:
            v=(xyz[:,0]-2.4)*abs(y)-(p[:,1]-2.66)*abs(x)*np.sign(x*y)
        return (L+'LB' if y>.12 else L+'D'),np.column_stack((p[:,2]*149+467,655+149*v))
    if label.endswith('Shoulder return') and i>=2:
        if 16<=i<=20:
            return L+'LB',np.column_stack((p[:,2]*146+307,650-p[:,1]*146))
        if 35<=i:
            return L+'D',np.column_stack((p[:,2]*141+144,748-p[:,1]*141))
        # Follow each arc out of the knuckle. Use the same coordinates on
        # both banks, and the same diagonal even on the two small mitres.
        if 3<=i<=7 or 30<=i<=34:
            outer=i<8
            rows=objects[('Li_starboard_sidepanel_lod1','R Shoulder return')]
            path=[row[1][0 if outer else 1,[1,2]] for row in rows[2 if outer else 29:8 if outer else 35]]
            dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
            j=i-(3 if outer else 30)
            return L+('LB' if outer else 'D'),np.column_stack(
                (285+dist[[j+1,j+1,j,j]]*132,555+138*(xyz[:,0]-1.86)))
    if label=='Main pressure hull':
        if mat in (F,D,C+'D') and abs(x)>.984:
            return mat,t[:,6:]*1024
        if abs(x)>.984 and p[:,2].max()<=12.16 and np.min(abs(p[:,0]))>1.17:
            if abs(p[:,0].mean())>2.145:
                # The light and dark fields of liberty1 meet along the sheer.
                return L+('B' if mat==L+'B' else 'LB'),np.column_stack(
                    (p[:,2]*161+212,537+p[:,1]*149))
        if y>.97 and p[:,2].max()<=12.16 and np.ptp(p[:,0])>1.5:
            return L+'LB',np.column_stack((p[:,2]*150+214,512+p[:,0]*150))
        if y<-.92 and p[:,2].max()<=12.16 and np.ptp(p[:,0])>1.5:
            return L+'D',np.column_stack((p[:,2]*166+107,586+p[:,0]*166))
    if label=='Turtleback':
        if y>.93 or y<-.93:
            return L+('' if y>0 else 'D'),np.column_stack(
                (xyz@unit(Z+.206*Y)*150+271,p[:,0]*150+542))
        if abs(x)>.98:
            return L+'B',np.column_stack((p[:,2]*145+271,1339-p[:,1]*145))
    if label.endswith('Chine') and abs(z)<.55:
        return L+('LB' if abs(x)>.7 else 'D'),np.column_stack(
            (p[:,2]*134+472,592+(x*p[:,1]-y*(xyz[:,0]-1.8))*134))
    if label=='Power house' and i in (0,3,7,9,14,16,50,52):
        if i==0:
            return L+'D',np.column_stack((p[:,2]*137,487+p[:,0]*137))
        if i==9:
            return L+'B',np.column_stack((p[:,0]*137+512,p@unit(Z+1.063*Y)*141-294))
    if label.endswith('Fan casting') and i==0:
        return L+'D',np.column_stack((p[:,2]*159,456+p[:,1]*142))
    if label=='Forecastle' and i in (12,153):
        return C+'D',np.column_stack(((p[:,0]*np.sign(p[0,0])-.515)*115+598,145-p[:,1]*133))
    if label=='Forecastle' and abs(x)>.999 and abs(abs(p[:,0].mean())-2.18)<.00001:
        if p[:,2].max()<-7.60 and mat in (F+'B',L+'B'):
            return L+'B',np.column_stack((p[:,2]*129+1611,705-p[:,1]*129))
    if label=='Forecastle' and i in (140,281):
        return L,np.column_stack((512+p[:,0]*135,554-p[:,1]*135))
    if label=='Forecastle' and i>=304:
        rows=objects['Root','Forecastle'][304:]
        path=np.array([row[1][0,1:3] for row in rows]+[rows[-1][1][1,1:3]])
        dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
        run=np.interp(p[:,2],path[:,1],dist)
        return L+'D',np.column_stack((run*155+20,643+p[:,0]*155))
    if label=='Transverse belly' and i==263:
        return L+'D',np.column_stack((p[:,0]*143+512,622+(p[:,2]+6.72)*143))
    if label=='Transverse belly' and i==357:
        return L+'D',np.column_stack((p[:,0]*156+412,653+(p[:,2]+8.48)*156))
    if label.endswith('Prow guard') and i==60:
        uv=project(p,unit(p[1]-p[2]) if label[0]=='R' else unit(p[2]-p[1]))
        return F+'W',(uv-uv.mean(0))*102+[386,839]

    # Use a physical chart whenever an old patch could not supply enough
    # pixels. Preserve full painted windows, hatch and vent outlines.
    edges=t[1:3]-t[0]
    if abs(np.linalg.det(edges[:,6:]))<1e-10:
        return mat,t[:,6:]*1024
    sig=1/np.linalg.svd(np.linalg.inv(edges[:,6:]*1024)@edges[:,:3],compute_uv=False)
    if sig[0]>=107 and sig[1]<sig[0]*1.32:
        return mat,t[:,6:]*1024
    if mat in (F,C,D,'engine_grill01') and sig[0]>108:
        return mat,t[:,6:]*1024
    if mat==F+'D' and t[:,7].mean()<.5:
        return mat,t[:,6:]*1024
    if mat==C+'D' and t[:,7].mean()<.78 and sig[0]>94:
        return mat,t[:,6:]*1024
    if label.endswith('Fan casting') and mat==L+'R':
        forward=p[:,2].mean()<1
        u=unit(at(4.2,1249 if forward else 1283,879)-at(3.08,1191 if forward else 1341,845))
        return mat,np.column_stack((xyz@u*147,671+(xyz@unit(Y-u*u[1])+1)*144))
    lengths=np.linalg.norm(np.roll(p,-1,axis=0)-p,axis=1)
    j=lengths.argmax()
    uv=project(p,p[(j+1)%len(p)]-p[j])
    uv-=(uv.min(0)+uv.max(0))/2
    if np.ptp(uv[:,1])>np.ptp(uv[:,0]):
        uv=uv[:,::-1]
    if mat==F+'D':
        if np.ptp(uv[:,1])<.405:
            return mat,uv*132+[512,912]
        if np.ptp(uv[:,0])<2.45 and np.ptp(uv[:,1])<1.78:
            return mat,uv*124+[166,665]
        mat=L+'D'
    if mat in (F+'B',E+'LB',D+'D'):
        mat=L+('D' if mat==D+'D' else 'LB')
    if mat==F+'W':
        mat=L
    if mat in (C,C+'D') and np.ptp(uv[:,1])<1.38:
        return mat,uv*141+[416,915]
    return mat,uv*139+[490,653]


def sill_panels(i,mat,t):
    # Each long white insert uses the full clear strip between the two
    # transverse joints. Cut through the whole section for a welded edge.
    panels=[t]
    for u in (1297.5,1357):
        z=(u-1252)/15.55
        if t[:,2].min()<z<t[:,2].max():
            halves=[[],[]]
            for a,b in zip(t,np.roll(t,-1,axis=0)):
                halves[int(a[2]>z)].append(a)
                if (a[2]-z)*(b[2]-z)<0:
                    c=a+(z-a[2])/(b[2]-a[2])*(b-a)
                    c[2]=z
                    for part in halves:
                        part.append(c)
            panels=[np.array(half) for half in halves]
    for p in panels:
        if 17<=i<=20:
            mat=D
            p[:,6]=(512+(p[:,2]-p[:,2].mean())*118)/1024
            p[:,7]=(648-(p[:,1]-2.684)*102)/1024
        yield mat,p


def prepare():
    if (OUT/BLEND).exists():
        raise FileExistsError('Keep working Blender edits')
    assert sha(SOURCE/WORK)==SHA
    src=SOURCE/'geometry_03.json'
    assert sha(src)=='1fe229839c0a76995a33e0431cd5bbd8eff24213da36d5e0cd39bcdad6243b1b'
    data=json.loads(src.read_text())
    for path,digest in data['sources'].items():
        assert sha(Path(path))==digest
    old={r['label']:r for r in data['objects']}
    objects.clear()
    forecastle(old['Forecastle']['faces'])
    keel(old['Transverse belly']['faces'])
    last=hull(old['Main pressure hull']['faces'])
    power_house(old['Power house']['faces'])
    fan(old['R Fan casting']['faces'])
    stern(last)
    engines(old)
    for label,row in old.items():
        key=row['owner'],label
        if key not in objects:
            objects[key]=[(m,np.array(t)) for m,t in row['faces']]
    parts=[]
    used=set()
    right={}
    for (owner,label),rows in objects.items():
        faces=[]
        for i,(name,t) in enumerate(rows):
            t=t.copy()
            if label.startswith('L '):
                name,other=right[label[2:]][i]
                assert np.allclose(t[:,:3],other[::-1,:3]*[-1,1,1])
                t[:,6:]=other[::-1,6:]
            elif label=='Forecastle' and 141<=i<=281:
                name,other=faces[i-141]
                t[:,6:]=np.array(other)[::-1,6:]
            elif label not in CABIN:
                name,uv=retile(label,i,name,t)
                t[:,6:]=uv/1024
            if label.startswith('R '):
                right.setdefault(label[2:],[]).append((name,t.copy()))
            assert np.isfinite(t).all(),(label,i)
            panels=sill_panels(i,name,t) if label.endswith('Shoulder sill') else [(name,t)]
            for material,panel in panels:
                used.add(material)
                faces.append((material,panel.astype('<f4').tolist()))
        parts.append(dict(label=label,owner=owner,faces=faces))
    cap=audit.material_table([CAP])
    library=audit.material_table([MAT])
    assert np.array_equal(np.asarray(library[crc(L)]['image']),np.asarray(cap[crc(L)]['image']))
    materials={}
    for name in sorted(used):
        m=(library if crc(name) in library else cap)[crc(name)]
        tx=m['texture']
        assert m['name']==name and 'metal' not in (name+tx).lower()
        path='textures/'+Path(tx).stem+'.png' if tx else None
        if path:
            assert (SOURCE/path).is_file()
        materials[name]=dict(library=(MAT if crc(name) in library else CAP).name,
            image=path,texture=tx,colour=m['colour'].tolist())
    output=dict(objects=parts,materials=materials,source=SHA,sources=data['sources'])
    OUT.mkdir(exist_ok=True,parents=True)
    (OUT/'geometry_04.json').write_text(json.dumps(output))
    print('LF47',len(parts),len(used),sum(len(o['faces']) for o in parts))


if __name__=='__main__':
    prepare()


