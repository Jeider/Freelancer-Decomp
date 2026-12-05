"""Standalone installed EngBase DLL regression; does not launch the game."""
import json,os,subprocess,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env
GAME=Path('D:/Games/FL_MOD')
OUT=ROOT/'out/ship_design/bw_family/freighter/bw_pir_freighter/lod_revision'
CACHE=ROOT/'out/ship_design/tool_cache/bw_freighter_native'


def main():
    CACHE.mkdir(exist_ok=True)
    compiler,env=compiler_env();env['INCLUDE']=str(ROOT/'src/include')+';'+env['INCLUDE']
    env['LIB']=str(ROOT/'bin')+';'+env['LIB'];env['PATH']=str(GAME/'bin')+';'+env['PATH']
    subprocess.run([str(compiler/'cl.exe'),'/nologo','/std:c++17','/O2','/MD','/EHsc',
        str(ROOT/'tools/procedural_ships/check_bw_freighter_native.cpp'),'/Fecheck.exe',
        '/link','DALib.lib','dacom.lib'],cwd=CACHE,env=env,check=True)
    dll=GAME/'bin/EngBase.dll';ini=CACHE/'dacom.ini'
    ini.write_text('[DACOM]\nIgnoreDACOMEnv = true\nDllPath = '+str(GAME/'bin')+'\\\n'
        '[Libraries]\nReadFile.dll\nx86math.dll\n'+str(dll)+'\n[Engine]\nAnimation\nHardpoint\n')
    report=[]
    for label,path,missing in [('installed',GAME/'DATA/ships/border_world/bw_pir_freighter/bw_pir_freighter.cmp',3),
                              ('fixed',OUT/'bw_pir_freighter_native_fixed.cmp',0),
                              ('silhouette',OUT/'bw_pir_freighter.cmp',0)]:
        result=subprocess.run([str(CACHE/'check.exe'),str(ini),str(path),str(missing)],cwd=CACHE,env=env,
            capture_output=True,timeout=45)
        (OUT/(label+'_native.log')).write_bytes(result.stdout+result.stderr)
        print(label,result.stdout.decode(errors='replace'),result.stderr.decode(errors='replace'))
        result.check_returncode()
        report.append(dict(model=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),expected_missing=missing))
    (OUT/'native_loader_check.json').write_text(json.dumps(dict(dll=str(dll),dll_sha256=hashlib.sha256(dll.read_bytes()).hexdigest(),
        models=report,game_launched=False),indent=2)+'\n')


if __name__=='__main__':main()
