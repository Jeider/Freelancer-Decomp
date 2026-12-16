"""LF47/08. A single top lid between the cockpit and the fixed deckhouse."""
from pathlib import Path
import numpy as np
import li_freighter_lf47_07 as prior
from li_freighter_lf47_07 import (NAME,DONOR,SHIP,CAP,RECEIVERS,SUFFIX,ENGINES,SLIDES,FIXED,DOORS,
    read,write,sha,add,box,bridge,reflect,pirate,X,Y,Z)

OUT=prior.OUT.parent/'lf47_08'
RELEASE=OUT/'release'
ASSETS=RELEASE/'assets'
BLEND=OUT/(NAME+'_08.blend')
SOURCE=prior.RELEASE/prior.BLEND.name
FRONT=-5.36
AFT=1.36
ANGLE=np.deg2rad(72.)
PIVOT=[0,3.676,FRONT-.006]
ORIGINS=dict(prior.ORIGINS)
ORIGINS[DOORS[0]]=PIVOT
ORIGINS[DOORS[1]]=PIVOT


def trim(faces,z,forward):
    # Cut the existing longitudinal strips, including the artist's tiled UV.
    rows=[]
    ring=[]
    for mat,t in faces:
        p=np.asarray(t)
        keep=(p[:,2]<z) if forward else (p[:,2]>z)
        if keep.all():
            rows.append([mat,t])
        elif keep.any():
            q=[]
            for j,b in enumerate(p):
                a=p[j-1]
                if keep[j-1]!=keep[j]:
                    lo,hi=(a,b) if a[2]<b[2] else (b,a)
                    c=lo+(z-lo[2])/(hi[2]-lo[2])*(hi-lo)
                    c[2]=z
                    ring.append(c[:3])
                    q.append(c.tolist())
                if keep[j]:
                    q.append(b.tolist())
            rows.append([mat,q])
    ring=np.unique(np.array(ring),axis=0)
    x,y,_=(ring-ring.mean(0)).T
    add(rows,ring[np.argsort(np.arctan2(y,x))],'freighter1D',reverse=not forward)
    return rows


def underside(z):
    return 3.254+(z-FRONT)*.176


def deck(z):
    return np.interp(z,[FRONT,-3.987,-.9,AFT],[3.504,3.559,4.237,4.735])


def raised_strip(rows,centre):
    strip=trim(trim(rows,FRONT,False),AFT,True)
    result=[]
    for mat,t in strip:
        p=np.array(t)
        for corner in p:
            x,y,z=corner[:3]
            height=deck(z)-.056 if centre else underside(z)
            if y<height+.15:
                outer=abs(x if centre else x-1.535)>.28
                corner[1]=height+(.053 if outer else 0)
            elif centre and z<FRONT+.001:
                corner[1]=3.671 if abs(x)<.25 else 3.601
        # Reproject only the shortened webs, maintaining the U run along the slope.
        if np.ptp(p[:,2])<.001:
            add(result,p[:,:3],mat)
        elif mat=='pir_liberty1_256LB':
            uv=p[:,6:].copy()
            distance=deck(p[:,2])-p[:,1]
            uv[:,0]=.16*(p[:,2]+.45)-.03*distance+.22
            uv[:,1]=.555+.146*distance
            add(result,p[:,:3],mat,uv)
        else:
            add(result,p[:,:3],mat,p[:,6:])
    return result


def cover(source):
    rows=[]
    rings=[]
    for z in (FRONT,-3.987,-.9,AFT):
        y=deck(z)
        low=underside(z)
        rings.append(np.array([[-1.535,y,z],[1.535,y,z],[1.535,low,z],[-1.535,low,z]]))
    add(rows,rings[0],'freighter1D')
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        p=np.array([b[0],b[1],a[1],a[0]])
        # Interpolate both UV boundaries of the old dorsal plating.
        mat,t=source[1+8*i]
        t=np.array(t)
        coords=[]
        for j,q in enumerate(p):
            first,last=(t[3],t[0]) if q[0]<0 else (t[2],t[1])
            k=(q[2]-first[2])/(last[2]-first[2])
            coords.append(first[6:]+(last[6:]-first[6:])*k)
        add(rows,p,mat,np.array(coords))
        for j in (1,2,3):
            k=(j+1)%4
            p=np.array([b[j],b[k],a[k],a[j]])
            if j==2:
                add(rows,p,'metal03D',p[:,[0,2]]*[.36,.365])
            else:
                add(rows,p,'freighter1D')
    add(rows,rings[-1],'freighter1D',reverse=True)
    return rows


def coaming():
    rows=[]
    rings=[]
    for z in (FRONT-.078,AFT+.08):
        h=underside(z)-.063
        rings.append(np.array([[1.197,h,z],[1.738,h,z],[1.797,h-.047,z],
                              [1.797,3.016,z],[1.197,3.016,z]]))
    a,b=rings
    add(rows,a,'freighter1D')
    bridge(rows,b,a,['freighter1D','freighter1W','liberty1_256B','freighter1D','metal03D'])
    add(rows,b,'freighter1D',reverse=True)
    return rows


def recess(faces):
    # Replace three horizontal quads with a well in the actual pressure hull.
    rows=[r for i,r in enumerate(faces) if i not in (25,33,41)]
    a,b,c=[np.array(faces[i][1])[:,:3] for i in (25,33,41)]
    deck_edge=np.array([c[0],c[1],b[1],a[1],a[2],a[3],a[0],b[0]])
    rim=deck_edge.copy()
    rim[:,0]=np.sign(rim[:,0])*1.197
    rim[[0,1],2]=.758
    rim[[4,5],2]=-5.213
    lip=rim.copy()
    lip[:,0]*=1.118/1.197
    lip[[0,1],2]-=.079
    lip[[4,5],2]+=.079
    lip[:,1]-=.077
    base=lip.copy()
    base[:,1]=1.376
    foot=base.copy()
    foot[:,1]-=.102
    foot[:,0]*=.90
    foot[[0,1],2]-=.112
    foot[[4,5],2]+=.112
    for start,end,mat in [(deck_edge,rim,'freighter1D'),(rim,lip,'freighter1W'),
                          (lip,base,'metal03D'),(base,foot,'metal03')]:
        bridge(rows,start,end,mat)
    for i in range(3):
        q=foot[[i,1+i,2+i,7-i]] if i==0 else foot[[8-i,1+i,2+i,7-i]]
        add(rows,q,'metal03',q[:,[0,2]]*[.44,.45])
    return rows


def build():
    if BLEND.exists() or (RELEASE/BLEND.name).exists():
        raise FileExistsError('Keep working source')
    RELEASE.mkdir(parents=True,exist_ok=True)
    report=read(prior.RELEASE/'manifest.json')
    assert sha(SOURCE)==read(prior.RELEASE/'working.json')['sha256']
    assert sha(prior.BLEND)==report['blend']
    assert sha(prior.OUT/'geometry.json')==read(prior.OUT/'review.json')['geometry']
    for path,digest in report['sources'].items():
        assert sha(Path(path))==digest
    data=read(prior.OUT/'geometry.json')
    for key in ('animated','review'):
        p=Path(report[key]['path'])
        assert sha(p)==report[key]['sha256'],'Inspect manual controls'
        data['sources'][str(p)]=sha(p)
    data['sources'][str(SOURCE)]=sha(SOURCE)
    original={r['label']:r for r in data['objects']}
    base=read(prior.SRC/'geometry_06.json')
    rows={r['label']:r for r in base['objects']}
    for r in rows.values():
        for f in r['faces']:
            f[0]=pirate(f[0])
    parts=[]
    def part(label,faces,owner='Root'):
        parts.append(dict(label=label,owner=owner,faces=faces))
    for label,row in rows.items():
        if label=='Power house':
            part(label,row['faces'])
        elif label=='Main pressure hull':
            part(label,recess(original[label]['faces']))
        elif label=='Dorsal step':
            part(label,trim(row['faces'],FRONT-.06,True))
        elif label in ('Centre roof spine','R Roof spine','L Roof spine','Turtleback'):
            fixed=trim(row['faces'],FRONT-.017,True)
            if label=='Centre roof spine':
                # Run the painted crest down to the height of the outboard
                # strips at the leading edge. Keep its cockpit end unchanged.
                for mat,face in fixed:
                    for p in face:
                        if p[2]>FRONT-.02 and p[1]>3.70:
                            p[1]=3.671 if abs(p[0])<.25 else 3.601
                for i,(mat,face) in enumerate(fixed):
                    if max(p[2] for p in face)>FRONT-.02:
                        revised=[]
                        add(revised,np.array(face)[:,:3],mat)
                        fixed[i]=revised[0]
            part('Forward '+label,fixed)
            part('Aft '+label,trim(row['faces'],AFT+.042,False))
        else:
            parts.append(original[label])
    rim=coaming()
    part('R Hold surround',rim)
    part('L Hold surround',reflect(rim))
    part('Deck lid',cover(rows['Turtleback']['faces']),DOORS[0])
    part('Crown rib',raised_strip(rows['Centre roof spine']['faces'],True),DOORS[1])
    rail=raised_strip(rows['R Roof spine']['faces'],False)
    part('R Edge rib',rail,DOORS[1])
    part('L Edge rib',reflect(rail),DOORS[1])
    for s,side in zip((-1,1),('L','R')):
        part(side+' Floor track',box([s*.714,1.305,-2.23],[.087,.052,2.822],
             [X,Y,Z],'metal03D','metal03'))
        for i,z in enumerate((-4.88,-3.55,-2.23,-.91,.413)):
            part(side+' Hold web '+str(i),box([s*1.082,2.19,z],[.071,.87,.084],
                 [X,Y,Z],'metal03','metal03D'))
    for i,z in enumerate((-4.69,-3.26,-1.83,-.4,.912)):
        part('Lid liner '+str(i),box([0,underside(z)-.022,z],[1.087,.044,.088],
             [X,Y,Z],'metal03','metal03D'),DOORS[0])
    data.update(objects=parts,origins=ORIGINS,angle=ANGLE)
    mats=data['materials']
    for row in parts:
        for mat,t in row['faces']:
            assert mat in mats
            if 'metal' in (mat+mats[mat]['texture']).lower():
                assert row['label'] in ('Main pressure hull','Deck lid') or any(
                    s in row['label'] for s in ('Hold web','Hold surround','Floor track','Lid liner'))
    write(OUT/'geometry.json',data)
    print(len(parts),'objects',sum(len(t)-2 for r in parts for m,t in r['faces']),'triangles')


if __name__=='__main__':
    build()
