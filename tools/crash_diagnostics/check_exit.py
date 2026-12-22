"""Exercise launcher, light and asteroid cleanup with the client's CRT exit order."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env
OUT=ROOT/'out/crash_diagnostics/launcher_exit'

PREFIX=r'''
#define NOMINMAX
#include <windows.h>
#include <cstdlib>
#include <cstdio>
#include <cassert>
#include <map>
#include <unordered_map>
#include <vector>
#include "cockpit_effect_brightness.h"
#include "server_asteroid_fade.h"
struct ICamera {};struct FSpaceCamera:ICamera {};
FSpaceCamera* GetFirstPersonSpaceCamera(){return nullptr;}
ICamera* AsCamera(FSpaceCamera* p){return p;}
struct FCliLauncherFx {};
struct FTransform {};
FTransform IdentityTransform(){return {};}
struct FEffectBase {
    int detached=0, killed=0, released=0;
    void Kill(){assert(!released); ++killed;}
};
void EffectAttach(FEffectBase* effect,void* host,int index,FTransform const* transform){
    assert(!effect->killed && !host && index==-1 && transform);
    ++effect->detached;
}
void EffectRelease(FEffectBase* effect){
    assert(effect->killed==1);
    ++effect->released;
}
'''
MAIN=r'''
static int light, asteroid, ordinarySolar;
static FCliLauncherFx dropped, mounted, unused;
static FEffectBase first, second, third;
void Teardown(){
 // Dropped equipment has already released its flashes. A mounted launcher
 // detaches the remaining flashes while the space state is destroyed.
 FlsharpReleaseExtraMuzzleEffects(&unused,true);
 FlsharpReleaseExtraMuzzleEffects(&dropped,true);
 assert(!first.detached && first.killed==1 && first.released==1);
 FlsharpReleaseExtraMuzzleEffects(&mounted,true);
 for(auto const* flash:{&second,&third})
     assert(flash->detached==1 && flash->killed==1 && flash->released==1);
 assert(G_FlsharpExtraMuzzleMap.empty());
 puts("PASS: launcher drop, destruction and exactly one release per muzzle flash at exit");
 // Every solar calls Forget, including objects that never started a fade.
 ServerAsteroidFade::Forget(&ordinarySolar);
 assert(ServerAsteroidFade::Opacity(&asteroid)==0.5f);
 ServerAsteroidFade::Forget(&asteroid);
 assert(ServerAsteroidFade::Ages().empty());
 assert(CockpitEffectBrightness::KindOf(&light)==CockpitEffectBrightness::Kind::Weapon);
 CockpitEffectBrightness::Forget(&light);
 assert(CockpitEffectBrightness::KindOf(&light)==CockpitEffectBrightness::Kind::None);
 puts("PASS: solar and light cleanup during client exit");
}
int main(){
 SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
 // main.cpp registers this before any lights/effects are created.
 atexit(Teardown);
 FlsharpExtraMuzzleEffects(&dropped)={&first};
 FlsharpExtraMuzzleEffects(&mounted)={&second,nullptr,&third};
 FlsharpReleaseExtraMuzzleEffects(&dropped,false);
 assert(first.released==1 && !second.released && !third.released);
 {CockpitEffectBrightness::CreationScope scope(CockpitEffectBrightness::Kind::Weapon);
  CockpitEffectBrightness::Register(&light);}
 ServerAsteroidFade::Begin(&asteroid);
 ServerAsteroidFade::Tick(&asteroid,ServerAsteroidFade::Duration*0.5f);
 // Destructors registered after Teardown run first.
 return 0;
}
'''
source=(ROOT/'src/freelancer/Client/cockpit_effect_brightness.cpp').read_text()
source='\n'.join(line for line in source.splitlines() if not line.startswith('#include'))
launcher=(ROOT/'src/freelancer/Client/cli_projectile_fx.cpp').read_text(encoding='utf-8')
registry=launcher.index('namespace',launcher.index('#include "common_flsharp.h"'))
release=launcher.rindex('namespace',0,launcher.rindex('void FlsharpReleaseExtraMuzzleEffects('))
for start in (registry,release):
    source+='\n'+launcher[start:launcher.index('#endif',start)]
compiler,env=compiler_env()
OUT.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory(dir=OUT) as directory:
    work=Path(directory)
    cpp=work/'exit_order.cpp'
    cpp.write_text(PREFIX+source+MAIN,encoding='utf-8')
    exe=work/'exit_order.exe'
    subprocess.run([str(compiler/'cl.exe'),'/nologo','/EHsc','/O2','/std:c++17','/utf-8',
        '/MD','/D_ITERATOR_DEBUG_LEVEL=1',
        '/I'+str(ROOT/'src/freelancer/Client'),str(cpp),'/Fe'+str(exe)],env=env,cwd=work,check=True)
    result=subprocess.run([str(exe)],cwd=work,capture_output=True,text=True,timeout=10)
    print(result.stdout,end='')
    print(f'Exit code: {result.returncode & 0xffffffff:08x}')
    result.check_returncode()
