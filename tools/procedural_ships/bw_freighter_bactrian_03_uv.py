"""Deliberate native atlas fields for BF28, in physical ship coordinates."""
import math
from collections import defaultdict
import numpy as np
import bw_freighter_bf28_uv_06 as u

CHARTS, ENGINES = [], []
GRILL = 254424827
# Larger useful fields, excluding border garbage and atlas gutters. The old
# .12-wide machinery crops were stretched over entire four-unit hull bays.
PALE = [(0.01,.23,.53,.49),(.43,.50,.96,.72),(.43,.74,.98,.97),
        (.01,.02,.99,.20)]
MACHINE = [(.025,.12,.40,.37),(.43,.12,.985,.37),(.025,.405,.40,.675),
           (.41,.41,.81,.68),(.42,.12,.81,.37)]


def fields(obj, beds=False):
    """Use common charts on connected directions, not one crop per triangle."""
    groups = defaultdict(list)
    for g in obj['groups']:
        for t in np.asarray(g['corners']):
            n = u.normal(t)
            axis = int(np.argmax(abs(n)))
            # Separate opposed sides, but retain the same longitudinal phase.
            key = (axis, 1 if n[axis]>0 else -1, g['material'] if beds else 0)
            groups[key].append(t.copy())
    return groups


def patch_grid(ts, xy, material, crops, seed, density, rows, label):
    """Small panels with a fixed physical scale and different adjacent crops.

    UV-only cuts happen at panel boundaries. A crop is never fitted to the
    bounding box of an individual facet or restarted on an existing mesh seam.
    """
    lo = xy.reshape(-1,2).min(0);hi = xy.reshape(-1,2).max(0)
    # Each row has a common scale. Crop selection changes only paint, not size.
    height = min(c[3]-c[1] for c in crops)/density
    width = min(c[2]-c[0] for c in crops)/density
    first = np.floor(lo/[width,height]).astype(int)
    last = np.floor((hi-1e-8)/[width,height]).astype(int)
    charts = 0
    for j in range(first[1],last[1]+1):
        for i in range(first[0],last[0]+1):
            a,b = np.array([i*width,j*height]),np.array([(i+1)*width,(j+1)*height])
            crop = crops[(i+2*j+seed)%len(crops)]
            uv_origin = (np.array(crop[:2])+crop[2:])/2
            count = 0
            for t,q in zip(ts,xy):
                if (q.max(0)<a-1e-8).any() or (q.min(0)>b+1e-8).any():continue
                poly = np.c_[q,t]
                for axis in (0,1):
                    poly = u.clip_half(poly,axis,a[axis],True)
                    if len(poly):poly = u.clip_half(poly,axis,b[axis],False)
                    if not len(poly):break
                for c in u.fan(poly):
                    tri = c[:,2:].copy()
                    tri[:,6:] = uv_origin + (c[:,:2]-(a+b)/2)*density
                    rows[material].append(tri);count += 1
            if count:charts += 1
    CHARTS.append(dict(object=label,material=material,density=density,
                       physical_cell=[width,height],patches=charts,atlas_fields=crops))


def projection(ts, axis):
    # Dominant-axis projection is continuous over adjacent tapered triangles.
    # Correct its transverse length using the actual average surface normal.
    if axis==0:
        a,b = np.array([0.,0,1]),np.array([0.,1,0])
    elif axis==1:
        a,b = np.array([0.,0,1]),np.array([1.,0,0])
    else:
        a,b = np.array([1.,0,0]),np.array([0.,1,0])
    nn = np.array([u.normal(t) for t in ts]);areas=u.native.area(ts[:,:,:3])
    n = u.normalize(np.sum(nn*areas[:,None],axis=0))
    a = u.normalize(a-n*(n@a));b = u.normalize(b-n*(n@b)-a*(a@b))
    return np.stack([ts[:,:,:3]@a,ts[:,:,:3]@b],-1)


def skin(obj, seed):
    name = obj['name'];output=defaultdict(list)
    for (axis,sign,mid),values in fields(obj,True).items():
        ts=np.asarray(values);xy=projection(ts,axis)
        # Preserve mechanical recesses authored inside the older hull objects.
        recessed = mid==u.D or (mid==u.PD and ('recess' in name.lower() or 'inset' in name.lower() or name.startswith('Lid | Clipped')))
        crops = MACHINE if recessed else PALE
        mat = u.D if recessed else u.P
        density=.17 if recessed else .22
        # The long lower side belt is a warmer, darker structural band, as on
        # the native freighter. Pale decks remain visually separate above it.
        flank = axis==0 and (name.startswith('BF28 |') or name.startswith('Continuous forebody'))
        if flank:
            mat=u.PD
            # Warm hull paint, without scattering little vents over every
            # repeated side panel. Machinery belongs in the designed openings.
            crops = [(.01,.23,.53,.49),(.43,.74,.98,.97),(.43,.50,.96,.72)]
            density=.19
        if 'Louvers on' in name:
            mat=u.PANEL;crops=[(.02,.86,.98,.98),(.02,.01,.98,.115)];density=.17
        if 'Deep aft ventilation chamber' in name:
            mat=u.D;crops=MACHINE;density=.17
        patch_grid(ts,xy,mat,crops,seed,density,output,name)
    obj['groups']=u.groups(output)


def recess(obj, index):
    output=defaultdict(list)
    for (axis,sign,mid),values in fields(obj,True).items():
        ts=np.asarray(values);xy=projection(ts,axis)
        if mid==u.D:
            # A narrow vent has a single legible motif. Larger wells contain
            # several neighbouring pieces of machinery, without repeating one.
            span=np.ptp(xy.reshape(-1,2),axis=0)
            if span.min()<.60 and span.max()<3.0:
                # The wider vent crop is more legible than magnified honeycomb
                # cells. Both sides use the same motif for the same feature.
                pipes='Inner bevel' in obj['name'] or 'waist' in obj['name']
                crop=u.PIPES if pipes else u.VENT
                q=xy[...,::-1] if span[0]>span[1] else xy
                lo=q.reshape(-1,2).min(0);hi=q.reshape(-1,2).max(0)
                scale=max(.12 if pipes else .16,min((np.array(crop[2:])-crop[:2])/(hi-lo)))
                # Long narrow wells can show the neighbouring painted panels
                # beside the vent, at native scale, rather than enlarging it.
                ts[:,:,6:]=(np.array(crop[:2])+crop[2:])/2+(q-(lo+hi)/2)*scale
                output[u.D].extend(ts)
                CHARTS.append(dict(object=obj['name'],material=u.D,atlas_crop=crop,method='one complete narrow mechanical motif'))
            else:
                patch_grid(ts,xy,u.D,MACHINE,index,.18,output,obj['name'])
        else:
            # Well walls remain calm, slightly darker hull paint. Coordinates
            # follow the face, so diagonal bevels cannot collapse into a line.
            patch_grid(ts,xy,u.PD,PALE,index+2,.22,output,obj['name'])
    obj['groups']=u.groups(output)


def engine(obj):
    small='Faceted lower engine' in obj['name']
    cx=(-5.539 if obj['name'].startswith('Port') else 5.539) if small else 0
    cy=-1.65 if small else 1.05
    rows=defaultdict(list);inner=defaultdict(list);beds=[]
    for g in obj['groups']:
        for t in np.asarray(g['corners']):
            n=u.normal(t);p=t[:,:3].mean(0);radial=p-[cx,cy,p[2]]
            if g['material']==u.ENGINE and n@radial<-.03 and abs(n[2])<.95:
                sector=int(round(math.atan2(radial[1],radial[0])/(math.pi/4)))%8
                # Intake and exhaust receive separate charts.
                inner[(sector,p[2]>3 if small else True)].append(t.copy())
            elif g['material']==u.ENGINE and abs(n[2])>.95:
                beds.append(t.copy())
            elif abs(n[2])>.95 and g['material']!=u.ENGINE:
                t=t.copy()
                t[:,6:]=np.c_[t[:,0]-cx,t[:,1]-cy]*.22+[.48,.61]
                rows[u.P].append(t)
            else:rows[g['material']].append(t)
    for key,values in inner.items():
        ts=np.asarray(values)
        n=u.normalize(sum(u.normal(t) for t in ts))
        a=u.normalize(np.cross([0,0,1],n));b=u.normalize(np.cross(n,a))
        q=np.stack([ts[:,:,:3]@a,ts[:,:,:3]@b],-1)
        lo=q.reshape(-1,2).min(0);hi=q.reshape(-1,2).max(0)
        uv=q.copy();uv[:,:,0]=q[:,:,0]*.46+.33
        uv[:,:,1]=.34+(q[:,:,1]-lo[1])/(hi[1]-lo[1])*.57
        ts[:,:,6:]=uv;rows[u.ENGINE].extend(ts)
    for tri in beds:
        # Existing backing geometry, now using the native nozzle grille.
        tri[:,6:]=np.c_[tri[:,0]-cx,tri[:,1]-cy]*.42+.5
        rows[GRILL].append(tri)
    obj['groups']=u.groups(rows)
    check=u.engine_uv(obj)
    check.update(inner_sectors=len(inner),backing_triangles=len(beds),grille_material=GRILL,
                 geometry_added=False,side_engine_geometry_unchanged=small)
    assert inner and beds,check
    ENGINES.append(check)


def remap(objects):
    for index,obj in enumerate(objects):
        name=obj['name']
        if name.startswith('Fitted Dromedary'):continue
        stem=name.replace('Port','').replace('Starboard','')
        seed=sum(ord(c) for c in stem)
        if 'Faceted lower engine' in name or name.startswith('Central engine'):
            engine(obj)
        elif obj.get('category')=='Structural recess | closed':
            recess(obj,seed%len(MACHINE))
        else:
            # Opposite sides use the same authored panel order. Distinct parts
            # have offsets so adjacent upper/lower panels do not repeat.
            skin(obj,seed%len(PALE))
