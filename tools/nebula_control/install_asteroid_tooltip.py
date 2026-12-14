"""Install only the client tooltip fix and matching symbols; never start the game."""
from pathlib import Path
import json, sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/shader_startup'))
import install_animation as base
OUT=ROOT/'out/graphics_settings/nebula_asteroid_mesh/handoff/tooltip'
BUILD=OUT/'build';PLAN=OUT/'install.json'
base.OUT,base.BUILD=OUT,BUILD
FILES=('freelancer.exe','freelancer.pdb')
SOURCES=('src/freelancer/Client/hud_targetable_objects.cpp','src/include/common_server_asteroid.h')

def prepare():
    dependencies,count=base.verify_imports(('freelancer.exe',))
    guards={n:base.digest(base.GAME/n) for n in ('Server.dll','Common.dll','RP9.dll','nomad_legacy_engine.ini')}
    plan={'installed':False,'game_launched':False,'cache_cleared':False,
        'sources':{n:base.digest(ROOT/n) for n in SOURCES},'dependencies':dependencies,'guards':guards,
        'verified_imports':count,'embedded_animation_bytes':base.verify_resource(BUILD/'bin/freelancer.exe'),
        'files':{n:{'before':base.digest(base.GAME/n),'after':base.digest(BUILD/'bin'/n)} for n in FILES},
        'installer':base.digest(Path(__file__))}
    PLAN.write_text(json.dumps(plan,indent=2))
    print(f'Ready: client + PDB; {count} imports verified; no DATA/config/shader changes')

def apply():
    base.idle();plan=json.loads(PLAN.read_text());assert not plan['installed']
    assert base.digest(Path(__file__))==plan['installer']
    for n,h in plan['sources'].items():assert base.digest(ROOT/n)==h,n
    for n,h in {**plan['dependencies'],**plan['guards']}.items():assert base.digest(base.GAME/n)==h,n
    before={};after={}
    for n in FILES:
        p=base.safe(base.GAME/n,base.GAME);src=base.safe(BUILD/'bin'/n,BUILD)
        assert base.digest(p)==plan['files'][n]['before'] and base.digest(src)==plan['files'][n]['after'],n
        before[p]=p.read_bytes();after[p]=src.read_bytes()
    written=[]
    try:
        for p,data in after.items():written.append(p);p.write_bytes(data)
        for p,data in after.items():assert p.read_bytes()==data,p
        for n,h in plan['guards'].items():assert base.digest(base.GAME/n)==h,n
        base.verify_resource(base.GAME/'freelancer.exe')
    except BaseException:
        for p in reversed(written):p.write_bytes(before[p])
        raise
    before.clear();after.clear();plan['installed']=True;PLAN.write_text(json.dumps(plan,indent=2))
    plan['removed_bytes']=base.cleanup();PLAN.write_text(json.dumps(plan,indent=2))
    print(f"Installed and hash-verified tooltip fix; cleaned {plan['removed_bytes']/1024**2:.1f} MiB; game not launched")

if __name__=='__main__':apply() if '--apply' in sys.argv else prepare()
