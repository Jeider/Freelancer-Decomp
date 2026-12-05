"""Run standalone EngBase and Common/IVP loaders on the staged terminal only."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env
from depot_terminal_dt16_cmp import OUT
GAME=Path('D:/Games/FL_MOD')
CACHE=ROOT/'out/ship_design/tool_cache/depot_terminal_native'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    out=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else OUT
    CACHE.mkdir(parents=True,exist_ok=True)
    compiler,env=compiler_env()
    env['INCLUDE']=str(ROOT/'src/include')+';'+env['INCLUDE']
    env['LIB']=str(ROOT/'bin')+';'+env['LIB']
    env['PATH']=str(GAME/'bin')+';'+env['PATH']
    manifest=json.loads((out/'manifest.json').read_text('utf8'))
    data=json.loads(Path(manifest.get('geometry',out/'geometry.json')).read_text('utf8'))
    cmp_path=Path(manifest['cmp'])
    sur_path=Path(manifest['sur']['path'])
    expected=[str(len(manifest['parts']))]
    for row in manifest['parts']:
        expected.append(row['name']+' '+' '.join(map(str,manifest['resource_mapping'][row['name']]['origin'])))
    expected.append(str(len(data['hardpoints'])))
    for hp in data['hardpoints']:
        expected.append(hp['name']+' '+' '.join(map(str,hp['position']+[v for r in hp['orientation'] for v in r])))
    wires=manifest.get('wire',{}).get('edges',{})
    expected.append(str(len(wires)))
    expected.extend(name+' '+str(edges) for name,edges in wires.items())
    poses=CACHE/'expected.txt';poses.write_text('\n'.join(expected)+'\n')
    ini=CACHE/'dacom.ini'
    ini.write_text('[DACOM]\nIgnoreDACOMEnv = true\nDllPath = '+str(GAME/'bin')+'\\\n'
        '[Libraries]\nReadFile.dll\nx86math.dll\n'+str(GAME/'bin/EngBase.dll')+'\n'
        +(str(GAME/'bin/RendComp.dll')+'\n' if wires else '')
        +'[Engine]\nAnimation\nHardpoint\n'+('VMeshWire\n' if wires else ''))
    compiled=subprocess.run([str(compiler/'cl.exe'),'/nologo','/std:c++17','/O2','/MD','/EHsc',
        str(ROOT/'tools/procedural_ships/check_depot_terminal_native.cpp'),'/Fecheck.exe',
        '/link','DALib.lib','dacom.lib'],cwd=CACHE,env=env,capture_output=True)
    (CACHE/'compile.log').write_bytes(compiled.stdout+compiled.stderr);compiled.check_returncode()
    checks=[('cmp',[str(CACHE/'check.exe'),str(ini),str(cmp_path),str(poses)]
        +(['docks',str(manifest.get('dock_travel',13))] if manifest.get('animation') else [])),
        ('sur',[str(ROOT/'src/obj/train_sur_check/check.exe'),str(sur_path)])]
    for name,args in checks:
        result=subprocess.run(args,cwd=CACHE,env=env,capture_output=True,timeout=45)
        (out/(name+'_native.log')).write_bytes(result.stdout+result.stderr)
        print(result.stdout.decode(errors='replace'),result.stderr.decode(errors='replace'),flush=True)
        result.check_returncode()
    report=dict(cmp_sha256=sha(cmp_path),sur_sha256=sha(sur_path),
        dlls={name:dict(path=str(GAME/'bin'/name),sha256=sha(GAME/'bin'/name)) for name in
              (('EngBase.dll','Common.dll','ReadFile.dll','RendComp.dll') if wires else ('EngBase.dll','Common.dll','ReadFile.dll'))},
        part_count=len(manifest['parts']),hardpoints=len(data['hardpoints']),receivers=12,
        dock_animations_checked=manifest.get('animation',False),native_wire_edges=wires,game_launched=False,installed=False)
    (out/'native_loader_check.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
