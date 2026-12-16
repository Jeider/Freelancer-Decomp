"""Inspect the issued native files, including LOD changes and single-sided fractures."""
from collections import Counter
from pathlib import Path
import struct
import numpy as np
from li_freighter_lf47_07_export import (MODEL,REVIEW,DONOR,SHIP,RELEASE,OUT,ORIGINS,RECEIVERS,
    FIXED,SLIDES,ENGINES,DOORS,mesh,sha,read,write,damage_path,full,audit,extract,check,intersections)
from li_freighter_lf47_07 import CAP
from li_freighter_lf47_07_collision import verify_hulls


def pose(nodes,flight,opened):
    flat={p.lower():n.blob for p,n in mesh.walk(nodes)}
    joints=full.constructs(flat)
    channels=full.channels(flat,joints)
    values={}
    for c in channels:
        if c['script']=='sc_open baydoor':
            values[c['child'].lower()]=c['last'] if opened else c['first']
        if c['script']=='sc_extend wing':
            values[c['child'].lower()]=c['first'] if flight else c['last']
    return full.matrices(joints,values)


def world(nodes,report,level,transforms):
    library=mesh.child(nodes[0],'VMeshLibrary')
    table={mesh.crc(n.name):audit.decode(mesh.child(n,'VMeshData').blob) for n in library.children}
    entries={v['crc']:v for v in report['resources'].values()}
    groups=[]
    for path,node in mesh.walk(nodes):
        if not path.endswith('/Level'+str(level)+'/VMeshPart/VMeshRef'):
            continue
        owner=entries[struct.unpack_from('<I',node.blob,4)[0]]['owner']
        rot,pos=transforms[owner.lower()]
        for group in audit.extract(node.blob,table):
            p=group['corners'].astype(float)
            p[:,:,:3]=p[:,:,:3]@rot.T+pos
            p[:,:,3:6]=p[:,:,3:6]@rot.T
            groups.append(dict(group,corners=p,owner=owner))
    return groups


def through(scene):
    points=np.concatenate([g['corners'] for g in scene])
    count=0
    for y in (3.81,4.07,4.42,4.83,5.102):
        for z in np.linspace(4.44,8.231,17):
            try:
                intersections([dict(groups=[dict(corners=points)])],0,[y,z])
            except AssertionError:
                count+=1
    return count


def culled(groups,mats,name,camera,center,radius,size,release=RELEASE):
    visible=[]
    for group in groups:
        t=group['corners']
        n=np.cross(t[:,1,:3]-t[:,0,:3],t[:,2,:3]-t[:,0,:3])
        facing=n@camera>0
        if facing.any():
            visible.append(dict(group,corners=t[facing]))
    image=audit.render(visible,mats,np.array(center),radius,camera,size=size,mode='texture')
    image.save(release/(name+'.png'))


def closed(groups):
    t=np.concatenate([g['corners'] for g in groups])
    a,b=t[:,1,:3]-t[:,0,:3],t[:,2,:3]-t[:,0,:3]
    assert np.min((np.cross(a,b)[:,None]*t[:,:,3:6]).sum(axis=2))>0
    edges=Counter()
    for tri in t[:,:,:3]:
        for u,v in zip(tri,np.roll(tri,1,axis=0)):
            edges[tuple(u),tuple(v)]+=1
    assert all(n==1 and edges[b,a]==1 for (a,b),n in edges.items())
    assert np.linalg.det(t[:,:,:3]).sum()>0
    return len(edges)//2


def verify():
    manifest=read(RELEASE/'manifest.json')
    levels=read(RELEASE/'levels.json')
    points=read(RELEASE/'controls.json')['hardpoints']
    assert sha(RELEASE/'levels.json')==manifest['levels']
    for path,digest in manifest['sources'].items():
        assert sha(Path(path))==digest
    assert sha(DONOR)==manifest['sources'][str(DONOR)]
    nodes=mesh.read_tree(MODEL.read_bytes())[1]
    model=manifest['animated']
    for path,entry in ((MODEL,model),(REVIEW,manifest['review'])):
        assert sha(path)==entry['sha256']
        actual=mesh.read_tree(path.read_bytes())[1]
        info=check(actual,entry['resources'],levels['ship'],points,animated=path==MODEL)
        assert info['counts']==entry['counts']
        files={v['owner']:k for k,v in entry['resources'].items() if k.endswith('.3db')}
        expected=[dict(p,source_submodel=files[p['owner']]) for p in points]
        assert extract(path)['hardpoints']==expected
    assert sha(MODEL.with_suffix('.sur'))==manifest['sur']['sha256']
    verify_hulls(MODEL.with_suffix('.sur').read_bytes())
    players=audit.material_table([SHIP])
    caps=audit.material_table([CAP])
    mats={**caps,**players}
    result=dict(cmp=sha(MODEL),sur=manifest['sur']['sha256'],levels=[],caps={})
    missing=set()
    flight=pose(nodes,True,False)
    opening=pose(nodes,True,True)
    baseline=world(nodes,model,0,flight)
    for i in range(3):
        current=world(nodes,model,i,flight)
        opened=world(nodes,model,i,opening)
        rays=[through(current),through(opened)]
        print('Native hatch LOD',i,'closed / open',rays,flush=True)
        assert rays==[0,85]
        missing.update(mats[g['material']]['name'] for g in current if g['material'] not in players)
        result['levels'].append(dict(lod=i,rays=rays,triangles=sum(len(g['corners']) for g in current)))
        culled(current,mats,'lod'+str(i),[-1,.32,-.72],[0,.35,-.3],14.1,710)
    result['missing']=sorted(missing)
    culled(world(nodes,model,0,opening),mats,'aperture',[1,.16,.11],[1.84,4.48,6.32],4.15,700)
    for owner,report in manifest['caps'].items():
        path=damage_path(owner)
        assert sha(path)==report['sha256'] and sha(path.with_suffix('.sur'))==report['sur_sha256']
        verify_hulls(path.with_suffix('.sur').read_bytes())
        ns=mesh.read_tree(path.read_bytes())[1]
        check(ns,report['resources'],levels['caps'][owner],points,owner)
        dp=next(p for p in points if p['name']==RECEIVERS[owner])['values']
        conn=mesh.child(mesh.child(mesh.child(ns[0],'Hardpoints'),'Fixed'),'DpConnect')
        r=np.frombuffer(mesh.child(conn,'Orientation').blob,'<f4').reshape(3,3).T
        rot=np.array(dp['Orientation']).reshape(3,3).T@np.linalg.inv(r.astype(float))
        trans={owner.lower():(rot,np.array(dp['Position']))}
        hidden=[owner]
        if owner in FIXED:
            hidden.append(SLIDES[FIXED.index(owner)])
        kept=[g for g in baseline if g['owner'] not in hidden]
        result['caps'][owner]=[]
        for i in (0,1):
            groups=world(ns,report,i,trans)
            assert all(g['material'] in players for g in groups)
            count=closed(groups)
            print('Closed edges',owner,i,count,flush=True)
            result['caps'][owner].append(dict(lod=i,paired_edges=count))
            if owner in FIXED:
                sign=np.sign(ORIGINS[owner][0])
                view=([sign,.24,.14],[sign*2.7,.45,.9],6.35)
            else:
                view=([.53,.29,1],[0,1.49,13.87],3.02)
            culled(kept+groups,mats,owner+'_'+str(i),*view,630)
    write(RELEASE/'checks.json',result,2)


if __name__=='__main__':
    verify()
