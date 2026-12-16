"""Re-read each DX06 resource. All checks use exported VMesh data."""
from collections import Counter,defaultdict
from itertools import product
import struct
from pathlib import Path
import numpy as np
from scipy.spatial import ConvexHull
import full_ship_audit as aa
import li_elite as mesh
import bh_freighter_collision as bc
from li_pir_elite_release import (
    WORK,SRC,DONOR,SHIP,REVIEW,DAMAGE,TAIL,ENGINES,ORIGINS,SLIDES,WINGS,DOORS,
    physical,read,save,SWITCH,crc,sha,extract,cap_path)
from li_pir_elite_cmp import markers,ANGLE


def unpack(blob):
    _,_,ng,ni,fvf,nv=struct.unpack_from('<II4H',blob)
    assert fvf==0x112
    indices=np.frombuffer(blob,'<u2',ni,16+12*ng)
    xyz=np.frombuffer(blob,'<f4',offset=16+12*ng+2*ni).reshape(-1,8)
    assert len(xyz)==nv and np.isfinite(xyz).all()
    result={}
    offset=0
    for i in range(ng):
        mat,start,end,n,flags=struct.unpack_from('<I4H',blob,16+12*i)
        ids=indices[offset:offset+n].astype(int)+start
        assert ids.max()<=end<nv and mat not in result
        result[mat]=xyz[ids].reshape(-1,3,8)
        offset+=n
    assert offset==ni
    return xyz,result


def read_model(path,info,levels,lines=None,part=None,points=None):
    assert sha(path)==info['sha256']
    root=mesh.read_tree(path.read_bytes())[1][0]
    flat={p.lower():n.blob for p,n in mesh.walk([root])}
    assert not any('material library' in p or 'texture library' in p for p in flat)
    blobs={}
    for node in mesh.child(root,'VMeshLibrary').children:
        assert info['salt'] in node.name and crc(node.name) not in blobs
        blobs[crc(node.name)]=mesh.child(node,'VMeshData').blob
    if part:
        assert next(v for k,v in flat.items() if k.endswith('/dpconnect/position'))==bytes(12)
        items={part:''}
    else:
        controls=extract(path)
        assert len(controls['hardpoints'])==56
        if points is None:
            points=markers()
        for h in points:
            row=next(i for i in controls['hardpoints'] if i['name']==h['name'])
            assert row['tree']==h['tree'] and row['owner']==h['owner']
        items={name:f.lower()+'/' for f,name in controls['components'].items()}
        assert set(items)==set(ORIGINS)
    used=set()
    for name,file in items.items():
        key='/\\/'+file
        assert list(np.frombuffer(flat[key+'multilevel/switch2'],'<f4'))==list(SWITCH)
        if lines:
            assert info['salt'] in file
            if name not in lines:
                assert physical(name) in WINGS and physical(name) in lines
                assert key+'vmeshwire/vwiredata' not in flat
        if lines and name in lines:
            payload=flat[key+'vmeshwire/vwiredata']
            _,code,start,n,count,_=struct.unpack_from('<II4H',payload)
            xyz,unused=unpack(blobs[code])
            index=np.frombuffer(payload,'<u2',offset=16)
            assert index.max()<n and len(index)==count
            actual=xyz[start+index,:3].reshape(-1,2,3)+ORIGINS[name]
            assert np.max(abs(actual-lines[name]))<.000011
            used.add(code)
        for i,objects in enumerate(levels):
            ref=flat[key+'multilevel/level'+str(i)+'/vmeshpart/vmeshref']
            size,code,v,n,j,ni,first,num=struct.unpack_from('<II6H',ref)
            vertices,groups=unpack(blobs[code])
            used.add(code)
            assert size==60 and v==first==j==0 and n==len(vertices) and num==len(groups)
            assert ni==3*sum(map(len,groups.values()))
            offsets=Counter()
            for obj in objects:
                if obj['part']!=name:
                    continue
                for m,points in obj['faces']:
                    k=crc(m)
                    actual=groups[k][offsets[k]].astype(float)
                    offsets[k]+=1
                    actual[:,:3]+=ORIGINS[name]
                    assert np.max(abs(actual-points))<.000002
                    assert np.linalg.norm(np.cross(actual[1,:3]-actual[0,:3],actual[2,:3]-actual[0,:3]))>1.e-9
                    if not obj['label'].startswith(('Cockpit','Defender')):
                        assert abs(np.linalg.det(actual[1:,6:]-actual[:1,6:]))>1.e-10
                    points[:]=actual.tolist()
            assert offsets=={k:len(v) for k,v in groups.items()}
    assert used==set(blobs)
    return flat


def motion(flat,review):
    joints=aa.constructs(flat)
    channels=aa.channels(flat,joints)
    assert len(joints)==16 and len(channels)==16
    assert all(c['bound_joint'] and c['native_size_valid'] and c['monotonic_times'] for c in channels)
    for name,(_,pos) in aa.matrices(aa.constructs(review)).items():
        assert np.allclose(pos,ORIGINS[next(p for p in ORIGINS if p.lower()==name)])
    for clip,time,fold in [(None,0,1),('sc_extend wing',0,0),('sc_extend wing',1,.5),
                           ('sc_extend wing',2,1),('sc_force extend',5,0),
                           ('sc_launch extend',0,1),('sc_launch extend',5,1),('sc_launch extend',7,0),
                           ('sc_open baydoor',.5,1),('sc_end anim',0,1)]:
        values={c['child'].lower():[np.interp(time,c['times'],np.array(c['values'])[:,0])]
                for c in channels if c['script']==clip}
        pose=aa.matrices(joints,values)
        for part,origin in ORIGINS.items():
            r,p=pose[part.lower()]
            offset=np.zeros(3)
            key=part
            while key in SLIDES:
                key,delta=SLIDES[key]
                offset-=np.asarray(delta)*fold
            assert np.linalg.norm(p-origin-offset)<.000003
            if part in DOORS and clip=='sc_open baydoor':
                assert abs(r[0,0]-np.cos(ANGLE))<.00001
            else:
                assert np.allclose(r,np.eye(3))
    return Counter(c['script'] for c in channels)


def intersections(objects):
    xyz=[]
    names=[]
    for o in objects:
        if o['label'].startswith(('Cockpit','Defender')):
            continue
        for m,v in o['faces']:
            p=np.round(np.array(v)[:,:3],5)
            for i in range(1,len(p)-1):
                xyz.append(p[[0,i,i+1]])
                names.append(o['label'])
    t=np.array(xyz)
    ends=t.max(1)
    starts=t.min(1)
    i,j=np.where(np.all(ends[:,None,:]>=starts,axis=2))
    hits=(i<j)&(ends[j]>=starts[i]).all(1)&~(t[i,:,None,:]==t[j,None,:,:]).all(-1).any((1,2))
    i,j=i[hits],j[hits]
    def cuts(p,q):
        # Open edge against a triangle, excluding parallel/coplanar pairs.
        ray=np.roll(p,-1,axis=1)-p
        d=p-q[:,:1]
        a=q[:,1:2]-q[:,:1]
        b=q[:,2:]-q[:,:1]
        def dot(u,v):
            return np.sum(u*v,axis=2)
        r=np.cross(ray,b)
        s=np.cross(d,a)
        det=dot(a,r)
        with np.errstate(divide='ignore',invalid='ignore'):
            u=dot(d,r)/det
            v=dot(ray,s)/det
            depth=dot(b,s)/det
            return ((abs(det)>1.e-11)&(u>=-1.e-8)&(v>=-1.e-8)&(u+v<=1.00000001)&(depth>1.e-8)&(depth<.99999999)).any(1)
    bad=cuts(t[i],t[j])|cuts(t[j],t[i])
    return Counter((names[a],names[b]) for a,b in zip(i[bad],j[bad]))



def boundary(rows):
    edges=Counter()
    for o in rows:
        for mat,t in o['faces']:
            p=np.array(t)[:,:3].round(5)
            for a,b in zip(p,np.roll(p,-1,axis=0)):
                edges[tuple(a),tuple(b)]+=1
    return Counter({(a,b):n-edges[b,a] for (a,b),n in edges.items() if n>edges[b,a]})


def check_damage(objects,caps,level):
    # Test the 32 combinations of external seams, including simultaneous
    # loss of the upper drive and wing. Retail double-sided canopy excluded.
    skin=[o for o in objects if o['label'] not in (
        'Dorsal ridge','Prow ridge','Shoulder rib','Fin relief','Shoulder flutes',
        'Sliding panel','Wing seat','Bay hatch','Defender frame','Defender glazing','Cockpit liner')]
    roots=[o for o in skin if physical(o['part'])=='Root']
    groups={p:[o for o in skin if physical(o['part'])==p] for p in DAMAGE}
    rims={p:boundary(rows) for p,rows in groups.items()}
    for p,rows in caps.items():
        assert rims[p]==boundary(rows),(level,p)
    assert not intersections(skin)
    for p in DAMAGE:
        rest=[o for o in skin if physical(o['part'])!=p]
        hits=intersections(rest+caps[p])
        assert not hits,(level,p,hits)
    assert not intersections(roots+sum(caps.values(),[]))
    for pos in product([False,True],repeat=5):
        e=boundary(roots)
        for flag,part in zip(pos,DAMAGE):
            e+=boundary(caps[part]) if flag else rims[part]
        unmatched=[(a,b) for (a,b),n in e.items() if n>e[b,a]]
        assert len(unmatched)==(10 if level==0 else 0) and all(a[2]<-3.8 for a,b in unmatched)
    return {p:len(v) for p,v in rims.items()}


def build():
    report=read(WORK/'manifest.json')
    data=read(WORK/'levels.json')
    assert sha(WORK/'levels.json')==report['levels']
    for path,digest in report['source'].items():
        assert sha(Path(path))==digest
    review=read_model(REVIEW,report['review'],data['ship'],data['lines'])
    flat=read_model(SHIP,report['animated'],data['ship'],data['lines'])
    scripts=motion(flat,review)
    assert sha(SHIP.with_suffix('.sur'))==report['sur']['sha256']
    for p in DAMAGE:
        read_model(cap_path(p),report['caps'][p],data['caps'][p],part=p)
        assert sha(cap_path(p).with_suffix('.sur'))==report['caps'][p]['sur_sha256']
    seams=[]
    for i,objs in enumerate(data['ship']):
        caps={p:levels[i] for p,levels in data['caps'].items()}
        seams.append(check_damage(objs,caps,i))
    print(report['triangles'],scripts,seams[0])
    save('verified.json',dict(ships=[sha(SHIP),sha(REVIEW)],levels=report['levels'],wire=report['wire'],
                              controls=56,clips=scripts,seams=seams,states=96,vertex_tolerance=.000002,
                              seam_rounding=5,original_cockpit_excluded=True,overlap_test='noncoplanar'),2)


if __name__=='__main__':
    build()
