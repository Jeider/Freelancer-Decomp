"""Seventeen local review corrections, authored from the ORIGINAL UV/11.

UV/12 and its rejected rollback derivatives are not input sources.
Geometry changes are explicitly limited; texture-only regions are verified
against the source surface independently of UV subdivision.
"""
import copy
import json
import shutil
from collections import defaultdict
from pathlib import Path

import numpy as np
import bw_elite_b04_uv_11 as base
import bw_elite_b04_uv_03 as charts
import uv_mesh_seams

b=base.b; f=base.f
P,D,W,A,WP=base.P,base.D,base.W,base.A,base.WP
E=b.E; K=f.mesh.crc('engine_128'); METAL=f.mesh.crc('metal03D')
OUT=base.OUT.parent/'b04_uv_13'
recalc=base.recalc; intersections=base.intersections
VENT=(.826,.124,.981,.365)
HONEY=(.040,.125,.216,.367)
PIPES=(.041,.392,.216,.669)
BELT=(.022,.692,.985,.839)
QUIET=(.46,.868,.77,.975)
PALE=(.018,.237,.278,.475)
RECIPES=[]
CHANGES={}
OUTLINE=np.array([[1.47,-1.95],[1.88,-2.38],[4.72,-.98],[5.17,-.495],
    [5.08,-.13],[4.44,.18],[4.44,.51],[3.27,.98],[3.27,1.30],[1.85,1.68],[1.47,1.32]])


def rows_to_groups(rows):
    return [dict(material=int(k),corners=np.array(v)) for k,v in rows.items() if len(v)]


def points(o):
    return np.concatenate([np.array(g['corners']).reshape(-1,8)[:,:3] for g in o['groups']])


def fit(ts,patch,axes=None,flip=(False,False),rotate=False):
    """An affine chart over an entire selected bed, never independently per tri."""
    q=ts[:,:,:3]
    if axes is None:
        n=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]).sum(0)
        axis=np.argmax(abs(n)); axes=[2,1] if axis==0 else ([0,2] if axis==1 else [0,1])
    q=q[:,:,axes].copy()
    if axes[0]==0:q[:,:,0]=abs(q[:,:,0]) if not (q[:,:,0].min()<0<q[:,:,0].max()) else q[:,:,0]
    if rotate:q=q[:,:,::-1]
    lo=q.min((0,1));span=np.ptp(q.reshape(-1,2),axis=0)
    assert min(span)>1e-9,(patch,span)
    uv=(q-lo)/span
    for i in range(2):
        if flip[i]:uv[:,:,i]=1-uv[:,:,i]
    ts[:,:,6:8]=np.array(patch[:2])+uv*(np.array(patch[2:])-patch[:2])
    return ts


def calm(t,axes=None,scale=.17):
    n=t[0,3:6]
    if axes is None:
        axis=np.argmax(abs(n));axes=[2,1] if axis==0 else ([0,2] if axis==1 else [0,1])
    q=t[:,axes].copy()
    t[:,6:8]=np.array([.5,.91])+q*scale*np.array([1,.36])
    # Keep plain wall charts within the lower unadorned panel field.
    t[:,6:8]=np.array(QUIET[:2])+(t[:,6:8]-.5)*.09
    return t


def plain_walls(o,material):
    rows=defaultdict(list)
    for g in o['groups']:
        ts=np.array(g['corners'])
        if g['material']!=material:rows[g['material']].extend(ts);continue
        for ids in charts.components(ts,planar=True):
            piece=ts[ids].copy();n=np.cross(piece[:,1,:3]-piece[:,0,:3],piece[:,2,:3]-piece[:,0,:3]).sum(0)
            n/=np.linalg.norm(n);hint=np.array([0.,0.,1.])
            if abs(n@hint)>.9:hint=np.array([1.,0.,0.])
            u=hint-(hint@n)*n;u/=np.linalg.norm(u);v=np.cross(n,u)
            q=np.stack([piece[:,:,:3]@u,piece[:,:,:3]@v],-1)
            span=np.ptp(q.reshape(-1,2),axis=0)
            if span[0]<span[1]:q=q[:,:,::-1];span=span[::-1]
            size=np.array([.94,min(.114,.94*span[1]/span[0])])
            if size[1]==.114:size[0]=.114*span[0]/span[1]
            piece[:,:,6:8]=np.array([.028,.86])+(q-q.min((0,1)))/np.maximum(span,1e-10)*size
            rows[material].extend(piece)
    o['groups']=rows_to_groups(rows)


def cut(poly,val,positive=True,epsilon=1e-10):
    sign=1 if positive else -1;out=[]
    for p,q in zip(poly,poly[1:]+poly[:1]):
        a=sign*val(p);c=sign*val(q)
        if abs(a)<epsilon:a=0.
        if abs(c)<epsilon:c=0.
        if a>=0:out.append(p.copy())
        if a*c<0:out.append(p+(q-p)*a/(a-c))
    return out


def triangles(poly):
    result=[]
    for i in range(1,len(poly)-1):
        t=np.array([poly[0],poly[i],poly[i+1]])
        if np.linalg.norm(np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]))>1e-15:
            recalc(t);result.append(t)
    return result


def finish_splits(o):
    o['groups']=uv_mesh_seams.canonical(o['groups'],tolerance=1e-10)
    o['groups'],_=uv_mesh_seams.conform(o['groups'],tolerance=1e-10)
    o['groups']=uv_mesh_seams.canonical(o['groups'],tolerance=1e-10)


def uv_window(o,select,coord,bounds,patch,material=P,flip=(False,False)):
    """Partition existing triangles to paint a motif, without adding any skin."""
    rows=defaultdict(list);count=0
    u0,v0,u1,v1=bounds
    for g in o['groups']:
        for t in np.array(g['corners']):
            if not select(t,g['material']):rows[g['material']].append(t);continue
            poly=list(t);outside=[]
            for val in (lambda p:coord(p)[0]-u0,lambda p:u1-coord(p)[0],
                        lambda p:coord(p)[1]-v0,lambda p:v1-coord(p)[1]):
                outside+=triangles(cut(poly,val,False));poly=cut(poly,val)
                if not poly:break
            rows[g['material']]+=outside
            for q in triangles(poly):
                uv=(np.array([coord(p) for p in q])-bounds[:2])/(np.array(bounds[2:])-bounds[:2])
                for i in range(2):
                    if flip[i]:uv[:,i]=1-uv[:,i]
                q[:,6:8]=np.array(patch[:2])+uv*(np.array(patch[2:])-patch[:2])
                rows[material].append(q);count+=1
    o['groups']=rows_to_groups(rows)
    RECIPES.append(dict(object=o['name'],method='UV-only window',bounds=bounds,patch=patch,triangles=count))
    assert count>0,(o['name'],bounds)


def map_well_groups(o,selector=lambda t:True,patches=(VENT,PIPES,HONEY),axes=None):
    rows=defaultdict(list);i=0
    for g in o['groups']:
        a=np.array(g['corners']);chosen=[]
        for t in a:
            if g['material']==D and selector(t):chosen.append(t)
            else:rows[g['material']].append(t)
        if not chosen:continue
        ts=np.array(chosen)
        for ids in charts.components(ts,planar=True):
            piece=ts[ids].copy();patch=patches[i%len(patches)];i+=1
            n=np.cross(piece[:,1,:3]-piece[:,0,:3],piece[:,2,:3]-piece[:,0,:3]).sum(0)
            axis=int(np.argmax(abs(n)))
            plane=axes if axes is not None else ([2,1] if axis==0 else ([0,2] if axis==1 else [0,1]))
            size=np.ptp(piece[:,:,plane].reshape(-1,2),axis=0);ratio=size[0]/size[1]
            # Preserve mechanical proportions. Long bays show the stacked
            # honeycomb + pipes; wide bays show several native mechanisms.
            if ratio<.46:patch=(.040,.124,.216,.669)
            elif ratio>3.0:patch=(.040,.124,.981,.367)
            elif ratio>1.5:patch=(.040,.124,.981,.669)
            elif ratio>.9:patch=(.040,.124,.366,.367)
            width,height=patch[2]-patch[0],patch[3]-patch[1]
            if width/height>ratio:
                width=height*ratio;patch=(patch[0],patch[1],patch[0]+width,patch[3])
            else:
                height=width/ratio;patch=(patch[0],patch[1],patch[2],patch[1]+height)
            fit(piece,patch,axes)
            rows[D].extend(piece)
            RECIPES.append(dict(object=o['name'],method='complete recessed mechanical field',patch=patch,
                                bounds=[piece[:,:,:3].min((0,1)),piece[:,:,:3].max((0,1))]))
    o['groups']=rows_to_groups(rows)


def engine_fit(o):
    """Flatten ONLY the inherited bulging front shoulder, keeping the mouth/UV."""
    verts=np.unique(points(o),axis=0);clusters=[]
    for p in verts[np.argsort(verts[:,2])]:
        if not clusters or p[2]-np.mean(np.array(clusters[-1])[:,2])>.01:clusters.append([])
        clusters[-1].append(p)
    assert list(map(len,clusters))==[8,8,8,8,8],(o['name'],list(map(len,clusters)))
    rings=list(map(np.array,clusters));center=(rings[0][:,:2].min(0)+rings[0][:,:2].max(0))/2
    rings=[r[np.argsort(np.arctan2(r[:,1]-center[1],r[:,0]-center[0]))] for r in rings]
    old=rings[1];a=rings[0];c=rings[3];target=old.copy()
    for i,p in enumerate(old):
        t=(p[2]-a[i,2])/(c[i,2]-a[i,2]);target[i,:2]=a[i,:2]+t*(c[i,:2]-a[i,:2])
    table={tuple(p):q for p,q in zip(old,target)}
    for g in o['groups']:
        ts=np.array(g['corners'])
        for tri in ts:
            for p in tri:
                if tuple(p[:3]) in table:p[:3]=table[tuple(p[:3])]
            recalc(tri)
        g['corners']=ts
    CHANGES[o['name']]=dict(type='geometry only; native UV exact',moved_ring=old,new_ring=target,
        unchanged_rings=[0,2,3,4])


def lower_block(o):
    zs=np.array([-4.14,-2.891,-2.0055,-.8405,-.258,.3245])
    los=np.array([-5.401,-5.511,-5.624,-5.658,-5.676,-5.66])
    his=np.array([-4.890,-4.781,-4.222,-4.118,-4.097,-4.139])
    for g in o['groups']:
        ts=np.array(g['corners']);z=ts[:,:,2]
        oldlo=np.interp(z,zs,los);oldhi=np.interp(z,zs,his)
        hi=np.interp(z,[-4.14,-.8405],[-4.94,-4.118])
        frac=(ts[:,:,1]-oldlo)/(oldhi-oldlo)
        ts[:,:,1]=np.where(z<-.8405,oldlo+frac*(hi-oldlo),ts[:,:,1])
        for t in ts:recalc(t)
        g['corners']=ts
    source=copy.deepcopy(o['groups'])
    # The same louver on the two side cheeks, away from the wing and keel roots.
    uv_window(o,lambda t,m:abs(t[0,3])>.65 and m not in (D,W),
              lambda p:np.array([p[2],p[1]]),(-1.42,-4.95,-1.08,-4.43),VENT,P,(False,True))
    finish_splits(o)
    o['groups'],_=uv_mesh_seams.clean(o['groups'],source,True,conform_tolerance=1e-10)
    CHANGES[o['name']]=dict(type='local geometry and UV',top_profile=[[-4.14,-4.94],[-.8405,-4.118]],
                           width_and_bottom='UV11 preserved',vent='panel256 louvers on both cheeks')


def new_lower_wings():
    # Three pockets: long oblique inboard machine bay, leading vent and outer
    # tapered cell. The weapon pad remains on a solid web, not over a hole.
    pockets=[np.array([[1.94,-1.77],[2.80,-1.35],[2.80,.84],[2.06,1.19],[1.94,.84]]),
             np.array([[3.02,-1.27],[4.48,-.62],[4.68,-.39],[4.10,-.31],
                       [3.90,-.62],[3.90,-.80],[3.02,-1.10]]),
             np.array([[3.03,.10],[3.81,-.10],[4.12,.02],[3.99,.22],[3.03,.67]])]
    top=lambda q:np.c_[q[:,0],-4.99-.040*(q[:,0]-1.47),q[:,1]]
    bottom=lambda q:np.c_[q[:,0],-5.29-.025*(q[:,0]-1.47),q[:,1]]
    normal=np.array([.04,1,0]);normal/=np.linalg.norm(normal)
    m=b.B()
    up=b.panel(m,OUTLINE,top,normal,pockets,A)
    for h in up[1:]:b.recess(m,h,top,normal,.055,D,W)
    low=b.panel(m,OUTLINE,bottom,[.025,-1,0],pockets,A)
    for h in low[1:]:b.recess(m,h,bottom,[.025,-1,0],.055,D,W)
    b.ribbon(m,top(up[0]),bottom(up[0]),W)
    result=[]
    for side,label in [(-1,'Port'),(1,'Starboard')]:
        b.add(label+'_Lower_compact_stepped_blade',b.mirror(m.groups(),side),
              'bw_'+('port' if side<0 else 'star')+'_wingX02_lod1','Lower wings / UV11 outline, three mechanical bays')
        o=copy.deepcopy(b.OBJECTS[-1]);rows=defaultdict(list)
        for g in o['groups']:
            for t in np.array(g['corners']):
                n=recalc(t)
                if g['material']==A:
                    t[:,6:8]=np.c_[.035+(abs(t[:,0])-1.47)*.22,.03+(t[:,2]+2.38)*.22]
                elif g['material']==W:
                    if abs(n[1])<.5:
                        along=t[:,2] if abs(n[0])>abs(n[2]) else abs(t[:,0])
                        t[:,6:8]=np.c_[.11+along*.13,.91+(t[:,1]+5.3)*.15]
                rows[g['material']].append(t)
        o['groups']=rows_to_groups(rows)
        map_well_groups(o,patches=(PIPES,VENT,HONEY),axes=[0,2])
        finish_splits(o)
        CHANGES[o['name']]=dict(type='internal geometry and UV',outline=OUTLINE,pockets=pockets,
                                exact_source_outer_contour=True,both_surfaces=True)
        result.append(o)
    return result


def wing_uv(o):
    source=[dict(g,corners=np.array(g['corners'])) for g in o['groups']]
    rows=defaultdict(list)
    for g in o['groups']:
        for t in np.array(g['corners']):
            n=t[0,3:6];mid=g['material']
            if mid in (P,A) and abs(n[1])>.65:
                # Same physical coordinates above and below; no independent flips.
                t[:,6:8]=np.c_[.02+(abs(t[:,0])-2.66)*.211,.02+(t[:,2]+2.98)*.137];mid=A
            rows[mid].append(t)
    o['groups']=rows_to_groups(rows)
    # Tile deliberately cropped mechanics within beds only. Native panel256's
    # oblique honeycomb line runs outward/forward: V increases toward -Z.
    rows=defaultdict(list)
    for g in o['groups']:
        for tri in np.array(g['corners']):
            if g['material']!=D:rows[g['material']].append(tri);continue
            coord=lambda p:np.array([abs(p[0]),-p[2]])
            q=np.array([coord(p) for p in tri]);cell=np.array([1.65,1.95]);origin=np.array([2.66,-3.93])
            lo=np.floor((q.min(0)-origin)/cell).astype(int);hi=np.floor((q.max(0)-origin)/cell).astype(int)
            for i in range(lo[0],hi[0]+1):
                for j in range(lo[1],hi[1]+1):
                    start=origin+cell*[i,j];poly=list(tri)
                    for k in range(2):
                        poly=cut(poly,lambda p,k=k:coord(p)[k]-start[k],epsilon=1e-7)
                        poly=cut(poly,lambda p,k=k:start[k]+cell[k]-coord(p)[k],epsilon=1e-7)
                    patch=(.04,.125,.366,.367) if (i+j)%2==0 else (.826,.124,.981,.365)
                    for t in triangles(poly):
                        if np.linalg.norm(np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]))<1e-9:continue
                        uv=(np.array([coord(p) for p in t])-start)/cell
                        t[:,6:8]=np.array(patch[:2])+uv*(np.array(patch[2:])-patch[:2])
                        rows[D].append(t)
    o['groups']=rows_to_groups(rows);finish_splits(o)
    CHANGES[o['name']]=dict(type='UV only',exterior='panel128',beds='panel256 angular grille and louvers',both_surfaces=True)


def arch(o):
    for g in o['groups']:
        ts=np.array(g['corners']);x,y=ts[:,:,0].copy(),ts[:,:,1];t=np.clip((y-.27)/1.09,0,1)
        ts[:,:,0]=np.sign(x)*(1.67+(abs(x)-1.67)/(1-.30*t)*(1-.70*t))
        for tri in ts:recalc(tri)
        g['corners']=ts
    # Narrow vent motif follows the front ramp surface. There is no added slot,
    # decal, extrusion or cut into the front platform.
    # Normalized X/width clipping uses linear halfplanes (X and Y relation).
    front=lambda t,m:m==A and t[0,4]>.6 and t[:,2].mean()<-1.35
    outer=lambda p:1.15*(1-.70*np.clip((p[1]-.27)/1.09,0,1))
    # Use width-scaled coordinate, which is exact along each straight ramp ray.
    coord=lambda p:np.array([(abs(p[0])-1.67)/outer(p),p[2]])
    uv_window(o,front,coord,(.19,-2.68,.72,-1.68),VENT,P,(False,True))
    finish_splits(o)
    CHANGES[o['name']]=dict(type='crown bevel geometry; front vent UV only',old_taper=.30,new_taper=.70)


def nose(o):
    source=copy.deepcopy(o['groups'])
    for g in source:g['corners']=np.array(g['corners'])
    rows=defaultdict(list)
    for g in o['groups']:
        for t in np.array(g['corners']):
            mid=g['material'];n=t[0,3:6];y=t[:,1].mean()
            topbed=n[1]>.85 and y>.10
            sidebed=abs(n[0])>.94 and abs(n[0])<.975 and y<.2
            if mid==K or (mid==E and not(topbed or sidebed)):
                mid=D;calm(t)
            rows[mid].append(t)
    o['groups']=rows_to_groups(rows)
    # Exact existing small forward bed; its exterior surface remains untouched.
    uv_window(o,lambda t,m:m==P and t[0,4]>.98 and -.01<t[:,1].mean()<.31,
              lambda p:np.array([p[0],p[2]]),(-.30,-9.38,.30,-8.28),VENT,P,(False,True))
    # Piecewise affine YZ deformation preserves the triangulated shell and
    # avoids folding skinny original UV triangles under a nonlinear warp.
    start=-7.51;end=float(np.float32(-5.461));span=end-start
    low=float(np.float32(-.74));high=float(np.float32(.535))
    src=np.array([[start,low,1],[end,low,1],[end,high,1]])
    coeff=np.linalg.solve(src,np.array([low,-.82,.226]))
    rows=defaultdict(list)
    diag=lambda p:p[1]-(low+(p[2]-start)/span*(high-low))
    for g in o['groups']:
        for t in np.array(g['corners']):
            left=triangles(cut(list(t),lambda p:p[2]-start,False))
            active=cut(list(t),lambda p:p[2]-start)
            rows[g['material']]+=left
            for above in (True,False):
                for tri in triangles(cut(active,diag,above)):
                    if above:tri[:,1]-=(high-.226)*(tri[:,2]-start)/span
                    else:tri[:,1]=coeff[0]*tri[:,2]+coeff[1]*tri[:,1]+coeff[2]
                    recalc(tri);rows[g['material']].append(tri)
    o['groups']=rows_to_groups(rows)
    plain_walls(o,D)
    finish_splits(o)
    o['groups'],_=uv_mesh_seams.clean(o['groups'],source,True)
    CHANGES[o['name']]=dict(type='rear transition geometry and local UV',blend_start_z=start,
        end_z=-5.461,end_y=[-.82,.226],recess_walls='plain dark exterior',beds='existing grille preserved')


def seat(o):
    rows=defaultdict(list)
    for g in o['groups']:
        for t in np.array(g['corners']):
            mid=g['material'];n=t[0,3:6]
            if mid==P and (n[1]<-.7 or abs(n[0])>.95):
                if abs(n[0])>.95:t[:,6:8]=np.c_[.015+(t[:,2]+5.461)*.067,.465-(t[:,1]+.82)*.19]
                else:t[:,6:8]=np.c_[.02+(t[:,0]+1.92)*.245,.02+(t[:,2]+5.461)*.23]
                mid=A
            elif mid==W:calm(t)
            rows[mid].append(t)
    o['groups']=rows_to_groups(rows)
    uv_window(o,lambda t,m:m==A and abs(t[0,3])>.95,
              lambda p:np.array([p[2],p[1]]),(-5.10,-.72,-4.58,.08),VENT,P,(False,True))
    map_well_groups(o,patches=(PIPES,VENT),axes=[0,2])
    plain_walls(o,W)
    finish_splits(o)
    CHANGES[o['name']]=dict(type='UV only',cheeks='framed louver motif',bottom='panel128 frame / panel256 mechanisms')


def keel(o):
    rows=defaultdict(list)
    for g in o['groups']:
        for t in np.array(g['corners']):
            mid=g['material'];n=t[0,3:6]
            if mid==P:
                if abs(n[0])>.5:t[:,6:8]=np.c_[.015+(t[:,2]+2.27)*.194,.02+(-t[:,1]-.49)*.25]
                else:
                    axis=np.argmax(abs(n));axes=[0,2] if axis==1 else [0,1]
                    t[:,6:8]=.1+t[:,axes]*.17
                mid=A
            elif mid==W:calm(t)
            rows[mid].append(t)
    o['groups']=rows_to_groups(rows)
    map_well_groups(o,patches=(VENT,PIPES,HONEY))
    plain_walls(o,W)
    CHANGES[o['name']]=dict(type='UV only',exterior='panel128',recesses='panel256 louver/pipe/honeycomb fields')


def body(o):
    rows=defaultdict(list)
    for g in o['groups']:
        for t in np.array(g['corners']):
            mid=g['material'];n=t[0,3:6];x,y,z=t[:,:3].mean(0)
            if mid in (P,A) and n[1]>.3 and y>1.3:
                t[:,6:8]=np.c_[.015+(t[:,0]+2.085)*.232,.015+(t[:,2]+1.45)*.146];mid=A
            elif mid in (P,A) and y<-.16 and abs(x)>1.20 and abs(n[2])<.8:
                # One continuous native panel row along the entire lower belt.
                t[:,6:8]=np.c_[.022+(t[:,2]+1.45)/6.60*.963,.839-(t[:,1]+.901)/.78*.147];mid=P
            rows[mid].append(t)
    o['groups']=rows_to_groups(rows)
    map_well_groups(o,lambda t:t[0,4]>.7 and t[:,1].mean()>1.3,patches=(PIPES,VENT),axes=[0,2])
    CHANGES[o['name']]=dict(type='UV only',roof='panel128',roof_wells='panel256 mechanics',lower_belt='continuous panel256 small-panel row')


def archive_refs():
    folder=OUT/'references';folder.mkdir(exist_ok=True)
    ids=['EzfdwS','NcCROt','JDKr7S','Ifi2sK','I5wSvw','YnRQ3K','h14MoN','c5t02y','RvjHDD',
         '0ya7tX','keyWYR','UH6KgG','C5fadw','v5TY0c','oNz9T3','2JWABv','MI5wfD']
    refs=[]
    for i,key in enumerate(ids,1):
        src=Path('C:/Users/Freel/AppData/Local/Temp')/('codex-clipboard-'+key+'.png')
        dest=folder/f'review_{i:02d}.png'
        if not dest.exists():shutil.copyfile(src,dest)
        refs.append(dict(number=i,path=str(dest),sha256=f.digest(dest)))
    b.dump(folder/'manifest.json',refs)


def main():
    assert shutil.disk_usage(b.ROOT).free>4*1024**3
    OUT.mkdir(exist_ok=True);archive_refs()
    data=json.loads((base.OUT/'geometry.json').read_text(encoding='utf8'))
    manifest=json.loads((base.OUT/'manifest.json').read_text(encoding='utf8'))
    b.OBJECTS.clear();new=new_lower_wings()
    for o in data['objects']:
        name=o['name']
        if 'Lower_compact_stepped_blade' in name:
            o.update(next(n for n in new if n['name']==name));continue
        if 'Native_BW_exhaust_transition' in name:engine_fit(o)
        elif 'Compact_lower_gondola' in name:lower_block(o)
        elif 'Short_B04_arch' in name:arch(o)
        elif 'Spear_nose' in name:nose(o)
        elif 'Canopy_seat' in name:seat(o)
        elif 'wide_wing_sculpted' in name:wing_uv(o)
        elif 'Detailed_native_profile_keel' in name:keel(o)
        elif 'Octagonal_upper_fuselage' in name:body(o)
    b.dump(OUT/'geometry.json',data)
    world={}
    for o in data['objects']:
        for g in o['groups']:world.setdefault(o['owner'],[]).append(dict(g,corners=np.array(g['corners'])))
    world={k:f.merge(v) for k,v in world.items()}
    header,nodes=f.mesh.read_tree(base.prev.oldrig.old.shape.PINNED.read_bytes())
    data['sources'][str(base.OUT/'geometry.json')]=f.digest(base.OUT/'geometry.json')
    old_out=base.prev.OUT;base.prev.OUT=OUT
    try:animated=base.prev.rig(header,nodes,world)
    finally:base.prev.OUT=old_out
    manifest.update(revision='B04 UV/13 — original UV11 + seventeen explicit local corrections',sources=data['sources'],
        reference_priority=['User seventeen-point review, archived references/review_01.png through review_17.png',
                            'Exact original b04_uv_11 geometry, materials and UV as baseline',
                            'Native BW panel128/panel256 motif placements and original engine transitions'],
        total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),
        export=b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_review_open.cmp'),
        animated_export=animated,authored_changes=CHANGES,uv_recipes=RECIPES,baseline=str(base.OUT/'geometry.json'),
        rejected_inputs_not_used=['b04_uv_12','b04_uv_12/uv_rollback','b04_uv_12/uv11_geometry_only'])
    shutil.copyfile(base.OUT/'b04_review_palette.mat',OUT/'b04_review_palette.mat')
    shutil.copyfile(base.OUT/'pylon_fit.json',OUT/'pylon_fit.json')
    manifest['external_prototype_palette']['path']=str(OUT/'b04_review_palette.mat')
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest)
    print('UV13:',manifest['total_triangles'],'triangles; source',f.digest(base.OUT/'geometry.json'))


if __name__=='__main__':main()
