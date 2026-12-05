"""Physical UV charts on front-hump returns and exhaust HP at grille faces."""
import copy
import json
import shutil
from collections import defaultdict

import numpy as np
from scipy.spatial import ConvexHull
import bw_freighter_bactrian_cmp_06 as previous

old,u,f,native,uv=previous.old,previous.u,previous.f,previous.native,previous.uv
ROOT,SOURCE=previous.ROOT,previous.OUT
OUT=SOURCE.parent/'bf28_cmp_07'
USER=OUT/'source/user_review_open.cmp'
USER_SHA='c6b730a32678db45870ffa4660faf476ec1715828cbfe2491938979c8504e341'
ORIGIN=previous.ORIGIN


def dump(name,data):native.dump(OUT/name,data)


def anisotropy(t):
    e=t[:,1:,:3]-t[:,:1,:3];d=t[:,1:,6:]-t[:,:1,6:]
    length=np.linalg.norm(e[:,0],axis=1)
    x=np.sum(e[:,1]*e[:,0],axis=1)/np.maximum(length,1e-14)
    y=np.sqrt(np.maximum(np.sum(e[:,1]**2,axis=1)-x*x,1e-30))
    matrix=np.zeros((len(t),2,2));matrix[:,0,0]=length;matrix[:,1,0]=x;matrix[:,1,1]=y
    singular=np.linalg.svd(np.linalg.pinv(matrix)@d,compute_uv=False)
    keep=length*y>1e-6
    return singular[keep,0]/np.maximum(singular[keep,1],1e-14)


def ledges(objects):
    report=[]
    for e in objects:
        lower=e['name'].endswith('Lower inset wall beneath the upper return')
        upper=e['name'].endswith('Upper bevel frame and recessed quadrilateral')
        if not (lower or upper):continue
        points=u.triangles(e)[:,:,:3].reshape(-1,3)
        loop2=points[:,[2,1]]
        loop2=loop2[ConvexHull(loop2).vertices]
        # Structural corners, without collinear UV subdivision points.
        while len(loop2)>3:
            for i in range(len(loop2)):
                a,c=loop2[i]-loop2[i-1],loop2[(i+1)%len(loop2)]-loop2[i]
                if abs(a[0]*c[1]-a[1]*c[0])<1e-5:
                    loop2=np.delete(loop2,i,axis=0);break
            else:break
        loop3=np.array([points[np.argmin(np.linalg.norm(points[:,[2,1]]-p,axis=1))] for p in loop2])
        edge=np.roll(loop2,-1,axis=0)-loop2
        lengths=np.linalg.norm(np.roll(loop3,-1,axis=0)-loop3,axis=1)
        phase=np.r_[0,np.cumsum(lengths)]
        for g in e['groups']:
            if g['material']!=(u.PANEL if lower else u.D):continue
            t=np.array(g['corners']);original=t.copy();batches=defaultdict(list)
            for i,tri in enumerate(t):
                n=u.normal(tri)
                # Keep the accepted broad backing fields and all pale/blue trim.
                if abs(n[0])>=.84:continue
                center=tri[:,:3].mean(0);p=center[[2,1]]
                fraction=np.clip(np.sum((p-loop2)*edge,axis=1)/np.sum(edge*edge,axis=1),0,1)
                k=int(np.argmin(np.linalg.norm(p-loop2-fraction[:,None]*edge,axis=1)))
                key=(k,*np.round(n,4),round(float(n@center),4))
                batches[key].append(i)
            mapped=[]
            for key,ids in batches.items():
                k=key[0];part=t[ids];weights=u.native.area(part[:,:,:3])
                normal=u.normalize(sum(u.normal(tri)*w for tri,w in zip(part,weights)))
                along=loop3[(k+1)%len(loop3)]-loop3[k]
                along=u.normalize(along-normal*(normal@along))
                across=u.normalize(np.cross(normal,along))
                p=part[:,:,:3]-loop3[k]
                # One physical chart per planar strip, shared by every triangle.
                # A quiet panel256 band avoids dragging grille artwork over lips.
                t[ids,:,6]=.11+(p@along+phase[k])*.18
                width=p@across
                t[ids,:,7]=.925+(width-(width.min()+width.max())/2)*.18
                mapped.extend(ids)
            if mapped:
                ids=np.array(sorted(mapped));before=anisotropy(original[ids]);after=anisotropy(t[ids])
                assert max(after)<1.02,(e['name'],max(after))
                assert np.array_equal(t[:,:,:6],original[:,:,:6])
                g['corners']=t
                report.append(dict(object=e['name'],material=g['material'],triangles=len(ids),
                    indices=ids,before_max=float(max(before)),after_max=float(max(after)),
                    before_median=float(np.median(before)),after_median=float(np.median(after))))
    dump('rim_uv_check.json',report)


def hardpoints(nodes,objects):
    hp=copy.deepcopy(old.controls.extract(USER)['hardpoints']);changes=[]
    targets={}
    for owner in ('bw_port_eng_lod1','bw_star_eng_lod1','main_engine'):
        triangles=np.concatenate([np.array(g['corners']) for e in objects if e['owner']==owner
            for g in e['groups'] if g['material']==uv.GRILL])
        z=triangles[:,:,2].max()
        rear=triangles[np.all(abs(triangles[:,:,2]-z)<1e-5,axis=1)]
        p=rear[:,:,:3].reshape(-1,3);center=(p.min(0)+p.max(0))/2
        center[2]+=.005
        targets[owner]=dict(grille_z=float(z),center=center,clearance=.005)
    for h in hp:
        if h['name'] in ('HpEngine01','HpEngine02','HpEngine03','HpEngineGlow'):
            before=h['values']['Position'];p=targets[h['owner']]['center'].astype('<f4')
            node=old.controls.decode(h['tree']);f.mesh.child(node,'Position').blob=p.tobytes()
            h['tree']=old.controls.encode(node);h['values']['Position']=p.tolist()
            changes.append(dict(name=h['name'],owner=h['owner'],before=before,after=p,
                grille_z=targets[h['owner']]['grille_z'],clearance=.005))
            h['method']='At the actual aft nozzle grille, 0.005 outward clearance'
        else:h['method']='Current user CMP06 review: exact tree and owner preserved'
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
    data=json.loads((SOURCE/'geometry.json').read_text('utf8'));ledges(data['objects'])
    data['cmp07']=dict(geometry_unchanged=True,source_user_cmp_sha256=USER_SHA)
    dump('geometry.json',data);shutil.copyfile(SOURCE/'materials.json',OUT/'materials.json')
    header,nodes=f.mesh.read_tree((SOURCE/'bw_pir_freighter_animated.cmp').read_bytes())
    hp=hardpoints(nodes,data['objects']);world=defaultdict(list)
    for e in data['objects']:world[e['owner']].extend(e['groups'])
    world={n:f.merge(gs) for n,gs in world.items()};exports=[]
    assert u.digest(SOURCE/'bw_pir_freighter_review_open.cmp')==USER_SHA
    for file,animated in [('bw_pir_freighter_review_open.cmp',False),('bw_pir_freighter_animated.cmp',True)]:
        exports.append(previous.previous.export(header,nodes,world,('Sc_extend wing',0),OUT/file,animated))
    opened=copy.deepcopy(world);static=copy.deepcopy(nodes)
    for owner,groups in opened.items():
        if owner.startswith('baydoor'):
            side=1 if owner=='baydoor01_lod1' else -1
            for g in groups:g['corners'][:,:,:3]+=[side*1.42,.19,0]
    f.mesh.child(f.mesh.child(static[0],'Cmpnd'),'Cons').children=[f.mesh.Node('Fix',b''.join(old.joint('Root',n,'Fix') for n in f.component_map(static).values() if n!='Root'))]
    static[0].children=[n for n in static[0].children if n.name.lower()!='animation']
    exports.append(previous.previous.export(header,static,opened,('Sc_extend wing',0),OUT/'bw_pir_freighter_review_bay_open.cmp'))
    dump('authoring_controls.json',old.controls.extract(OUT/'bw_pir_freighter_animated.cmp'))
    shutil.copyfile(SOURCE/'rig.json',OUT/'rig.json')
    dump('manifest.json',dict(stage='BF28 CMP/07: physical rim UV and nozzle HP; user contrails preserved',
        source_geometry_sha256=u.digest(SOURCE/'geometry.json'),source_user_cmp_sha256=USER_SHA,
        geometry_sha256=u.digest(OUT/'geometry.json'),shared_mat=str(native.MAT),shared_mat_sha256=u.digest(native.MAT),
        exports=exports,hardpoints=len(hp),geometry_unchanged=True,installed=False,lods=1,sur=False,damage=False,wire=False))
    print('EXPORTED',data['triangles'],'triangles',len(hp),'HP',flush=True)


if __name__=='__main__':main()
