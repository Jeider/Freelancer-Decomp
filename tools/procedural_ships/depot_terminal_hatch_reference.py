"""Read the actual gas miner docking face and retain native geometry and UVs."""
import hashlib
import json
from pathlib import Path
import numpy as np
import style_audit as source
import full_ship_audit as audit
import bw_family_audit as layout

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/ship_design/depot_terminal/analysis/gas_miner_hatch'


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    path=source.DATA/'solar/dockable/gas_miner_lod.cmp'
    record,groups=audit.read_model(path,{'aliases':{}},{})
    mats=source.material_table([source.DATA/'solar/solar_mat_misc01.mat',
        source.DATA/'fx/envmapbasic.mat',path])
    data=dict(path=str(path),sha256=record['sha256'],bounds=layout.bounds(groups),
        groups=[dict(material=g['material'],name=mats.get(g['material'],{}).get('name'),
            part=g['part'],bounds=layout.bounds([g])) for g in groups])
    (OUT/'source.json').write_text(json.dumps(data,indent=2),encoding='utf8')
    (OUT/'geometry.json').write_text(json.dumps(groups,default=lambda a:a.tolist()),encoding='utf8')
    center,r=layout.frame(groups)
    source.render(groups,mats,center,r,(1,.3,-1),1000,'texture').save(OUT/'gas_miner_whole.png')
    hatch=[]
    for group in groups:
        corners=np.asarray(group['corners'])
        if group['part'].startswith('dock01_door'):
            hatch.append(group)
        elif group['part'].startswith('main_') and group['material']==4073089810:
            chosen=np.all(corners[:,:,2]<-280,axis=1)
            if chosen.any():hatch.append(dict(group,corners=corners[chosen]))
    (OUT/'hatch_geometry.json').write_text(json.dumps(hatch,default=lambda a:a.tolist()),encoding='utf8')
    center,r=layout.frame(hatch)
    source.render(hatch,mats,center,r,(0,0,-1),900,'texture').save(OUT/'hatch_front.png')
    source.render(hatch,mats,center,r,(.6,.25,-1),900,'texture').save(OUT/'hatch_oblique.png')
    table={}
    for mid in {g['material'] for g in groups}:
        m=mats[mid];row=dict(name=m['name'],texture=m['texture'],colour=list(m['colour']))
        if m['image'] is not None:
            image=OUT/(m['texture'].strip()+'.png');m['image'].save(image);row['image']=str(image)
        table[str(mid)]=row
    (OUT/'materials.json').write_text(json.dumps(table,indent=2),encoding='utf8')
    assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
    print(json.dumps(dict(sha256=data['sha256'],hatch_triangles=sum(len(g['corners']) for g in hatch),hatch_bounds=layout.bounds(hatch)),indent=2))


if __name__=='__main__':main()
