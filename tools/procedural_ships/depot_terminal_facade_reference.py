"""Pinned native small-station mast and outpost end studies for DT16/05."""
import hashlib
import json
import shutil
from pathlib import Path
import numpy as np
import style_audit as source
import full_ship_audit as audit
import bw_family_audit as layout

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/ship_design/depot_terminal/analysis/facade_mast'


def main():
    assert shutil.disk_usage(ROOT).free>4*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    mats=source.material_table([source.DATA/'solar/solar_mat_dockable02.mat',source.DATA/'fx/envmapbasic.mat'])
    records={}
    for key,filename in [('small_a','station_small_a_lod.cmp'),('small_b','station_small_b_lod.cmp'),('outpost','trading_outpost_lod.cmp')]:
        path=source.DATA/'solar/dockable'/filename
        record,groups=audit.read_model(path,{'aliases':{}},{})
        mats.update(source.material_table([path]))
        bounds=layout.bounds(groups)
        records[key]=dict(path=str(path),sha256=record['sha256'],bounds=bounds,
            groups=[dict(material=g['material'],name=mats[g['material']]['name'],part=g['part'],bounds=layout.bounds([g])) for g in groups])
        (OUT/(key+'_geometry.json')).write_text(json.dumps(groups,default=lambda a:a.tolist()),encoding='utf8')
        center,r=layout.frame(groups)
        source.render(groups,mats,center,r,(1,.4,-1.3),1000,'texture').save(OUT/(key+'_whole.png'))
        if key.startswith('small'):
            max_y=bounds['max'][1]
            cutoff=max_y-(bounds['max'][1]-bounds['min'][1])*.27
            selected=[]
            for g in groups:
                choose=np.all(g['corners'][:,:,1]>cutoff,axis=1)
                if choose.any():selected.append(dict(g,corners=g['corners'][choose]))
            center,r=layout.frame(selected)
            source.render(selected,mats,center,r,(1,.1,-1.3),1000,'texture').save(OUT/(key+'_mast.png'))
            (OUT/(key+'_mast_geometry.json')).write_text(json.dumps(selected,default=lambda a:a.tolist()),encoding='utf8')
        else:
            center,r=layout.frame(groups)
            source.render(groups,mats,center,r,(1,0,0),1200,'texture').save(OUT/'outpost_end.png')
        assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
    table={}
    used={g['material'] for r in records.values() for g in r['groups']}
    for mid in used:
        m=mats[mid]
        row=dict(name=m['name'],texture=m['texture'],colour=list(m['colour']))
        if m['image'] is not None:
            path=OUT/(m['texture'].strip()+'.png');m['image'].save(path);row['image']=str(path)
        table[str(mid)]=row
    (OUT/'sources.json').write_text(json.dumps(records,indent=2),encoding='utf8')
    (OUT/'materials.json').write_text(json.dumps(table,indent=2),encoding='utf8')
    print(json.dumps({k:dict(bounds=v['bounds'],sha256=v['sha256']) for k,v in records.items()},indent=2))


if __name__=='__main__':main()
