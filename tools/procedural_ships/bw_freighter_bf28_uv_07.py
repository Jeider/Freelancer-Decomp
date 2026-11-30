"""BF28 accepted forebody/06: actual structural wells and deliberate native UVs."""
import copy
import json
import shutil
import math
from collections import defaultdict
import numpy as np
import bw_freighter_bf28_uv_06 as u

ROOT=u.ROOT
SOURCE=u.OUT.parent/'bf28_forebody_06'
OUT=u.OUT.parent/'bf28_uv_07'
mesh=u.mesh

def hull2(points):
    points=sorted(set(tuple(p) for p in np.round(points,8)))
    def cross(a,b,c):
        v=np.array(b)-a;w=np.array(c)-a
        return v[0]*w[1]-v[1]*w[0]
    low=[];high=[]
    for p in points:
        while len(low)>1 and cross(low[-2],low[-1],p)<=1e-10:low.pop()
        low.append(p)
    for p in points[::-1]:
        while len(high)>1 and cross(high[-2],high[-1],p)<=1e-10:high.pop()
        high.append(p)
    return np.array(low[:-1]+high[:-1])

def plane_field(obj,predicate):
    n,d=u.find_plane(obj,predicate);a,b=u.frame(n)
    ts=[t for t in u.triangles(obj) if u.normal(t)@n>.99999 and max(abs(t[:,:3]@n-d))<2e-4]
    xyz=np.array(ts)[:,:,:3].reshape(-1,3)
    return n,d,a,b,hull2(np.c_[xyz@a,xyz@b])

def field_wells(obj,predicate,label,depth=.14,bevel=.045,parts=1,art=u.VENT,upper_only=False):
    n,d,a,b,poly=plane_field(obj,predicate)
    lo=poly.min(0);hi=poly.max(0)
    if upper_only:
        poly=u.clip_half(poly,1,lo[1]+.64*(hi[1]-lo[1]),True)
        lo=poly.min(0);hi=poly.max(0)
    result=[]
    # Author two elongated fields with an intact bridge between them. Work on
    # the true inclined surface, rather than a guessed world-space rectangle.
    for i in range(parts):
        left=lo[0]+(hi[0]-lo[0])*(.09+.82*i/parts)
        right=lo[0]+(hi[0]-lo[0])*(.09+.82*(i+1)/parts-.06*(parts>1))
        q=u.clip_half(poly,0,left,True);q=u.clip_half(q,0,right,False)
        center=q.mean(0);q[:,1]=center[1]+(q[:,1]-center[1])*.62
        q[:,0]=center[0]+(q[:,0]-center[0])*.96
        loop=q[:,0,None]*a+q[:,1,None]*b+n*d
        result.append(u.cut_well(obj,n,d,loop,depth,bevel,label+f' {i+1}',art,True))
    return result

def explicit(obj,predicate,q,axes,label,depth=.14,bevel=.055,art=u.VENT,rotate=True):
    n,d=u.find_plane(obj,predicate)
    return u.cut_well(obj,n,d,u.on_plane(np.array(q),n,d,axes),depth,bevel,label,art,rotate)

def carve(objects):
    lookup={o['name']:o for o in objects};extra=[]
    for side,sign in [('Port',-1),('Starboard',1)]:
        # Upper hump: two long recesses in each of the two existing bevel bands.
        for band in ('Inner bevel','Outer bevel into flank'):
            obj=lookup[side+' | Upper shoulder | '+band]
            extra+=field_wells(obj,lambda n,d,t:abs(n[2])<1e-5 and n[1]>.2,
                side+' | hump '+band,parts=2,art=u.PIPES if band=='Inner bevel' else u.VENT)
        deck=lookup['BF28 | Short flat deck behind cabin']
        extra.append(explicit(deck,lambda n,d,t:n[0]*sign>.97,
            [[-11.65,1.35],[-10.03,1.35],[-9.88,1.51],[-10.03,1.96],[-11.50,1.96],[-11.65,1.80]],
            [2,1],side+' | cabin roof side machinery',depth=.16,art=u.VENT))
        q=np.array([[.18,-11.65],[.79,-11.65],[.92,-11.40],[.92,-10.05],[.18,-10.05]])
        q[:,0]*=sign
        extra.append(explicit(deck,lambda n,d,t:n[1]>.999,q,[0,2],side+' | cabin roof service well',depth=.13,art=u.PIPES,rotate=False))
        # Deep aft flank panels flank the engine without changing the nozzle.
        shell=lookup[side+' | Continuous shell and stepped recess entry']
        extra+=field_wells(shell,lambda n,d,t:n[0]*sign>.9 and n[2]>.19 and t[:,2].min()>6.5,
            side+' | aft flank service pocket',depth=.12,bevel=.04,art=u.HONEY,upper_only=True)
    # A vent on the second prow, leaving its stepped tip and borders intact.
    obj=lookup['BF28 | Short upper prow over lower blade']
    extra.append(explicit(obj,lambda n,d,t:n[1]>.99 and 2.23<d<2.24,
        [[-.48,-17.60],[.48,-17.60],[.69,-16.55],[-.69,-16.55]],
        [0,2],'Prow | central inset ventilation',depth=.08,bevel=.045,art=u.VENT,rotate=False))
    cheeks=lookup['BF28 | Wide cabin terraces and outer chines']
    # Belly channels are split around the keel; avoid cutting beneath its root.
    for sign,side in [(-1,'Port'),(1,'Starboard')]:
        q=np.array([[.73,-12.55],[1.37,-12.55],[1.74,-10.70],[.73,-10.70]])
        q[:,0]*=sign
        extra.append(explicit(cheeks,lambda n,d,t:n[1]<-.999 and .99<d<1.05,
            q,[0,2],side+' | forebody belly channel',depth=.15,art=u.PIPES,rotate=False))
    # Additional nested front ramp fields accent the existing hull slope.
    obj=lookup['Lid | Main front slope']
    extra+=field_wells(obj,lambda n,d,t:n[1]>.69 and 7.65<d<7.67,
        'Hump | front slope sunken field',depth=.12,bevel=.07,art=u.PIPES)
    objects.extend(extra)

def forebody_uv(obj):
    """Continuous signed projections across neighbouring forebody facets."""
    rows=defaultdict(list);fields=defaultdict(list)
    for g in obj['groups']:
        for t in np.asarray(g['corners']):
            n=u.normal(t)
            if abs(n[2])>.8:key='end';axes=(0,1)
            elif abs(n[1])>=abs(n[0]):key='top' if n[1]>0 else 'bottom';axes=(2,0)
            else:key='side';axes=(2,1)
            fields[key].append((t,t[:,axes]))
    for key,items in fields.items():
        q=np.array([q for t,q in items]);lo=q.reshape(-1,2).min(0);hi=q.reshape(-1,2).max(0)
        # Calm whole fields with 2-3 changes along the long nose, not per facet.
        count=max(1,math.ceil((hi[0]-lo[0])/3.6)) if key!='end' else 1
        for i in range(count):
            left=lo[0]+(hi[0]-lo[0])*i/count;right=lo[0]+(hi[0]-lo[0])*(i+1)/count
            box=[(.015,.240,.530,.480),(.545,.505,.805,.955),(.025,.035,.520,.195)][i%3]
            mat=u.P
            if key=='side':box=(.012,.697,.985,.816);mat=u.PANEL
            for t,xy in items:
                poly=u.clip_half(np.c_[xy,t],0,left,True)
                if len(poly):poly=u.clip_half(poly,0,right,False)
                for c in u.fan(poly):
                    tri=c[:,2:].copy();tri[:,6:]=u.physical_uv(c[:,:2],box,[left,lo[1]],[right,hi[1]])
                    rows[mat].append(tri)
    obj['groups']=u.groups(rows)

def main():
    assert shutil.disk_usage(ROOT).free>3*1024**3
    v=json.loads((SOURCE/'validation.json').read_text('utf8'))
    assert u.digest(SOURCE/'geometry.json')==v['geometry_sha256']
    assert u.digest(SOURCE/'bw_pir_freighter_bf28.blend')==v['blend_sha256']
    reg=json.loads((ROOT/'assets/design/retained_models.json').read_text('utf8'))
    record=next(m for m in reg['models'] if m['model']=='bw_pir_freighter')['editable_scene']
    assert u.digest(ROOT/record['path'])==record['sha256'],'Inspect manual Blender changes first'
    OUT.mkdir(parents=True,exist_ok=True)
    data=json.loads((SOURCE/'geometry.json').read_text('utf8'));objects=data['objects']
    carve(objects)
    for obj in objects:
        if obj['name'].startswith('Fitted Dromedary'):continue
        if obj['name'].startswith('BF28'):
            forebody_uv(obj)
        elif 'Structural recess' not in obj.get('category',''):
            u.map_skin(obj)
    # Maintain phase over the stepped main roof rather than restarting per face.
    u.coherent_bands([o for o in objects if o['name'].startswith('Lid |') or 'Upper shoulder' in o['name']])
    data['triangles']=sum(len(g['corners']) for o in objects for g in o['groups'])
    data['scope']='Forebody/06 preserved; additional structural wells and deliberate native panel UVs.'
    mesh.dump(OUT/'geometry.json',data)
    for name in ('materials.json','native_material_audit.json','authoring_controls.json','cockpit_fit.json','user_flank_reference.png'):
        shutil.copyfile(SOURCE/name,OUT/name)
    mesh.dump(OUT/'geometry_check.json',dict(triangles=data['triangles'],new_wells=u.CUTS,sources=[dict(path=str(SOURCE),blend_sha256=v['blend_sha256'],geometry_sha256=v['geometry_sha256'])]))
    mesh.dump(OUT/'uv_recipes.json',dict(charts=u.CHARTS,policy='Pale native 128 shell; dark 256 machinery beds; hull-textured well walls.'))
    u.native.OUT=OUT
    mesh.dump(OUT/'uv_distortion.json',u.native.uv_distortion(objects))
    print(json.dumps(dict(triangles=data['triangles'],new_wells=len(u.CUTS),output=str(OUT))))

if __name__=='__main__':main()
