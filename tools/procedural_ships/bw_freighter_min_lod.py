"""Distant BF28 silhouette: hull sections and plain wings/pods, no panel relief."""
import json
import itertools
import numpy as np
from scipy.spatial import ConvexHull
import bw_freighter_final as d

OUT=d.OUT/'lod_revision'
ATLAS='bw_pir_freighter_projection_lod'
OBJECTS=d.read('input.json')['objects']


def groups(names):
    return [g for o in OBJECTS if names(o) for g in o['groups']]


def face(points, normal):
    ps=np.asarray(points,float);n=np.asarray(normal,float)
    if np.dot(np.cross(ps[1]-ps[0],ps[2]-ps[0]),n)<0:ps=ps[::-1]
    result=[]
    for i in range(1,len(ps)-1):
        tri=np.zeros((3,8));tri[:,:3]=ps[[0,i,i+1]]
        n=np.cross(tri[1,:3]-tri[0,:3],tri[2,:3]-tri[0,:3]);length=np.linalg.norm(n)
        if length<1e-8:continue
        tri[:,3:6]=n/length;result.append(tri)
    return result


def hull(gs, limit=26):
    ps=d.points(gs)
    directions=np.array([v for v in itertools.product((-1,0,1),repeat=3) if any(v)])
    ps=np.unique(ps[np.argmax(ps@directions.T,axis=0)].round(6),axis=0)
    h=ConvexHull(ps);ts=[]
    for ids,eq in zip(h.simplices,h.equations):ts+=face(ps[ids],eq[:3])
    return ts


def section(gs,z):
    ts=np.concatenate([np.array(g['corners'])[...,:3] for g in gs]);ps=[]
    for i in range(3):
        a=ts[:,i];b=ts[:,(i+1)%3];delta=b[:,2]-a[:,2]
        valid=(abs(delta)>1e-8)&((a[:,2]-z)*(b[:,2]-z)<=0)
        a=a[valid];b=b[valid];ps.extend(a+(b-a)*((z-a[:,2])/(b[:,2]-a[:,2]))[:,None])
    ps=np.array(ps);assert len(ps)>3,z
    return ps


def lower_body():
    gs=groups(lambda o:o['name'].endswith('Tapered lower hull with framed service field') or o['name'].startswith('Continuous forebody'))
    # Preserve the two large concave belly notches. No service-window geometry.
    zs=[-4.48,-2.7,-1.2,-.3,1.2,2.,4.,4.7,6.,7.,9.,10.4,11.87]
    rings=[]
    for z in zs:
        p=section(gs,z);w=max(abs(p[:,0]));bottom=p[:,1].min();top=.6
        low=p[p[:,1]<bottom+.025];bw=max(abs(low[:,0]))
        bw=min(w,max(.6,bw))
        rings.append(np.array([[-bw,bottom,z],[bw,bottom,z],[w,-.2,z],[w,top,z],[-w,top,z],[-w,-.2,z]]))
    return loft(rings)


def loft(rings,open_roof=False):
    ts=[];middle=np.concatenate(rings).mean(0);count=len(rings[0])
    for a,b in zip(rings,rings[1:]):
        for i in range(count):
            if open_roof and i==3 and a[0,2]>=-1.17 and b[0,2]<=7.58:continue
            ps=np.array([a[i],a[(i+1)%count],b[(i+1)%count],b[i]])
            n=np.cross(ps[1]-ps[0],ps[2]-ps[0])
            ts+=face(ps,n)
    ts+=face(rings[0],[0,0,-1]);ts+=face(rings[-1],[0,0,1])
    return ts


def crown():
    # Outer silhouette stations, including the shallow flat-bottomed notch.
    gs=groups(lambda o:o['owner']=='bf28_crown_lod1')
    zs=[-4.48,-3.61,-1.57,-1.17,1.3,2.1,3.8,5.,7.58,7.93,9.43,10.28,11.87]
    rings=[]
    for z in zs:
        p=section(gs,z);w=max(abs(p[:,0]));top=p[:,1].max()
        # Actual section supports preserve shoulder bevels, without recesses.
        upper=p[p[:,1]>top-.025];tw=max(.05,max(abs(upper[:,0])))
        tw=min(tw,w);shoulder=min(w,max(tw+.55,w*.73))
        middle=max(.61,top-.62)
        rings.append(np.array([[-w,.6,z],[w,.6,z],[shoulder,middle,z],[tw,top,z],[-tw,top,z],[-shoulder,middle,z]]))
    ts=loft(rings,True)
    # Closed hold remains visible when the independently animated leaves slide.
    ts+=face([[-1.27,2.5,-1.16],[1.27,2.5,-1.16],[1.27,2.5,7.56],[-1.27,2.5,7.56]],[0,1,0])
    return ts


def leaf(side):
    gs=groups(lambda o:o['owner']==('baydoor01_lod1' if side>0 else 'baydoor02_lod1'))
    p=d.points(gs)
    zs=[p[:,2].min()+.001,1.3,2.1,3.8,5.,p[:,2].max()-.001]
    x0,x1=sorted((side*.01,side*1.27));rings=[]
    for z in zs:
        top=section(gs,z)[:,1].max()
        rings.append(np.array([[x0,4.83,z],[x1,4.83,z],[x1,top,z],[x0,top,z]]))
    return loft(rings)


def main():
    OUT.mkdir(exist_ok=True)
    parts={};root=lower_body()
    for name in ('Forebody keel |','BF28 | Broad flat prow','BF28 | Wide cabin terraces','BF28 | Short flat deck','BF28 | Short upper prow','Lower aft deck'):
        root+=hull(groups(lambda o:o['name'].startswith(name)))
    parts['Root']=[dict(material=0,corners=root,unused=204)]+groups(lambda o:o['name'].startswith('Fitted Dromedary frame'))
    parts['bw_glass_lod1']=groups(lambda o:o['owner']=='bw_glass_lod1')
    parts['bf28_crown_lod1']=[dict(material=0,corners=crown(),unused=204)]
    for side,label in ((-1,'port'),(1,'star')):
        owner='baydoor02_lod1' if side<0 else 'baydoor01_lod1'
        parts[owner]=[dict(material=0,corners=leaf(side),unused=204)]
        owner='bw_'+label+'_wing2_lod1'
        parts[owner]=[dict(material=0,corners=hull(groups(lambda o:o['owner']==owner and 'Solid tapered wing' in o['name'])),unused=204)]
        owner='bw_'+label+'_wing_lod1'
        parts[owner]=groups(lambda o:o['owner']==owner)
        owner='bw_'+label+'_eng_lod1'
        ts=hull(groups(lambda o:o['owner']==owner and 'Faceted lower engine' in o['name']))
        ts+=hull(groups(lambda o:o['owner']==owner and 'Independent hull' in o['name']))
        parts[owner]=[dict(material=0,corners=ts,unused=204)]
    parts['main_engine']=[dict(material=0,corners=hull(groups(lambda o:o['owner']=='main_engine')),unused=204)]
    counts={n:sum(len(g['corners']) for g in gs) for n,gs in parts.items()}
    assert sum(counts.values())<1000,counts
    d.prototype.native.dump(OUT/'proxy_world.json',parts)
    d.prototype.native.dump(OUT/'proxy_geometry.json',dict(parts=counts,total=sum(counts.values()),
        panel_relief=False,source='accepted CMP07',method='silhouette lofts and convex structural volumes'))
    print('SILHOUETTE',sum(counts.values()),counts)


if __name__=='__main__':main()
