"""Source geometry and material samples of the laser emitters in the Sphere core."""
import json
import numpy as np
from sphere_power_site import DATA, TOPIC, SYSTEM, SOLAR, sections, lod_mesh, materials, mesh, sha

OUT = TOPIC.parent/'sun/round_02'
REF = OUT/'reference'


def extract():
    REF.mkdir(parents=True,exist_ok=True)
    (OUT/'review').mkdir(exist_ok=True)
    source = SYSTEM.with_name('sphere_dev.ini')
    loadouts = DATA/'SOLAR/loadouts.ini'
    arch = next(s for k,s in sections(SOLAR) if s.get('nickname')=='sphere_generator')
    assert arch['loadout']=='sphere_generator_laser'
    load = next(s for k,s in sections(loadouts) if s.get('nickname')==arch['loadout'])
    assert 'alien_laser, hpfx01' in load['equip']
    rows = [s for k,s in sections(source) if k=='object' and s.get('archetype')=='sphere_generator']
    assert len(rows)==32
    model = DATA/arch['da_archetype']
    material_file = DATA/arch['material_library'][0]
    palette = materials(material_file)
    groups,_,warnings = lod_mesh(model)
    assert not warnings
    fixed = {name.split('/')[-2]:np.frombuffer(n.blob,'<f4').tolist()
             for name,n in mesh.walk(mesh.read_tree(model.read_bytes())[1]) if name.endswith('/Position')}
    assert fixed['HpFx01']==[0,100,0]
    parts = []
    textures = {}
    for g in groups:
        mat = palette[g['material']]
        path = REF/(mat['name']+'.dds')
        if not path.exists():
            path.write_bytes(mat['blob'])
        assert path.read_bytes()==mat['blob']
        textures[mat['name']] = sha(path)
        parts.append(dict(material=mat['name'],faces=g['corners'].tolist()))
    assert len(parts)==7 and len(textures)==4
    report = dict(sources={str(p):sha(p) for p in (source,SOLAR,loadouts,model,material_file)},
                  loadout=load,positions=rows,hp=fixed,textures=textures,groups=parts)
    (REF/'emitter.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(arch['nickname'],len(rows),sum(len(p['faces']) for p in parts),textures.keys())


if __name__=='__main__':
    extract()
