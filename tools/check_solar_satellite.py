"""Run offline native component and IVP checks for the SA03 prototypes."""
import json
import subprocess
import sys
import numpy as np
from solar_satellite_export import ROOT,DATA,CACHE,ASSETS,OUT,sha

sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env


def main():
    report = json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
    cache = CACHE/'native'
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
    run([compiler/'cl.exe','/nologo','/std:c++17','/O2','/MD','/EHsc',ROOT/'tools/check_solar_satellite.cpp',
         '/Fetest.exe','/link','DALib.lib','dacom.lib'],cache/'compile.log')
    results = []
    for name,file in report['files'].items():
        path = ASSETS/name
        assert sha(path)==file['sha256']
        results.append(name+' '+sha(path))
        if path.suffix=='.sur':
            args = [ROOT/'src/obj/train_sur_check/check.exe',path]
        else:
            owners = {v['owner']:k for k,v in file['parts'].items()}
            points = [p for p in report['points'] if p['owner'] in owners]
            rows = [f'{len(points)} {len(owners)}']
            for p in points:
                numbers = [*p['pos'],*np.ravel(p['orientation'])]
                rows.append(owners[p['owner']]+' '+p['name']+' '+' '.join(map(str,numbers)))
            expected = cache/'points.txt'
            expected.write_text('\n'.join(rows)+'\n')
            args = [cache/'test.exe',ini,path,expected]
        data = run(args,cache/(name+'.log'))
        results.append(data)
        print(name,data.strip().splitlines()[-1])
    (OUT/'native.log').write_text('\n'.join(results),encoding='utf8')


if __name__=='__main__':
    main()
