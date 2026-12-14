"""Install checked alpha-mask classification in Shading.dll; never launch the game."""
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/shader_startup'))
import install_animation as base
import install_asteroid_fog as cleanup
OUT=ROOT/'out/graphics_settings/nebula_asteroid_mesh/fog_coverage/alpha'
BUILD=OUT/'build';PLAN=OUT/'install.json'
base.OUT,base.BUILD=OUT,BUILD;cleanup.OUT=OUT
FILES=('Shading.dll','Shading.pdb')
def prepare():
    check=json.loads((OUT/'after.json').read_text())
    assert check['passed'] and check['regression'] and not check['expect_bug']
    for n,h in check['sources'].items():assert base.digest(ROOT/n)==h,n
    assert check['shading']==base.digest(BUILD/'bin/Shading.dll')
    assert check['material_sha256']==base.digest(Path(check['material']))
    dependencies,count=base.verify_imports(('Shading.dll',))
    guards=[base.GAME/n for n in ('freelancer.exe','freelancer.pdb','RP9.dll','Common.dll','Server.dll','nomad_legacy_engine.ini')]
    guards += [base.GAME.parent/'DATA_EXTRA/SHADERS'/n for n in ('surface_material.hlsl','nebula_volume.hlsl','nebula_composite.hlsl','solar_corona.hlsl','solar_rays.hlsl')]
    guards += [base.GAME.parent/'DATA_EXTRA/VOLUMETRIC/volumetric.ini',Path(check['material']),base.GAME.parent/'DATA/SOLAR/DOCKABLE/shipyard_a.3db']
    plan={'installed':False,'game_launched':False,'cache_cleared':False,'sources':check['sources'],
        'checks':base.digest(OUT/'after.json'),'installer':base.digest(Path(__file__)),
        'dependencies':dependencies,'verified_imports':count,'guards':{str(p):base.digest(p) for p in guards if p.exists()},
        'files':{n:{'before':base.digest(base.GAME/n),'after':base.digest(BUILD/'bin'/n)} for n in FILES}}
    PLAN.write_text(json.dumps(plan,indent=2));print(f'Ready: Shading DLL/PDB, {count} verified imports; no renderer/client/shader/config changes')
def apply():
    base.idle();plan=json.loads(PLAN.read_text());assert not plan['installed']
    assert base.digest(Path(__file__))==plan['installer'] and base.digest(OUT/'after.json')==plan['checks']
    for n,h in plan['sources'].items():assert base.digest(ROOT/n)==h,n
    for n,h in plan['guards'].items():assert base.digest(Path(n))==h,n
    for n,h in plan['dependencies'].items():assert base.digest(base.GAME/n)==h,n
    before={};after={};written=[]
    for n in FILES:
        target=base.safe(base.GAME/n,base.GAME);source=base.safe(BUILD/'bin'/n,BUILD)
        assert base.digest(target)==plan['files'][n]['before'] and base.digest(source)==plan['files'][n]['after']
        before[target]=target.read_bytes();after[target]=source.read_bytes()
    try:
        for p,data in after.items():written.append(p);p.write_bytes(data)
        for p,data in after.items():assert p.read_bytes()==data,p
        for n,h in plan['guards'].items():assert base.digest(Path(n))==h,n
    except BaseException:
        for p in reversed(written):p.write_bytes(before[p])
        raise
    before.clear();after.clear();plan['installed']=True;PLAN.write_text(json.dumps(plan,indent=2))
    plan['removed_bytes']=base.cleanup()+cleanup.cleanup_probes();PLAN.write_text(json.dumps(plan,indent=2))
    print(f"Installed/hash-verified alpha mask fix; cleaned {plan['removed_bytes']/1024**2:.1f} MiB; game not launched")
if __name__=='__main__':apply() if '--apply' in sys.argv else prepare()
