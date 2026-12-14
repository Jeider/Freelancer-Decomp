"""Install verified Ku Tagaki multi-field support; preserve DATA, RP9 and shaders."""
import argparse
import json
import os
from pathlib import Path
import sys
import check_asteroid_fields as check
from build_asteroid_fields import FILES

ROOT,OUT=check.ROOT,check.OUT
BUILD=OUT/'build';PLAN=OUT/'installation.json'
sys.path.insert(0,str(ROOT/'tools/shader_startup'))
import install_animation as base
base.OUT,base.BUILD=OUT,BUILD
GAME=base.GAME.parent

def matches(records,root=Path()):
    for name,expected in records.items():assert base.digest(root/name)==expected,name

def prepare():
    if PLAN.exists():assert not json.loads(PLAN.read_text())['installed'],'Already installed'
    checks=json.loads((OUT/'checks.json').read_text());build=json.loads((OUT/'build.json').read_text())
    data=json.loads((OUT/'data.json').read_text())
    assert checks['passed'] and data['passed'] and len(data['fields'])==13
    assert checks['sources']==build['sources']
    matches(checks['sources'],ROOT);matches(data['assets']);matches(build['binaries'],BUILD/'bin')
    for name,record in build['exports'].items():assert base.digest(base.GAME/name)==record['before'],name
    assert data['script']==base.digest(ROOT/'tools/nebula_control/audit_asteroid_fields.py')
    dependencies,count=base.verify_imports(('Server.dll','freelancer.exe'))
    resource=base.verify_resource(BUILD/'bin/freelancer.exe')
    guards=[base.GAME/name for name in ('RP9.dll','RP9.pdb','Common.dll','Shading.dll','Content.dll','nomad_legacy_engine.ini')]
    guards += list((GAME/'DATA_EXTRA/SHADERS').glob('*.hlsl'))
    guards += [GAME/'DATA_EXTRA/VOLUMETRIC/volumetric.ini']
    native=json.loads((OUT.parents[1]/'lod/native/om15_trial/installation.json').read_text())
    guards += [GAME/'DATA'/name for name in native['files']]
    guarded={str(p):base.digest(p) for p in guards};guarded.update(data['assets'])
    plan={'installed':False,'game_launched':False,'data_changed':False,'cache_cleared':False,
          'checks':{name:base.digest(OUT/name) for name in ('checks.json','build.json','data.json')},
          'installer':base.digest(Path(__file__)),'sources':checks['sources'],
          'helpers':{str(Path(base.__file__)):base.digest(Path(base.__file__)),
                     str(ROOT/'tools/nebula_control/audit_asteroid_fields.py'):data['script']},
          'dependencies':dependencies,'verified_imports':count,'embedded_bytes':resource,'guards':guarded,
          'files':{name:{'before':base.digest(base.GAME/name),'after':build['binaries'][name]} for name in FILES}}
    PLAN.write_text(json.dumps(plan,indent=2))
    print(f'Ready: client/Server and current symbols; {count} verified imports; 13 Ku Tagaki fields; DATA/RP9/shaders preserved')

def verify(plan):
    assert plan['installed']
    for name,record in plan['files'].items():assert base.digest(base.GAME/name)==record['after'],name
    matches(plan['guards']);base.verify_resource(base.GAME/'freelancer.exe')

def cleanup_probes():
    pending=[]
    for folder in (OUT/'probe',OUT/'client_probe'):
        for directory,children,files in os.walk(base.safe(folder,OUT),followlinks=False):
            for child in children:base.safe(Path(directory)/child,folder)
            for name in files:
                p=base.safe(Path(directory)/name,folder)
                if p.suffix.lower() in ('.exe','.obj','.pdb','.lib','.exp','.cpp','.inl'):
                    pending.append((p,p.stat()))
    total=0
    for p,old in pending:
        now=p.stat();assert (now.st_size,now.st_mtime_ns)==(old.st_size,old.st_mtime_ns),p
        p.unlink();total+=old.st_size
    return total

def apply():
    base.idle();plan=json.loads(PLAN.read_text());assert not plan['installed']
    assert base.digest(Path(__file__))==plan['installer']
    matches(plan['checks'],OUT);matches(plan['sources'],ROOT);matches(plan['helpers'])
    matches(plan['guards']);matches(plan['dependencies'],base.GAME)
    before={};after={};written=[]
    for name in FILES:
        target=base.safe(base.GAME/name,base.GAME);source=base.safe(BUILD/'bin'/name,BUILD)
        assert base.digest(target)==plan['files'][name]['before'] and base.digest(source)==plan['files'][name]['after']
        before[target]=target.read_bytes();after[target]=source.read_bytes()
    base.idle()
    try:
        for path,data in after.items():written.append(path);path.write_bytes(data)
        plan['installed']=True;verify(plan)
    except BaseException:
        for path in reversed(written):path.write_bytes(before[path])
        raise
    before.clear();after.clear();PLAN.write_text(json.dumps(plan,indent=2))
    plan['cleaned_bytes']=base.cleanup()+cleanup_probes();PLAN.write_text(json.dumps(plan,indent=2))
    print(f'Installed/hash-verified; cleaned {plan["cleaned_bytes"]/1024**2:.1f} MiB; no DATA/shader/cache changes or game launch')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--apply',action='store_true');mode.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify(json.loads(PLAN.read_text()));print('PASS installed client/Server, symbols, animation and preserved files')
    elif args.apply:apply()
    else:prepare()
