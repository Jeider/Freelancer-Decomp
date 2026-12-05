"""Read all native outpost LODs and pin the terminal's current authoring inputs."""
import json
import re
import shutil
import struct
from collections import defaultdict
from pathlib import Path
import numpy as np
import depot_terminal_dock_cmp as source
import bw_family_audit as layout

ROOT=Path(__file__).resolve().parents[2]
TOPIC=ROOT/'out/ship_design/depot_terminal'
OUT=TOPIC/'analysis/lod_reference'
CURRENT=TOPIC/'prototypes/dt16_cmp_02'


def write(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,
        default=lambda x:x.tolist())+'\n',encoding='utf8')


def read_levels(path):
    _,nodes=source.mesh.read_tree(path.read_bytes())
    flat={p.lower():n.blob for p,n in source.mesh.walk(nodes)}
    transforms=source.full.matrices(source.full.constructs(flat))
    names={source.mesh.string(b).lower():source.mesh.string(flat[p.rsplit('/',1)[0]+'/object name'])
        for p,b in flat.items() if '/cmpnd/' in p and p.endswith('/file name')}
    libs={source.mesh.crc(p.split('/')[-2]):source.audit.decode(n.blob)
        for p,n in source.mesh.walk(nodes) if p.lower().endswith('/vmeshdata')}
    levels=defaultdict(list);stats=[];switches={}
    for p,b in flat.items():
        if p.endswith('/switch2'):switches[names[p.split('/')[2]]]=list(struct.unpack('<'+'f'*(len(b)//4),b))
        if not p.endswith('/vmeshref'):continue
        file=p.split('/')[2];name=names[file]
        match=re.search(r'/level(\d+)/',p);level=int(match.group(1)) if match else 0
        _,mid,_,nv,_,ni,_,ng=struct.unpack_from('<II6H',b)
        if mid==0:continue
        groups=source.audit.extract(b,libs)
        r,t=transforms.get(name.lower(),(np.eye(3),np.zeros(3)))
        for group in groups:
            group['corners'][:,:,:3]=group['corners'][:,:,:3]@r.T+t
            group['corners'][:,:,3:6]=group['corners'][:,:,3:6]@r.T
            levels[level].append(dict(group,part=name))
        stats.append(dict(part=name,level=level,triangles=ni//3,vertices=nv,materials=ng))
    return levels,dict(path=str(path),sha256=source.sha(path),parts=stats,switches=switches,
        triangles={k:sum(len(g['corners']) for g in gs) for k,gs in levels.items()})


def main():
    assert shutil.disk_usage(ROOT).free>4*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    path=source.DATA/'solar/dockable/trading_outpost_lod.cmp'
    levels,report=read_levels(path)
    mats=source.audit.material_table([source.DATA/'solar/solar_mat_dockable02.mat',source.DATA/'fx/envmapbasic.mat'])
    mats.update(source.audit.material_table([path]))
    center,radius=layout.frame(levels[0])
    for level,groups in levels.items():
        write(OUT/f'outpost_lod{level}.json',dict(groups=groups))
        for label,direction in [('top',(1,.7,-1.3)),('bottom',(1,-.7,-1.3))]:
            source.audit.render(groups,mats,center,radius,direction,900,'texture').save(OUT/f'outpost_lod{level}_{label}.png')
    report['bounds']=layout.bounds(levels[0])
    write(OUT/'outpost.json',report)
    manifest=json.loads((CURRENT/'manifest.json').read_text('utf8'))
    assert source.sha(Path(manifest['source']['working_blend']))==manifest['source']['working_blend_sha256'],'Manual Blender change: inspect first'
    assert source.sha(Path(manifest['cmp']))==manifest['cmp_sha256'],'Manual CMP change: inspect first'
    native=source.DATA/'solar/depot_terminal.cmp'
    current=source.controls.extract(native)
    staged=source.controls.extract(Path(manifest['cmp']))
    # Live CMP may still be the older review, but its user-edited HPs are authoritative.
    old={h['name']:h for h in current['hardpoints']}
    newer={h['name']:h for h in staged['hardpoints']}
    changed=[name for name,h in old.items() if name not in newer or newer[name]['values']!=h['values']]
    write(OUT/'authority.json',dict(working=manifest['source'],cmp=manifest['cmp'],cmp_sha256=manifest['cmp_sha256'],
        live_path=str(native),live_sha256=source.sha(native),live_hp_changes=changed))
    assert not changed,('Reconcile user controls',changed)
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
