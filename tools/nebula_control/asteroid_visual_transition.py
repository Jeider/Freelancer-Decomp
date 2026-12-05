"""Build/check/install matching asteroid decoration and native shaders, without game launch."""
from pathlib import Path
import argparse,json,os,shutil,subprocess,sys
import asteroid_relief_range as probe

ROOT=probe.ROOT
OUT=ROOT/'out/graphics_settings/nebula_asteroid_mesh/handoff/material_transition/decorations'
BUILD,PROBE=OUT/'build',OUT/'probe'
perf=probe.perf
base=perf.base
GAME=perf.GAME
FILES=('RP9.dll','RP9.pdb','freelancer.exe','freelancer.pdb')
SHADERS=('surface_material.hlsl','asteroid_simple.hlsl','rock_relief.hlsli')
probe.OUT,probe.BUILD,probe.PROBE=OUT,BUILD,PROBE
perf.OUT,perf.BUILD,perf.PROBE=OUT,BUILD,PROBE
probe.hidden.OUT=OUT
base.OUT,base.BUILD=OUT,BUILD
perf.SOURCES+=('src/freelancer/Client/far_rocks.cpp','src/include/dacom_iids.h',
    'src/freelancer/Client/cli_asteroid.cpp','src/freelancer/Client/cli_asteroid.h',
    'src/freelancer/Client/space_scene_obj_draw.cpp',
    'DATA_EXTRA/SHADERS/asteroid_simple.hlsl','DATA_EXTRA/SHADERS/rock_relief.hlsli',
    'tools/nebula_control/asteroid_visual_transition.py','tools/nebula_control/asteroid_decoration_cases.inl')

def build():
    print('Free GiB:',round(shutil.disk_usage(ROOT).free/1024**3,2),flush=True)
    assert shutil.disk_usage(ROOT).free>4*1024**3
    before=probe.hashes()
    shared=perf.shared
    shared.OUT,shared.BUILD,shared.FILES,shared.SOURCES=OUT,BUILD,FILES,perf.SOURCES
    shared.PROJECTS=(('RP9','RP9.dll'),('freelancer','freelancer.exe'))
    shared.main()
    assert before==probe.hashes(),'Sources changed during build'

def check():
    probe.check(False)
    for name in ('gpu.log','comparison.png'):
        shutil.copy2(OUT/name,OUT/('relief_'+name))
    probe.check(False,'asteroid_decoration_cases.inl',gpu_timeout=600)
    checks=perf.read('checks.json')
    deps,count=base.verify_imports(('RP9.dll','freelancer.exe'))
    checks.update(dependencies=deps,imports=count,embedded_bytes=base.verify_resource(BUILD/'bin/freelancer.exe'))
    perf.save('checks.json',checks)

def prepare():
    built=perf.read('build.json');checks=perf.read('checks.json')
    assert built['sources']==checks['sources']==probe.hashes()
    assert checks['passed'] and checks['build']==base.digest(OUT/'build.json')
    for name,h in checks['dependencies'].items():assert base.digest(GAME/'bin'/name)==h,name
    payload={GAME/'bin'/n:BUILD/'bin'/n for n in FILES}
    payload.update({GAME/'DATA_EXTRA/SHADERS'/n:ROOT/'DATA_EXTRA/SHADERS'/n for n in SHADERS})
    for name in FILES:assert base.digest(BUILD/'bin'/name)==built['binaries'][name]
    guards=list((GAME/'bin').glob('*'))+list((GAME/'DATA_EXTRA/SHADERS').glob('*'))
    guards=[p for p in guards if p.is_file() and p not in payload and p.suffix.lower() in ('.exe','.dll','.pdb','.ini','.hlsl','.hlsli')]
    guards.extend(Path(n) for n in checks['assets'])
    files={str(t):dict(source=str(s),before=base.digest(t) if t.exists() else None,after=base.digest(s)) for t,s in payload.items()}
    perf.save('installation.json',dict(installed=False,game_launched=False,files=files,
        guards={str(p):base.digest(p) for p in guards},sources=probe.hashes(),
        checks=base.digest(OUT/'checks.json'),build=base.digest(OUT/'build.json')))
    print(f'Prepared {", ".join(FILES)} and {len(SHADERS)} shader sources; no DATA or cache removal')

def verify():
    plan=perf.read('installation.json');assert plan['installed']
    for n,v in plan['files'].items():assert base.digest(Path(n))==v['after'],n
    for n,h in plan['guards'].items():assert base.digest(Path(n))==h,n
    print('PASS installed hashes and all guarded modules, settings, shaders and assets')

def install(cleanup_root=None):
    base.idle();plan=perf.read('installation.json');assert not plan['installed']
    assert plan['sources']==probe.hashes()
    assert plan['checks']==base.digest(OUT/'checks.json') and plan['build']==base.digest(OUT/'build.json')
    for n,h in plan['guards'].items():assert base.digest(Path(n))==h,n
    allowed={GAME/'bin'/n for n in FILES}|{GAME/'DATA_EXTRA/SHADERS'/n for n in SHADERS}
    old={};new={};written=[]
    for n,v in plan['files'].items():
        path=Path(n);assert path in allowed
        base.safe(path,GAME);source=base.safe(Path(v['source']),ROOT)
        assert base.digest(source)==v['after']
        assert (base.digest(path) if path.exists() else None)==v['before'],n
        old[path]=path.read_bytes() if path.exists() else None
        new[path]=source.read_bytes()
    base.idle()
    try:
        for path,data in new.items():
            written.append(path);path.write_bytes(data)
        for n,v in plan['files'].items():assert base.digest(Path(n))==v['after'],n
    except BaseException:
        for path in reversed(written):
            if old[path] is None:base.safe(path,GAME).unlink(missing_ok=True)
            else:path.write_bytes(old[path])
        raise
    old.clear();new.clear();plan['installed']=True;perf.save('installation.json',plan)
    verify()
    removed=0
    for folder in (BUILD,PROBE):
        pending=[]
        for root,dirs,files in os.walk(base.safe(folder,cleanup_root or OUT),followlinks=False):
            for name in dirs:base.safe(Path(root)/name,folder)
            for name in files:
                path=base.safe(Path(root)/name,folder)
                if path.suffix.lower() not in ('.log','.json','.def','.cpp','.hlsl','.hlsli'):
                    s=path.stat();pending.append((path,s.st_size,s.st_mtime_ns))
        for path,size,mtime in pending:
            s=path.stat();assert (s.st_size,s.st_mtime_ns)==(size,mtime)
            path.unlink();removed+=size
    plan['cleaned_bytes']=removed;perf.save('installation.json',plan)
    print('Cleaned temporary MiB:',round(removed/1024**2,1))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('build','check','prepare','install','verify'))
    action=parser.parse_args().action;probe.hidden.run_hidden(action,__file__);globals()[action]()
