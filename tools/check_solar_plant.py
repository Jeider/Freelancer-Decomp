"""Use the project's standalone CMP, animation and IVP checks on the offline pair."""
import json
import io
from PIL import Image
import subprocess
import sys
from pathlib import Path
import numpy as np
from solar_plant_export import ROOT,DATA,CMP,SUR,OUT,sha,read_cmp,full,save,mesh,ATLAS

sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env


def main(CMP=CMP, SUR=SUR, OUT=OUT):
    report = json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
    cache = ROOT/'out/stations/tool_cache/solar_native'
    if '--cargo' in sys.argv:
        cache = cache/'cargo'
        OUT = OUT/'cargo'
        cargo = json.loads((OUT/'model.json').read_text())
        assert cargo['source_sha256']==report['cmp_sha256']
        CMP = OUT/CMP.name
        if not CMP.exists():
            CMP = DATA/'SOLAR/DOCKABLE'/CMP.name
        SUR = CMP.with_suffix('.sur')
        assert sha(CMP)==cargo['sha256'] and sha(SUR)==cargo['sur_sha256']
        for name, point in cargo['points'].items():
            report['points'].append(dict(name=name,owner='Root',pos=point['position'],orientation=point['orientation']))
    else:
        assert sha(CMP)==report['cmp_sha256'] and sha(SUR)==report['sur']['sha256']
    cache.mkdir(parents=True,exist_ok=True)
    compiler,env = compiler_env()
    env['INCLUDE'] = str(ROOT/'src/include')+';'+env['INCLUDE']
    env['LIB'] = str(ROOT/'bin')+';'+env['LIB']
    env['PATH'] = str(DATA.parent/'bin')+';'+env['PATH']
    ini = cache/'dacom.ini'
    ini.write_text('[DACOM]\nIgnoreDACOMEnv = true\nDllPath = '+str(DATA.parent/'bin')+'\\\n'
                   '[Libraries]\nReadFile.dll\nx86math.dll\n'+str(DATA.parent/'bin/EngBase.dll')+'\n'
                   +str(DATA.parent/'bin/RendComp.dll')+'\n[Engine]\nAnimation\nHardpoint\nVMeshWire\n')
    def run(args,log):
        result = subprocess.run(args,cwd=cache,env=env,capture_output=True,timeout=60)
        log.write_bytes(result.stdout+result.stderr)
        if result.returncode:
            print((result.stdout+result.stderr).decode(errors='replace')[-700:])
            result.check_returncode()
        return result.stdout.decode(errors='replace')
    for test,source in [('poses',ROOT/'tools/check_solar_plant.cpp'),
                        ('components',ROOT/'tools/procedural_ships/check_depot_terminal_native.cpp')]:
        run([compiler/'cl.exe','/nologo','/std:c++17','/O2','/MD','/EHsc',source,
             '/Fe'+test+'.exe','/link','DALib.lib','dacom.lib'],cache/(test+'.log'))
    levels,joints,flat,owners = read_cmp(CMP)
    tr = full.matrices(joints)
    rows = [str(len(owners))]
    for n in owners:
        rows.append(n+' '+' '.join(map(str,tr[n.lower()][1])))
    hp = [h for h in report['points'] if h['owner']=='Root']
    rows.append(str(len(hp)))
    for h in hp:
        rows.append(h['name']+' '+' '.join(map(str,h['pos']+np.ravel(h['orientation']).tolist())))
    wire = [n+' '+str(p['wire']['edges']) for n,p in report['resource_mapping'].items() if 'wire' in p]
    rows.extend([str(len(wire)),*wire])
    (cache/'expected.txt').write_text('\n'.join(rows)+'\n')
    run([cache/'components.exe',ini,CMP,cache/'expected.txt'],OUT/'cmp_native.log')
    run([ROOT/'src/obj/train_sur_check/check.exe',SUR],OUT/'sur_native.log')
    data = run([cache/'poses.exe',ini,CMP],cache/'poses.txt')
    channels = full.channels(flat,joints)
    errors = {}
    for line in data.splitlines():
        if line.startswith('SCRIPT '):
            name = line[7:].lower()
            result = errors[name] = dict(samples=0,position=0.,rotation=0.)
            tracks = [c for c in channels if c['script']==name]
            frames = [full.matrices(joints,{c['child']:c['values'][i] for c in tracks})
                      for i in range(tracks[0]['count'])]
        if line.startswith('POSE '):
            _,index,part,*values = line.split()
            r,p = frames[int(index)][part.lower()]
            v = np.array(values,float)
            result['samples'] += 1
            result['position'] = max(result['position'],float(abs(p-v[:3]).max()))
            result['rotation'] = max(result['rotation'],float(abs(r-v[3:].reshape(3,3)).max()))
    print(errors)
    assert sum(e['samples'] for e in errors.values())==320*len(owners)
    assert all(e['position']<.002 and e['rotation']<.001 for e in errors.values())
    save(OUT/'native.json',dict(cmp_sha256=sha(CMP),sur_sha256=sha(SUR),parts=len(owners),
        root_hardpoints=len(hp),wire=wire,playback=errors,game_launched=False))
    from solar_plant_collision import read_hulls
    hulls = read_hulls(SUR,owners)
    cells = {name:[h.points[h.simplices] for h in hs] for name,hs in hulls.items()}
    save(cache/'review.json',dict(cmp_sha256=sha(CMP),sur_sha256=sha(SUR),lods=levels[1:],sur=cells))
    for field,item in report['materials'][str(ATLAS)]['maps'].items():
        _,nodes = mesh.read_tree(Path(item['library']).read_bytes())
        key = '/texture library/'+item['texture']+'/mips'
        blob = next(n.blob for p,n in mesh.walk(nodes) if p.lower().endswith(key))
        Image.open(io.BytesIO(blob)).save(cache/(field+'.png'))


if __name__=='__main__':
    main()
