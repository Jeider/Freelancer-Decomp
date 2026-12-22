"""Exercise projectile dispatch and the Health overlay with a recording HUD camera."""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'tools/nebula_control'))
from build_asf_hq import compiler_env

client = root / 'src/freelancer/Client'
health = (client / 'hud_health.cpp').read_text()
header = (client / 'hud_health.h').read_text()
gameobj = (client / 'client_gameobj.cpp').read_text()


def method(source, signature):
    start = source.index(signature)
    return source[start:source.index('\n}', start) + 2] + '\n'


assert gameobj.count('HUD_Health::NotifyProjectileHit(') == 1
assert 'DrawProjectileHits(ship)' in method(health, 'void HUD_Health::DrawShip()')
code = r'''
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <vector>
struct FVector {float X,Y,Z;};
using Vector = FVector;
struct FTransform {float x=0;};
struct Watchable {};
struct IObjRW : Watchable {
    FTransform transform;
    FTransform const& get_transform(){return transform;}
};
void HudInverseTransformPoint(FTransform const* t,FVector* out,FVector const* p){
    *out=*p;out->X-=t->x;
}
void HudTransformPoint(FTransform const* t,FVector* out,FVector const* p){
    *out=*p;out->X+=t->x;
}
double gameTime=1;
double GetClientAccumulatedTime(){return gameTime;}
struct Camera {
    int Viewport[4]={780,400,979,539};
    bool side=false;
    int ProjectVec(float* out,float* point){
        out[0]=880+(side?point[2]:point[0]);
        out[1]=470-(side?point[1]:point[2]);
        return 1;
    }
};
Camera* AsCamera(Camera* c){return c;}
enum {kWin3DTexture2D,kWin3DDepthTest,kWin3DCullFace,kWin3DBlend,kWin3DBlendSrcAlpha,
      kWin3DBlendInvSrcAlpha,kWin3DTriangles};
struct Vertex {float x,y,r,g,b,a;};
Vertex current;
std::vector<Vertex> vertices;
int draws=0;
void Win3DDisable(int){} void Win3DEnable(int){} void Win3DSetBlendFunc(int,int){}
void Win3DSetOrtho2DForCamera(Camera*){}
void Win3DBegin(int mode){assert(mode==kWin3DTriangles);++draws;}
void Win3DEnd(){assert(vertices.size()%3==0);}
void Win3DColor4f(float r,float g,float b,float a){current={0,0,r,g,b,a};}
void Win3DVertex3f(float x,float y,float){current.x=x;current.y=y;vertices.push_back(current);}
struct HUD_Health {
    struct {unsigned TotalVertices=1;} PartCache;
    struct {Watchable* ship=nullptr;Watchable* target(){return ship;}} ViewObject;
    Camera ViewCamera;
    static void NotifyProjectileHit(IObjRW*,FVector const&,bool);
    bool HitFlash() const;
    void DrawProjectileHits(FTransform const&);
'''
code += header[header.index('    struct ProjectileHit'):header.index('    unsigned savedStateRevision')]
code += '};\nHUD_Health* ActiveHealth=nullptr;\n'
code += next(line for line in health.splitlines() if 'constexpr float HitSeconds' in line) + '\n'
code += method(health, 'void HUD_Health::NotifyProjectileHit(')
code += method(health, 'bool HUD_Health::HitFlash() const')
code += method(health, 'void HUD_Health::DrawProjectileHits(')
code += r'''
struct FClientGameobj : IObjRW {Vector get_velocity(){return {};}} shot;
struct FClientEquippedObj : FClientGameobj {void Slot1a4(void const*,void const*,FClientGameobj*){}};
struct FClientShipGameobj : FClientEquippedObj {
    unsigned Field_0x18c=0;
    void Slot1a4(void const*,void const*,FClientGameobj*);
} player,npc;
void* GetPlayerObjRW(){return &player;}
struct Indicator {void FlashAlongRay(Vector const*,Vector const*){}};
Indicator* GetHudDamageIndicator(){return nullptr;}
namespace SubObjectID {bool IsShieldEquipID(unsigned short id){return id==2;}}
'''
code += method(gameobj, 'void FClientShipGameobj::Slot1a4(')
code += r'''
int main(){
    HUD_Health panel;
    FVector point={120,12,-30};
    player.transform.x=100;
    player.Slot1a4(&point,nullptr,&shot); // No panel.
    ActiveHealth=&panel;
    panel.ViewObject.ship=&player;
    npc.Slot1a4(&point,nullptr,&shot);
    assert(panel.nextHit==0 && !panel.HitFlash());
    player.Slot1a4(&point,nullptr,&shot);
    assert(panel.HitFlash());
    assert(panel.nextHit==1 && panel.hits[0].local.X==20 && player.Field_0x18c==1);
    player.transform.x=10;
    panel.DrawProjectileHits(player.transform);
    auto hull=vertices.at(0);
    assert(hull.x==130 && hull.y==100 && hull.r>hull.b && draws==1);
    auto count=vertices.size();
    vertices.clear();
    gameTime+=.1;
    panel.ViewCamera.side=true;
    point.Z=400;
    player.Slot1a4(&point,reinterpret_cast<void*>(2u),&shot);
    assert(player.Field_0x18c==3 && panel.HitFlash());
    panel.DrawProjectileHits(player.transform);
    assert(vertices.size()==2*count && draws==2);
    assert(vertices[0].x==70 && vertices[0].y==58 && vertices[0].a<hull.a);
    auto shield=vertices.at(count);
    assert(shield.x<200 && shield.x>190 && shield.b>shield.r);
    vertices.clear();
    gameTime+=.08;
    for(int i=0;i<30;++i) player.Slot1a4(&point,nullptr,&shot);
    assert(!panel.HitFlash()); // A burst must not pin the button yellow.
    gameTime+=.10;
    assert(panel.HitFlash());
    panel.DrawProjectileHits(player.transform);
    assert(draws==3 && vertices.size()==panel.hits.size()*count);
    gameTime+=HitSeconds+.01;
    panel.DrawProjectileHits(player.transform);
    assert(draws==3 && !panel.HitFlash());
    player.Slot1a4(&point,reinterpret_cast<void*>(2u),&shot);
    assert(panel.HitFlash());
    panel.hits={};
    assert(!panel.HitFlash());
    puts("PASS: player projectile hits, local contact, both views, shield edge, burst blink, expiry and reset");
}
'''

compiler, env = compiler_env()
with tempfile.TemporaryDirectory(prefix='health_hits_') as folder:
    work = Path(folder)
    (work / 'check.cpp').write_text(code)
    subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/W4', '/WX', '/EHsc',
                    '/MT', 'check.cpp', '/Fecheck.exe'], cwd=work, env=env, check=True)
    subprocess.run([work / 'check.exe'], cwd=work, check=True)
