"""Whole-silhouette nebula composite trial. Hidden builds and offline GPU checks."""
from pathlib import Path
import argparse,json,struct,subprocess
import painted_fog as previous

task=previous.task
ROOT=task.ROOT
OUT=ROOT/'out/graphics_settings/nebula_badlands/object_composite'
BUILD,PROBE=OUT/'build',OUT/'probe'
for module in (previous,task,task.probe,task.perf,task.base):
    module.OUT,module.BUILD,module.PROBE=OUT,BUILD,PROBE
task.probe.hidden.OUT=OUT
task.SHADERS+=('object_fog_visibility.hlsli','nebula_object_fade.hlsl')
task.probe.SHADERS+=('object_fog_visibility.hlsli','nebula_object_fade.hlsl')
task.perf.SOURCES=tuple(sorted(set(task.perf.SOURCES)|{
    'DATA_EXTRA/SHADERS/object_fog_visibility.hlsli','DATA_EXTRA/SHADERS/nebula_object_fade.hlsl',
    'tools/nebula_control/object_fade.py','tools/nebula_control/object_fade_cases.inl'}))


def assets():
    mesh=task.probe.mesh
    model=mesh.DATA/'SOLAR/ASTEROIDS/models/badlands_large.3db'
    mat=mesh.DATA/'SOLAR/ast_badlands.mat'
    nodes=mesh.leaves(model.read_bytes())[1]
    library=mesh.leaves(mat.read_bytes())[1]
    blobs=[b for n,_,b in nodes if n.lower().endswith('/vmeshdata')]
    # Keep authored normals and first UVs. These meshes also carry a second UV set.
    for label,blob in (('badlands',blobs[0]),('badlands_lod2',blobs[2])):
        flags,primitive,groups,count,fvf,vertices=struct.unpack_from('<II4H',blob)
        assert primitive==4 and groups==1 and fvf==0x212
        material,lo,hi,size,_=struct.unpack_from('<I4H',blob,16)
        assert size==count
        start=28+count*2
        assert start+vertices*40==len(blob)
        indices=struct.unpack_from('<'+'H'*count,blob,28)
        corners=[blob[start+40*(i+lo if flags&1 else i):start+40*(i+lo if flags&1 else i)+32] for i in indices]
        (PROBE/(label+'.bin')).write_bytes(struct.pack('<I',count)+b''.join(corners))
    texture=next(b for n,_,b in library if n.lower().endswith('/bad_obsidian.tga/mips'))
    (PROBE/'badlands.texture').write_bytes(texture)
    background=OUT/'timing/badlands_candidate.csv_camera0.png'
    assert background.exists(),'Run object_fade_measure.py before the visual checks'
    return {str(p):task.base.digest(p) for p in (model,mat,background)}


def check():
    PROBE.mkdir(parents=True,exist_ok=True)
    inputs=assets()
    task.probe.check(False,'object_fade_cases.inl',gpu_timeout=1500)
    checks=task.perf.read('checks.json')
    deps,count=task.base.verify_imports(('RP9.dll','freelancer.exe'))
    checks['assets'].update(inputs)
    checks.update(dependencies=deps,imports=count,
        embedded_bytes=task.base.verify_resource(BUILD/'bin/freelancer.exe'))
    task.perf.save('checks.json',checks)


def smoke():
    # Development-only preview while the exhaustive compiler check runs separately.
    # Separate outputs; never writes checks.json or installation receipts.
    assets()
    compiler,env=task.base.compiler_env()
    env['INCLUDE']=';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper())+';C:/DXSDK_Jun10/Include'
    env['PATH']=str(ROOT/'bin')+';'+str(task.GAME/'bin')+';'+env['PATH']
    env['FREELANCER_SHADER_CACHE_DIR']=str(PROBE/'cache');env['TEMP']=env['TMP']=str(PROBE)
    source=PROBE/'smoke.cpp'
    source.write_text('#define OBJECT_FADE_SKIP_WARMUP\n'+(PROBE/'route.cpp').read_text())
    task.perf.run('smoke_compile',[compiler/'cl.exe','/nologo','/EHsc','/MD','/O2','/std:c++17','/utf-8',
        '/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS','/DNOMINMAX','/DRP_DIRECT3D9','/DFREELANCER_DLSS5','/DASTEROID_SPAWN_CHECK',
        *['/I'+str(ROOT/n) for n in ('src/RP9','src/include','src/freelancer/Client','tools/nebula_control')],
        source,'/Fo'+str(PROBE/'smoke.obj'),'/Fe'+str(PROBE/'bin/smoke.exe'),
        *[BUILD/'obj/RP9'/(n+'.obj') for n in ('RP9','RP9Ex','Mgsdb')],
        '/link','/LTCG','/LIBPATH:'+str(ROOT/'bin'),'d3d9.lib','user32.lib','gdi32.lib','dacom.lib','ddraw.lib','version.lib',
        'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib','C:/DXSDK_Jun10/Lib/x86/DxErr.lib','legacy_stdio_definitions.lib'],env)
    with (OUT/'smoke_gpu.log').open('wb') as log:
        subprocess.run([str(PROBE/'bin/smoke.exe'),str(OUT/'preview.png')],cwd=PROBE,env=env,
            stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,timeout=180,check=True)
    print((OUT/'smoke_gpu.log').read_text(errors='replace')[-3500:])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('build','check','smoke','prepare','install','verify'))
    action=parser.parse_args().action
    task.probe.hidden.run_hidden(action,__file__)
    (globals()[action] if action in ('check','smoke') else previous.prepare if action=='prepare' else getattr(task,action))()
