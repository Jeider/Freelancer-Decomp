"""DX06, UV 03. Work on the validated triangles of release 03, in flight space."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
from li_pir_elite_release import WORK,sha,read,crc,audit
from li_pir_elite_pir_fit import SAMPLE,FIT

from li_pir_elite_damage import survivor

BASE=WORK.parent/'uv_02'
OUT=WORK.parent/'uv_03'
PALETTE=WORK.parent/'li_pir_playerships.mat'
REVIEW=OUT/'li_pir_elite_uv03_open.cmp'
ASSETS=OUT/'assets'
SHIP=ASSETS/'li_pir_elite.cmp'
HULL='pir_elite_256LB'
LIGHT='pir_elite_256'
SLOTS='pir_liberty3_256'


def write(path,data,indent=2):
    path.write_text(json.dumps(data,indent=indent)+'\n','utf8')


def belly(obj):
    # The keel and its two flanks share one panel. Mirror at the centre
    # like the Anubis. Fit edge lengths on the ridges before placing the
    # longitudinal chart in the bottom half of the 1024 px Defender sheet.
    skin=[]
    for mat,t in obj['faces']:
        a=np.array(t)
        if a[:,1].max()<-.79 and a[:,2].min()>=-2.93 and a[0,4]<-.2:
            skin.append(a[:,:3])
    xyz=np.vstack(skin)
    xyz[:,0]=abs(xyz[:,0])
    p,ids=np.unique(xyz.round(6),axis=0,return_inverse=True)
    faces=ids.reshape(-1,3)
    edges=np.column_stack([faces.ravel(),np.roll(faces,1,axis=1).ravel()])
    a,b=np.unique(np.sort(edges,axis=1),axis=0).T
    length=np.linalg.norm(p[b]-p[a],axis=1)
    start=p[:,[2,0]]
    def errors(flat):
        q=flat.reshape(-1,2)
        delta=np.linalg.norm(q[b]-q[a],axis=1)-length
        return np.r_[delta,.06*(q-start).ravel(),q[p[:,0]==0,1]*10]
    xy=least_squares(errors,start.ravel()).x.reshape(-1,2)
    xy[p[:,0]==0,1]=0
    return {tuple(v):[1002-100*(z+2.96),980-100*w] for v,(z,w) in zip(p,xy)}


# One island for the pad and all three steps of its aft bevel. The little
# gold leading edge stays separate. Coordinates refer to the unmirrored
# vertices of the three versions of this pylon, in pixels on pir_elite_256.
PYLON = {
    (1.331114, 1.590, 5.325): (632, 524),
    (1.490, -.156, 5.325): (626, 794),
    (1.458, 1.483, 5.181): (605, 542),
    (1.617, .102, 5.189): (597, 756),
    (1.659, 1.389, 5.087): (575, 560),
    (1.743, .342, 5.073): (573, 718),
    (1.558, 1.331, 4.110): (423, 559),
    (1.604, .653, 4.115): (426, 690),
    (1.833, 1.215, 4.255): (449, 598),
    (1.833, 1.215, 4.885): (540, 594),
    (1.833, .585, 4.255): (455, 670),
    (1.833, .585, 4.885): (545, 680),
}


def pylon(mat, t):
    if mat == 'pir_freighter1W':
        return None
    if t[:,2].min() < 4.1 or t[:,2].max() > 5.325:
        return None
    keys = [(abs(x),y,z) for x,y,z in t[:,:3].round(6)]
    if all(p in PYLON for p in keys):
        return np.array([PYLON[p] for p in keys])
    return None


def map_face(label,material,t,keel):
    # Each return names one complete chart. Keep authored UVs on the
    # reliefs, nozzles, cuts and moving edges.
    x,y,z=t[:,:3].T
    w=abs(x)
    nx,ny,nz=t[0,3:6]
    u,v=t[:,6:].T*1024
    if label=='Airframe':
        if z.max()<-2.69 and material in ('pir_liberty1_256LB','pir_liberty1_256'):
            # Both bands of the collar follow the perimeter across the chines.
            if abs(nz)>.58:
                return 'collar return',HULL,np.column_stack([512+173*x,724-173*y])
            arc=np.arctan2(w,y+.25)
            return 'collar',HULL,np.column_stack([60+280*arc,840+235*(z+3.45)])
        if y.max()<-.79 and z.min()>=-2.93 and ny<-.2:
            points=np.column_stack([w,y,z]).round(6)
            return 'keel',HULL,np.array([keel[tuple(p)] for p in points])
        if material in ('pir_liberty1_256LB','pir_liberty1_256') and z.max()<-1.12:
            if z.max()<=-2.0 and y.min()>=.78:
                return 'deck',HULL,np.column_stack([190+173*(z+2.01),751+173*x])
            if abs(nx)>.48:
                return 'inlet bevel',HULL,np.column_stack([197+199*(z+3),731-153*y])
        if material==LIGHT and v.max()<225:
            # Atlas rows increase downwards. Place the star at the foot of
            # the recess and follow the slight rake of the top edge.
            row=19+(197-4*(z-.602))*(y-.036)
            return 'emblem',LIGHT,np.column_stack([384+162*(z-.602),row])
        if material=='engine_grill01':
            # Actual louvres on Liberty 3, inside the two cheek recesses.
            return 'intake',SLOTS,np.array([[548 if k<-2.4 else 648,
                                            16 if h>.35 else 255] for k,h in zip(z,y)])
        if z.min()>=2.44 and y.min()>1.42 and ny>.72 and z.max()>2.46:
            return 'saddle',HULL,np.column_stack([992-117*(z-2.45),749+117*x])
        if y.min()>=.78 and z.min()>=-2.02 and z.max()<=2.451 and ny>.48:
            return 'deck',HULL,np.column_stack([190+173*(z+2.01),751+173*x])
        pad=pylon(material,t)
        if pad is not None:
            return 'side pad',HULL,pad
        if z.min()>=-2.02 and z.max()<=5.326 and w.min()>1 and w.max()<1.36:
            # Keep the separate gold lip and the tapered Elite wing insert.
            if (material in ('pir_liberty1_256LB','pir_liberty1_256B') or
                    (material==LIGHT and y.min()>1 and v.min()>440)) and abs(nx)>.9:
                return 'border',HULL,np.column_stack([68+122*(z+2.01),842-124*y])
        if z.min()>=2.44 and w.max()>1.4 and material.startswith('pir_liberty1'):
            if abs(nz)>.52:
                return 'shoulder return',HULL,np.column_stack([110+195*w,821-150*y])
            if abs(ny)>.57:
                return 'shoulder ledge',HULL,np.column_stack([136+191*(z-2.45),1000-193*w])
        if y.max()<=-.7 and z.min()>5.3 and abs(nz)>.65:
            return 'aft return',HULL,np.column_stack([511+147*x,620-144*(y+.72)])
    elif label in ('Fixed root','Sliding panel') and ny>.64 and material in (HULL,'pir_liberty1_256LB'):
        # Run the same seams through all three deployed sections. A tint
        # change on the tapered centre stripe follows the original wedge.
        span=(np.minimum(w,7.237)-1.44)*np.hypot(1,.43)+np.maximum(w-7.237,0)*np.hypot(1,.58)
        u=68+82*(.759*span+.651*(z+1.178))
        v=540+82*(.759*(z+1.178)-.651*span)
        return 'wing',HULL if material==HULL else LIGHT,np.column_stack([u,v])
    elif label in ('Upper drive','Lower drive') and material=='pir_liberty1_256LB':
        centre=.124 if label=='Upper drive' else -1.372
        u=936-200*(z-6.604)
        if abs(ny)>.72:
            return 'drive top' if ny>0 else 'drive base',HULL,np.column_stack([u,743+200*x])
        if abs(nx)>.57:
            v=731-200*(.85*(y-centre)+.53*(w-.8))
            # The raised arrow has its own exposed face on each engine.
            tip=1.15073 if label=='Upper drive' else .85043
            finish=LIGHT if abs(w.max()-tip)<.0001 else HULL
            return 'drive flank',finish,np.column_stack([u,v])
    elif label in ('Shoulder rib','Prow ridge','Dorsal ridge'):
        u=51+157*(z+2.97) if label!='Shoulder rib' else 53+161*(z+1.92)
        if ny>.96:
            return 'rail cap',LIGHT,np.column_stack([u,660+153*(w-(.86 if label=='Shoulder rib' else 0))])
        if abs(nx)>.6:
            return 'rail',HULL,np.column_stack([u,920-164*(y-.88)])
    elif label=='Wing seat' and material=='pir_liberty1_256LB':
        return 'wing pad',HULL,np.column_stack([u,v])
    elif label=='Shield seat':
        if y.min()>2.08 and y.max()<2.082:
            return 'shield',SLOTS,np.column_stack([512+241*x,531-188*(z-2.738)])
        if abs(nx)>.46:
            return 'shield bevel',HULL,np.column_stack([242+176*(z-2.45),901-189*(y-1.56)])
    elif label in ('Fixed root','Sliding panel') and nz>.82 and material=='pir_liberty1_256LB':
        return 'trailing edge',HULL,np.column_stack([105+119*(w-1.6),710-138*(y+.43*(w-1.44))])
    elif label=='Defender frame' and material=='pir_liberty1_256LB':
        if y.min()>-1.25 and y.max()<-.99 and w.min()>.23 and z.max()<-4.9:
            return 'chin',HULL,np.column_stack([142+210*(z+6.5),635+210*(.81*w+.58*(y+1.24))])
        return 'nose',HULL,np.column_stack([277+(u-711)*1.87,539+(v-323)*3.28])
    elif label=='Bay hatch' and ny>.95:
        return 'deck',HULL,np.column_stack([190+173*(z+2.01),751+173*x])
    elif label=='Aft casing':
        # The skin between the mating seam and the point is one continuous
        # surface. The narrow folded rim around it belongs to a separate strip.
        if z.min()>=7.48 and ny<-.86:
            return 'underside',HULL,np.column_stack([510+140*x,531+140*(z-7.49+.26*(y-.727))])
        if z.min()>9.60 and z.max()>10.74 and ny<.11:
            return 'rim end',LIGHT,np.column_stack([456+180*(z-9.60),948-170*(y-1.6)])
        if ny>.39 and y.min()>1.54 and y.max()<2.01 and material!='pir_freighter1W':
            return 'saddle',HULL,np.column_stack([992-117*(z-2.45),749+117*x])
        if abs(nx)>.975 and z.min()>=5.32 and y.min()<1.65:
            return 'casing side',HULL,np.column_stack([66+188*(z-5.325),919-188*y])
        if ny<-.5 and material=='pir_freighter1W' and z.max()<10:
            return 'lip',LIGHT,np.column_stack([46+180*(z-5.32),987+163*(w-1.42+.142*(z-5.32))])
        if ny>.5 and material=='pir_freighter1W' and w.min()>.6:
            return 'top edge',LIGHT,np.column_stack([32+173*(z-5.325),624+168*(w-1.2+.148*(z-5.325))])
        if ny>.95 and y.min()>2:
            return 'spine pad',HULL,np.column_stack([507+300*x,711+300*(z-8.879)])
    elif label=='Fin' and abs(nx)>.97 and w.min()>.04:
        if material==HULL and v.max()<460:
            return None
        return 'fin',HULL,np.column_stack([96+162*(z-4.161),1000-162*(y-1.74)])
    return None


def measure(t,uv):
    p=t[1:,:3]-t[0,:3]
    local=np.linalg.cholesky(p@p.T)
    scales=np.linalg.svd(np.linalg.solve(local,uv[1:]-uv[0]),compute_uv=False)
    return [float(np.sqrt(scales.prod())),float(scales[0]/scales[1])]


def prepare():
    assert sha(WORK/'levels.json')==read(FIT/'fit.json')['levels']
    data=read(WORK/'levels.json')
    names={m:r['name'] for m,r in read(FIT/'fit.json')['materials'].items()}
    keep=defaultdict(list)
    for level in data['ship']:
        for obj in level:
            for face in obj['faces']:
                face[0]=names[face[0]]
    keel=belly(next(o for o in data['ship'][0] if o['label']=='Airframe'))
    for i,level in enumerate(data['ship']):
        for obj in level:
            for j,face in enumerate(obj['faces']):
                mat,values=face
                t=np.array(values)
                result=map_face(obj['label'],mat,t,keel)
                if result is None:
                    continue
                tag,new,uv=result
                assert uv.min()>0 and uv.max()<1024,(tag,i,j,uv)
                before=measure(t,t[:,6:]*1024)
                after=measure(t,uv)
                assert np.isfinite(after).all() and after[0]>1,(tag,i,j,uv)
                keep[i,tag].append((mat,before,after))
                t[:,6:]=uv/1024
                face[:]=[new,t.tolist()]
    for part in data['caps']:
        data['caps'][part]=[survivor(objects,part,i) for i,objects in enumerate(data['ship'])]
    stats={}
    for (i,key),rows in keep.items():
        old=np.array([r[1] for r in rows])
        new=np.array([r[2] for r in rows])
        stats[f'{i} {key}']=dict(tris=len(rows),previous=Counter(r[0] for r in rows),
               density_before=np.median(old[:,0]),density_after=np.median(new[:,0]),
               stretch_max=new[:,1].max())
    table=audit.material_table([PALETTE])
    materials={}
    for name in sorted(set(names.values())|{SLOTS}):
        m=table[crc(name)]
        assert m['name']==name
        image=''
        if m['texture']:
            image=Path(m['texture']).stem+'.png'
            m['image'].save(OUT/image)
        materials[name]=dict(image=image,texture=m['texture'],colour=m['colour'].tolist())
    data['materials']=materials
    return data,stats


if __name__=='__main__':
    data,stats=prepare()
    for tag,s in stats.items():
        print(tag,s['tris'],round(s['density_before']),round(s['density_after']),round(s['stretch_max'],2))
