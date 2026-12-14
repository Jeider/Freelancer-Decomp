"""Build the space-depth trial and preserve every installed export ordinal."""
from pathlib import Path
import json, re, struct, subprocess, sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/graphics_settings/space_depth';BUILD=OUT/'build'
sys.path.insert(0,str(ROOT/'tools/shader_startup'))
import install_animation as base

FILES=('Common.dll','Common.pdb','RP9.dll','RP9.pdb','freelancer.exe','freelancer.pdb')
PROJECTS=(('Common','Common.dll'),('RP9','RP9.dll'),('freelancer','freelancer.exe'))
SOURCES=(
    'src/include/graphics_policy.h','src/include/graphics_settings.h','src/include/dacom_iids.h',
    'src/include/render/IRPPlanetAtmosphere.h','src/include/render/IRPLocalShadows.h',
    'src/RP9/RP9.h','src/RP9/RP9.cpp','src/RP9/RP9Ex.h','src/RP9/RP9Ex.cpp',
    'src/RP9/RP9AtmosphereScene.inl','src/RP9/RP9ShaderManifest.h',
    'src/freelancer/Client/space_scene_obj_draw.cpp','src/freelancer/Client/star_sphere.cpp',
    'src/freelancer/Client/tradelane_visual.cpp','src/freelancer/Client/tradelane_visual.h',
    'src/freelancer/Client/tradelane_exit_light.h','src/Common/nomad_config.cpp',
    'DATA_EXTRA/SHADERS/planet_atmosphere.hlsl','DATA_EXTRA/SHADERS/tradelane_corridor.hlsl',
    'DATA_EXTRA/SHADERS/surface_material.hlsl')

def source_hashes():return {n:base.digest(ROOT/n) for n in SOURCES}

def main():
    sources=source_hashes()
    if '--pin-only' not in sys.argv:
        subprocess.run([sys.executable,'-B','tools/shader_startup/build.py',
            *(['--common'] if any(p=='Common' for p,n in PROJECTS) else []),
            '--build-dir',str(BUILD)],cwd=ROOT,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    compiler,env=base.compiler_env()
    def exports(path):
        listing=subprocess.check_output([str(compiler/'dumpbin.exe'),'/exports',str(path)],env=env,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
        return {name:(int(ordinal),int(rva,16)) for ordinal,rva,name in
            re.findall(r'^\s+(\d+)\s+[0-9A-F]+\s+([0-9A-F]+)\s+(\S+)',listing,re.M)}
    records={}
    for project,name in PROJECTS:
        installed=base.GAME/name;target=BUILD/'bin'/name
        old,current=exports(installed),exports(target)
        assert old.keys()<=current.keys(),(name,old.keys()-current.keys())
        pinned={n:o for n,(o,r) in old.items()}
        for n in sorted(current.keys()-old.keys()):pinned[n]=max(pinned.values())+1
        data=target.read_bytes();pe=struct.unpack_from('<I',data,0x3c)[0]
        count,optional=struct.unpack_from('<H',data,pe+6)[0],struct.unpack_from('<H',data,pe+20)[0]
        ranges=[]
        for i in range(count):
            offset=pe+24+optional+40*i
            size,rva,raw=struct.unpack_from('<III',data,offset+8)
            flags=struct.unpack_from('<I',data,offset+36)[0]
            ranges.append((rva,rva+max(size,raw),bool(flags&0x20000000)))
        lines=['EXPORTS']
        for n,o in pinned.items():
            code=next(code for lo,hi,code in ranges if lo<=current[n][1]<hi)
            lines.append(f'    {n} @{o}'+('' if code else ' DATA'))
        definition=BUILD/(project+'_exports.def');definition.write_text('\n'.join(lines)+'\n',encoding='ascii')
        commands=(BUILD/'obj'/project/(project+'.tlog/link.command.1.tlog')).read_text(encoding='utf-16').splitlines()
        assert sum(x.startswith('^') for x in commands)==1
        command='\n'.join(commands[1:]);assert '/DEF:' not in command.upper()
        response=BUILD/(project+'_exports.rsp');response.write_text(command+f'\n/DEF:"{definition}"\n',encoding='utf-8')
        with (BUILD/(project+'_exports.log')).open('wb') as log:
            subprocess.run([str(compiler/'link.exe'),'@'+str(response)],cwd=ROOT/'src'/project,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        assert {n:o for n,(o,r) in exports(target).items()}==pinned
        records[name]={'before':base.digest(installed),'preserved':len(old),'added':len(pinned)-len(old)}
        print(name,records[name],flush=True)
    assert sources==source_hashes(),'Sources changed while linking'
    (OUT/'build.json').write_text(json.dumps({'sources':sources,'exports':records,
        'binaries':{n:base.digest(BUILD/'bin'/n) for n in FILES},
        'rp9_objects':{n:base.digest(BUILD/'obj/RP9'/(n+'.obj')) for n in ('RP9','RP9Ex','Mgsdb')}},indent=2))
    print('PASS installed exports preserved; staged binary and source hashes recorded')

if __name__=='__main__':main()
