"""Read user CMP controls, native gas-miner docks and station materials offline."""
import hashlib
import json
from pathlib import Path
import numpy as np
import style_audit as audit
import full_ship_audit as full
import archive_authoring_controls as controls
import li_elite as mesh

ROOT=Path(__file__).resolve().parents[2]
TOPIC=ROOT/'out/ship_design/depot_terminal'
OUT=TOPIC/'analysis/dock_02'
SOURCE=TOPIC/'prototypes/dt16_cmp_01'


def write(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,
        default=lambda x:x.tolist())+'\n',encoding='utf8')


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    gas=audit.DATA/'solar/dockable/gas_miner_lod.cmp'
    installed=audit.DATA/'solar/depot_terminal.cmp'
    cp=controls.extract(installed)
    write('user_controls.json',cp)
    old=json.loads((SOURCE/'authoring_controls.json').read_text('utf8'))
    previous={h['name']:h for h in old['hardpoints']}
    changed=[h['name'] for h in cp['hardpoints'] if h['name'] not in previous or h['tree']!=previous[h['name']]['tree']]
    record,groups=full.read_model(gas,{'aliases':{}},{})
    write('gas_model.json',record)
    write('gas_geometry.json',groups)
    write('gas_controls.json',controls.extract(gas))
    polys={}
    for g in groups:
        polys.setdefault(g['part'],[]).extend(np.asarray(g['corners'])[:,:,:3].reshape(-1,3))
    bounds={name:dict(min=np.min(p,axis=0),max=np.max(p,axis=0)) for name,p in polys.items()}
    libs=[audit.DATA/'solar/solar_mat_dockable02.mat',audit.DATA/'solar/solar_mat_misc01.mat',audit.DATA/'fx/envmapbasic.mat']
    mats=audit.material_table(libs)
    dependencies=json.loads((SOURCE/'material_dependencies.json').read_text('utf8'))
    used=[int(k) for k in dependencies['materials']]
    write('materials.json',{str(k):{p:v for p,v in mats[k].items() if p!='image'} for k in used})
    # Latest user selection is a semantic subelement, not a separate filename.
    donor=audit.DATA/'solar/dockable/gas_miner_b_lod.cmp'
    record_b,groups_b=full.read_model(donor,{'aliases':{}},{})
    write('gas_b_model.json',record_b);write('gas_b_geometry.json',groups_b)
    write('gas_b_controls.json',controls.extract(donor))
    ring=[]
    for group in groups_b:
        if not group['part'].startswith('gas_miner_rear_lod1_'):continue
        corners=np.asarray(group['corners'])
        radius=np.linalg.norm(corners[:,:,:2]-[-.066,-50.48],axis=2)
        selected=np.all((radius>18)&(radius<33)&(corners[:,:,2]>190),axis=1)
        if np.any(selected):ring.append(dict(group,corners=corners[selected]))
    assert sum(len(g['corners']) for g in ring)==96
    assert {g['material'] for g in ring}=={4230472974}
    write('white_ring.json',ring)
    white=dict(mats[4230472974]);white.pop('image').save(OUT/'4230472974.png')
    white['image']=str(OUT/'4230472974.png');write('white_materials.json',{4230472974:white})
    missing=[k for k in used if k not in mats or mats[k]['image'] is None]
    assert not missing,missing
    geom=json.loads((SOURCE/'geometry.json').read_text('utf8'))
    windows=[]
    for obj in geom['objects']:
        if ('windows' not in obj['name'] and 'command row' not in obj['name']) or 'surround' in obj['name']:continue
        points=np.concatenate([np.asarray(g['corners']) for g in obj['groups']])
        a,b,c=points[0,:,:3];normal=np.cross(b-a,c-a);normal/=np.linalg.norm(normal)
        windows.append(dict(name=obj['name'],center=points[:,:,:3].mean((0,1)),normal=normal,
            materials=[mats[g['material']]['name'] for g in obj['groups']]))
    write('input_check.json',dict(user_cmp=str(installed),user_cmp_sha256=cp['source']['sha256'],
        previous_cmp_sha256=old['source']['sha256'],changed_hardpoints=changed,
        materials_missing=missing,windows=windows,gas_bounds=bounds,
        source_libraries=[dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in libs]))
    solar=[v for kind,v in audit.sections(audit.DATA/'solar/solararch.ini')
        if kind=='solar' and 'gas_miner_lod.cmp' in v.get('da_archetype',[''])[0].lower()]
    write('gas_solar.json',solar)
    print(json.dumps(dict(user_changes=changed,missing_materials=missing,gas_bounds=bounds,
        joints=record['constructs'],channels=record['channels'],solar=solar,windows=windows[:4]),default=lambda x:x.tolist(),indent=2))


if __name__=='__main__':main()
