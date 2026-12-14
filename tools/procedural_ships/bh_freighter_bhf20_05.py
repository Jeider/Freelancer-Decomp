"""BHF20 05. Flight-view stern and small BH-style mounting plates. Blender study only."""
import numpy as np

import bh_freighter_bhf20 as first
import bh_freighter_bhf20_02 as hull
import bh_freighter_bhf20_03 as aft
import bh_freighter_bhf20_04 as bow
from bh_freighter_bhf20_02 import (
    UP, AFT, RIGHT, DRIVE, BH, unit, octagon, paint, loft, link, recess,
    origins, objects, plots, sides,
)

OUT = first.OUT.with_name('bhf20_05')
plots.update({
    'plate': ('weaponplate2',249,249,775,775,1024),
    'return': (BH,276,539,648,769,164),
    'blue': ('freighter1B',22,567,305,780,150),
    'seal': (DRIVE,12,328,375,481,169),
    'grate': (DRIVE,316,807,455,868,151),
})


def stations():
    # The outer cap and the side strips are the two regions used on the BH fighter.
    sockets = []
    def plate(name,owner,center,normal,depth=.202):
        key = (owner,name+' seat')
        center = np.array(center)
        across = RIGHT if normal[0]==0 else UP
        foot = []
        top = []
        for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]:
            foot.append(center+.311*u*across+.315*v*AFT-depth*normal)
            top.append(center+.253*u*across+.256*v*AFT)
        for i in range(4):
            j = (i+1)%4
            out = top[i]+top[j]-2*center
            uv = np.array([[-.073,.140],[-.073,.851],[.155,.785],[.155,.206]])
            paint(key,[foot[i],foot[j],top[j],top[i]],out,'plate',chart=uv*1024)
        paint(key,foot,-normal,'plate',across)
        paint(key,top,normal,'plate',chart=[[249,249],[249,775],[775,775],[775,249]])
        x,y,_ = normal
        orientation = [y,x,0,-x,y,0,0,0,1]
        sockets.append(dict(owner=owner,name=name,values=dict(Position=(center-origins[owner]).tolist(),
                            Orientation=orientation)))

    plate('HpTurret01','Root',[0,5.063,11.739],UP,.298)
    for i,(s,label) in enumerate(sides,2):
        plate('HpWeapon0'+str(i),label+'_wing_lod1',[s*5.897,.887,3.073],UP,.245)
        plate('HpTurret0'+str(i),'Root',[s*4.873,0.,11.03],s*RIGHT)
    return sockets


def corner_chart(rails):
    # This corner rolls towards both the stern and the outside. Unfold the
    # triangles together, pinning the first row to the end of the long rail.
    p = np.array(rails)[:,:5].reshape(-1,3)
    rows = []
    for i in range(len(p)-5):
        if i%5==4:
            continue
        for a,b,c in [(i,i+5,i+6),(i,i+6,i+1)]:
            e,f = p[b]-p[a],p[c]-p[a]
            area = np.linalg.norm(np.cross(e,f))
            # Complex ratio of the two edges in their local tangent plane.
            z = (np.dot(e,f)+1j*area)/np.dot(e,e)
            eq = np.zeros(len(p),complex)
            eq[[a,b,c]] = [z-1,-z,1]
            rows.append(eq*np.linalg.norm(e)/np.sqrt(area))
    system = np.array(rows)
    start = 1j*np.r_[0,np.cumsum(np.linalg.norm(np.diff(p[:5],axis=0),axis=1))]
    result = np.linalg.lstsq(system[:,5:],-system[:,:5] @ start,rcond=None)[0]
    uv = np.r_[start,result].reshape(-1,5)
    return np.stack((uv.real,uv.imag),axis=-1)


def coamings():
    for s,label in sides:
        key = ('Root',label+' rolled coaming')
        rails = bow.coaming_sections(s)
        # One unbroken belt, from the end of the ramp to the aft corner.
        # The upper chart uses the actual distance over the rolled lip.
        charts = []
        distance = 0.
        for i,ring in enumerate(rails):
            if i:
                distance += np.linalg.norm(ring[0]-rails[i-1][0])
            ring[5:,1] = 3.84
            across = np.r_[0,np.cumsum(np.linalg.norm(np.diff(ring[:5],axis=0),axis=1))]
            charts.append(np.column_stack((np.full(5,17+distance*125),547+across*125)))
        charts[6:] = corner_chart(rails[6:])*125+charts[6][0]
        for i,(a,b) in enumerate(zip(rails,rails[1:])):
            for j in range(4):
                q = np.array([a[j],b[j],b[j+1],a[j+1]])
                n = unit(np.cross(q[1]-q[0],q[3]-q[0]))*s
                if j==3 and i in (1,4):
                    recess(key,q,n,'panel','grate' if i==1 else 'inlet',.079,.8,.67)
                    continue
                ca,cb = charts[i:i+2]
                uv = np.array([ca[j],cb[j],cb[j+1],ca[j+1]])
                style = 'wing' if j<2 else 'return'
                if i in (2,3) and j>0:
                    style = 'blue'
                    uv[:,0] -= 261
                paint(key,q,n,style,chart=uv)
            q = np.array([a[4],b[4],b[5],a[5]])
            paint(key,q,s*RIGHT,'edge',chart=bow.belt_uv(q))
            link(key,a,b,'joint',skip=(0,1,2,3,4))
        paint(key,rails[0],-AFT,'jade',UP)
        paint(key,rails[-1],AFT,'edge',RIGHT)

    # Roll one entire pale atlas panel over the stern. Preserve the longitudinal
    # position of the paint as the surface turns from horizontal to vertical.
    key = ('Root','Stern eyebrow')
    rings = [octagon(*row) for row in [
        (18.47,0,1.657,4.67,5.27,.086),(18.782,0,1.67,4.54,5.252,.102),
        (19.035,0,1.68,4.18,5.154,.114),(19.264,0,1.682,4.111,4.97,.115),
        (19.448,0,1.666,4.07,4.70,.088),(19.545,0,1.632,4.063,4.373,.062)]]
    distance = 0.
    for a,b in zip(rings,rings[1:]):
        rise = np.linalg.norm(b[0]-a[0])
        q = np.array([a[0],b[0],b[1],a[1]])
        uv = np.column_stack((q[:,0]*148+423,545+(distance+np.array([0,rise,rise,0]))*148))
        paint(key,q,UP+AFT,'wing',chart=uv)
        link(key,a,b,['','ivory','hull','hull','joint','joint','hull','panel'],skip=(0,))
        distance += rise
    paint(key,rings[0],-AFT,'panel',RIGHT)
    paint(key,rings[-1],AFT,'edge',RIGHT)


def stern(last):
    # Recess the service spine between two bevelled uprights. Keep the outer rim
    # inside the existing gearbox envelope, with a continuous panel on each stile.
    key = ('Root','Stern surround')
    outer = octagon(19.397,0,1.96,-.24,4.234,.23)
    shoulder = octagon(19.398,0,1.763,-.129,4.103,.183)
    inner = octagon(19.095,0,1.63,-.071,4.01,.167)
    for i in range(8):
        j = (i+1)%8
        paint(key,[last[i],last[j],outer[j],outer[i]],AFT,'hull' if i%2==0 else 'jade')
        paint(key,[outer[i],outer[j],shoulder[j],shoulder[i]],AFT,'blue' if i in (2,6) else 'edge')
        paint(key,[shoulder[i],shoulder[j],inner[j],inner[i]],AFT,'joint')
    paint(key,inner,AFT,'dark',UP)
    for s,label in sides:
        # Broad accent plate with a short bank of grilles in the lower half.
        key = ('Root',label+' stern stile')
        pts = [(1.067,.517),(1.386,.187),(1.585,.286),(1.585,3.713),
               (1.375,3.949),(1.067,3.949)]
        q = np.array([[x*s,y,19.354] for x,y in pts])
        foot = q-.295*AFT
        link(key,foot,q,'edge')
        paint(key,foot,-AFT,'dark',UP)
        lower = q[[0,1,2,3,5]].copy()
        lower[3:,1] = 1.65
        paint(key,lower,AFT,'blue',UP)
        high = q[[0,2,3,4,5]].copy()
        high[:2,1] = 2.71
        paint(key,high,AFT,'return',UP)
        recess(key,[high[0],high[1],lower[3],lower[4]],AFT,'edge','slot',.083,.79,.87)
    key = ('Root','Aft service hatch')
    # Chamfered central door, with dark reveals and one shallow inset.
    frame = octagon(19.349,0,1.047,1.419,4.046,.151)
    wall = octagon(19.061,0,1.063,1.393,4.055,.15)
    lip = octagon(19.379,0,.922,1.536,3.929,.142)
    bed = octagon(19.263,0,.836,1.602,3.85,.112)
    link(key,wall,frame,'joint')
    for i in range(8):
        j = (i+1)%8
        paint(key,[frame[i],frame[j],lip[j],lip[i]],AFT,'panel' if i%2 else 'edge')
        paint(key,[lip[i],lip[j],bed[j],bed[i]],AFT,'seal')
    uv = np.column_stack((bed[:,0]*151+424,(bed[:,1]-1.60)*151+382))
    paint(key,bed,AFT,'return',chart=uv)
    # A shallow lintel and a pair of small coloured lenses recessed under its edge.
    loft(key,[(19.24,0,.668,1.802,2.139,.058),(19.393,0,.623,1.821,2.097,.056)],
         'edge',back='joint')
    for s,label in sides:
        q = np.array([[s*x,y,19.4] for x,y in [(.059,2.061),(.533,2.061),(.533,1.852),(.059,1.852)]])
        paint(key,q,AFT,'porcelain',chart=[[13,32],[412,32],[412,239],[13,239]])

    key = ('Root','Keel exchanger')
    rings = [octagon(*row) for row in [
        (19.01,0,1.215,-.453,1.463,.32),(19.41,0,1.189,-.445,1.411,.307),
        (19.565,0,1.071,-.323,1.293,.258),(19.573,0,.93,-.193,1.167,.215),
        (19.424,0,.858,-.118,1.092,.193)]]
    link(key,rings[0],rings[1],'dark')
    paint(key,rings[0],-AFT,'dark',RIGHT)
    for a,b,style in zip(rings[1:],rings[2:],['porcelain','edge','seal']):
        for i in range(8):
            j = (i+1)%8
            paint(key,[a[i],a[j],b[j],b[i]],AFT,style,a[j]-a[i])
    paint(key,rings[-1],AFT,'joint',RIGHT)
    for y in (.072,.347,.622,.897):
        loft(key,[(19.417,0,.711,y-.074,y+.074,.027),(19.552,0,.671,y-.045,y+.087,.034)],
             'seal',back='grate')


def build():
    hull.cockpit([0.,-.07,.79],rake=bow.RAKE)
    origins['glass_lod1'] = [0,1.03,3.22]
    hull.bow(folding=True,center_only=True)
    bow.neck(belt=True)
    stern(bow.cargo_body(belt=True))
    coamings()
    aft.hatches(hinges=False)
    for s,label in sides:
        bow.pocket(s,label)
        bow.foreplane(s,label)
        bow.shoulders(s,label,landing=True)
        aft.drive_fairing(s,label,plates=False)
    hull.engines(faired=True)
    sockets = stations()
    bow.soften()
    total = sum(map(len,objects.values()))
    print('Triangles',total)
    assert total<=8000
    hull.write_study(OUT,'05',first.LIBRARY,translation=[0,-1.255,15.51],
                     sockets=sockets,motion=dict(travel=bow.TRAVEL,rake=bow.RAKE))


if __name__=='__main__':
    build()
