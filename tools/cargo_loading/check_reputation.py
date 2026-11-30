"""Run real Content reputation functions with a small in-memory world fixture."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/cargo_loading/miner_cargo/reputation'
BUILD=ROOT/'out/cargo_loading/build/bin'
GAME=Path('D:/Games/FL_MOD/bin')
sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    OUT.mkdir(parents=True,exist_ok=True)
    compiler,env=compiler_env()
    env['PATH']=str(BUILD)+';'+str(GAME)+';'+env['PATH']
    fixture=OUT/'empathy.ini'
    fixture.write_text('[RepChangeEffects]\ngroup = owner\nevent = cargo_pod_destruction, -0.1\n'
                       'empathy_rate = ally, 0.5\nempathy_rate = enemy, -0.25\n',encoding='ascii')
    sources=[ROOT/'tools/cargo_loading/test_reputation.cpp',ROOT/'src/Content/CombatReputation.cpp',
             ROOT/'src/Content/FactionProps.cpp']
    objects=[]
    for source in sources:
        obj=OUT/(source.stem+'.obj');objects.append(obj)
        cmd=[str(compiler/'cl.exe'),'/nologo','/std:c++17','/EHsc','/MD','/O2','/GL','/Gy','/Gw','/c',
             '/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS','/DWIN32',
             '/I'+str(ROOT/'src/include'),'/I'+str(ROOT/'src/Content'),
             '/FI'+str(ROOT/'tools/cargo_loading/reputation_fixture.h'),str(source),'/Fo:'+str(obj)]
        result=subprocess.run(cmd,cwd=OUT,env=env,capture_output=True)
        (OUT/(source.stem+'.log')).write_bytes(result.stdout+result.stderr)
        if result.returncode:
            print((result.stdout+result.stderr).decode(errors='replace'));result.check_returncode()
    exe=BUILD/'cargo_reputation_check.exe'
    link=[str(compiler/'link.exe'),'/nologo','/LTCG','/OPT:REF','/OUT:'+str(exe),*map(str,objects),
          '/LIBPATH:'+str(BUILD),'/LIBPATH:'+str(ROOT/'bin'),'Common.lib','DALib.lib','dacom.lib']
    for phase,cmd in [('link',link),('run',[str(exe),str(fixture)])]:
        result=subprocess.run(cmd,cwd=OUT,env=env,capture_output=True,timeout=60)
        (OUT/(phase+'.log')).write_bytes(result.stdout+result.stderr)
        print((result.stdout+result.stderr).decode(errors='replace'),flush=True)
        result.check_returncode()
    inputs=[*sources,Path(__file__),ROOT/'tools/cargo_loading/reputation_fixture.h',BUILD/'Common.dll']
    (OUT/'checked.json').write_text(json.dumps(dict(status='passed',inputs={
        str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}),indent=2),encoding='utf-8')


if __name__=='__main__':main()
