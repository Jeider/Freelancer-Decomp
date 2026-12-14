"""Install only the verified RP9 atmosphere identity fix, after the game closes."""
from pathlib import Path
import json, os, sys
import check_atmosphere_stability as check

ROOT,OUT,BUILD,base=check.ROOT,check.OUT,check.BUILD,check.base
GAME=Path('D:/Games/FL_MOD');PLAN=OUT/'install.json'
base.OUT,base.BUILD=OUT,BUILD
FILES=('RP9.dll','RP9.pdb')

def validate_check():
    report=json.loads((OUT/'after.json').read_text())
    assert report['passed'] and not report['baseline_bug_expected']
    assert report['sources']==check.hashes(),'Sources changed after GPU check'
    assert base.digest(OUT/'after.log')==report['log_sha256']
    for name,h in report['objects'].items():assert base.digest(OUT/name)==h,name
    before=json.loads((OUT/'before.json').read_text())
    assert before['passed'] and before['baseline_bug_expected']
    assert base.digest(OUT/'before.log')==before['log_sha256']
    original=json.loads((check.shared.OUT/'checks.json').read_text())
    for name in ('src/RP9/RP9Ex.cpp','src/RP9/RP9Ex.h'):
        assert before['sources'][name]==original['sources'][name],name
    return report

def prepare():
    report=validate_check();deps,count=base.verify_imports(('RP9.dll',))
    files={GAME/'bin'/n:BUILD/'bin'/n for n in FILES}
    guards={str(GAME/n):base.digest(GAME/n) for n in (
        'bin/Common.dll','bin/freelancer.exe','bin/freelancer.pdb','bin/nomad_legacy_engine.ini',
        'bin/Shading.dll','bin/Server.dll','bin/Content.dll',
        'DATA_EXTRA/SHADERS/planet_atmosphere.hlsl','DATA_EXTRA/SHADERS/tradelane_corridor.hlsl',
        'DATA_EXTRA/SHADERS/surface_material.hlsl','DATA_EXTRA/SHADERS/nebula_volume.hlsl')}
    plan={'installed':False,'game_launched':False,'shader_cache_changed':False,
        'verified_imports':count,'dependencies':deps,'guards':guards,
        'check_sha256':base.digest(OUT/'after.json'),'installer_sha256':base.digest(Path(__file__)),
        'files':{str(p):{'source':str(s),'before':base.digest(p),'after':base.digest(s)} for p,s in files.items()}}
    PLAN.write_text(json.dumps(plan,indent=2));print(f'Ready: RP9 and symbols only, {count} imports resolved; no game changes')

def apply():
    base.idle();plan=json.loads(PLAN.read_text());assert not plan['installed']
    assert base.digest(Path(__file__))==plan['installer_sha256']
    assert base.digest(OUT/'after.json')==plan['check_sha256'];validate_check()
    for name,h in plan['dependencies'].items():assert base.digest(GAME/'bin'/name)==h,name
    for name,h in plan['guards'].items():assert base.digest(Path(name))==h,name
    cleanup=[]
    for directory in (BUILD,OUT/'probe'):
        for folder,dirs,names in os.walk(base.safe(directory,OUT),followlinks=False):
            for name in dirs:base.safe(Path(folder)/name,directory)
            for name in names:
                p=base.safe(Path(folder)/name,directory)
                remove=p.suffix.lower() not in ('.log','.json','.def') if directory==BUILD else p.suffix.lower() in (
                    '.dll','.exe','.pdb','.obj','.ilk','.lib','.exp','.bin','.iobj','.ipdb','.pch')
                if remove:
                    s=p.stat();cleanup.append((p,s.st_size,s.st_mtime_ns))
    before={};after={}
    for name,item in plan['files'].items():
        p=base.safe(Path(name),GAME/'bin');src=base.safe(Path(item['source']),BUILD)
        assert p.name in FILES and base.digest(p)==item['before'] and base.digest(src)==item['after'],p
        before[p]=p.read_bytes();after[p]=src.read_bytes()
    base.idle();written=[]
    try:
        for p,data in after.items():
            with p.open('wb') as f:written.append(p);f.write(data)
        for name,item in plan['files'].items():assert base.digest(Path(name))==item['after'],name
        for name,h in plan['guards'].items():assert base.digest(Path(name))==h,name
    except BaseException:
        for p in reversed(written):p.write_bytes(before[p])
        raise
    before.clear();after.clear();plan['installed']=True;PLAN.write_text(json.dumps(plan,indent=2))
    removed=0
    for p,size,mtime in cleanup:
        base.safe(p,OUT);s=p.stat();assert (s.st_size,s.st_mtime_ns)==(size,mtime),p
        p.unlink();removed+=size
    plan['cleaned_bytes']=removed;PLAN.write_text(json.dumps(plan,indent=2))
    print(f'Installed and hash-verified RP9; cleaned {removed/1024**2:.1f} MiB. Game not launched.')

if __name__=='__main__':apply() if '--apply' in sys.argv else prepare()
