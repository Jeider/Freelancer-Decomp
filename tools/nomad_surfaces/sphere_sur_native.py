"""Standalone Common/IVP readback. The game and server are never started."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env
from sphere_sur import DATA, OUT, sha


def native_check(paths,log):
    compiler,env = compiler_env()
    bin_dir = DATA.parent/'bin'
    env['PATH'] = str(bin_dir)+';'+env['PATH']
    env['LIB'] = str(ROOT/'bin')+';'+env['LIB']
    env['INCLUDE'] = str(ROOT/'src/include')+';'+str(ROOT/'src/Common')+';'+env['INCLUDE']
    assert OUT.resolve()==OUT
    with tempfile.TemporaryDirectory(dir=OUT,prefix='native_') as temp:
        dest = Path(temp)
        exe = dest/'check.exe'
        (dest/'check_dacom.ini').write_text(
            '[DACOM]\nIgnoreDACOMEnv = true\nDllPath = '+str(bin_dir)+'\\\n'
            '[Libraries]\nReadFile.dll\nx86math.dll\nEngBase.dll\nsystem.dll\n'
            '[System]\n[Engine]\nHardpoint\nAnimation\n')
        cmd = [str(compiler/'cl.exe'),'/nologo','/std:c++17','/O2','/MD','/EHsc',
               '/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS',str(ROOT/'tools/train_sur/check.cpp'),
               '/Fe:'+str(exe),'/Fo:'+str(dest/'check.obj'),'/link','Common.lib','DALib.lib','dacom.lib']
        subprocess.run(cmd,cwd=dest,env=env,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        result = subprocess.run([str(exe),'--allow-sheets',*map(str,paths)],cwd=dest,env=env,
                                capture_output=True,timeout=120,creationflags=subprocess.CREATE_NO_WINDOW)
        output = result.stdout+result.stderr
        (OUT/log).write_bytes(output)
        if result.returncode:
            print(output[-750:].decode(errors='replace'))
            result.check_returncode()
        assert output.count(b'Loaded ')==len(paths)
        return dict(models=len(paths),parts=output.count(b'PASS '),common=sha(bin_dir/'Common.dll'),log=sha(OUT/log))
