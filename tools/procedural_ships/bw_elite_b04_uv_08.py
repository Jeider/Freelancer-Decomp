"""Local B04 correction: short arches, small wing roots, native BW exhaust."""
import copy,json,shutil
from collections import defaultdict
import numpy as np
import bw_elite_b04_uv_07 as prev
b=prev.b;f=prev.f;P=prev.P;D=prev.D;W=prev.W
OUT=prev.OUT.parent/'b04_uv_08'

def roots_and_arch():
    for side,label in [(-1,'Port'),(1,'Starboard')]:
        m=b.B()
        # Local solid receiver only within the blade's longitudinal envelope.
        outline=np.array([[1.68,-2.94],[2.65,-2.94],[2.96,-2.54],
                          [2.96,3.35],[2.60,3.65],[1.68,3.65]])
        a=np.c_[outline[:,0],np.full(len(outline),-.49),outline[:,1]]
        c=a.copy();c[:,1]=.37
        b.loft(m,[a,c],P)
        b.add(label+'_Wing_receiver_local_land',b.mirror(m.groups(),side))
        m=b.B()
        # Narrow shoulder, with the crown ending around the middle of the side.
        outline=[[-2.94,.27],[-2.94,.44],[-1.35,1.25],[-1.05,1.36],
                 [.62,1.36],[1.02,1.03],[1.30,.39],[1.30,.27]]
        hole=[[-2.16,.45],[-1.25,.94],[-.95,1.08],[.43,1.08],[.79,.80],[.91,.45]]
        mapping=lambda q:np.c_[np.full(len(q),2.82),q[:,1],q[:,0]]
        loops=b.panel(m,outline,mapping,[1,0,0],[hole],P)
        b.recess(m,loops[1],mapping,[1,0,0],.40,D,W)
        a=mapping(loops[0]);c=a.copy();c[:,0]=1.67
        b.ribbon(m,a,c,P);m.face(c,P,normal=[-1,0,0])
        b.add(label+'_Short_B04_arch',b.mirror(m.groups(),side))
        m=b.B()
        outline=np.array([[1.03,-1.94],[1.46,-1.94],[1.80,-1.58],
                          [1.80,.62],[1.48,.92],[1.03,.58]])
        a=np.c_[outline[:,0],np.full(len(outline),-5.36),outline[:,1]]
        c=a.copy();c[:,1]=-4.94
        b.loft(m,[a,c],P)
        b.add(label+'_Lower_local_wing_land',b.mirror(m.groups(),side))

def surface_map(obj):
    for g in obj['groups']:
        for t in g['corners']:
            n=prev.recalc(t);axis=int(np.argmax(abs(n)));x,y,z=t[:,:3].T;ax=x if 'native_collar' in obj['name'] else abs(x)
            if axis==0:q=np.c_[z,y]
            elif axis==1:q=np.c_[z,ax]
            else:q=np.c_[ax,y]
            if g['material']==D:
                # One deliberate dark panel field in each arch, never pale hull paint.
                t[:,6:8]=np.c_[.24+(z+2.2)*.13,.18+(y-.4)*.13]
            elif g['material']==W:
                t[:,6:8]=[.61,.92]+(q-[0,1])*.075
            elif 'Short_B04' in obj['name']:
                if axis==1:t[:,6:8]=np.c_[.48+(z+2.94)*.105,.86+(ax-1.67)*.095]
                else:t[:,6:8]=[.60,.89]+(q-[0,.4])*.08
            else:
                dy=5.2 if 'Lower' in obj['name'] else 0
                if axis==1:t[:,6:8]=np.c_[.06+(z+2.94)*.12,.42+(ax-1.0)*.12]
                else:t[:,6:8]=np.c_[.52+q[:,0]*.07,.92+(q[:,1]+dy)*.075]

def native_engines(data,old6):
    native=prev.prev.prev.NATIVE
    scene,mats,_=f.audit.load(dict(model=str(native),materials=['ships/border_world/bw_ships.mat','fx/envmapbasic.mat']),('Sc_extend wing',0))
    gs=[copy.deepcopy(g) for g in scene if 'bw_eng01_' in g['part']]
    xyz=np.concatenate([np.array(g['corners'])[:,:,:3].reshape(-1,3) for g in gs])
    zmin=xyz[:,2].min();native_ring=np.unique(np.round(xyz[np.isclose(xyz[:,2],zmin,atol=.008)],6),axis=0)
    native_ring[:,2]=zmin
    # Native profile: angled octagonal casing, a small bevel and deep throat.
    audit=[]
    for label,owner,body,station,depth in [('Upper','bw_eng01_lod1',next(o for o in old6['objects'] if o['name'].startswith('Upper_tapered_exhaust')),5.15,1.05),
                                         ('Lower','bw_eng02_lod1',next(o for o in old6['objects'] if o['name'].startswith('Lower_tapered_exhaust')),.3245,.85)]:
        bodyxyz=np.concatenate([np.array(g['corners'])[:,:,:3].reshape(-1,3) for g in body['groups']])
        ring=bodyxyz[np.isclose(bodyxyz[:,2],station,atol=.003)]
        xy=np.unique(np.round(ring[:,:2],6),axis=0);xy=xy[prev.ConvexHull(xy).vertices]
        center=(xy.min(0)+xy.max(0))/2;scale=np.ptp(xy,axis=0)/np.ptp(native_ring[:,:2],axis=0)
        nc=(native_ring[:,:2].min(0)+native_ring[:,:2].max(0))/2
        sz=depth/(xyz[:,2].max()-zmin);groups=[]
        for g in gs:
            a=np.array(g['corners']);frontmask=np.isclose(a[:,:,2],zmin,atol=.008)
            for t,i in zip(*np.where(frontmask)):
                nearest=np.argmin(np.linalg.norm(native_ring[:,:2]-a[t,i,:2],axis=1))
                a[t,i,:3]=native_ring[nearest]
            a[:,:,:2]=(a[:,:,:2]-nc)*scale+center;a[:,:,2]=(a[:,:,2]-zmin)*sz+station+.10
            for t in a:prev.recalc(t)
            name=mats[g['material']]['name'].lower()
            mid=f.mesh.crc('pir_'+name) if name.startswith('bw_') else g['material']
            groups.append(dict(material=mid,corners=a))
        # Short collar joins our hull end to the native octagonal entry.
        nr=native_ring.copy();nr[:,:2]=(nr[:,:2]-nc)*scale+center;nr[:,2]=station+.10
        def ordered(a):
            angles=np.arctan2(a[:,1]-center[1],a[:,0]-center[0]);return a[np.argsort(angles)]
        nr=ordered(nr);rr=ordered(np.c_[xy,np.full(len(xy),station)])
        assert len(nr)==len(rr)==8,(len(nr),len(rr))
        m=b.B();b.loft(m,[rr,nr],P,caps=False);m.face(rr,P,normal=[0,0,-1])
        obj=dict(name=label+'_native_collar',groups=m.groups());surface_map(obj)
        groups+=obj['groups']
        groups,_=b.fix_tjunctions(groups)
        b.add(label+'_Native_BW_exhaust_transition',groups,owner)
        audit.append(dict(part=label,native_profile_scale=scale,depth_scale=sz,base=station))
    b.dump(OUT/'native_exhaust_reference.json',dict(path=str(native),sha256=f.digest(native),profile='Original BW engine triangle/UV construction, scaled to our hull and joined by a short collar',parts=audit))

def main():
    assert shutil.disk_usage(b.ROOT).free>2*1024**3
    OUT.mkdir(exist_ok=True);data=json.loads((prev.OUT/'geometry.json').read_text(encoding='utf8'));manifest=json.loads((prev.OUT/'manifest.json').read_text(encoding='utf8'))
    old6=json.loads((prev.prev.OUT/'geometry.json').read_text(encoding='utf8'))
    remove=('Wing_receiver_B04','Faceted_lower_carrier','Unified_exhaust')
    data['objects']=[o for o in data['objects'] if not any(s in o['name'] for s in remove)]
    gondola=copy.deepcopy(next(o for o in old6['objects'] if o['name'].startswith('Compact_lower_gondola')))
    # Retain the exact earlier narrow curved form, without UV/07's broad box.
    data['objects'].append(gondola)
    restored=[]
    for o in data['objects']:
        if 'wingX' in o['owner'] and 'plate' not in o['name']:
            groups=defaultdict(list)
            for g in o['groups']:
                for t in np.array(g['corners']):
                    n=prev.recalc(t);target=D if g['material']==b.D else g['material']
                    q=np.c_[abs(t[:,0]),t[:,2]]
                    if 'Lower_blade' in o['name']:
                        top=-4.897-.065*(q[:,0]-1.55);bottom=top-.43
                    else:
                        top=prev.shape.wing_top(q)[:,1];bottom=prev.shape.wing_bottom(q)[:,1]
                    if (n[1]>.65 and np.all(t[:,1]<top-.025)) or (n[1]<-.65 and np.all(t[:,1]>bottom+.025)):
                        target=D
                    groups[target].append(t)
            o['groups']=[dict(material=k,corners=np.array(v)) for k,v in groups.items()];restored.append(o['name'])
    b.OBJECTS.clear();roots_and_arch()
    for o in b.OBJECTS:surface_map(o)
    native_engines(data,old6);data['objects']+=b.OBJECTS
    data['sources'][str(prev.OUT/'geometry.json')]=f.digest(prev.OUT/'geometry.json')
    data['sources'][str(prev.prev.prev.NATIVE)]=f.digest(prev.prev.prev.NATIVE)
    manifest.update(revision='B04 UV/08',sources=data['sources'],restored_dark_recesses=restored,
                    authored_changes=['Restore exact UV06 gondola form','Short narrow arches ending near mid-body; no added broad crown','Local root lands inside blade length','Original BW nozzle geometry/UV construction','Restore graphite wing recesses; retain coherent UV07 charts'])
    shutil.copyfile(prev.OUT/'b04_review_palette.mat',OUT/'b04_review_palette.mat');manifest['external_prototype_palette']['path']=str(OUT/'b04_review_palette.mat')
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest)
    prev.prev.OUT=OUT;prev.prev.export()
if __name__=='__main__':main()
