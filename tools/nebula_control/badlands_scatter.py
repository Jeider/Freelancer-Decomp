"""Check the Badlands-only solar scattering against the actual native halo path."""
import json
import sys
from pathlib import Path
import badlands as task

ROOT = task.ROOT
OUT = task.OUT/'scatter'


def check():
    OUT.mkdir(parents=True,exist_ok=True)
    source = (ROOT/'src/freelancer/Client/star_sphere.cpp').read_text(encoding='utf-8-sig')
    baseline = (OUT/'star_sphere.cpp').read_text(encoding='utf-8-sig')
    # Keep the accepted wide footprint, planet ordering and boundary transitions exactly.
    preserved = ('void StarSphereDrawNebulaHalo(', 'void StarSpherePreparePlanetHalos(',
                 'void StarGlowDrawBillboard(', 'float SolarNebulaThrough(', 'float SolarVisualImmersion(')
    for signature in preserved:
        assert task.function(source,signature)==task.function(baseline,signature),signature
    nebula = (ROOT/'src/freelancer/Client/nebula_volume.cpp').read_text(encoding='utf-8-sig')
    code = task.function(nebula,'bool NebulaVolume::SunScatter(')
    code += task.function(source,'bool DrawNebulaSunScatter(')
    (OUT/'scatter_production.inl').write_text(code)
    sys.path.insert(0,str(ROOT/'tools'))
    from generate_station_lods import read_tree,child
    library = child(read_tree((task.GAME/'DATA/FX/sun.txm').read_bytes())[1][0],'texture library')
    (OUT/'glow2.tga').write_bytes(child(child(library,'glow2'),'MIP0').blob)
    compiler,env = task.base.compiler_env()
    env['INCLUDE'] += ';C:/DXSDK_Jun10/Include'
    task.run('scatter_compile',[compiler/'cl.exe','/nologo','/EHsc','/MT','/O2','/std:c++17',
        '/DNOMINMAX','/D_CRT_SECURE_NO_WARNINGS','/I'+str(OUT),'/I'+str(ROOT/'src/freelancer/Client'),
        ROOT/'tools/nebula_control/badlands_scatter.cpp','/Fo'+str(OUT/'scatter.obj'),
        '/Fe'+str(OUT/'scatter.exe'),'/link','d3d9.lib','user32.lib','C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'],env)
    task.run('scatter_result',[OUT/'scatter.exe'],env,cwd=OUT)
    (OUT/'checks.json').write_text(json.dumps(dict(passed=True,preserved_functions=preserved,
        sources=task.sources(),
        game_launched=False),indent=2))

