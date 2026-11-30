"""User-requested UV rollback, retaining the UV/12 geometric corrections."""
import copy,json,shutil
from collections import defaultdict
import numpy as np
import bw_elite_b04_uv_12 as u
b=u.b;f=u.f;P,D,W,A,WP=u.P,u.D,u.W,u.A,u.WP
OUT=u.OUT/'uv_rollback'
intersections=u.intersections

def projection(ts,axis):
    p=ts[:,:,:3];axes=[i for i in range(3) if i!=axis]
    return np.concatenate([p[:,:,axes],np.ones((*p.shape[:2],1))],axis=2)

def wing_mapping(obj,source):
    # The UV/10 wing skin and wells used the same affine span/chord layout.
    refs=np.concatenate([np.array(g['corners']) for g in source['groups'] if g['material']==P])
    refs=refs[abs(refs[:,0,4])>.7]
    q=projection(refs,1);uv=refs[:,:,6:8]
    matrix=np.linalg.lstsq(q.reshape(-1,3),uv.reshape(-1,2),rcond=None)[0]
    error=float(np.max(abs(q@matrix-uv)));assert error<1e-5,error
    rows=defaultdict(list)
    for g in obj['groups']:
        for t in np.array(g['corners']):
            n=u.recalc(t);x,y,z=t[:,:3].T
            if abs(n[1])>.65:
                t[:,6:8]=np.c_[x,z,np.ones(3)]@matrix
                mid=D if g['material']==D else P
            else:
                # Restore the former small calm brown strip, with the same
                # longitudinal/world scale as UV/10's lower wing return faces.
                along=z if abs(n[0])>abs(n[2]) else abs(x)
                t[:,6:8]=np.c_[.55+along*.18,.92+(y+5.05)*.18];mid=W
            rows[mid].append(t)
    obj['groups']=u.regroup(rows)
    return dict(source=source['name'],affine_reference_error=error,span_chord_matrix=matrix)

def quad_coordinates(ts):
    """Surface coordinates shared by old and fitted octagonal nozzle facets."""
    p=ts[:,:,:3].reshape(-1,3);lo,hi=p[:,2].min(),p[:,2].max()
    assert hi-lo>.005
    center=p[:,:2].mean(0);normal=ts[0,0,3:6]
    tangent=np.array([-normal[1],normal[0]])
    if np.linalg.norm(tangent)<1e-5:
        radial=center; tangent=np.array([-radial[1],radial[0]])
    tangent/=np.linalg.norm(tangent)
    front=p[abs(p[:,2]-lo)<1e-4];back=p[abs(p[:,2]-hi)<1e-4]
    af,bf=(front[:,:2]@tangent).min(),(front[:,:2]@tangent).max()
    ab,bb=(back[:,:2]@tangent).min(),(back[:,:2]@tangent).max()
    s=(p[:,2]-lo)/(hi-lo);v=((p[:,:2]@tangent)-((1-s)*af+s*ab))/np.maximum(1e-7,(1-s)*(bf-af)+s*(bb-ab))
    return np.c_[s,v,np.ones(len(p))],tangent

def nozzle_mapping(obj,source):
    old=list(u.sections(source));rows=defaultdict(list);proof=[]
    source_all=np.concatenate([np.array(g['corners']) for g in source['groups']])
    center=(source_all[:,:,:2].reshape(-1,2).min(0)+source_all[:,:,:2].reshape(-1,2).max(0))*.5
    for mid,ts in u.sections(obj):
        p=ts[:,:,:3];n=ts[0,0,3:6];radial=p.mean((0,1))[:2]-center
        if mid==b.G:
            ref=np.concatenate([a for m,a in old if m==b.G]);q=ref[:,:,:2].reshape(-1,2);v=ref[:,:,6:8].reshape(-1,2)
            mat=np.linalg.lstsq(np.c_[q,np.ones(len(q))],v,rcond=None)[0]
            oldlo=q.min(0);oldspan=np.ptp(q,axis=0);pp=p[:,:,:2];pp=(pp-pp.min((0,1)))/np.ptp(pp.reshape(-1,2),axis=0)*oldspan+oldlo
            ts[:,:,6:8]=np.concatenate([pp,np.ones((*pp.shape[:2],1))],2)@mat;target=b.G
        elif n[2]<-.9:
            ref=next(a for m,a in old if m==P and a[0,0,5]<-.9)
            q=projection(ref,2);mat=np.linalg.lstsq(q.reshape(-1,3),ref[:,:,6:8].reshape(-1,2),rcond=None)[0]
            ts[:,:,6:8]=projection(ts,2)@mat;target=P
        else:
            throat=mid==W
            candidates=[a for m,a in old if m==(b.D if throat else b.E)
                        and (abs(a[0,0,5])<.70 if throat or abs(n[2])<.7 else a[0,0,5]>.7)]
            def score(a):
                r=a[:,:,:2].mean((0,1))-center
                return float(radial@r/max(1e-9,np.linalg.norm(radial)*np.linalg.norm(r)))
            ref=max(candidates,key=score)
            if abs(n[2])>.9:
                # Native lip artwork follows the same corresponding contour face.
                q,ta=quad_coordinates(ref)
                # Our flat lip is parameterized across its physical radial width.
                xy=p[:,:,:2];tangent=np.array([-radial[1],radial[0]]);tangent/=np.linalg.norm(tangent)
                normal=radial/np.linalg.norm(radial);a=xy@normal;v=xy@tangent
                qq=np.stack([(a-a.min())/max(1e-8,np.ptp(a)),(v-v.min())/max(1e-8,np.ptp(v)),np.ones(a.shape)],-1)
                mat=np.linalg.lstsq(q,ref[:,:,6:8].reshape(-1,2),rcond=None)[0];ts[:,:,6:8]=qq@mat
            else:
                q,_=quad_coordinates(ref);qq,_=quad_coordinates(ts)
                mat=np.linalg.lstsq(q,ref[:,:,6:8].reshape(-1,2),rcond=None)[0];ts[:,:,6:8]=(qq@mat).reshape(-1,3,2)
            target=b.D if throat else b.E
        rows[target].extend(ts);proof.append(dict(material=int(target),triangles=len(ts)))
    obj['groups']=u.regroup(rows)
    return proof

def main():
    assert shutil.disk_usage(b.ROOT).free>2*1024**3
    OUT.mkdir(exist_ok=True)
    old=json.loads((u.prev.OUT/'geometry.json').read_text(encoding='utf8'))
    old10=json.loads((u.prev.prev.OUT/'geometry.json').read_text(encoding='utf8'))
    current=json.loads((u.OUT/'geometry.json').read_text(encoding='utf8'))
    data=copy.deepcopy(old);old_by={o['name']:o for o in old['objects']}
    remove=('Lower_compact_stepped_blade','Native_BW_exhaust_transition','Square_pylon_HpWeapon05','Square_pylon_HpWeapon06')
    data['objects']=[o for o in data['objects'] if not any(k in o['name'] for k in remove)]
    u.stronger_arch(data)
    changed=[]
    for o in data['objects']:
        if 'Compact_lower_gondola' in o['name']:u.gondola_wedge(o);changed.append(o['name'])
        if 'Short_B04_arch' in o['name']:changed.append(o['name'])
    transfer={}
    for obj in current['objects']:
        name=obj['name']
        if 'Lower_recesses' in name:
            o=copy.deepcopy(obj);source=next(x for x in old10['objects'] if x['owner']==o['owner'] and 'Lower_stepped' in x['name'])
            transfer[name]=wing_mapping(o,source);data['objects'].append(o);changed.append(name)
        elif 'Fitted_BW_exhaust' in name:
            o=copy.deepcopy(obj);source=next(x for x in old['objects'] if x['owner']==o['owner'] and 'Native_BW_exhaust' in x['name'])
            transfer[name]=nozzle_mapping(o,source);data['objects'].append(o);changed.append(name)
        elif name in ('Square_pylon_HpWeapon05','Square_pylon_HpWeapon06'):data['objects'].append(copy.deepcopy(obj))
    exact=[o['name'] for o in data['objects'] if o['name'] not in changed and o['name'] in old_by and o==old_by[o['name']]]
    world={}
    for o in data['objects']:
        for g in o['groups']:world.setdefault(o['owner'],[]).append(dict(g,corners=np.array(g['corners'])))
    world={k:f.merge(v) for k,v in world.items()}
    header,nodes=f.mesh.read_tree(u.prev.prev.oldrig.old.shape.PINNED.read_bytes())
    data['sources'][str(u.OUT/'geometry.json')]=f.digest(u.OUT/'geometry.json')
    data['sources'][str(u.prev.OUT/'geometry.json')]=f.digest(u.prev.OUT/'geometry.json')
    oldout=u.prev.prev.OUT;u.prev.prev.OUT=OUT;animated=u.prev.prev.rig(header,nodes,world);u.prev.prev.OUT=oldout
    manifest=json.loads((u.OUT/'manifest.json').read_text(encoding='utf8'))
    manifest.update(revision='B04 UV/12 geometry + UV rollback',sources=data['sources'],
        total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),
        export=b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_review_open.cmp'),animated_export=animated,
        authored_changes=['User rejected UV12; restore UV11 object data exactly where geometry is unchanged',
                          'Keep UV12 wedge, stronger arches, lower wings/recesses and fitted exhaust contours',
                          'Transfer UV10 lower wing chart and former native engine materials to changed parts'])
    shutil.copyfile(u.prev.OUT/'b04_review_palette.mat',OUT/'b04_review_palette.mat')
    manifest['external_prototype_palette']['path']=str(OUT/'b04_review_palette.mat')
    shutil.copyfile(u.OUT/'pylon_fit.json',OUT/'pylon_fit.json')
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest)
    b.dump(OUT/'rollback_report.json',dict(uv12_artistic_status='rejected_by_user',uv_source=str(u.prev.OUT/'geometry.json'),
        exact_restored_objects=exact,retained_geometry_changes=changed,transferred_uv=transfer))
    print('Rollback:',manifest['total_triangles'],'triangles;',len(exact),'exact restored objects')

if __name__=='__main__':main()
