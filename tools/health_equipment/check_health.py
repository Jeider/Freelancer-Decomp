"""Check remaining Health controls; hardware tests live in tools/hardware_skills."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env

source = (ROOT / 'src/freelancer/Client/hud_health.cpp').read_text()


def method(signature, source=source):
    start = source.index(signature)
    return source[start:source.index('\n}', start) + 2]


code = r'''
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include "hud_interface_ids.h"
constexpr unsigned kWin3DPickable=8,kWin3DVisible=2,kWin3DActive=1,SUBOBJ_ID_NONE=0xffff;
void* lastDraw=nullptr;
struct FVector {float X,Y,Z;};
struct WinControl {
    unsigned Flags=3,mockTip=0;bool mockSelected=false;float x=0,y=0,HalfExtents[3]={};std::string mockMesh;int draws=0;
    virtual ~WinControl()=default;
    virtual void Draw(){lastDraw=this;++draws;}
    void SetOffset(float a,float b,float){x=a;y=b;}
    virtual intptr_t SetProperty(int n,uintptr_t a,uintptr_t){
        if(n==1)Flags=a?Flags&~3u:Flags|3;if(n==0xc)mockSelected=a!=0;if(n==3)mockTip=unsigned(a);return 0;
    }
};
struct NnButtonControl:WinControl {
    unsigned char bits=2;unsigned char GetFlags331(){return bits;}void SetFlags331(unsigned char b){bits=b;}
    void Draw()override{
        if(!(Flags&kWin3DVisible)||(!(bits&0x10)&&!(Flags&kWin3DActive)))return;
        WinControl::Draw();
    }
};
bool G_bNnScreenUp=false;
void HudShowPanelButton(WinControl* button,bool visible){button->SetProperty(1,!visible,0);}
struct ButtonMover {bool moving=false;bool IsActive()const{return moving;}};
struct ButtonScaler {bool IsActive()const{return false;}};
struct Host:ButtonMover,ButtonScaler {
    bool bExpanded=true;
    struct Button {float Offset[3]={};} toggle;
    Button* ToggleButton=&toggle;
    FVector HomePosition={};
    unsigned command=0;bool OnEvent(unsigned id){command=id;return true;}
};
struct HUD_Targeting {
    Host host;
    Host const* Source()const{return &host;}
    FVector IconHome()const;
};
struct {int current=0;int GetCurrent(){return current;}} G_WeaponGroups;
bool groups=false,mockWing=true,mockPaused=false,mockSliding=false;int played=0,pauseCalls=0;
bool GetShowWeaponGroups(){return groups;}bool WingAnimAvailable(){return mockWing;}
bool WingAnimPaused(){return mockPaused;}int WingAnimDisplayState(){return 0;}
bool WingAnimCanPause(){return true;}void WingAnimRequestToggle(){++played;}
void WingAnimTogglePause(){++pauseCalls;}void SetSavedHealthViewLeft(bool){}
struct HUD_Health:WinControl {
    bool show=true,open=true,animating=false,bExpanded=false,viewLeft=false;Host host;
    struct {bool present=true;void* target(){return present?this:nullptr;}} ViewObject;
    struct {float X=.152f,Y=-.300f;} center;
    static constexpr float PanelHalfWidth=.0923861f;
    static constexpr char HealthMesh[]="interface\\hud\\HUD_targetedobject.3db";
    std::vector<WinControl*> owned;WinControl* toolbar[4]={};WinControl* weaponGroups[3]={};
    NnButtonControl slide,background;WinControl* slideIcon=&slide;WinControl* closeButton=nullptr;
    WinControl* ViewPanel=&background;
    WinControl* windowButton=nullptr;struct {bool open=true;} windowState;
    unsigned SubTargetId=SUBOBJ_ID_NONE;
    struct ButtonMover {static bool IsActive(){return mockSliding;}};
    struct ButtonScaler {static bool IsActive(){return false;}};
    ~HUD_Health(){for(auto* c:owned)delete c;}
    Host* Source(){return &host;}bool CanShow(){return show;}bool IsAnimating(){return animating;}
    void NormalizeIcon(WinControl*,int,float){}void SetWindowOpen(bool value){open=windowState.open=value;}
    void TogglePanel(){open=windowState.open=!windowState.open;}
    bool flash=false;
    bool HitFlash()const{return flash;}
    Host const* Source()const{return &host;}
    FVector IconHome()const;
    WinControl* CreateButtonControl(char const*,char const* mesh,void*,char const*,void*,float const* pos,void*,float const* half,int,int,int,int,int tip,int,int){
        auto* c=new NnButtonControl;c->x=pos[0];c->y=pos[1];c->HalfExtents[0]=half[0];c->HalfExtents[1]=half[1];
        c->mockMesh=mesh;c->mockTip=tip;owned.push_back(c);return c;
    }
    void DrawShip(){}void Draw()override;
    bool Create();void UpdateVisibility();intptr_t SetProperty(int,uintptr_t,uintptr_t)override;
};
'''
start = source.index('    char const* const names[] =')
end = source.index('    ViewPanel->Flags &=', start)
code += 'bool HUD_Health::Create(){\n' + source[start:end] + 'return true;\n}\n'
code += method('FVector HUD_Health::IconHome()') + '\n'
code += method('FVector HUD_Targeting::IconHome()', (ROOT / 'src/freelancer/Client/hud_targeting.cpp').read_text()) + '\n'
code += method('void HUD_Health::UpdateVisibility()') + '\n'
code += method('intptr_t HUD_Health::SetProperty(') + '\n'
code += method('void HUD_Health::Draw()') + '\n'
code += r'''
int main(){
    HUD_Health p;assert(p.Create());assert(p.owned.size()==9);
    assert(std::fabs(p.windowButton->x-.222f)<.00001f&&p.windowButton->y==-.370f);
    HUD_Targeting target;
    assert(std::fabs(target.IconHome().X+.225f)<.00001f);
    p.host.bExpanded=target.host.bExpanded=false;
    assert(p.IconHome().X==.253f && target.IconHome().X==-.254f);
    p.host.moving=target.host.moving=true;
    for(int i=0;i<=10;++i){
        float progress=i*.1f;
        p.host.toggle.Offset[0]=.371f*progress;
        target.host.toggle.Offset[0]=-.375f*progress;
        p.UpdateVisibility();
        assert(std::fabs(p.windowButton->x-(.253f-.031f*progress))<.00001f);
        assert(target.IconHome().X+.012f<-.189f-.022f); // Radar toggle clearance.
    }
    p.host.moving=false;
    p.open=false;p.flash=true;p.UpdateVisibility();assert(p.windowButton->mockSelected);
    p.flash=false;p.UpdateVisibility();assert(!p.windowButton->mockSelected);
    assert(p.closeButton->x-p.closeButton->HalfExtents[0]>p.center.X-p.PanelHalfWidth);
    assert(p.closeButton->y+p.closeButton->HalfExtents[1]<p.center.Y+.082f);
    for(int i=0;i<3;++i){
        auto* c=p.weaponGroups[i];assert(c->x<p.toolbar[2]->x);assert(c->y==p.toolbar[2]->y);
        if(i)assert(p.weaponGroups[i-1]->x+p.weaponGroups[i-1]->HalfExtents[0]<c->x-c->HalfExtents[0]);
        assert(c->x==p.center.X+(i-2)*.026f);
    }
    for(bool show:{false,true})for(bool open:{false,true})for(bool anim:{false,true})
    for(bool present:{false,true})for(bool group:{false,true}){
        p.show=show;p.open=open;p.animating=anim;p.ViewObject.present=present;groups=group;p.UpdateVisibility();
        bool const toggle=show&&!open&&!anim;
        assert(bool(p.windowButton->Flags&kWin3DVisible)==toggle);
        int const before=p.windowButton->draws;p.Draw();assert(p.windowButton->draws==before+int(toggle));
        bool visible=show&&open&&!anim;
        for(int i=0;i<3;++i){
            assert(bool(p.weaponGroups[i]->Flags&kWin3DVisible)==(visible&&present&&group));
            p.host.command=0;p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.weaponGroups[i]),0);
            assert(p.host.command==((visible&&group)?unsigned(0x91+i):0));
        }
        assert(bool(p.toolbar[0]->Flags&kWin3DVisible)==(visible&&present&&!group));
        assert(bool(p.toolbar[2]->Flags&kWin3DVisible)==(visible&&present));
    }
    p.show=p.open=p.ViewObject.present=true;p.animating=true;mockSliding=true;p.UpdateVisibility();
    int const slideBefore=p.slideIcon->draws;p.Draw();assert(p.slideIcon->draws==slideBefore+1);
    assert(!(p.slideIcon->Flags&kWin3DPickable));
    p.animating=false;mockSliding=false;
    G_bNnScreenUp=true;
    p.UpdateVisibility();assert(p.closeButton->Flags&kWin3DVisible);
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.closeButton),0);assert(p.open);
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.toolbar[0]),0);assert(played==0);
    G_bNnScreenUp=false;
    for(int i=0;i<6;++i){G_WeaponGroups.current=i;p.UpdateVisibility();for(int j=0;j<3;++j)assert(p.weaponGroups[j]->mockSelected==(i==j));}
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.toolbar[0]),0);assert(played==1);
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.toolbar[1]),0);assert(pauseCalls==1);
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.toolbar[3]),0);assert(p.viewLeft);
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.toolbar[2]),0);assert(!p.viewLeft);
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.closeButton),0);assert(!p.open);
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.windowButton),0);assert(p.open);
    assert(!(p.windowButton->Flags&kWin3DVisible));
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.windowButton),0);assert(p.open); // Hidden toggle is inert.
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.closeButton),0);assert(!p.open);
    p.UpdateVisibility();assert(p.windowButton->Flags&kWin3DVisible);
    p.show=false;p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.windowButton),0);assert(!p.open);
    puts("PASS: Health groups, wing controls, view selection and close; no duplicate hardware controls");
}
'''
out = ROOT / 'out/hardware_skills'
out.mkdir(parents=True, exist_ok=True)
compiler, env = compiler_env()
with tempfile.TemporaryDirectory(prefix='health_', dir=out) as temporary:
    work = Path(temporary)
    (work / 'health.cpp').write_text(code)
    with (out / 'health_regression.log').open('wb') as log:
        subprocess.run([str(compiler/'cl.exe'), '/nologo', '/std:c++17', '/W4', '/WX', '/EHsc', '/MT',
                        '/I'+str(ROOT/'src/freelancer/Client'), 'health.cpp', '/Fehealth.exe'],
                       cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
        subprocess.run([str(work/'health.exe')], cwd=work, stdout=log, stderr=subprocess.STDOUT, check=True)
print('PASS: remaining Health controls')
