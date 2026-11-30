"""B04 UV/12: reviewed silhouettes and authored native atlas roles.

UV borders are cut into the existing skin, never laid over it as decals.
No game installation, texture-library rewrite, or final equipment placement.
"""
import copy,json,math,shutil
from collections import defaultdict
import numpy as np
from scipy.spatial import ConvexHull
import bw_elite_b04_uv_11 as prev
import bw_elite_b04_uv_03 as charts
import bw_elite_b04_uv_12_reference as reference
import uv_mesh_seams
b=prev.b;f=prev.f;shape=prev.shape
P,D,W,A,WP=prev.P,prev.D,prev.W,prev.A,prev.WP
OUT=reference.OUT
recalc=prev.recalc;intersections=prev.intersections
RECIPES=[]
# Atlas coordinates are native CMP UVs: V=0 is the top of the source image.
BELT=(.035,.690,.984,.835)
VENT=(.831,.124,.975,.364)
FIELD128=(.326,.245,.539,.464)
PALE128=(.310,.025,.926,.200)
HONEY_FRAME=(.040,.125,.216,.365)
PANEL_FRAME=(.235,.167,.362,.366)

def record(obj,role,material,patch):
    RECIPES.append(dict(object=obj,role=role,material=int(material),crop=patch))

def regroup(rows):return [dict(material=k,corners=np.array(v)) for k,v in rows.items() if len(v)]

def finish(obj):
    obj['groups']=uv_mesh_seams.canonical(obj['groups'])
    obj['groups'],_=uv_mesh_seams.conform(obj['groups'])
    obj['groups']=uv_mesh_seams.canonical(obj['groups'])
    for g in obj['groups']:
        for t in g['corners']:recalc(t)

def sections(obj,threshold=.999999):
    """Strict planar islands, not smooth-normal buckets spanning a whole hull."""
    for g in obj['groups']:
        a=np.array(g['corners']);parent=list(range(len(a)));edges=defaultdict(list)
        def root(i):
            while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
            return i
        for i,t in enumerate(a):
            recalc(t)
            p=[tuple(np.round(v[:3],7)) for v in t]
            for u,v in zip(p,p[1:]+p[:1]):edges[tuple(sorted((u,v)))].append(i)
        for ids in edges.values():
            for i,j in zip(ids,ids[1:]):
                if a[i,0,3:6]@a[j,0,3:6]>threshold:parent[root(j)]=root(i)
        islands=defaultdict(list)
        for i,t in enumerate(a):islands[root(i)].append(t)
        for ts in islands.values():yield g['material'],np.array(ts)

def fit(ts,patch,axes=None):
    """One affine chart for a complete surface; orient its long axis to U."""
    p=ts[:,:,:3];n=ts[0,0,3:6]
    if axes is not None:q=p[:,:,axes]
    else:
        normal=n/np.linalg.norm(n);preferred=np.array([0.,0.,1.])
        if abs(normal@preferred)>.92:preferred=np.array([1.,0.,0.])
        u=preferred-normal*(normal@preferred);u/=np.linalg.norm(u);v=np.cross(normal,u)
        q=np.stack([p@u,p@v],-1)
    lo=q.min((0,1));span=np.ptp(q.reshape(-1,2),axis=0)
    if span[0]<span[1] and patch[2]-patch[0]>1.4*(patch[3]-patch[1]):q=q[:,:,::-1];lo=lo[::-1];span=span[::-1]
    ts[:,:,6:8]=np.array(patch[:2])+(q-lo)/np.maximum(span,1e-10)*(np.array(patch[2:])-patch[:2])
    return ts

def tri_poly(poly):
    return [np.array([poly[0],poly[i],poly[i+1]]) for i in range(1,len(poly)-1)
            if np.linalg.norm(np.cross(poly[i][:3]-poly[0][:3],poly[i+1][:3]-poly[0][:3]))>1e-11]

def cut(poly,value,positive=True):
    sign=1 if positive else -1;out=[]
    for p,q in zip(poly,poly[1:]+poly[:1]):
        a=sign*value(p);c=sign*value(q)
        if abs(a)<1e-5:a=0.
        if abs(c)<1e-5:c=0.
        if a>=0:out.append(p.copy())
        if (a>0 and c<0) or (a<0 and c>0):out.append(p+(q-p)*a/(a-c))
    return out

def painted_band(obj,a,c,width=.13,upper=True):
    """UV-only border following one physical XZ contour segment."""
    a=np.array(a);c=np.array(c);v=c-a;length=np.linalg.norm(v);v/=length
    n=np.array([-v[1],v[0]])
    # Paint both sides of a boundary; only exposed exterior top/bottom faces qualify.
    rows=defaultdict(list)
    for g in obj['groups']:
        triangles=[]
        for original in np.array(g['corners']):
            if original[:,0].min()< -1e-7 and original[:,0].max()>1e-7:
                for positive in (False,True):triangles+=tri_poly(cut(list(original),lambda p:p[0],positive))
            else:triangles.append(original)
        for t in triangles:
            if g['material'] not in (P,A) or (t[0,4] if upper else -t[0,4])<.65:
                rows[g['material']].append(t);continue
            coords=lambda p:np.array([abs(p[0]),p[2]])-a
            d=np.array([coords(p) for p in t]);u=d@v;w=d@n
            if u.max()<0 or u.min()>length or w.max()< -width or w.min()>width:
                rows[g['material']].append(t);continue
            poly=list(t);outside=[]
            for val in (lambda p:coords(p)@v,lambda p:length-coords(p)@v,
                        lambda p:width-coords(p)@n,lambda p:width+coords(p)@n):
                outside+=tri_poly(cut(poly,val,False));poly=cut(poly,val)
                if not poly:break
            rows[g['material']]+=outside
            for q in tri_poly(poly):
                d=np.array([coords(p) for p in q]);u=d@v;w=d@n
                # Framing edge from the user's angular panel, at consistent scale.
                q[:,6]=.236+u/max(length,1e-8)*.125
                q[:,7]=.169+abs(w)/width*.016
                # A triangle crossing the centre of the strip is normally clipped
                # by the modeled opening/outer edge. Use a signed affine V to
                # avoid folded UVs where a contour meets a sloping exterior plane.
                q[:,7]=.177+w/width*.008
                rows[P].append(q)
    obj['groups']=regroup(rows)

def stronger_arch(data):
    old=json.loads((prev.prev.OUT/'geometry.json').read_text(encoding='utf8'))
    for o in data['objects']:
        if 'Short_B04_arch' not in o['name']:continue
        source=next(x for x in old['objects'] if x['name']==o['name']);o['groups']=copy.deepcopy(source['groups'])
        for g in o['groups']:
            a=np.array(g['corners']);x,y=a[:,:,0].copy(),a[:,:,1]
            scale=1-.66*np.clip((y-.27)/1.09,0,1)
            a[:,:,0]=np.sign(x)*(1.67+(abs(x)-1.67)*scale)
            for t in a:recalc(t)
            g['corners']=a

def gondola_wedge(obj):
    # Compress the WHOLE leading section to the requested straight rising line.
    # Keep the tail station, wing-root embedding and keel seating fixed.
    old_z=np.array([-4.14,-2.891,-2.0055,-.8405,-.258,.3245])
    old_lo=np.array([-5.401,-5.511,-5.624,-5.658,-5.676,-5.66])
    old_hi=np.array([-4.890,-4.781,-4.222,-4.118,-4.097,-4.139])
    for g in obj['groups']:
        a=np.array(g['corners']);z=a[:,:,2];oldlow=np.interp(z,old_z,old_lo);oldhigh=np.interp(z,old_z,old_hi)
        top=np.interp(z,[-4.14,-1.56,-.84,.3245],[-4.99,-4.17,-4.118,-4.139])
        bottom=np.interp(z,[-4.14,-1.56,-.84,.3245],[-5.40,-5.64,-5.658,-5.66])
        alpha=(a[:,:,1]-oldlow)/(oldhigh-oldlow)
        mask=z< -1.56
        a[:,:,1]=np.where(mask,bottom+alpha*(top-bottom),a[:,:,1])
        # Keep a small chisel nose, instead of ending in a needle in plan view.
        a[:,:,0]*=1+.20*np.clip((-z-2.90)/1.24,0,1)
        for t in a:recalc(t)
        g['corners']=a

def new_lower_wings():
    # EXACT UV/10 exterior envelope; independently authored shallow paired fields.
    outline=shape.WING.copy();outline[:,0]=1.55+(outline[:,0]-2.66)*.8
    outline[:,1]=-.4955+(outline[:,1]-.475)*.61
    def original(q):return np.c_[2.66+(q[:,0]-1.55)/.8,.475+(q[:,1]+.4955)/.61]
    def top(q):
        q=np.asarray(q);p=shape.wing_top(original(q));return np.c_[q[:,0],-5+p[:,1]*.75,q[:,1]]
    def bottom(q):
        q=np.asarray(q);p=shape.wing_bottom(original(q));return np.c_[q[:,0],-5+p[:,1]*.75,q[:,1]]
    # Oblique leading pocket + trailing chevron: different from the upper
    # longitudinal duct/stepped slit. Solid web includes the equipment seat.
    front=np.array([[2.12,-1.91],[4.68,-.95],[4.74,-.56],[3.76,-.36],[2.12,-1.12]])
    rear=np.array([[2.10,-.75],[3.10,-.32],[3.10,.05],[3.63,-.08],
                   [3.66,.35],[2.57,.63],[2.57,1.11],[2.10,1.22]])
    m=b.B();slope=1.39/3.35
    # Convert the two breaks in the top profile into the lower-wing coordinates.
    origin=-2.98-3.34*slope
    breaks=[]
    for offset in [0,.43]:
        # z_original - slope*x_original = origin+offset
        n=np.array([-slope/.8,1/.61]);off=origin+offset-.475-.4955/.61+slope*(2.66-1.55/.8)
        breaks.append((n,off))
    sections_=shape.split_sections(outline,breaks)
    for section in sections_:
        local=[h for h in [front,rear] if shape.geom.inside(h.mean(0),section)]
        b.panel(m,section,top,[.08,1,0],local,P)
    for h,depth in [(front,.055),(rear,.06)]:b.recess(m,h,top,[.08,1,0],depth,D,W)
    b.panel(m,outline,bottom,[0,-1,0],[front,rear],P)
    for h in [front,rear]:b.recess(m,h,bottom,[0,-1,0],.045,D,W)
    # Collect top-profile breakpoints on the perimeter before closing the edge.
    boundary={tuple(p) for p in outline}
    for sec in sections_:
        for p in sec:
            if shape.geom.boundary_parameter(p,outline)[0]<1e-6:boundary.add(tuple(p))
    contour=np.array(sorted(boundary,key=lambda p:shape.geom.boundary_parameter(np.array(p),outline)[1]))
    b.ribbon(m,top(contour),bottom(contour),W)
    for side,label in [(-1,'Port'),(1,'Starboard')]:
        b.add(label+'_Lower_recesses_in_UV10_outline',b.mirror(m.groups(),side),
              'bw_'+('port' if side<0 else 'star')+'_wingX02_lod1','Lower wings / restored UV10 outline, oblique wells')
        o=b.OBJECTS[-1];o['groups']=uv_mesh_seams.canonical(o['groups'],tolerance=1e-6);finish(o)
    return outline,[front,rear]

def exhaust(data,label,bodyname,station,depth):
    body=next(o for o in data['objects'] if bodyname in o['name'])
    p=np.concatenate([np.array(g['corners']).reshape(-1,8)[:,:3] for g in body['groups']])
    ring=np.unique(np.round(p[np.isclose(p[:,2],station,atol=2e-5),:2],6),axis=0)
    ring=ring[ConvexHull(ring).vertices]
    ring=np.array([q for p,q,r_ in zip(np.roll(ring,1,axis=0),ring,np.roll(ring,-1,axis=0))
                   if abs(np.linalg.det(np.array([q-p,r_-p])))>2e-6])
    assert len(ring)==8,(label,ring)
    center=(ring.min(0)+ring.max(0))*.5
    def r(poly,z):return np.c_[poly,np.full(len(poly),z)]
    mouth=center+(ring-center)*.89
    # Offset the actual convex contour by a fixed perpendicular wall thickness.
    def inset(poly,d):
        lines=[]
        for a,c in zip(poly,np.roll(poly,-1,axis=0)):
            e=c-a;n=np.array([-e[1],e[0]])/np.linalg.norm(e);lines.append((n,n@a+d))
        return np.array([np.linalg.solve(np.array([lines[i-1][0],lines[i][0]]),[lines[i-1][1],lines[i][1]]) for i in range(len(poly))])
    inside=inset(mouth,.145 if label=='Upper' else .12)
    throat=center+(inside-center)*.94
    m=b.B();start=r(ring,station);back=r(mouth,station+depth);lip=r(inside,station+depth)
    b.ribbon(m,start,back,P);m.face(start,P,normal=[0,0,-1])
    b.ribbon(m,back,lip,P);b.ribbon(m,lip,r(throat,station+depth*.43),W,inward=True)
    m.face(r(throat,station+depth*.43),b.G,normal=[0,0,1])
    owner='bw_eng01_lod1' if label=='Upper' else 'bw_eng02_lod1'
    b.add(label+'_Fitted_BW_exhaust_transition',m,owner)
    obj=b.OBJECTS[-1];rows=defaultdict(list)
    for mid,ts in sections(obj):
        if mid==b.G:
            p=ts[:,:,:2];ts[:,:,6:8]=.5+(p-center)*.48;rows[mid].extend(ts)
        elif mid==W:rows[mid].extend(fit(ts,(.44,.859,.78,.970)))
        elif abs(ts[0,0,5])>.8:rows[P].extend(fit(ts,(.242,.170,.361,.365)))
        else:rows[A].extend(fit(ts,(.03,.024,.304,.18)))
    obj['groups']=regroup(rows);finish(obj)
    return dict(part=label,station=station,base=ring,mouth=mouth,inside=inside,wall_thickness=.145 if label=='Upper' else .12)

def wing_uv(obj,outline,holes):
    rows=defaultdict(list)
    lower='X02' in obj['owner']
    for mid,ts in sections(obj):
        n=ts[0,0,3:6]
        if abs(n[1])>.65:
            if mid in (D,b.D):
                # Complete, calm dark field. The separate pale frame remains visible.
                fit(ts,FIELD128,axes=[2,0]);rows[D].extend(ts)
                # D uses panel256: use a real quiet panel region in that atlas.
                fit(ts,(.452,.170,.765,.505),axes=[2,0])
            else:
                # A coherent native layout on the large plane, later bordered below.
                p=ts[:,:,:3];ax=abs(p[:,:,0]);z=p[:,:,2]
                if lower:uv=np.stack([.045+(z+2.61)*.145,.035+(5.11-ax)*.105],-1)
                else:uv=np.stack([.05+(z+2.98)*.105,.03+(7.10-ax)*.105],-1)
                ts[:,:,6:8]=uv;rows[A].extend(ts)
        else:
            patch=BELT if mid not in (D,b.D) else (.44,.859,.78,.970)
            rows[P if mid not in (D,b.D) else W].extend(fit(ts,patch))
    obj['groups']=regroup(rows)
    for contour in [outline]+holes:
        # The very narrow upper stepped slit is already its own rim; a second
        # 0.26-wide UV band would overlap both sides at its concave corners.
        if not lower and len(contour)==8:continue
        for a,c in zip(contour,np.roll(contour,-1,axis=0)):
            painted_band(obj,a,c,.13,True);painted_band(obj,a,c,.13,False)
    if lower:obj['groups']=uv_mesh_seams.canonical(obj['groups'],tolerance=1e-7)
    finish(obj)
    record(obj['name'],'Continuous model-edge borders from framed panel256; separated recessed fields',P,PANEL_FRAME)
    record(obj['name'],'Straight thickness faces with small panel row',P,BELT)

def surface_uv(obj):
    """Explicit material roles on intact authored surfaces, preserving cabin/hold."""
    name=obj['name'];rows=defaultdict(list);vents=defaultdict(list)
    for mid,ts in sections(obj,.90):
        n=ts[0,0,3:6];p=ts[:,:,:3];lo=p.min((0,1));hi=p.max((0,1));span=hi-lo
        if mid==WP or mid==3821786036:rows[mid].extend(ts);continue
        if mid in (b.E,55347487):
            # Only the actual inset floor receives ventilation. Sidewall normals
            # are checked against each part's intended aperture direction.
            for t in ts:
                nn=recalc(t);center=t[:,:3].mean(0);side=1 if center[0]>0 else -1
                if name.startswith('Spear'):
                    top=nn[1]>.85 and center[1]>.18
                    lateral=abs(nn[0])>.85 and nn[0]*center[0]>0 and center[1]<.18
                    bed=mid==b.E and (top or lateral)
                    key=('top' if top else 'side',side)
                else:bed=mid==b.E and abs(nn[0])>.75 and nn[0]*center[0]>0;key=('side',side)
                if bed:vents[key].append(t)
                else:
                    # Metric hull plate on the return, no grille drawn across it.
                    axes=[2,1] if abs(nn[0])>.5 else ([2,0] if abs(nn[1])>.5 else [0,1])
                    t[:,6:8]=[.44,.875]+t[:,axes]*.08
                    rows[W].append(t)
            continue
        if mid in (D,b.D):
            rows[D].extend(fit(ts,(.452,.170,.765,.505)));continue
        if mid==W:
            rows[W].extend(fit(ts,(.43,.862,.78,.974)));continue
        if 'Spear_nose' in name:
            if abs(n[0])>.6:
                # Native long panel/rivet belt. One phase along each long side.
                z=p[:,:,2];y=p[:,:,1]
                low=np.interp(z,[-11.8,-10,-7.67,-5.461],[-.20,-.38,-.74,-.74])
                high=np.interp(z,[-11.8,-10,-7.67,-5.461],[-.025,.13,.34,.535])
                ts[:,:,6]=.035+(z+11.8)/6.339*.949
                ts[:,:,7]=.835-(y-low)/np.maximum(.1,high-low)*.145
                rows[P].extend(ts)
            elif abs(n[1])>.65:
                rows[A].extend(fit(ts,PALE128 if span[2]>2 else FIELD128))
            else:rows[P].extend(fit(ts,(.242,.17,.361,.365)))
        elif 'Canopy_seat' in name:
            rows[P].extend(fit(ts,BELT if abs(n[0])>.65 else (.44,.855,.975,.978)))
        elif 'Short_B04_arch' in name:
            rows[P].extend(fit(ts,BELT if abs(n[1])<.65 else (.035,.015,.316,.055)))
        elif 'Detailed_native_profile_keel' in name:
            rows[P].extend(fit(ts,BELT if abs(n[0])<.6 else (.437,.005,.77,.110)))
        elif 'Compact_lower_gondola' in name:
            rows[P].extend(fit(ts,BELT if abs(n[0])>.65 else (.437,.005,.77,.110)))
        elif 'Wing_receiver' in name or 'Lower_local' in name or 'arch_to_core' in name:
            rows[P].extend(fit(ts,BELT if abs(n[1])<.65 else (.439,.009,.770,.108)))
        elif 'Square_pylon' in name:
            rows[P].extend(fit(ts,(.242,.17,.361,.365)))
        elif 'baydoor' in obj['owner'].lower():
            rows[A].extend(fit(ts,PALE128))
        else:
            # The broad fuselage retains source scale; split into deliberate
            # longitudinal panel fields instead of refitting an atlas to its AABB.
            rows[mid].extend(ts)
    for key,ts in vents.items():
        ts=np.array(ts);fit(ts,VENT,axes=[0,2] if key[0]=='top' else [2,1]);rows[P].extend(ts)
        record(name,'Single complete ventilation artwork on '+str(key),P,VENT)
    obj['groups']=regroup(rows)
    record(name,'Native surface chart composition; dark pockets retained',P,BELT)

def nose_borders(obj):
    # Highlight the long spear and the two existing intake openings, using their
    # actual modeled boundaries rather than adding a decorative floating strip.
    outline=np.array([[.08,-11.8],[.40,-10.0],[1.1,-7.67],[1.7,-5.461]])
    for a,c in zip(outline,outline[1:]):painted_band(obj,a,c,.12,True)
    finish(obj)

def main():
    assert shutil.disk_usage(b.ROOT).free>2*1024**3
    OUT.mkdir(exist_ok=True)
    data=json.loads((prev.OUT/'geometry.json').read_text(encoding='utf8'))
    manifest=json.loads((prev.OUT/'manifest.json').read_text(encoding='utf8'))
    remove=('Lower_compact_stepped_blade','Native_BW_exhaust_transition','Square_pylon_HpWeapon05','Square_pylon_HpWeapon06')
    data['objects']=[o for o in data['objects'] if not any(k in o['name'] for k in remove)]
    stronger_arch(data)
    for o in data['objects']:
        if 'Compact_lower_gondola' in o['name']:gondola_wedge(o)
    b.OBJECTS.clear();outline,lower_holes=new_lower_wings()
    nozzles=[exhaust(data,'Upper','Octagonal_upper',5.15,1.15),exhaust(data,'Lower','Compact_lower_gondola',.3245,.95)]
    data['objects']+=copy.deepcopy(b.OBJECTS)
    upper_holes=[np.array(q) for q in [
        [[3.17,-1.77],[3.90,-1.48],[3.90,1.89],[3.17,2.17]],
        [[4.27,1.87],[5.31,1.52],[5.31,.84],[6.54,.40],[6.58,.54],[5.49,.96],[5.49,1.67],[4.30,2.06]],
        [[4.20,-1.68],[6.46,-.73],[6.46,.15],[5.08,.65],[5.08,1.23],[4.20,1.52]]]]
    for o in data['objects']:
        if o['category'] in ('Immutable original cabin','Native rig helpers') or 'Fitted_BW_exhaust' in o['name']:continue
        source=[dict(g,corners=np.array(g['corners'])) for g in o['groups']]
        if 'Lower_recesses' in o['name']:wing_uv(o,outline,lower_holes)
        elif '_wide_wing_' in o['name']:wing_uv(o,shape.WING,upper_holes)
        else:surface_uv(o)
        if 'Spear_nose' in o['name']:nose_borders(o)
        if 'wingX' in o['owner'] and 'Square_pylon' not in o['name'] or 'Spear_nose' in o['name']:
            o['groups'],cleanup=uv_mesh_seams.clean(o['groups'],source,True)
        else:cleanup={'geometry':'no UV subdivision; source edge topology retained'}
        print(o['name'],sum(len(g['corners']) for g in o['groups']),cleanup,flush=True)
    prev.prev.prev.PROOF.clear();b.OBJECTS.clear()
    for side,label,num in [(-1,'port','05'),(1,'star','06')]:
        prev.prev.prev.pad(data,'HpWeapon'+num,'bw_'+label+'_wingX02_lod1',1,1,[side*3.45,-.50],.25)
    for o in b.OBJECTS:prev.prev.prev.map_local(o)
    data['objects']+=copy.deepcopy(b.OBJECTS)
    b.dump(OUT/'geometry.json',data)
    world={}
    for o in data['objects']:
        for g in o['groups']:world.setdefault(o['owner'],[]).append(dict(g,corners=np.array(g['corners'])))
    world={k:f.merge(v) for k,v in world.items()};header,nodes=f.mesh.read_tree(prev.prev.oldrig.old.shape.PINNED.read_bytes())
    data['sources'][str(prev.OUT/'geometry.json')]=f.digest(prev.OUT/'geometry.json')
    data['sources'][str(prev.prev.OUT/'geometry.json')]=f.digest(prev.prev.OUT/'geometry.json')
    old_out=prev.prev.OUT;prev.prev.OUT=OUT
    animated=prev.prev.rig(header,nodes,world);prev.prev.OUT=old_out
    manifest.update(revision='B04 UV/12',sources=data['sources'],total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),
        export=b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_review_open.cmp'),animated_export=animated,
        authored_changes=['Restore exact UV10 lower wing envelope with independent oblique wells','Full lower prow wedge profile','Strong 66 percent arch crown taper','Exhaust perimeter fitted to actual hull section with constant-width inner lip','Native atlas framing on actual edges; panel/rivet belts; vent beds separated from walls'])
    shutil.copyfile(prev.OUT/'b04_review_palette.mat',OUT/'b04_review_palette.mat');manifest['external_prototype_palette']['path']=str(OUT/'b04_review_palette.mat')
    fit_=json.loads((prev.OUT/'pylon_fit.json').read_text());fit_=[r for r in fit_ if r['name'] not in ('HpWeapon05','HpWeapon06')]+prev.prev.prev.PROOF
    manifest['square_mounts']=fit_
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest);b.dump(OUT/'pylon_fit.json',fit_)
    b.dump(OUT/'atlas_recipes.json',RECIPES);b.dump(OUT/'exhaust_sections.json',nozzles)
    print('UV12',manifest['total_triangles'])

if __name__=='__main__':main()
