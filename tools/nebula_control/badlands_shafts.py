"""Native fog-sun selection and real D3D9 silhouette shafts; no game process."""
import json
from pathlib import Path
import badlands as task

OUT = task.OUT/'shafts'


def check():
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'checks.json').write_text('{"passed":false}')
    source = (task.ROOT/'src/freelancer/Client/star_sphere.cpp').read_text(encoding='utf-8-sig')
    baseline = (task.OUT/'scatter/star_sphere.cpp').read_text(encoding='utf-8-sig')
    preserved = ('void StarSpherePreparePlanetHalos(', 'void StarGlowDrawBillboard(',
                 'float SolarNebulaThrough(', 'float SolarVisualImmersion(')
    for signature in preserved:
        assert task.function(source,signature)==task.function(baseline,signature),signature
    assert 'DrawNebulaSunScatter' not in source
    assert 'Shafts,Sphere->StarGlow->InnerColor' in source
    assert 'Sphere->DrawBillboard(Cam, Strength * NebulaVolume::SunHaloOpacity(), Size)' in source
    nebula = (task.ROOT/'src/freelancer/Client/nebula_volume.cpp').read_text(encoding='utf-8-sig')
    assert 'SunScatter' not in nebula
    (OUT/'shaft_selection.inl').write_text(task.function(nebula,'float NebulaVolume::SunShaftStrength(')+
                                        task.function(nebula,'float NebulaVolume::SunHaloOpacity('))
    (OUT/'object_visibility.inl').write_text(task.function(nebula,'FRPExTexture* NebulaVolume::ObjectFadeVisibility('))
    compiler,env = task.base.compiler_env()
    env['INCLUDE'] += ';C:/DXSDK_Jun10/Include'
    common = [compiler/'cl.exe','/nologo','/EHsc','/MT','/O2','/std:c++17','/DNOMINMAX',
              '/D_CRT_SECURE_NO_WARNINGS','/I'+str(OUT),'/I'+str(task.ROOT/'src/freelancer/Client'),
              '/I'+str(task.ROOT/'src/RP9')]
    for name in ('lifetime','gpu'):
        task.run('shafts_'+name+'_compile',common+[task.ROOT/('tools/nebula_control/badlands_shafts_'+name+'.cpp'),
            '/Fo'+str(OUT/(name+'.obj')),'/Fe'+str(OUT/(name+'.exe')),
            '/link','user32.lib','d3d9.lib','C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'],env)
        task.run('shafts_'+name,[OUT/(name+'.exe'),str(task.ROOT/'DATA_EXTRA/SHADERS')+'/'],env,cwd=OUT)
    odd = OUT/'odd_resolution'
    odd.mkdir(exist_ok=True)
    task.run('shafts_odd_resolution',[OUT/'gpu.exe',str(task.ROOT/'DATA_EXTRA/SHADERS')+'/',1287,729],env,cwd=odd)
    (OUT/'checks.json').write_text(json.dumps(dict(passed=True,sources=task.sources(),
        preserved_functions=preserved,game_launched=False),indent=2))
