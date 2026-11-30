"""Read current accepted BW parts, dump collision groups and align exhaust HPs."""
import copy
import html
import json
from pathlib import Path
import secrets
import shutil
import struct
import sys

sys.dont_write_bytecode = True
import numpy as np
from scipy.spatial import ConvexHull
import bw_elite_final as d
import rh_engine_exhaust_alignment as alignment
from rh_pir_elite_build import salt_tree
from rh_concept_b_v2_sur import read_hulls
from ship_collision_audit import sur_parts, surface
from bw_elite_final_check import simple_level

f = d.f
OUT = d.OUT / 'collision_groups'
HP = d.OUT / 'exhaust_alignment'
LIVE = d.GAME / 'DATA/ships/border_world/bw_pir_elite/bw_pir_elite.cmp'
SOURCE = d.GAME / 'Assets/Pythonlancer/assets/ships/border_world/bw_pir_elite'
POSE = ('Sc_extend wing', 0)


def targets(nodes):
    hp = d.hardpoints(nodes, POSE)
    geometry = d.world(nodes, POSE)
    result, evidence = {}, {}
    for key in ('hpengine01', 'hpengine02'):
        h = hp[key]
        tri = np.concatenate([g['corners'][...,:3] for g in geometry[h['owner']]
                              if g['material'] == f.mesh.crc('engine_grill01')])
        cross = np.cross(tri[:,1]-tri[:,0], tri[:,2]-tri[:,0])
        area = np.linalg.norm(cross, axis=1)
        center = np.average(tri.mean(1), weights=area, axis=0)
        normal = cross.sum(0); normal /= np.linalg.norm(normal)
        assert normal @ h['orientation'][:,2] > .9999
        deviation = (tri.reshape(-1,3)-center) @ normal
        # The fitted native BW grille is very slightly nonplanar (~0.0007).
        # Place the effect just beyond the most outward actual surface point.
        assert np.ptp(deviation) < .002
        result[key] = center + normal*(deviation.max()+.005)
        evidence[key] = dict(owner=h['owner'], before=h['position'], after=result[key],
                             grille_center=center, normal=normal, minimum_gap=.005,
                             grille_planarity_span=float(np.ptp(deviation)))
    result['hpengineglow'] = (result['hpengine01']+result['hpengine02'])*.5
    evidence['hpengineglow'] = dict(before=hp['hpengineglow']['position'], after=result['hpengineglow'],
                                   placement='midpoint of both corrected exhaust points')
    return result, evidence


def align():
    _, game = d.tree(LIVE)
    review = d.OUT / 'bw_pir_elite_review_open.cmp'
    _, opened = d.tree(review)
    assert f.digest(LIVE) == f.digest(SOURCE / LIVE.name)
    gh, rh = d.hardpoints(game, POSE), d.hardpoints(opened)
    assert gh.keys() == rh.keys()
    for key in gh:
        assert gh[key]['owner'] == rh[key]['owner']
        assert np.allclose(gh[key]['position'], rh[key]['position'], atol=2e-5, rtol=0), key
        assert np.allclose(gh[key]['orientation'], rh[key]['orientation'], atol=2e-5, rtol=0), key
    wanted, evidence = targets(game)
    sur_ids = set()
    for pid, chunks in sur_parts(LIVE.with_suffix('.sur').read_bytes()):
        sur_ids.add(pid)
        for tag, blob in chunks:
            if tag == b'hpid': sur_ids.update(np.frombuffer(blob, '<u4'))
            if tag == b'surf': sur_ids.update(h['client'] for h in surface(blob)['hulls'])
    assert all(f.mesh.crc(k) not in sur_ids for k in alignment.KEYS)
    HP.mkdir(exist_ok=True)
    files = {}
    for src, pose in ((LIVE, POSE), (review, None)):
        header, before = d.tree(src)
        after = copy.deepcopy(before)
        alignment.patch_positions(after, wanted, pose)
        salt = secrets.token_hex(6); mapping = salt_tree(after, salt)
        dst = HP / src.name; dst.write_bytes(f.mesh.write_tree(header, after))
        _, saved = d.tree(dst)
        checks = alignment.check_exact(before, saved, mapping, wanted, pose)
        if pose:
            for t in (0, .75, 1.5):
                h = d.hardpoints(saved, ('Sc_extend wing',t))
                assert all(np.allclose(h[k]['position'],wanted[k],atol=2e-6,rtol=0) for k in wanted)
        files[src.name] = dict(path=str(dst), sha256=f.digest(dst), source=str(src),
                              source_sha256=f.digest(src), export_salt=salt,
                              private_resources=mapping, checks=checks)
    d.dump(HP/'manifest.json',dict(model='bw_pir_elite',files=files,changes=evidence,
             unchanged_sur=dict(path=str(LIVE.with_suffix('.sur')),sha256=f.digest(LIVE.with_suffix('.sur'))),
             shared_mat=dict(path=str(d.MAT),sha256=f.digest(d.MAT)),installed=False))
    return d.tree(HP/LIVE.name)[1], evidence


def export_cmp(name, groups, header, root_record):
    """One static world-space review part, using only existing external materials."""
    salt = secrets.token_hex(6)
    file = 'bw_dump_'+name+'_'+salt+'.3db'
    library = 'bw_dump_'+name+'_'+salt+'.vms'
    groups = f.merge(groups)
    blob, vertices = f.mesh.pack(groups)
    cmpnd = copy.deepcopy(root_record)
    f.mesh.child(cmpnd,'File name').blob = file.encode()+b'\0'
    f.mesh.child(cmpnd,'Object name').blob = b'Root\0'
    f.mesh.child(cmpnd,'Index').blob = struct.pack('<I',0)
    nodes = [f.folder('\\',
        f.folder('Cmpnd',cmpnd,f.folder('Cons',f.mesh.Node('Fix',b''))),
        f.folder('VMeshLibrary',f.folder(library,f.mesh.Node('VMeshData',blob))),
        f.folder(file,f.folder('MultiLevel',f.mesh.Node('Switch2',np.array([0,10000],'<f4').tobytes()),
            f.folder('Level0',f.folder('VMeshPart',f.mesh.Node('VMeshRef',f.fresh_ref(library,blob,vertices)))))))]
    path = OUT/(name+'.cmp'); path.write_bytes(f.mesh.write_tree(header,nodes))
    saved = d.tree(path)[1]
    back = next(iter(d.world(saved).values()))
    a, b = f.merge(groups), f.merge(back)
    assert len(a)==len(b)
    for ga, gb in zip(a,b):
        assert ga['material']==gb['material'] and np.allclose(ga['corners'],gb['corners'],atol=2e-6)
    return dict(file=path.name,sha256=f.digest(path),triangles=sum(len(g['corners']) for g in groups),
                export_salt=salt,resources={file:f.mesh.crc(file),library:f.mesh.crc(library)})


def export_sur(name, nodes):
    """Native convex hull vertices, with convex faces reconstructed for OBJ viewing."""
    pid = f.mesh.crc(name)
    hp = d.hardpoints(nodes,POSE)
    allowed = {pid} | {f.mesh.crc(h['name']) for h in hp.values()
                       if d.physical(h['owner'])==name and h['name'].lower()!='hpmount'}
    r,t = d.runtime(nodes)[name.lower()]
    lines = ['# Native SUR hull points; faces reconstructed as convex hulls. Game XYZ coordinates.']
    offset = 0; hull_count = 0
    for part,chunks in sur_parts(LIVE.with_suffix('.sur').read_bytes()):
        if part!=pid: continue
        for tag,blob in chunks:
            if tag!=b'surf': continue
            for client,p in read_hulls(blob):
                if client not in allowed: continue
                q=p if name=='Root' else p@r.T+t
                cv=ConvexHull(q); lines.append(f'o {name}_hull_{hull_count}_{client:08x}')
                lines += ['v '+' '.join(f'{x:.7f}' for x in v) for v in q]
                for ids,eq in zip(cv.simplices,cv.equations):
                    a,b,c=q[ids]
                    if np.cross(b-a,c-a)@eq[:3]<0:ids=ids[[0,2,1]]
                    lines.append('f '+' '.join(str(int(i)+offset+1) for i in ids))
                offset+=len(q);hull_count+=1
    assert hull_count
    path=OUT/(name+'_SUR.obj');path.write_text('\n'.join(lines)+'\n',encoding='utf8')
    return dict(file=path.name,hulls=hull_count,vertices=offset)


def main():
    assert shutil.disk_usage(d.OUT).free>200*1024**2
    OUT.mkdir(exist_ok=True)
    nodes,evidence=align()
    header,_=d.tree(LIVE)
    root_record=next(n for n in f.mesh.child(nodes[0],'Cmpnd').children
                     if n.name!='Cons' and f.mesh.string(f.mesh.child(n,'Object name').blob)=='Root')
    geometry=d.world(nodes,POSE)
    owners={name:d.physical(name) for name in geometry}
    hp=d.hardpoints(nodes,POSE)
    intact={name:sum((gs for part,gs in geometry.items() if owners[part]==name),[]) for name in ('Root',*d.PARTS.values())}
    caps={}
    result=[]
    for z in d.read('build.json')['damage']:
        _,cap=d.tree(SOURCE/z['file']);local=simple_level(cap,0);h=hp[z['hardpoint'].lower()]
        caps[z['part']]=f.base.world(local,h['orientation'],h['position'])
    for name,gs in intact.items():
        zone=next((z for z,p in d.PARTS.items() if p==name),'root')
        row=dict(zone=zone,part=name,visual_parts=[n for n,o in owners.items() if o==name],
                 intact=export_cmp(zone+'_intact',gs,header,root_record),sur=export_sur(name,nodes))
        if name!='Root':
            wounded=sum((v for k,v in intact.items() if k!=name),[])+caps[name]
            row['damaged_ship']=export_cmp(zone+'_damaged_ship',wounded,header,root_record)
            row['survivor']=export_cmp(zone+'_survivor',caps[name],header,root_record)
        result.append(row)
    all_damage=export_cmp('all_damage',intact['Root']+sum(caps.values(),[]),header,root_record)
    manifest=dict(source_cmp_sha256=f.digest(LIVE),aligned_cmp_sha256=f.digest(HP/LIVE.name),
                  groups=result,all_damage=all_damage,materials=[str(d.MAT),str(d.ENV)],
                  no_embedded_materials=True,pose='extended flight',exhaust_changes=evidence)
    d.dump(OUT/'manifest.json',manifest)
    cells=[]
    for row in result:
        links=[]
        for key,title in (('intact','Целая деталь'),('damaged_ship','Корабль после отрыва'),('survivor','Рваный остаток'),('sur','SUR — OBJ')):
            if key in row:
                p=OUT/row[key]['file'];links.append(f'<a href="{p.as_uri()}">{title}</a>')
        cells.append('<tr><td>'+html.escape(row['zone'])+'</td><td>'+html.escape(', '.join(row['visual_parts']))+'</td><td>'+' · '.join(links)+'</td></tr>')
    page='<!doctype html><meta charset="utf-8"><title>BW elite — collision groups</title><style>body{background:#18212a;color:#e0e7ed;font:16px system-ui;margin:32px}a{color:#92c9ff}td,th{padding:12px;border-bottom:1px solid #456}table{border-collapse:collapse}</style><h1>BW elite — collision groups</h1><p>Root и шесть отделяемых групп. В дамп включены движущиеся дочерние крылья. CMP — статический LOD0 в полётной позе; SUR показан отдельно в OBJ.</p><p>Материалы: D:/Games/FL_MOD/DATA/ships/border_world/bw_pir_ships.mat и D:/Games/FL_MOD/DATA/fx/envmapbasic.mat.</p><p><a href="'+(OUT/'all_damage.cmp').as_uri()+'">Все разрушения одновременно</a> · <a href="'+(HP/LIVE.name).as_uri()+'">CMP с исправленными точками выхлопа</a></p><table><tr><th>Группа</th><th>Визуальные части</th><th>Дампы</th></tr>'+''.join(cells)+'</table>'
    (OUT/'index.html').write_text(page,encoding='utf8')
    (OUT/'README.md').write_text('# BW elite: collision groups\n\n[D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/bw_pir_elite/collision_groups/index.html](D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/bw_pir_elite/collision_groups/index.html)\n\nСемь целых групп, шесть состояний корабля после отрыва, шесть рваных остатков и все разрушения вместе. Семь OBJ показывают физические оболочки SUR. Дампы предназначены для просмотра, не установки вместо корабля. Подключать только общий BW MAT и envmapbasic.\n',encoding='utf8')
    print('DUMPED: 7 collision groups, 6 damaged ship states, 6 survivors, all-damage CMP, 7 SUR OBJ; 3 exhaust HP aligned, 54 unchanged.',flush=True)


if __name__=='__main__':main()
