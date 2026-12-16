"""Solar Plant / Stuttgart. Adapt local LOD0 surfaces for the editable study only."""
from pathlib import Path
import math
import json
import numpy as np
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'out/stations/solar_plant/prototype_03'
INPUT = OUT.parent / 'prototype_01/source/input.json'
source = json.loads((INPUT).read_text('utf8'))
station = source['plant']['groups']
depot = source['depot']['groups']
SCALE = 2.
RATIO = SCALE / 1.5
EXTRA = 4.  # Original hull units. Leaves 1.51 m behind the tube after scaling.
SLOPE = .65
DROP = EXTRA*SLOPE
X = -.00855*SCALE
CARGO = np.array([X, -.134*SCALE, 0.])
MOUTH = 79.243*RATIO
DOCK = np.array([X, -40.1472*SCALE, 0.])
LIP_Z = min(p[2] for face in station[2]['corners'][13:18] for p in face)*SCALE
DOOR_Z = LIP_Z + .015  # Running clearance behind the original copper panels.
TUBE_LENGTH = 42.
MOUNT = LIP_Z + TUBE_LENGTH/2

DARK = 'STADTLS2_128Dr'
RIM = 'STADTL2-256MB'
pieces = []
points = []
stats = {}


def group(material, corners):
    return dict(material=material, corners=corners)


def part(name, section, groups, parent='Root', pos=(0, 0, 0), **extras):
    pieces.append(dict(name=name, section=section, groups=groups, parent=parent, pos=pos, **extras))


def quad(verts, inside, uv):
    p = np.array(verts)
    if inside:
        p = p[::-1]
        uv = uv[::-1]
    result = []
    for ids in ([0, 1, 2], [0, 2, 3]):
        q = p[ids]
        n = np.cross(q[1]-q[0], q[2]-q[0])
        n /= np.linalg.norm(n)
        result.append(np.column_stack((q, [n]*3, np.array(uv)[ids])))
    return result


def ring(center, r, z, count, offset=0):
    a = np.arange(count)*math.tau/count + math.radians(offset)
    return center + np.column_stack((r*np.cos(a), r*np.sin(a), np.full(count, z)))


def strip(mat, a, b, reverse=False, box=None, unit=18, skip=()):
    # Loops run counterclockwise in model XY. Each UV follows the actual facet.
    triangles = []
    for i in range(len(a)):
        if i in skip:
            continue
        j = (i+1) % len(a)
        if box:
            u, v, right, bottom = box
        else:
            width = np.linalg.norm(a[j]-a[i]) / unit
            u, v = i*width, 0
            right, bottom = u+width, np.linalg.norm(a[i]-b[i]) / unit
        uv = [[u, v], [right, v], [right, bottom], [u, bottom]]
        triangles.extend(quad([a[i], a[j], b[j], b[i]], reverse, uv))
    return group(mat, np.array(triangles))


def cap(mat, loop, center, radius, sign=1):
    triangles = []
    for i, a in enumerate(loop):
        b = loop[(i+1) % len(loop)]
        q = np.array([center, a, b])[::sign]
        uv = .5+(q[:, :2]-center[:2]) * [1, -1] * (.47/radius)
        triangles.append(np.column_stack((q, [[0, 0, sign]]*3, uv)))
    return group(mat, np.array(triangles))


def rear_section(i, c):
    # Separate the rear plate from the braces running to the little wing.
    x,y,z = c[...,0],c[...,1],c[...,2]
    moved = ((y.max(axis=1)<-21.59) & (z.min(axis=1)>16) &
             (z.max(axis=1)<20.5) & (np.abs(x).max(axis=1)<16))
    braces = np.zeros(len(c),bool)
    if i == 7:
        braces = y.min(axis=1)<-24
        braces[11:20] = False
        braces[89:98] = False
    return moved & ~braces, braces


def refresh_faces(c):
    n = np.cross(c[:,1,:3]-c[:,0,:3],c[:,2,:3]-c[:,0,:3])
    assert (np.sum(n*c[:,0,3:6],axis=1)>0).all()
    c[:,:,3:6] = (n/np.linalg.norm(n,axis=1)[:,None])[:,None,:]


def side_sign(p):
    return np.where(np.abs(p[...,0])<.01,0,np.sign(p[...,0]))


def lower_edge(p,dy):
    # Both sides follow the taper of the original window wall.
    p[...,1] -= dy
    p[...,0] += side_sign(p)*dy*.14488


def mitre(c):
    # Inner intersection of the old sloping trim and the new oblique band.
    # The outer corner at the base of the hub stays exactly where it was.
    corner = (np.abs(c[...,1]+21.6125)<.001)&(np.abs(c[...,2]-16.679)<.001)
    dy = 2.2*(math.hypot(1,SLOPE)-SLOPE)+.4938
    lower_edge(c,corner*dy)
    return corner


def extend_hull(rear):
    # Keep the outline below the cut and shorten only the top of the upper
    # rear recess. Slide UVs along the existing panels at their painted pitch.
    edges = {}
    for i,batch in enumerate(rear):
        c = batch['corners']
        for tri in c:
            for j in range(3):
                a, b = tri[j-1,:3],tri[j,:3]
                key = tuple(sorted((tuple(a.round(3)),tuple(b.round(3)))))
                if key in edges:
                    del edges[key]
                else:
                    edges[key] = (a.copy(),b.copy())
        top = c[...,1]>-26
        lower_edge(c,top*DROP)
        if i==0:
            # Meet the ends of the sloped trim on both rear shoulders.
            side = (np.abs(c[...,3])>.9)&(c[...,1]>-40.13)
            c[...,6][side] = .435-(40.1358+c[...,1][side])*.16154
            c[...,7][side] = .012+.34*(18.879-c[...,2][side])/2.2
            c[...,6][top & ~side] += DROP*.16154
        elif i==1:
            c[...,6][top] -= DROP*.01965
            c[...,7][top & (side_sign(c)!=0)] += .14488*DROP*.01965
        elif i==2:
            c[...,6][top & (side_sign(c)!=0)] += .14488*DROP*.0164
            c[...,7][top] += DROP*.0164
        elif i==4:
            sides = np.abs(c[...,3])>.5
            c[...,7][top & sides] -= DROP*.0806
            c[...,7][top & ~sides & (side_sign(c)!=0)] += .14488*DROP*.0806
        if top.any():
            refresh_faces(c)
        c[...,2] += EXTRA
        c[...,:3] *= SCALE
    assert len(edges)==14
    part('Plant | rear plates','Hull',rear)
    added = []
    # Use ordered boundary edges from the rear mesh. The edge at the far end
    # of each new quad must run in the opposite direction to the original.
    for a,b in edges.values():
        dy = abs(b[1]-a[1])
        if dy>10:
            upper = max(a[1],b[1])>-30
            rows = [(-30.56,-32.91,17.28,19.73,.41,.60),
                    (-36.11,-38.55,17.69,20.14,.61,.81)] if upper else [
                    (-48.26,-50.69,17.32,19.77,.01,.20),
                    (-59.78,-62.13,17.04,19.49,.41,.60)]
            side_panels(added,a,b,rows,upper)
            continue
        p = np.array([a,b,b+[0,0,EXTRA],a+[0,0,EXTRA]])
        if a[1]>-24:
            lower_edge(p[2:],DROP)
            if abs(a[2]-b[2])>2:
                # Follow the diagonal with the same five chevrons per tile
                # as the native vertical Kusari trim. Mitre both ends.
                z = p[:,2]-18.879
                down = -p[:,1]-22.1063
                length = math.hypot(1,SLOPE)
                u = .435-(40.1358-22.1063-DROP + EXTRA*length)*.16154
                u += (z+down*SLOPE)/length*.16154
                v = (down-z*SLOPE)/length
                assert np.allclose(np.sort(v),[0,0,2.2,2.2],atol=.001)
                uv = np.column_stack((u,.012+.34*v/2.2))
                material = 'K_panel_trimMB'
            elif abs(a[0])>8 and abs(b[0])>8:
                along = (p[:,2]-18.879)*math.hypot(1,SLOPE)
                across = 11.165 + (p[:,2]-18.879)*SLOPE*.14488-np.abs(p[:,0]+.00855)
                uv = np.column_stack((along*.16154,.012+.34*across/2.162))
                material = 'K_panel_trimMB'
            else:
                uv = np.column_stack((.8405-(p[:,2]-18.879)*math.hypot(1,SLOPE)*.01965,
                                      .7557+np.abs(p[:,0]+.00855)*.01965))
                material = 'STADTL1_256Dr'
        elif dy>2:  # lower copper border
            uv = np.column_stack((3.503+(p[:,2]-16.294)*.16154,
                                  .02155+(p[:,1]+66.5646)*.14425))
            material = 'K_panel_trimMB'
        elif a[1]<-65:
            uv = np.column_stack((.995+(p[:,2]-16.294)*.02664,
                                  .038+np.abs(p[:,0]+.00855)*.0267))
            material = 'STADTL1_256Dr'
        else:
            uv = np.column_stack((p[:,0],p[:,2]))/32
            material = 'STADTL1_256LR'
        added.append(group(material,np.array(quad(p,False,uv))))
    for batch in added:
        batch['corners'][...,:3] *= SCALE
    part('Plant | extended side plates and windows','Hull',added)


def side_panels(added,a,b,rows,upper):
    # Keep glass behind the shell, exactly as on the adjacent window rows.
    outward = np.sign(a[0])
    reverse = b[1]<a[1]
    def point(y,z=None):
        p = a+(b-a)*((y-a[1])/(b[1]-a[1]))
        if z is not None:
            p[2] = z
        return p
    def panel(top,bottom,start=None,end=None):
        lt,lb = point(top),point(bottom)
        rt,rb = lt+[0,0,EXTRA],lb+[0,0,EXTRA]
        if upper and top==max(a[1],b[1]):
            lower_edge(rt,DROP)
        if start is not None:
            lt[2] = lb[2] = start
        if end is not None:
            rt[2] = rb[2] = end
        p = np.array([lb,lt,rt,rb])
        uv = np.column_stack((.233676-(p[:,1]+40.1358)*.0317,
                              .720982+(p[:,2]-16.679)*.03028))
        added.append(group('STADTL1_256LR',np.array(quad(p,reverse,uv))))
    previous = max(a[1],b[1])
    for top,bottom,start,end,v0,v1 in rows:
        panel(previous,top)
        panel(top,bottom,end=start)
        panel(top,bottom,start=end)
        opening = np.array([point(bottom,start),point(top,start),point(top,end),point(bottom,end)])
        depth = opening-[outward*1.35,0,0]
        added.append(strip('STADTLS2_128',opening,depth,reverse,unit=17.5))
        u = round((end-start)/2.45)*.25
        uv = [(0,v0),(0,v1),(u,v1),(u,v0)]
        added.append(group('STAWIN2_128',np.array(quad(depth,reverse,uv))))
        previous = bottom
    panel(previous,min(a[1],b[1]))


def original():
    body, rear = [], []
    corners = []
    kept = {}
    windows = []
    for i, row in enumerate(station[:13]):
        if i==0:
            continue
        c = np.array(row['corners'])
        moved,braces = rear_section(i,c)
        if braces.any():
            # The thinner housing leaves room for both original wing stays.
            # Only their feet follow the wall. Keep the end at the fin fixed.
            stays = c[braces]
            stays[...,2][stays[...,2]<20] += EXTRA
            refresh_faces(stays)
            stays[...,:3] *= SCALE
            part('Plant | original wing stays','Hull',[group(row['material'],stays)])
        keep = ~(braces|moved)
        if i in (1,3):
            corner = mitre(c)
            selected = corner.any(axis=1)&keep
            keep[selected] = False
            t = c[selected]
            if i==1:
                down = -t[...,1]-22.1063
                run = 18.879-t[...,2]
                start = .435-(40.1358-22.1063-DROP + EXTRA*math.hypot(1,SLOPE))*.16154
                t[...,6] = start+5 + (.9*down+.435*run)*.16154
                t[...,7] = np.where(run-.483*down>1,.352,.012)
            else:
                shift = -t[...,1]-21.6125
                side = corner[selected] & (t[...,6]<0)
                upper = corner[selected] & ~side
                t[...,6][side] += shift[side]*.0317
                t[...,7][upper] -= shift[upper]*.0288
                # The lowered mitre crosses a long diagonal just below the
                # top window. Flip it and continue the hub UV across the pair.
                for offset,hand in [(0,1),(132,-1)]:
                    first,last = np.searchsorted(np.flatnonzero(selected),[42+offset,120+offset])
                    a,b,d = t[last].copy()[[0,1,2] if hand==1 else [1,0,2]]
                    mid = t[first,1 if hand==1 else 0].copy()
                    mid[6:] = a[6:] + (mid[[2,1]]-a[[2,1]])*.0288
                    t[first] = np.array([mid,b,d])[::hand]
                    t[last] = np.array([a,mid,d])[::hand]
            refresh_faces(t)
            t[...,:3] *= SCALE
            corners.append(group(row['material'],t))
        if moved.any():
            rear.append(group(row['material'],c[moved]))
        if i==6:
            keep[:60] = False
        c[..., :3] *= SCALE
        if i in (10,11):
            # Move only the inner glass plane and the backs of its reveals.
            inset = (np.abs(np.abs(c[...,0]-X)-22.976)<.02)&(c[...,1]>-77.2)&(c[...,1]<-72.1)
            selected = inset.any(axis=1)
            keep[selected] = False
            c[...,0][inset] += np.sign(c[...,0][inset])*2.86
            if i==10:
                c[...,7][inset] += 2.86*.029
            windows.append(group(row['material'],c[selected]))
        kept[str(i)] = np.flatnonzero(keep).tolist()
        if i==6:
            lip = c[:48].copy()
            coords = lip[..., :3]
            front = coords[..., 2] > 76*RATIO
            x, y = (coords[..., :2]-CARGO[:2]).transpose(2, 0, 1)
            angle = np.round(np.arctan2(y, x)*6/math.pi)*math.pi/6
            radius = np.where(np.hypot(x, y) < 10*RATIO, 9.075, 10.74*RATIO)
            coords[..., 0][front] = (X+radius*np.cos(angle))[front]
            coords[..., 1][front] = (CARGO[1]+radius*np.sin(angle))[front]
            coords[..., 2][front] = MOUTH
            for tri in lip:
                n = np.cross(tri[1,:3]-tri[0,:3],tri[2,:3]-tri[0,:3])
                tri[:, 3:6] = n / np.linalg.norm(n)
            part('Freight | original stepped rim', 'Freight', [group(row['material'], lip)])
        body.append(group(row['material'], c[keep]))
    stats['unchanged_root_triangles'] = sum(len(g['corners']) for g in body)
    stats['kept'] = kept
    stats['shallow_window_triangles'] = sum(len(g['corners']) for g in windows)
    stats['rear_translated_triangles'] = sum(len(g['corners']) for g in rear)
    part('Solar Plant | original shell and windows', 'Hull', body)
    part('Plant | trim mitres','Hull',corners)
    part('Plant | side windows beside doors','Hull',windows)
    extend_hull(rear)


def cargo():
    # The 12-sided opening is measured across flats. Guide faces recess INTO the wall.
    def loop(r, z):
        return ring(CARGO, r, z, 12)
    edge = loop(9.075, 79.243)
    bore = loop(8.43, 78.26)
    back = loop(8.43, 44.1)
    guides = (0, 5)
    lining = [strip(RIM, edge, bore, box=(.297,.214,.415,.273))]
    for a, b in [(78.26, 76.8), (76.8, 61.2), (61.2, 45.6), (45.6, 44.1)]:
        lining.append(strip(DARK, loop(8.43, a), loop(8.43, b), skip=guides if a in (76.8, 61.2) else ()))
    for i in guides:
        j = i+1
        for z, end in [(76.8,61.2),(61.2,45.6)]:
            p, q = loop(8.43,z), loop(8.43,end)
            ra, rb = loop(8.89,z), loop(8.89,end)
            def wall(verts, mat=DARK, uv=((0,0),(.05,0),(.05,1),(0,1))):
                lining.append(group(mat,np.array(quad(verts, False, uv))))
            wall([p[i],ra[i],rb[i],q[i]])
            wall([ra[j],p[j],q[j],rb[j]])
            for start, stop, mat, top, bottom in [(0,.38,RIM,.405,.479),(.38,.62,'STAWINS_128',.212,.372),(.62,1,RIM,.405,.479)]:
                def line(a,t):
                    return a[i]*(1-t)+a[j]*t
                u = 1 if mat == RIM else 2
                wall([line(ra,start),line(ra,stop),line(rb,stop),line(rb,start)],mat,
                     ((0,top),(0,bottom),(u,bottom),(u,top)))
            if z == 76.8:
                wall([p[i],p[j],ra[j],ra[i]])
            else:
                wall([q[i],rb[i],rb[j],q[j]])
    end = loop(8.31,43.243)
    lining += [strip(RIM,back,end,box=(.3,.22,.415,.27)),cap('STADTL3_256Br',end,CARGO+[0,0,43.243],8.31)]
    offset = MOUTH-79.243
    for g in lining:
        g['corners'][...,2] += offset
    part('Freight | 36 m bore and recessed guides','Freight',lining)
    for suffix,z in [('',99.243),('_inside',79.243),('_hidden',61.243),('_ready',85.243)]:
        points.append(dict(name='HpFreight01'+suffix,owner='Root',kind='Fixed',pos=CARGO+[0,0,z+offset],orientation=np.eye(3)))
    part('Test | cargopod_hightech','Test',source['pod']['groups'],pos=CARGO+[0,0,MOUTH-18],motion='pod')


def close_fan_edges(groups, middle):
    # The contacting edges of the original shared leaves have no end faces.
    # In a five-layer stack their cross sections are visible even when deployed.
    edges = {}
    for tri in np.concatenate([g['corners'] for g in groups]):
        for i in range(3):
            edge = tuple(sorted((tuple(tri[i,:3]),tuple(tri[i-1,:3]))))
            edges[edge] = edges.get(edge,0)+1
    boundary = np.unique([v for edge,n in edges.items() if n==1 for v in edge],axis=0)
    rays = np.round(np.degrees(np.arctan2(boundary[:,0],boundary[:,1])))
    ends = []
    for angle in np.unique(rays):
        assert abs(angle-middle)==20
        v = boundary[rays==angle]
        v = v[np.argsort(np.linalg.norm(v[:,:2],axis=1))]
        for i in range(0,len(v)-2,2):
            p = v[[i,i+1,i+3,i+2]]
            uv = np.column_stack((np.linalg.norm(p[:,:2],axis=1),p[:,2]))/18
            ends.extend(quad(p,angle<middle,uv))
    return group(DARK,np.array(ends))


def fan():
    # The native increment is ten degrees. Keep every honeycomb, bevel and UV,
    # bringing the old skewed radial edges onto corresponding rays.
    depths = [5.625,7.725,4.2,9.825,4.2]
    base = np.array(station[23]['corners'])
    base[..., :3] *= 1.5
    base[..., :3] += [9.56, 0, 1.25] - base[..., :3].mean((0,1))
    part('solar_poly_lod1','Fan',[group(DARK,base)],pos=(0,0,75),tilt=-15)
    for i, (start, stop) in enumerate([(51,131),(28.5,109),(28.5,81),(28.5,109),(28.5,81)]):
        name = f'solar{i+1}_lod1'
        native = station[13+2*i:15+2*i]
        p = np.concatenate([np.array(row['corners'])[..., :3] for row in native])*1.5
        r = np.linalg.norm(p[..., :2],axis=2)
        center = (p[..., 2].min()+p[..., 2].max())/2
        groups = []
        for row in native:
            c = np.array(row['corners'])
            xy = c[..., :2]*1.5
            old = np.arctan2(xy[...,0],xy[...,1])
            angle = np.round(old*18/math.pi)*math.pi/18
            radius = np.interp(np.linalg.norm(xy,axis=2),[r.min(),r.max()],[start,stop])
            c[...,0] = radius * np.sin(angle)
            c[...,1] = radius * np.cos(angle)
            c[...,2] = c[...,2]*1.5-center
            nx,ny = c[...,3].copy(),c[...,4].copy()
            c[...,3] = nx*np.cos(angle-old)+ny*np.sin(angle-old)
            c[...,4] = ny*np.cos(angle-old)-nx*np.sin(angle-old)
            groups.append(group(row['material'],c))
        groups.append(close_fan_edges(groups,[0,40,80,-40,-80][i]))
        owner = {2:'solar2_lod1',4:'solar4_lod1'}.get(i,'solar_poly_lod1')
        part(name,'Fan',groups,parent=owner,pos=(0,0,depths[i]),turn=[0,1,1,-1,-1][i])
        stats[name] = dict(depth=float(np.ptp(p[...,2])),origin=depths[i],native_triangles=len(p),
                           edge_triangles=len(groups[2]['corners']))
        # Separate concentric tracks let each web turn over the lower layers.
        middle = [0,45,80,-45,-80][i]
        track = [17.12,15.92,13.52,14.72,12.32][i]
        seat = 2.61-[5.625,7.725,11.925,9.825,14.025][i]
        brace = []
        for shift in (-6,6) if i==0 else (0,):
            angle = math.radians(middle+shift)
            u = np.array([math.cos(angle),-math.sin(angle),0])
            v = np.array([math.sin(angle),math.cos(angle),0])
            section = np.array([(track-.42,seat),(track+.42,seat),(track+.42,-.52),
                                (start+1.2,-.52),(start+1.2,.52),(track-.42,.52)])
            def cheek(sign):
                return np.array([v*y+u*sign*(1.61 if y>start else 1.28)+[0,0,z] for y,z in section])
            brace.append(strip(DARK,cheek(-1),cheek(1),unit=14))
            for sign in (-1,1):
                for ids in ([0,1,2,5],[2,3,4,5]):
                    side = cheek(sign)[ids]
                    brace.append(group('STADTL1_256MG',np.array(quad(side,sign<0,section[ids]/14))))
        part('Bearing | web '+str(i+1),'Fan',brace,parent=name)
    # Keep the original mouth visible. Only the upper half needs a support.
    arc = [ring(np.zeros(3),r,z,32)[:17] for r,z in
           [(11.6,-1.7),(18.4,-5.7),(18.4,1.45),(17.85,2.6),(11.6,2.6)]]
    rim = [strip(DARK,arc[0],arc[1],skip=(16,)),
           strip('STADTL1_256MG',arc[1],arc[2],unit=17,skip=(16,)),
           strip(RIM,arc[2],arc[3],box=(.3,.22,.415,.268),skip=(16,)),
           strip(DARK,arc[3],arc[4],unit=16,skip=(16,)),
           strip(DARK,arc[4],arc[0],skip=(16,))]
    for k in (0,-1):
        side = [b[k] for b in arc]
        for ids in ((0,1,2,4),(2,3,4)):
            q = np.array([side[j] for j in ids])
            if k == -1:
                q = q[::-1]
            uv = q[:,[0,2]]/16
            if len(q)==4:
                rim.append(group(DARK,np.array(quad(q,False,uv))))
            else:
                rim.append(group(DARK,np.array([np.column_stack((q,[[0,-1,0]]*3,uv))])))
    part('Bearing | recessed arc','Fan',rim,parent='solar_poly_lod1')


    for piece in pieces:
        if piece['section'] == 'Fan':
            piece['pos'] = np.array(piece['pos'])*RATIO
            for batch in piece['groups']:
                batch['corners'][...,:3] *= RATIO
            if piece['name'] in stats:
                stats[piece['name']]['origin'] *= RATIO
                stats[piece['name']]['depth'] *= RATIO


def hangar():
    # Keep Solar Plant's 18-sided entrance and UV pitch. Cut the last course
    # to length by interpolating along its generators, including rotated UVs.
    shell = np.array(station[0]['corners'])
    shell[...,1] += .1
    shell[...,2] -= .1
    shell[...,:3] *= SCALE
    cap = shell[:18].copy()
    first = shell[18:]
    end = LIP_Z+TUBE_LENGTH
    extra = end-cap[0,0,2]
    second = first.copy()
    for tri in second:
        back = tri[:,2]>0
        edge = tri[back] if back.sum()==2 else tri[~back]
        tip = tri[~back][0] if back.sum()==2 else tri[back][0]
        other = edge[np.argmin(np.linalg.norm(edge[:,:2]-tip[:2],axis=1))]
        rate = (tip[6:]-other[6:])/(tip[2]-other[2])
        tri[back,6:] += rate*(extra-16*SCALE)
    second[...,2] = np.where(first[...,2]>0,end,cap[0,0,2])
    cap[...,2] = end
    stats['tube_z'] = [float(first[...,2].min()),float(cap[...,2].max())]
    stats['tube_diameter_flats'] = float(np.ptp(first[...,0]))
    part('Plant | straight hangar', 'Dock', [group(station[0]['material'],
         np.concatenate([first,second,cap]))])

    # The four full-sized leaves are the only geometry borrowed from Depot.
    orient = np.array([[0,0,1],[0,1,0],[-1,0,0]])
    pivot = np.array([75.9806,.16,.125])
    plane = DOCK+[0,0,DOOR_Z]
    fixed = source['depot']['joints'][0]
    assert fixed['name'] == 'port_dock_lod1'
    for i in range(4):
        name = f'door_port{i+1}_lod1'
        joint = next(j for j in source['depot']['joints'] if j['name'] == name)
        hinge = np.array(joint['origin'])+fixed['origin']
        # The projecting badge has to clear its neighbour immediately.
        hinge[0] += 1.84
        # Keep the outer tips under the tapered side plates of Solar Plant.
        hinge[1:] = pivot[1:]+(hinge[1:]-pivot[1:])*.875
        rows = []
        for row in depot[20+3*i:23+3*i]:
            assert row['part'].startswith(name)
            c = np.array(row['corners'])
            c[...,1] += .017 if i<2 else -.017
            c[...,2] += .017 if i in (1,2) else -.017
            c[..., :3] = (c[..., :3]-hinge) @ orient.T
            c[..., 3:6] = c[..., 3:6] @ orient.T
            rows.append(group(row['material'],c))
        assert rows[1]['material']=='STANUMS_256'
        track = next(t for t in source['depot']['channels'] if t['child']==name)
        pos = plane+orient@(hinge-pivot)
        part(name,'Doors',rows,pos=pos,axis=orient@joint['axis'],opening=track['last'][0],seconds=track['duration'])
    part('Test | li_freighter','Test',source['ship']['groups'],pos=DOCK+[0,0,MOUNT],motion='ship')


def hardpoints():
    y = DOCK[1]
    changes = {'HpDockPointA02':(X,y,-130),'HpDockPointA01':(X,y,-55),
               'HpDockMountA':(X,y,MOUNT),'Hpxx01':(X,y+21,-12.5),
               'HpDockCamA':(-25,y+18,-41),'HpLaunchCamA':(25,y+15,-43)}
    lamps = {'HpRunningLight01':(0,131.4,.15),'HpRunningLight10':(0,129.8,.93),
             'HpRunningLight11':(92.8,53.58,.89),'HpRunningLight12':(-92.8,53.58,.89)}
    for hp in source['plant']['hp']:
        k = hp['name']
        pos = np.array(hp['values']['Position'])*SCALE
        if k == 'HpRadar':
            pos[2] += EXTRA*SCALE
        rot = np.array(hp['values']['Orientation']).reshape(3,3)
        if k in changes:
            pos = changes[k]
            if 'Cam' in k:
                look = DOCK+[0,0,DOOR_Z]-pos
                z = -look/np.linalg.norm(look)
                right = np.cross([0,1,0],z)
                right /= np.linalg.norm(right)
                rot = np.column_stack((right,np.cross(z,right),z))
            elif k != 'Hpxx01':
                rot = np.diag([-1.,1.,-1.])
        if k in lamps:
            pos = np.array(lamps[k])*RATIO
        points.append(dict(name=k,kind=hp['kind'],owner=hp['owner'],pos=pos,orientation=rot))
    assert len(set(p['name'] for p in points)) == len(points) == 35


def check():
    # Project onto each open leaf's radial bisector, which also bounds the
    # clearance of every point along the triangles (not just the vertices).
    for piece in pieces:
        if piece['section'] != 'Doors':
            continue
        v = np.concatenate([g['corners'] for g in piece['groups']])[..., :3].reshape(-1,3)
        center = piece['pos']-DOCK
        axis = center.copy()
        axis[2] = 0
        axis /= np.linalg.norm(axis)
        rot = Rotation.from_rotvec(piece['axis']*piece['opening'])
        free = ((rot.apply(v)+center)@axis).min()
        assert free>13,free
        stats[piece['name']] = dict(clear_radius_min=free)
    stats['total_station_triangles'] = sum(len(g['corners']) for piece in pieces
                                    if piece['section']!='Test' for g in piece['groups'])
    assert len(points)==35
    for piece in pieces:
        for g in piece['groups']:
            c = np.asarray(g['corners'])
            assert np.isfinite(c).all()
            area = np.linalg.norm(np.cross(c[:,1,:3]-c[:,0,:3],c[:,2,:3]-c[:,0,:3]),axis=1)
            if np.min(area)<1.e-9:
                print('Degenerate',piece['name'],g['material'],(area<1.e-9).sum())
    print({k:v for k,v in stats.items() if k!='kept'})


if __name__ == '__main__':
    (OUT/'source').mkdir(parents=True,exist_ok=True)
    stats.update(scale=SCALE, rear_extension=EXTRA*SCALE, cargo_z=MOUTH, dock_y=DOCK[1],
                 door_z=DOOR_Z, lip_z=LIP_Z, tube_length=TUBE_LENGTH, mount_z=MOUNT)
    original()
    cargo()
    fan()
    hangar()
    hardpoints()
    check()
    bundle = dict(pieces=pieces, points=points, kept=stats.pop('kept'), stats=stats)
    (OUT / 'source/geometry.json').write_text(json.dumps(bundle,default=lambda x:x.tolist()),encoding='utf8')
