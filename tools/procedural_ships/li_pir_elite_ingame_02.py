"""DX06 flight wire on the fixed wing bases and exhaust positions at the grilles. Offline only."""
from collections import Counter
import json
import os
import struct
import subprocess
import numpy as np

import li_elite as mesh
import li_pir_elite_cmp as cmp
import li_pir_elite_verify as verify
import li_pir_elite_native as native
import li_pir_elite_sur as sur
from li_pir_elite_ingame import OUT as BASE, SHIP, DATA, FOLDER, MAT, HULL, write, groups, check_skin
from li_pir_elite_release import (
    NAME, ORIGINS, WINGS, ENGINES, DAMAGE, SWITCH, physical, cap_path, sha, read, extract, crc)

OUT=BASE.parent/'ingame_02'
MODEL=OUT/SHIP.name
REVIEW=OUT/'li_pir_elite_open.cmp'
BLEND=BASE/'li_pir_elite_ingame_01.blend'
GAP=.005


def align(points,levels):
    targets={}
    measured={}
    for name,part in zip(('HpEngine01','HpEngine02'),ENGINES):
        grilles=[]
        for lod in levels:
            triangles=np.array([v for obj in lod if obj['part']==part
                                for mat,v in obj['faces'] if mat=='engine_grill01'])[:,:,:3]
            area=np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0])
            assert (area[:,2]>0).all() and np.ptp(triangles[:,:,2])<1.e-6
            center=np.average(triangles.mean(1),axis=0,weights=area[:,2])
            grilles.append(center)
        assert np.allclose(grilles,grilles[0],rtol=0,atol=1.e-6)
        hp=next(p for p in points if p['name']==name)
        assert hp['owner']==part and abs(center[0])<1.e-6
        targets[name]=np.array([0.,center[1],max(c[2] for c in grilles)+GAP])
        previous=ORIGINS[part]+hp['values']['Position']
        measured[name]=dict(centers=np.array(grilles).tolist(),previous=previous.tolist(),
                            old_gap=float(previous[2]-center[2]),target=targets[name].tolist())
    # The two engines have different lengths. Average in ship coordinates.
    targets['HpEngineGlow']=(targets['HpEngine01']+targets['HpEngine02'])*.5
    for hp in points:
        if hp['name'] not in targets:
            continue
        pos=np.asarray(targets[hp['name']]-ORIGINS[hp['owner']],'<f4')
        leaf=next(c for c in hp['tree']['children'] if c['name']=='Position')
        leaf['hex']=pos.tobytes().hex()
        hp['values']['Position']=pos.tolist()
    return measured


def check_sur(data):
    sets,sections=sur.regions(data['ship'][0])
    ids,equipment=sur.equipment(sets,MODEL,REVIEW)
    hulls=sum(sets.values(),[])
    hulls.append(sur.shield(hulls))
    ids['Root'].add(crc('HpMount'))
    raw=sur.HEADER+sur.bc.chunk(crc('Root'),hulls,set.union(*ids.values()),True)
    for part in DAMAGE:
        local=[sur.bc.sur.make_hull(h.points-ORIGINS[part],h.hull_id) for h in sets[part]]
        raw+=sur.bc.chunk(crc(part),local,ids[part])
    assert raw==SHIP.with_suffix('.sur').read_bytes()
    sur.check(raw)
    collision=read(BASE/'collision.json')
    assert collision['sections']==sections and collision['equipment']==equipment
    collision['cmp']=sha(MODEL)
    write(OUT/'collision.json',collision)


def build():
    assert not MODEL.exists() and not REVIEW.exists()
    OUT.mkdir(exist_ok=True)
    release=read(BASE/'manifest.json')
    assert sha(SHIP)==release['animated']['sha256']
    assert sha(MAT)==release['source_mat']
    assert sha(BLEND)==read(BASE/'blender.json')['scene']
    assert sha(BASE/'levels.json')==release['levels']
    for name,digest in read(BASE/'installation.json')['files'].items():
        assert sha(DATA/FOLDER/name)==digest,name
    current=extract(SHIP)
    assert current==read(BASE/'installed_controls.json')
    data=read(BASE/'levels.json')
    lines=json.loads(json.dumps(cmp.wire()))
    for part,edges in lines.items():
        if part not in WINGS:
            assert edges==data['lines'][part]
    data['lines']=lines
    write(OUT/'levels.json',data,None)
    points=current['hardpoints']
    measured=align(points,data['ship'])
    header,_=mesh.read_tree(SHIP.read_bytes())
    levels=groups(data['ship'])
    animated=cmp.export(header,MODEL,levels,points,lines,True,HULL)
    review=cmp.export(header,REVIEW,levels,points,lines,False,HULL)
    assert len({animated['salt'],review['salt'],release['animated']['salt']})==3
    report=dict(name=NAME,source_cmp=sha(SHIP),source_blend=sha(BLEND),source_mat=sha(MAT),
                levels=sha(OUT/'levels.json'),ranges=SWITCH,triangles=release['triangles'],
                wire=sum(map(len,lines.values())),exhaust=measured,animated=animated,review=review,
                sur=release['sur'],caps=release['caps'],assets={MODEL.name:sha(MODEL)})
    write(OUT/'manifest.json',report)
    write(OUT/'controls.json',extract(MODEL))


def decode(path):
    nodes=mesh.read_tree(path.read_bytes())[1]
    flat={p.lower():n.blob for p,n in mesh.walk(nodes)}
    library={crc(m.name):mesh.child(m,'VMeshData').blob for m in mesh.child(nodes[0],'VMeshLibrary').children}
    lines={}
    for file,part in extract(path)['components'].items():
        raw=flat.get('/\\/'+file.lower()+'/vmeshwire/vwiredata')
        if raw is None:
            continue
        _,key,bias,n,count,_=struct.unpack_from('<II4H',raw)
        idx=np.frombuffer(raw,'<u2',count,16).astype(int)
        xyz=verify.aa.decode(library[key])[0]
        lines[part]=xyz[bias+idx,:3].reshape(-1,2,3)
    return flat,library,lines


def wire_poses(path):
    flat,_,lines=decode(path)
    joints=verify.aa.constructs(flat)
    channels=verify.aa.channels(flat,joints)
    states={}
    for clip,time in [(None,0),('sc_launch extend',6),('sc_launch extend',7)]:
        values={c['child'].lower():[np.interp(time,c['times'],np.array(c['values'])[:,0])]
                for c in channels if c['script']==clip}
        pose=verify.aa.matrices(joints,values)
        state={}
        for owner,segments in lines.items():
            r,t=pose[owner.lower()]
            state[owner]=segments@r.T+t
        states[time]=state
    return states


def span(state):
    return float(np.ptp(np.concatenate(list(state.values()))[:,:,0]))


def check_wire(data):
    old=wire_poses(SHIP)
    new=wire_poses(MODEL)
    assert set(new[0])==set(data['lines'])
    assert {p for p in new[0] if physical(p) in WINGS}==set(WINGS)
    for part in WINGS:
        points=np.vstack([np.asarray(v)[:,:3] for obj in data['ship'][0] if physical(obj['part'])==part
                          for mat,v in obj['faces']])
        for p in new[0][part].reshape(-1,3):
            assert np.linalg.norm(points-p,axis=1).min()<.0001
        for state in new.values():
            assert np.array_equal(state[part],new[0][part])
    counts=Counter(tuple(p) for edges in data['lines'].values() for edge in edges for p in edge)
    assert min(counts.values())>=2
    assert np.allclose([span(s) for s in new.values()],15.39)
    assert np.isclose(span(old[0]),10.39) and np.isclose(span(old[7]),15.39)
    for path in (DATA/'SHIPS/ORDER/OR_ELITE/or_elite.cmp',DATA/'SHIPS/LIBERTY/LI_ELITE/li_elite.cmp'):
        refs=decode(path)[2]
        assert {k.lower()[3:] for k in refs if 'wing' in k.lower()}=={'port_wing_lod1','star_wing_lod1'}
    return dict(before=[span(s) for s in old.values()],after=[span(s) for s in new.values()],
                edges={k:len(v) for k,v in new[0].items()})


def native_wire(path,counts,folder=OUT):
    # The existing standalone wire probe queries EngBase and RendComp directly.
    cache=native.CACHE/'depot_terminal_native'
    joints=verify.aa.constructs(decode(path)[0])
    pose=verify.aa.matrices(joints)
    rows=[str(len(ORIGINS))]
    for part in ORIGINS:
        rows.append(part+' '+' '.join(map(str,pose[part.lower()][1])))
    hp=next(h for h in extract(path)['hardpoints'] if h['name']=='HpMount' and h['owner']=='Root')
    rows.extend(['1','HpMount '+' '.join(map(str,hp['values']['Position']+hp['values']['Orientation']))])
    rows.append(str(len(counts)))
    rows.extend(part+' '+str(n) for part,n in counts.items())
    expected=folder/(path.stem+'_wire.txt')
    expected.write_text('\n'.join(rows)+'\n','ascii')
    env=dict(os.environ)
    env['PATH']=str(native.DLL.parent)+';'+env['PATH']
    run=subprocess.run([str(cache/'check.exe'),str(cache/'dacom.ini'),str(path),str(expected)],
                              cwd=folder,env=env,capture_output=True,timeout=30)
    (folder/(path.stem+'_wire.log')).write_bytes(run.stdout+run.stderr)
    run.check_returncode()
    assert run.stdout.count(b'PASS WIRE ')==len(counts)
    return dict(cmp=sha(path),probe=sha(cache/'check.exe'),resolved=len(counts),edges=sum(counts.values()))


def validate():
    report=read(OUT/'manifest.json')
    data=read(OUT/'levels.json')
    assert sha(OUT/'levels.json')==report['levels']
    assert sha(SHIP)==report['source_cmp']
    points=extract(SHIP)['hardpoints']
    assert align(points,data['ship'])==report['exhaust']
    flat=verify.read_model(MODEL,report['animated'],data['ship'],data['lines'],points=points)
    review=verify.read_model(REVIEW,report['review'],data['ship'],data['lines'],points=points)
    scripts=verify.motion(flat,review)
    baseline,library,_=decode(SHIP)
    current=decode(MODEL)[1]
    old=read(BASE/'manifest.json')['animated']
    for part,res in report['animated']['resources'].items():
        source=old['resources'][part]
        for a,b in zip(res['meshes'].values(),source['meshes'].values(),strict=True):
            assert current[a['crc']]==library[b['crc']]
    for key,blob in baseline.items():
        if '/cmpnd/cons/' in key or '/animation/' in key:
            assert flat[key]==blob
    before=extract(SHIP)['hardpoints']
    changed={}
    for a,b in zip(before,extract(MODEL)['hardpoints'],strict=True):
        assert a['owner']==b['owner'] and a['name']==b['name'] and a['kind']==b['kind']
        if a['tree']==b['tree']:
            continue
        for left,right in zip(a['tree']['children'],b['tree']['children'],strict=True):
            assert left==right or left['name']==right['name']=='Position'
        pos=ORIGINS[b['owner']]+b['values']['Position']
        changed[a['name']]=dict(before=a['values']['Position'],after=b['values']['Position'],world=pos.tolist())
        if b['name'] in report['exhaust']:
            centers=report['exhaust'][b['name']]['centers']
            assert np.allclose(pos-np.array(centers),[0,0,GAP],atol=1.e-6)
    assert set(changed)=={'HpEngine01','HpEngine02','HpEngineGlow'}
    wire=check_wire(data)
    check_sur(read(OUT/'levels.json'))
    for part,info in report['caps'].items():
        path=SHIP.parent/cap_path(part).name
        verify.read_model(path,info,data['caps'][part],part=part)
        assert sha(path.with_suffix('.sur'))==info['sur_sha256']
    for i,objects in enumerate(data['ship']):
        caps={p:levels[i] for p,levels in data['caps'].items()}
        verify.check_damage(objects,caps,i)
        for part in DAMAGE:
            check_skin(objects,caps[part],part)
    report_native=dict(animated=native.check(MODEL,True,OUT),review=native.check(REVIEW,False,OUT))
    result=dict(cmp=sha(MODEL),hp=len(points),changed=changed,wire=wire,native=report_native,
                scripts=scripts,states=96,identical_render_meshes=51,sur=sha(SHIP.with_suffix('.sur')))
    result['native_wire']=[native_wire(path,wire['edges']) for path in (MODEL,REVIEW)]
    write(OUT/'verified.json',result)
    print(wire,changed)


if __name__=='__main__':
    build()
    validate()
