"""Read-only Ku Tagaki field/model audit; no DATA generation or installation."""
import json
from pathlib import Path
from check_asteroid_handoff_gpu import sections
from check_asteroid_mesh import leaves,triangles
from build_asteroid_lods import fnv
from check_asteroid_fields import ROOT,OUT,digest

DATA=Path('D:/Games/FL_MOD/DATA')
def main():
    system=DATA/'UNIVERSE/SYSTEMS_MOD/KU_TAGAKI/ku_tgk.ini'
    arches=lambda path:{dict(v)['nickname'].lower():v for n,v in sections(path) if 'nickname' in dict(v)}
    dyn_path,solar_path=DATA/'SOLAR/dasteroidarch.ini',DATA/'SOLAR/solararch.ini'
    ds,ss=arches(dyn_path),arches(solar_path)
    raw=sections(system);zones=arches(system)
    assets={str(p):digest(p) for p in (system,dyn_path,solar_path)}
    geometry=json.loads((OUT.parents[1]/'lod/decor/geometry.json').read_text())['models']
    models={};fields=[]
    for kind,items in raw:
        if kind!='asteroids':continue
        field=dict(items);path=DATA/field['file'];assets[str(path)]=digest(path)
        assert field['zone'].lower() in zones
        contents=sections(path);parsed={n:dict(v) for n,v in contents}
        assert 'band' in parsed and parsed['farrocks']['type']=='mesh'
        dynamic=[dict(v) for n,v in contents if n=='dynamicasteroids']
        physical=[dict(v) for n,v in contents if n=='serverdynamicasteroids']
        assert len(dynamic)==len(physical)==3
        assert all(int(v['count'])==0 for v in dynamic)
        matching=[]
        for decor,body in zip(dynamic,physical):
            d,s=ds[decor['asteroid']],ss[body['asteroid']]
            dm,sm=dict(d),dict(s);rel=dm['da_archetype'].replace('\\','/').lower()
            assert rel==sm['da_archetype'].replace('\\','/').lower()
            assert sm['type']=='SERVER_ASTEROID'
            assert [v.lower() for k,v in d if k=='material_library']==[v.lower() for k,v in s if k=='material_library']
            if rel not in models:
                model=DATA/rel;assets[str(model)]=digest(model)
                nodes=leaves(model.read_bytes())[1]
                blob=next(b for name,_,b in nodes if name.lower().endswith('/vmeshdata'))
                _,_,groups=triangles(blob);assert len(groups)==1
                fingerprint=hex(fnv(b''.join(groups[0])));record=geometry[rel]
                assert fingerprint==record['fingerprint']
                levels=record.get('levels') or geometry[record['shared_with']]['levels']
                models[rel]={'fingerprint':fingerprint,'levels':len(levels),'vertices':[l['vertices'] for l in levels]}
                for key,value in d:
                    if key=='material_library':assets[str(DATA/value)]=digest(DATA/value)
                sur=model.with_suffix('.sur');assets[str(sur)]=digest(sur)
            matching.append({'decor':decor['asteroid'],'physical':body['asteroid'],'model':rel})
        exclusions=[v for n,vs in contents if n=='exclusion zones' for k,v in vs if k=='exclusion']
        assert all(v.lower() in zones for v in exclusions)
        fields.append({'zone':field['zone'],'file':str(path),'models':matching,'exclusions':exclusions,
                       'far':parsed['farrocks']})
    assert len(fields)==13 and len({f['zone'] for f in fields})==13 and len(models)==3
    report={'passed':True,'data_changed':False,'fields':fields,'models':models,'assets':assets,
            'script':digest(Path(__file__))}
    (OUT/'data.json').write_text(json.dumps(report,indent=2))
    print('PASS 13 fields: Band, distinct zones, matching decorative/physical models and materials, zero legacy dynamic counts, valid exclusions, embedded LOD fingerprints')
    print(json.dumps(models,indent=2))
if __name__=='__main__':main()
