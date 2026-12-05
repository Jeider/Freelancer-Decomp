"""One straight stern taper; the complete terminal nozzle remains unchanged."""
import copy
import json
import shutil
from collections import defaultdict

import numpy as np
from scipy.spatial import ConvexHull
import bw_freighter_bactrian_cmp_05 as previous

old,u,f,native,uv=previous.old,previous.u,previous.f,previous.native,previous.uv
ROOT,SOURCE=previous.ROOT,previous.OUT
OUT=SOURCE.parent/'bf28_cmp_06'
USER=OUT/'source/user_review_open.cmp'
USER_SHA='e62433655de98c58eb00d56a28e48c8705a74c3c271a174f3e61792ba86b0048'
ORIGIN=previous.ORIGIN
START,SEAM,EXIT=6.32,previous.SEAM,previous.EXIT
CENTER=np.array([0.,previous.AXIS])
CHANGED=[]


def dump(name,data):native.dump(OUT/name,data)


def radial(loop,theta):
    """Radius to a convex contour from the common engine center."""
    h=ConvexHull(loop).equations
    direction=np.c_[np.cos(theta),np.sin(theta)]
    dot=direction@h[:,:2].T
    dist=-(h[:,:2]@CENTER+h[:,2])
    return np.min(np.where(dot>1e-10,dist/np.maximum(dot,1e-10),np.inf),axis=1)


class SternTaper:
    def __init__(self,objects):
        rows=[]
        for e in objects:
            if e['owner'] not in ('Root','bf28_crown_lod1'):continue
            if e['name']=='Lower aft deck above engine collar':continue
            if any(s in e['name'].lower() for s in ('pad','bracket','rail','receiver','bulkhead')):continue
            t=u.triangles(e)[:,:,:3]+ORIGIN
            rows.extend(t[t[:,:,2].max(1)>=START-1e-7])
        self.triangles=np.array(rows)
        self.low=self.triangles[:,:,2].min(1)
        self.high=self.triangles[:,:,2].max(1)
        self.cache={}
        self.start=self.section(START)
        join=json.loads((SOURCE/'engine_join.json').read_text('utf8'))
        self.end=np.array(join['outer_rings'])[-1,:,:2]
        angles=np.r_[np.arctan2(self.start[:,1]-CENTER[1],self.start[:,0]),
                     np.arctan2(self.end[:,1]-CENTER[1],self.end[:,0])]
        self.theta=np.unique(np.round(angles,10))
        direction=np.c_[np.cos(self.theta),np.sin(self.theta)]
        self.a=CENTER+direction*radial(self.start,self.theta)[:,None]
        self.b=CENTER+direction*radial(self.end,self.theta)[:,None]

    def section(self,z):
        key=round(float(z),7)
        if key in self.cache:return self.cache[key]
        t=self.triangles[(self.low<=z+1e-7)&(self.high>=z-1e-7)]
        a=t.reshape(-1,3);c=np.roll(t,-1,axis=1).reshape(-1,3)
        valid=((a[:,2]-z)*(c[:,2]-z)<=1e-12)&(abs(c[:,2]-a[:,2])>1e-10)
        a,c=a[valid],c[valid]
        p=a+(c-a)*((z-a[:,2])/(c[:,2]-a[:,2]))[:,None]
        p=np.unique(np.round(p[:,:2],7),axis=0)
        loop=p[ConvexHull(p).vertices]
        self.cache[key]=loop
        return loop

    def target(self,z):
        t=(z-START)/(EXIT-START)
        return self.a*(1-t)+self.b*t

    def old_section(self,z):
        if z<=SEAM:return self.section(z)
        join=json.loads((SOURCE/'engine_join.json').read_text('utf8'))
        a=np.array(join['outer_rings'])[0,:,:2]
        t=(z-SEAM)/(EXIT-SEAM)
        return a*(1-t)+self.end*t

    def transform(self,points):
        p=np.array(points,copy=True);shape=p.shape;p=p.reshape(-1,3)
        selected=(p[:,2]>START+1e-7)&(p[:,2]<EXIT-1e-7)
        # A section is evaluated at the actual vertex station, not sampled
        # heights. UV subdivision vertices cannot reintroduce a curved edge.
        for z in np.unique(p[selected,2]):
            ids=np.flatnonzero(selected&(p[:,2]==z))
            before=self.old_section(z);after=self.target(z)
            y=p[ids,1];up=y>=CENTER[1]
            old_y=np.where(up,before[:,1].max(),before[:,1].min())
            new_y=np.where(up,after[:,1].max(),after[:,1].min())
            moved_y=CENTER[1]+(y-CENTER[1])*(new_y-CENTER[1])/(old_y-CENTER[1])
            # Match the actual horizontal contours after the height change.
            # Polar scaling alone bowed the bottom between the two stations.
            def half_width(loop,heights):
                h=ConvexHull(loop).equations
                h=h[h[:,0]>1e-8]
                return np.min(-(heights[:,None]*h[:,1]+h[:,2])/h[:,0],axis=1)
            old_width=half_width(before,np.clip(y,before[:,1].min(),before[:,1].max()))
            new_width=half_width(after,np.clip(moved_y,after[:,1].min(),after[:,1].max()))
            p[ids,0]*=new_width/np.maximum(old_width,1e-8)
            p[ids,1]=moved_y
        return p.reshape(shape)


def update_hull(objects,taper):
    pads={}
    for e in objects:
        if e['owner'] not in ('Root','bf28_crown_lod1'):continue
        if any(s in e['name'].lower() for s in ('bracket','rail','receiver')):continue
        allpoints=u.triangles(e)[:,:,:3]+ORIGIN
        if allpoints[:,:,2].max()<=START:continue
        if 'equipment pad' in e['name']:
            center=(allpoints.reshape(-1,3).min(0)+allpoints.reshape(-1,3).max(0))/2
            delta=taper.transform(center[None])[0]-center
            pads[e['name']]=dict(center=center,delta=delta)
            for g in e['groups']:
                t=np.array(g['corners']);t[:,:,:3]+=delta;g['corners']=t
        else:
            for g in e['groups']:
                rows=[]
                for triangle in np.array(g['corners']):
                    z=triangle[:,2]+ORIGIN[2]
                    if z.min()<START-1e-7 and z.max()>START+1e-7:
                        plane=np.array([0.,0.,1.,ORIGIN[2]-START])
                        rows.extend(old.fan(old.clip(triangle,plane)))
                        rows.extend(old.fan(old.clip(triangle,plane,False)))
                    else:rows.append(triangle)
                t=np.array(rows);p=t[:,:,:3]+ORIGIN
                moved=taper.transform(p)
                changed=np.max(abs(moved-p),axis=(1,2))>1e-8
                t[:,:,:3]=moved-ORIGIN
                n=np.cross(moved[:,1]-moved[:,0],moved[:,2]-moved[:,0])
                length=np.linalg.norm(n,axis=1)
                n/=np.maximum(length,1e-12)[:,None]
                # Preserve native winding; use actual normals after reshaping.
                t[changed,:,3:6]=n[changed,None,:]
                g['corners']=t[length>1e-8]
        CHANGED.append(e['name'])
    return pads


def engine(objects,taper):
    objects[:]=[e for e in objects if e['owner']!='main_engine' or e['name']=='Main engine | native dark rim and recessed nozzle']
    shell=u.B();cap=u.B();root=taper.target(SEAM);end=taper.target(EXIT)
    stations=[SEAM,SEAM+.12*(EXIT-SEAM),SEAM+.32*(EXIT-SEAM),SEAM+.65*(EXIT-SEAM),EXIT]
    checks=[]
    for i in range(len(root)):
        j=(i+1)%len(root);along=u.normalize(np.r_[root[j]-root[i],0])
        for za,zb in zip(stations,stations[1:]):
            a,c=taper.target(za),taper.target(zb)
            q=np.array([[*a[i],za],[*a[j],za],[*c[j],zb],[*c[i],zb]])
            x=q@along
            tex=np.c_[(x-(np.r_[root[i],SEAM]@along))*.74+.08,
                (q[:,2]-SEAM)/(EXIT-SEAM)]
            normal=np.r_[q[:,:2].mean(0)-CENTER,0]
            for ids in ([0,1,2],[0,2,3]):
                shell.face(q[ids],u.ENGINE,(0,0,1,1),normal=normal,uv=tex[ids])
            checks.append(dict(facet=i,position=q,uv=tex,along=along))
    cap.face(np.c_[root,np.full(len(root),SEAM)],u.P,(0,0,1,1),normal=[0,0,-1],uv=root*.16+.5)
    for name,builder in [('Main engine | straight continuation of stern',shell),('Main engine | closed mounting face',cap)]:
        groups=builder.groups()
        for g in groups:g['corners'][:,:,:3]-=ORIGIN
        objects.append(dict(name=name,owner='main_engine',category='Prototype mechanism',groups=groups));CHANGED.append(name)
    dump('engine_uv_check.json',checks)
    dump('engine_join.json',dict(authoring_seam_z=SEAM,authoring_exit_z=EXIT,root=root,end=end,
        endpoint_nozzle_preserved=True,outline_start=taper.a,outline_end=taper.b,
        start_z=START,center_xy=CENTER))


def hardpoints(nodes,taper,pads):
    hp=copy.deepcopy(old.controls.extract(USER)['hardpoints']);changes=[]
    for h in hp:
        before=np.array(h['values']['Position']);p=before+ORIGIN;after=p.copy()
        if h['name'] in ('HpThruster01','HpThruster02','HpTurret04','HpTurret05'):
            pad=min(pads.values(),key=lambda d:np.linalg.norm(d['center']-p))
            assert np.linalg.norm(pad['center']-p)<.5
            after+=pad['delta']
        elif h['owner']=='main_engine' and h['name'] not in ('HpEngine03','HpEngineGlow'):
            after=taper.transform(p[None])[0]
        if np.max(abs(after-p))>1e-7:
            new=(after-ORIGIN).astype('<f4');changes.append(dict(name=h['name'],before=before,after=new))
            h['values']['Position']=new.tolist()
            node=old.controls.decode(h['tree']);f.mesh.child(node,'Position').blob=new.tobytes();h['tree']=old.controls.encode(node)
        h['method']='CMP05 user controls; only actual moved mounts follow their surface'
    for file,owner in f.component_map(nodes).items():
        part=f.mesh.child(nodes[0],file);part.children=[n for n in part.children if n.name.lower()!='hardpoints'];kinds=[]
        for kind in ('Fixed','Revolute'):
            entries=[old.controls.decode(h['tree']) for h in hp if h['owner']==owner and h['kind']==kind]
            if entries:kinds.append(f.folder(kind,*entries))
        if kinds:part.children.append(f.folder('Hardpoints',*kinds))
    dump('hardpoint_proposal.json',hp);dump('hardpoint_changes.json',changes)
    return hp


def main():
    assert shutil.disk_usage(ROOT).free>3*1024**3
    assert u.digest(SOURCE/'bw_pir_freighter_review_open.cmp')==USER_SHA,'Reconcile current user HP'
    (OUT/'source').mkdir(parents=True,exist_ok=True)
    if not USER.exists():shutil.copyfile(SOURCE/'bw_pir_freighter_review_open.cmp',USER)
    assert u.digest(USER)==USER_SHA
    if (OUT/'manifest.json').exists():
        for e in json.loads((OUT/'manifest.json').read_text('utf8'))['exports']:
            assert u.digest(OUT/e['path'].split('/')[-1])==e['sha256'],'Output was edited'
    data=json.loads((SOURCE/'geometry.json').read_text('utf8'));taper=SternTaper(data['objects'])
    pads=update_hull(data['objects'],taper);engine(data['objects'],taper)
    data['triangles']=sum(len(g['corners']) for e in data['objects'] for g in e['groups'])
    data['cmp06']=dict(changed_objects=CHANGED,origin_preserved=True,end_nozzle_preserved=True)
    dump('geometry.json',data);dump('mount_adjustments.json',pads)
    shutil.copyfile(SOURCE/'materials.json',OUT/'materials.json')
    header,nodes=f.mesh.read_tree((SOURCE/'bw_pir_freighter_animated.cmp').read_bytes());hp=hardpoints(nodes,taper,pads)
    world=defaultdict(list)
    for e in data['objects']:world[e['owner']].extend(e['groups'])
    world={n:f.merge(gs) for n,gs in world.items()};exports=[]
    for file,animated in [('bw_pir_freighter_review_open.cmp',False),('bw_pir_freighter_animated.cmp',True)]:
        exports.append(previous.export(header,nodes,world,('Sc_extend wing',0),OUT/file,animated))
    opened=copy.deepcopy(world);static=copy.deepcopy(nodes)
    for owner,groups in opened.items():
        if owner.startswith('baydoor'):
            side=1 if owner=='baydoor01_lod1' else -1
            for g in groups:g['corners'][:,:,:3]+=[side*1.42,.19,0]
    f.mesh.child(f.mesh.child(static[0],'Cmpnd'),'Cons').children=[f.mesh.Node('Fix',b''.join(old.joint('Root',n,'Fix') for n in f.component_map(static).values() if n!='Root'))]
    static[0].children=[n for n in static[0].children if n.name.lower()!='animation']
    exports.append(previous.export(header,static,opened,('Sc_extend wing',0),OUT/'bw_pir_freighter_review_bay_open.cmp'))
    dump('authoring_controls.json',old.controls.extract(OUT/'bw_pir_freighter_animated.cmp'))
    flat={p.lower():n.blob for p,n in f.mesh.walk(nodes)};audit=native.reference.a.full
    joints=audit.constructs(flat);dump('rig.json',dict(joints=joints,channels=audit.channels(flat,joints)))
    dump('manifest.json',dict(stage='BF28 CMP/06: straight stern edges, fixed terminal nozzle',source_geometry_sha256=u.digest(SOURCE/'geometry.json'),
        source_user_cmp_sha256=USER_SHA,geometry_sha256=u.digest(OUT/'geometry.json'),shared_mat=str(native.MAT),shared_mat_sha256=u.digest(native.MAT),
        exports=exports,hardpoints=len(hp),origin_preserved=True,installed=False,lods=1,sur=False,damage=False,wire=False))
    print('EXPORTED',data['triangles'],'triangles',len(hp),'HP',len(taper.cache),'actual sections',flush=True)


if __name__=='__main__':main()
