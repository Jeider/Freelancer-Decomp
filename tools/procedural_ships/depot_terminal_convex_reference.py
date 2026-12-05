"""Read native outpost / large station geometry, UV and windows for DT16/03."""
import json
import hashlib
from pathlib import Path
import numpy as np
import style_audit as source
import full_ship_audit as audit
import bw_family_audit as layout
import bh_family_audit as sheets

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/ship_design/depot_terminal/analysis/convex_hull'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    records = {}
    materials = source.material_table([source.DATA/'solar/solar_mat_dockable02.mat',
                                      source.DATA/'fx/envmapbasic.mat'])
    for key, filename in [('outpost','trading_outpost_lod.cmp'),
                          ('large','station_large_a_lod.cmp')]:
        path = source.DATA/'solar/dockable'/filename
        record, groups = audit.read_model(path, {'aliases': {}}, {})
        materials.update(source.material_table([path]))
        used = {g['material'] for g in groups}
        assert all(mid in materials for mid in used)
        center, radius = layout.frame(groups)
        rows = [[(name, source.render(groups, materials, center, radius, direction, 700, 'texture'))
                 for name,direction in [('Front',(.8,.45,-1.3)),('Rear',(-.8,.4,1.3))]]]
        layout.sheet(OUT/(key+'_whole.jpg'),rows,2,filename,'Native geometry / UV',size=700)
        sheets.texture_sheet(materials, OUT/(key+'_materials.jpg'),filename+' native materials',used)
        records[key] = dict(path=str(path),sha256=record['sha256'],bounds=layout.bounds(groups),
            groups=[dict(part=g['part'],material=g['material'],name=materials[g['material']]['name'],
                         triangles=len(g['corners']),bounds=layout.bounds([g])) for g in groups])
        # Preserve readable native inputs for exact UV crop / material selection.
        (OUT/(key+'_geometry.json')).write_text(json.dumps(groups,default=lambda v:v.tolist()),encoding='utf8')
        if key=='large':
            studies=[('large_control',lambda p:np.all((p[...,2]>750)&(p[...,1]>350),axis=1),(.8,.3,1)),
                     ('large_center',lambda p:np.all((p[...,2]<220)&(p[...,1]>-120)&(p[...,1]<570),axis=1),(.8,.3,1.3))]
        else:
            studies=[('outpost_body',lambda p:np.all((p[...,1]>-43)&(p[...,1]<55),axis=1),(.9,.6,-1.3))]
        for label,predicate,direction in studies:
            selection=[]
            for group in groups:
                choose=predicate(group['corners'][...,:3])
                if choose.any():
                    selection.append(dict(group,corners=group['corners'][choose]))
            centre,r=layout.frame(selection)
            source.render(selection,materials,centre,r,direction,1100,'texture').save(OUT/(label+'.png'))
            (OUT/(label+'_geometry.json')).write_text(json.dumps(selection,default=lambda v:v.tolist()),encoding='utf8')
        assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
    selected={mid:dict(name=m['name'],texture=m['texture'],colour=m['colour']) for mid,m in materials.items()}
    for mid in {g['material'] for r in records.values() for g in r['groups']}:
        mat=materials[mid]
        if mat['image'] is not None:
            file=OUT/(mat['texture'].strip()+'.png')
            mat['image'].save(file)
            selected[mid]['image']=str(file)
    (OUT/'sources.json').write_text(json.dumps(records,indent=2),encoding='utf8')
    (OUT/'materials.json').write_text(json.dumps(selected,indent=2,default=lambda v:v.tolist()),encoding='utf8')
    print(json.dumps(records,indent=2))


if __name__=='__main__':
    main()
