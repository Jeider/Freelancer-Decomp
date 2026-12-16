"""DX37/38 revision 06. Form the attachment flats directly in the flight skin."""
from collections import Counter
import numpy as np

from li_pir_elite_dx import (OUT as FIRST, TAIL, X, Y, BACK, groups, read_controls, save)
from li_pir_elite_dx_04 import (BODY, TAIL_SKIN, panel, mapped, strip, cockpit,
    collar, roof_ribs, relief, reflect)
from li_pir_elite_dx_05 import (WING_BREAK, distance, cuts, top_skin,
    edge_trim, underside, fixed_wing, torso, wedge, blade, drives, flutes)

OUT=FIRST.parent/'dx37_dx38_06'


def bevel(key,base,top,roles):
    # Both contours run in the same direction as the panel they replace.
    # An empty role leaves the edge open on the aircraft centre plane.
    for i,role in enumerate(roles):
        if role:
            j=(i+1)%4
            panel(key,[base[i],base[j],top[j],top[i]],role)


def flank(frame):
    # Anubis has a wide first slope and a short second step out to a
    # square 0.63 m face. The Defender fan sits on the forward slope.
    ledge=[[1.290,1.397,3.365],[1.458,1.483,5.181],
           [1.617,.102,5.189],[1.335,.871,3.383]]
    shoulder=[[1.558,1.331,4.11],[1.659,1.389,5.087],
              [1.743,.342,5.073],[1.604,.653,4.115]]
    seat=[[1.833,1.215,4.255],[1.833,1.215,4.885],
          [1.833,.585,4.885],[1.833,.585,4.255]]
    bevel(BODY,frame,ledge,['body','blue','step','slate'])
    bevel(BODY,ledge,shoulder,['rivet','body','dusk',None])
    mapped(BODY,[ledge[0],shoulder[0],shoulder[3],ledge[3]],'elite_256LB',
           [[585,249],[815,245],[815,442],[585,396]])
    bevel(BODY,shoulder,seat,['slate','step','body','rim'])
    mapped(BODY,seat,'liberty1_256LB',[[407,529],[619,529],[619,741],[407,741]])


def shoulder_seat(f,a,b,lo,hi):
    # The long forward ramp follows the outer roof rail. Its flanks
    # bridge the two deck stations on either side of the fin.
    row=[[.497,1.721,4.514],[.482,1.784,5.796],
         [1.117,1.741,5.764],[1.065,1.704,4.621]]
    panel(BODY,[f[1],f[0],lo],'body')
    panel(BODY,[f[1],lo,hi],'slate')
    panel(BODY,[f[1],hi,row[3]],'slate')
    panel(BODY,[f[2],f[1],row[3]],'rivet')
    panel(BODY,[hi,row[0],row[3]],'slate')
    panel(BODY,[hi,a[0],row[0]],'body')
    panel(BODY,[a[0],row[1],row[0]],'body')
    panel(BODY,[a[0],b[0],row[1]],'body')
    panel(BODY,[b[0],b[1],row[1]],'blue')
    panel(BODY,[b[1],row[2],row[1]],'blue')
    panel(BODY,[b[1],b[2],row[2]],'blue')
    panel(BODY,[b[2],a[2],row[2]],'rivet')
    panel(BODY,[a[2],row[3],row[2]],'rivet')
    panel(BODY,[a[2],f[2],row[3]],'rivet')
    top=[[.566,1.921,4.976],[.566,1.921,5.456],
         [1.046,1.921,5.456],[1.046,1.921,4.976]]
    bevel(BODY,row,top,['dusk','body','silver','rivet'])
    mapped(BODY,top,'liberty1_256LB',[[929,878],[929,982],[825,982],[825,878]])


def arrow_seat(h,k,hc,kc):
    # A single shallow rise on the centre of the spoiler. Leave the
    # long point and the clearance to the upper drive intact.
    front=[.329,1.949,8.774]
    rear=[.318,1.982,9.608]
    panel(BODY,[h[0],hc,front],'rivet')
    panel(BODY,[h[1],h[0],front],'slate')
    panel(BODY,[k[1],h[1],front,rear],'body')
    panel(BODY,[k[0],k[1],rear],'slate')
    panel(BODY,[kc,k[0],rear],'rivet')
    top=[[0,2.088,8.879],[0,2.088,9.399],
         [.26,2.088,9.399],[.26,2.088,8.879]]
    bevel(BODY,[hc,kc,rear,front],top,[None,'slate','rim','blue'])
    mapped(BODY,top,'liberty1_256LB',[[502,591],[619,591],[619,649.5],[502,649.5]])


def outer_chart(key,i,p):
    # Same flight-pose coordinates on both sides of the raised area.
    material=['elite_256LB','liberty1_256LB','elite_256LB'][i]
    uv=[]
    for x,y,z in p:
        span=distance(x)
        if i==0:
            u=128+88*(.854*span+.521*(z+1.178))
            v=596+88*(.854*(z+1.178)-.521*span)
        elif i==1:
            u=138+103*(.947*span+.322*(z-WING_BREAK))
            v=592+103*(.947*(z-WING_BREAK)-.322*span)
        else:
            h=6.441-.157*span-z
            u=106+107*span+16.8*(z-4)
            v=547+107*h
        uv.append([u,v])
    mapped(key,p,material,uv)


def wing_seat(key,a,b):
    # The outboard panel slides 1.50 relative to panel two. Start the
    # pedestal outside its swept edge, including the bevel at full fold.
    rows=[]
    for x,front,rear in [(6.478,3.717,4.728),(7.137,4.121,4.824)]:
        y=-.616-.43*(x-1.44)
        rows.append([[x,y,front],[x,y,WING_BREAK+.34*distance(x)],[x,y,rear]])
    left,right=rows
    for i in (0,1):
        outer=[a[i],a[i+1],b[i+1],b[i]]
        inner=[left[i],left[i+1],right[i+1],right[i]]
        for j in (0,2,3 if i==0 else 1):
            k=(j+1)%4
            outer_chart(key,i,[outer[j],outer[k],inner[k],inner[j]])
    outer_chart(key,2,[a[2],a[3],b[3],b[2]])
    seat=key[0],'Wing seat'
    top=[[6.569,-2.628,4.179],[6.569,-2.628,4.629],
         [7.019,-2.628,4.629],[7.019,-2.628,4.179]]
    panel(seat,[left[0],left[1],top[0]],'slate')
    panel(seat,[left[1],left[2],top[1],top[0]],'blue')
    panel(seat,[left[2],right[2],top[2],top[1]],'body')
    panel(seat,[right[2],right[1],top[2]],'body')
    panel(seat,[right[1],right[0],top[3],top[2]],'body')
    panel(seat,[right[0],left[0],top[0],top[3]],'slate')
    mapped(seat,top,'liberty1_256LB',[[427,551],[555,551],[555,679],[427,679]])


def moving_wings():
    for idx,rows,half in [
        (2,[(3.059,.282,5.975),(4.928,1.902,5.769)],.201),
        (3,[(4.707,1.913,5.721),(7.237,4.158,5.316),(7.695,4.496,5.547)],.111)]:
        key=f'Li_star_wing{idx}_lod1','Sliding panel'
        sections=[]
        for x,lead,trail in rows:
            y=-.727-.43*(x-1.44)+max(0,x-7.237)*1.01
            sections.append(np.array([[x,y+half,lead],[x,y+half,trail],
                       [x-.055,y-half,trail-.039],[x-.055,y-half,lead+.017]]))
        a=sections[0]
        inner=cuts(a[0],a[1])
        edge_trim(key,inner[::-1],a[2],a[3])
        for a,b in zip(sections,sections[1:]):
            if b is sections[-1]:
                f=b[0]+(a[0]-b[0])*.067/(b[0,0]-a[0,0])
                t=b[1]+(a[1]-b[1])*.067/(b[1,0]-a[1,0])
                b[:2]-=.034*Y
                outer=cuts(f,t)
                edge_trim(key,outer,b[0],b[1])
                panel(key,[a[3],a[0],f,b[3]],'dusk')
                panel(key,[f,b[0],b[3]],'dusk')
                panel(key,[a[1],a[2],b[2],t],'body')
                panel(key,[t,b[2],b[1]],'body')
            else:
                outer=cuts(b[0],b[1])
                panel(key,[a[3],a[0],b[0],b[3]],'dusk')
                panel(key,[a[1],a[2],b[2],b[1]],'body')
            if idx==3 and a is sections[0]:
                wing_seat(key,inner,outer)
            else:
                top_skin(key,inner,outer)
            underside(key,[a[2],a[3],b[3],b[2]])
            inner=outer
        panel(key,sections[-1],'rim')


def flare(a,b,c,d,e,lower):
    (p,m,q),(l,v,w),joint=fixed_wing()
    # The six structural corners and one UV split meet the saddle.
    tip=np.array([1.585,-.252,-1.07])
    mid=np.array([1.978,-.281,2.434])
    aft=np.array([2.371,-.493,5.386])
    # Reuse the tapered entry painted on elite_256. Defender and
    # Anubis share the forward anchors, including the join at U=353.
    # The high edge follows the sill. The bottom line meets the console.
    panel(BODY,[a[5],b[5],tip,p],'silver')
    mapped(BODY,[b[5],c[5],mid,tip],'elite_256',[[752,443],[372,383],[361,469],[748,483]])
    mapped(BODY,[p,tip,mid,m],'elite_256',[[759,508],[748,483],[361,469],[353,506]])
    mapped(BODY,[c[5],d,aft,mid],'elite_256',[[372,383],[115,375],[99,479],[361,469]])
    mapped(BODY,[d,e[4],q,aft],'elite_256',[[115,375],[9,339],[19,501],[99,479]])
    seam=np.array([353,506])+np.array([-334,-5])*((joint[2]-m[2])/(q[2]-m[2]))
    mapped(BODY,[m,mid,aft,joint],'elite_256',[[353,506],[361,469],[99,479],seam])
    mapped(BODY,[joint,aft,q],'elite_256',[seam,[99,479],[19,501]])
    panel(BODY,[a[5],p,l,a[6]],'step')
    panel(BODY,[q,e[4],e[5]],'body')
    panel(BODY,[q,e[5],e[6],w],'dusk')
    # Give the underside its own chine, terminating on the smaller bell.
    j=np.array([.468,-1.24,-1.131])
    k=np.array([.452,-1.327,2.5])
    # A level keel facet, without a separate plinth or mounting plate.
    u=np.array([.578,-1.937,5.392])
    base=np.array([.53,-1.937,6.492])
    low=np.array([1.363,-1.458,2.787])
    panel(BODY,[a[6],l,j,a[7]],'blue')
    panel(BODY,[l,v,low],'dusk')
    panel(BODY,[v,w,low],'step')
    panel(BODY,[l,low,k,j],'body')
    panel(BODY,[low,w,u,k],'rivet')
    panel(BODY,[w,e[6],lower[1]],'core')
    panel(BODY,[w,lower[1],u],'blue')
    panel(BODY,[u,lower[1],base],'blue')
    panel(BODY,[base,lower[1],lower[2]],'body')
    keel=[a[7],j,k,u,base,lower[2]]
    for x,y in zip(keel,keel[1:]):
        p=[x,y,y*[0,1,1],x*[0,1,1]]
        if x is base:
            panel(BODY,p,'body')
        elif x is u:
            mapped(BODY,p,'liberty1_256LB',[[424+198*(z-5.392),567+198*w] for w,h,z in p])
        else:
            mapped(BODY,p,'liberty1_256LB',[[320+64*z,625+64*w] for w,h,z in p])


def saddle(c,d):
    f=np.array([blade(BACK,1.565),[.763,1.552,BACK],c[2],c[3],c[4]])
    a=np.array([blade(5.325,1.749),[.776,1.736,5.325],[1.218,1.7,5.325],
            wedge(5.325,1.59),wedge(5.325,-.156)])
    b=np.array([blade(6.604,1.782),[.691,1.771,6.604],[1.088,1.748,6.604],
            wedge(6.604,1.659),wedge(6.604,.29),
            [1.01,.035,6.604],[.436,-.727,6.604],[0,-.727,6.604]])
    g=np.array([blade(7.49,1.841),[.582,1.819,7.49],[.963,1.765,7.49],
            wedge(7.49,1.688),wedge(7.49,.781),
            [1.107,.145,7.49],[.528,-.719,7.49],[0,-.719,7.49]])
    h=np.array([[.187,1.891,8.493],[.451,1.82,8.64],[.879,1.809,8.429],
            wedge(8.501,1.73),wedge(8.54,1.291)])
    k=np.array([[.159,1.938,9.973],[.374,1.872,9.74],[.714,1.872,9.465],
            wedge(9.616,1.784),wedge(9.609,1.631)])
    lo=np.array([.693,1.571,2.786])
    hi=np.array([.695,1.654,3.989])
    shoulder_seat(f,a,b,lo,hi)
    for r,t in ((f,a),(a,b),(b,g),(g,h),(h,k)):
        for i in range(4):
            if (r is f or r is a) and i<2:
                continue
            if r is h and i==0:
                continue
            p=[r[i],t[i],t[i+1],r[i+1]]
            if i==3:
                if r is f:
                    flank(p)
                elif r is a or r is b:
                    mapped(BODY,p,'liberty1_256LB',[[725+105*(z-5.325),469-89*y] for x,y,z in p])
                else:
                    mapped(BODY,p,'liberty1_256LB',[[232+101*(z-7.49),1016-103*y] for x,y,z in p])
            elif i==2:
                panel(BODY,p,'rim')
            elif i==1:
                panel(BODY,p,'rivet')
            else:
                panel(BODY,p,'body')
    panel(BODY,[c[1],f[1],c[2]],'step')
    panel(BODY,[c[0],f[0]*[0,1,1],f[0]],'body')
    panel(BODY,[c[0],f[0],f[1],c[1]],'body')
    fin(f[0],a[0],b[0],g[0],lo,hi)
    # Thin return along the red V. Only the front half bears on the
    # engine. Behind G the crease wraps below the free trailing blade.
    panel(BODY,[c[4],a[4],d],'silver')
    foot=d
    for front,rear in ((a,b),(b,g),(g,h),(h,k)):
        edge=rear[4]-.095*X-.054*Y
        panel(BODY,[front[4],rear[4],edge,foot],'rim')
        front[4]=foot
        foot=edge
    # Complete the lower skin with two swept facets on either side.
    top=np.array([[0,1.021,7.749],[.556,1.021,7.749],g[4]])
    under=np.array([[0,1.275,8.586],[.435,1.285,8.62],h[4]])
    rear=np.array([[0,1.512,9.975],[.358,1.536,9.71],foot])
    strip(BODY,top[::-1],under[::-1],['core','jet'])
    strip(BODY,under[::-1],rear[::-1],['dusk','core'])
    gc=g[0]*[0,1,1]
    hc=np.array([0,1.923,8.641])
    kc=np.array([0,1.951,10.101])
    strip(BODY,[gc,g[0]],[hc,h[0]],['step'])
    arrow_seat(h,k,hc,kc)
    # An arrow in plan view. A narrow edge remains visible from behind.
    peak=np.array([0,1.852,10.758])
    lower_tip=np.array([0,1.719,10.712])
    contour=[kc,*k,foot]
    for i,role in enumerate(['silver','rivet','rivet','slate','silver','rim']):
        panel(BODY,[contour[i],peak,contour[i+1]],role)
    panel(BODY,[foot,peak,lower_tip],'step')
    panel(BODY,[foot,lower_tip,rear[1]],'core')
    panel(BODY,[rear[1],lower_tip,rear[0]],'body')
    return b,drives(b,g,top)


def fin(f,a,b,g,lo,hi):
    # A raked cut in the trailing edge separates the upper tip from
    # the projection below it. All edge returns reach the centre plane.
    outline=[blade(z,y) for z,y in [
        (2.45,1.903),(4.161,2.167),(4.946,2.513),(6.794,4.484),
        (7.808,4.572),(8.221,4.345),(8.031,3.796),(7.452,3.672),
        (7.228,3.224),(7.96,3.305),(7.862,2.972)]]
    x,y,r,s,t,u,v,w,i,j,k=outline
    elbow=blade(6.065,2.665)
    def fill(p,material,origin,density):
        offset,level,z0,y0=origin
        uv=[[offset+density*(z-z0),level-density*(y-y0)] for x,y,z in p]
        mapped(TAIL_SKIN,p,material,uv)

    # The leading edge widens just behind the moving hatch, then
    # returns to the original thin fin before the climb to its tip.
    fore=np.array([.582,2.081,2.738])
    aft=np.array([.582,2.081,3.902])
    panel(TAIL_SKIN,[x,fore,lo,f],'rivet')
    panel(TAIL_SKIN,[fore,aft,hi,lo],'body')
    panel(TAIL_SKIN,[aft,y,hi],'slate')
    panel(TAIL_SKIN,[y,a,hi],'rivet')
    strip(TAIL_SKIN,[x*[0,1,1],x],[fore*[0,1,1],fore],['silver'])
    p=[fore*[0,1,1],aft*[0,1,1],aft,fore]
    mapped(TAIL_SKIN,p,'liberty1_256LB',[[416+169*(z-2.738),554+169*w] for w,h,z in p])
    strip(TAIL_SKIN,[aft*[0,1,1],aft],[y*[0,1,1],y],['slate'])
    fill([y,r,elbow,a],'liberty1_256LB',(200,982,2.45,1.565),78)
    fill([r,s,w,elbow],'liberty1_256LB',(285,773,4.946,2.513),111)
    for p in ([s,t,u,w],[w,u,v]):
        uv=[[833+119*(z-6.794),248+137*(4.572-y)] for x,y,z in p]
        mapped(TAIL_SKIN,p,'elite_256LB',uv)
    for p in ([elbow,w,i],[elbow,i,k],[i,j,k]):
        fill(p,'elite_256',(209,988,6.065,2.665),117)
    for p in ([a,elbow,b],[elbow,k,g,b]):
        fill(p,'liberty1_256LB',(719,478,5.325,1.749),99)
    line=[f,*outline,g]
    for m,n,role in zip(line,line[1:],['core','silver','rim','silver','slate','silver',
                                           'body','rim','core','rivet','rim','dusk']):
        if m is x:
            continue
        strip(TAIL_SKIN,[m*[0,1,1],m],[n*[0,1,1],n],[role])
    key=(TAIL,'Fin relief')
    relief(key,blade,[(5.075,2.49),(5.186,2.622),(7.842,2.931),(7.792,2.823)],.057,'cold')
    for n,z in enumerate([5.41,5.789,6.168]):
        relief(key,blade,[(z,1.947),(z+.071,2.384+.045*n),
                          (z+.283,2.409+.045*n),(z+.071,1.966)],.054,'rim')


def build():
    read_controls(OUT)
    edge,mid=cockpit()
    neck=collar(edge,mid)
    a,b,c,d=torso(neck)
    e,lower=saddle(c,d)
    flare(a,b,c,d,e,lower)
    moving_wings()
    roof_ribs()
    flutes()
    reflect(edge)
    counts=Counter()
    for (owner,label),rows in groups.items():
        counts[label]+=sum(len(p)-2 for _,p in rows)
    save(OUT,revision=6,by_surface=counts)


if __name__=='__main__':
    build()
