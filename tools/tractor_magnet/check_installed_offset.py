"""Read-only native check of the installed tractor configuration; never launches the game."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/tractor_magnet/offset'
GAME=Path('D:/Games/FL_MOD')
sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    compiler,env=compiler_env();env['PATH']=str(GAME/'bin')+';'+env['PATH']
    source=Path(__file__).with_suffix('.cpp')
    ini=GAME/'DATA/EQUIPMENT/misc_equip.ini'
    inputs=[source,ini,GAME/'bin/Common.dll',Path(__file__)]
    before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    with tempfile.TemporaryDirectory(prefix='native_',dir=OUT) as temp:
        work=Path(temp)
        (work/'check_dacom.ini').write_text('[DACOM]\nIgnoreDACOMEnv = true\nDllPath = '+str(GAME/'bin')+'\\\n[Libraries]\nReadFile.dll\nx86math.dll\nEngBase.dll\nsystem.dll\n[System]\n[Engine]\nHardpoint\nAnimation\n')
        command=[str(compiler/'cl.exe'),'/nologo','/std:c++17','/EHsc','/MD','/O2',
            '/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS','/I'+str(ROOT/'src/include'),
            str(source),'/Fe:check.exe','/link','/LIBPATH:'+str(ROOT/'bin'),'Common.lib','DALib.lib','dacom.lib']
        for name,args in [('compile',command),('runtime',[str(work/'check.exe'),str(GAME/'DATA'),str(ini)])]:
            result=subprocess.run(args,cwd=work,env=env,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
            (OUT/(name+'.log')).write_bytes(result.stdout+result.stderr)
            print((result.stdout+result.stderr).decode(errors='replace'),flush=True)
            result.check_returncode()
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in before.items()),'Inputs changed'
    (OUT/'native_checked.json').write_text(json.dumps(dict(status='passed',inputs=before),indent=2)+'\n')

if __name__=='__main__':main()
