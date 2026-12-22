"""Exercise production radar parent filtering and direct range handlers/layout with engine stubs."""
import os
from pathlib import Path
import subprocess
repo=Path(__file__).resolve().parents[2]
out=repo/'src/obj/radar_controls_check'
out.mkdir(parents=True,exist_ok=True)
source=(repo/'src/freelancer/Client/hud_radar.cpp').read_text()
def function(signature):
    start=source.index(signature);end=source.index('{',start)+1;depth=1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[start:end]
stub=r'''
#include <cassert>
#include <cstdint>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include "../../freelancer/Client/radar_danger.h"
#include "../../freelancer/Client/radar_deployment.h"
struct Id {unsigned value=0;bool IsEmpty()const{return value==0;}};
namespace Archetype {struct Solar {bool bRadarMining=false,bRadarHidden=false;};struct Scanner {float RadarRange=1000,valuableRange=0;float GetValuableDetectionRange()const{return valuableRange;}};}
struct Vector {float x=0,y=0,z=0;};
struct CObject {enum{ClassSolar=0x303,ClassShip=0x503};unsigned ObjectClass=0;bool valuable=false;};
namespace SensorDetection {
float EffectiveRange(float range,float interference){return range*(1.f-interference);}
bool InRange(Vector const& a,Vector const& b,float r){return r>0 && (a.x-b.x)*(a.x-b.x)+(a.y-b.y)*(a.y-b.y)+(a.z-b.z)*(a.z-b.z)<=r*r;}
bool IsValuable(CObject const* o){return o && o->valuable;}
}
struct CSolar:CObject {Id parent;Archetype::Solar arch;Id const& GetParentNickname()const{return parent;}
Archetype::Solar const* solararch()const{return &arch;}};
struct CEquip {};
struct CEScanner:CEquip {bool working=true;Archetype::Scanner arch;
struct OwnerType {float interference=0;float get_scanner_interference()const{return interference;}} owner;
OwnerType* Owner=&owner;
Archetype::Scanner const* ScannerArch()const{return &arch;}
static CEScanner* cast(CEquip* p){return static_cast<CEScanner*>(p);}
bool IsFunctioning()const{return working;}float GetRadarRange()const{return arch.RadarRange;}};
constexpr int EquipTypeScanner=1;
struct CShip:CObject {struct {CEScanner scanner;CEquip const* FindFirst(int)const{return &scanner;}} EquipManager;};
struct Transform {Vector Translation;struct {float E[3][3]={{1,0,0},{0,1,0},{0,0,1}};} Rotation;};
struct IObjRW {Transform transform; Transform const& get_transform()const{return transform;} CObject* object=nullptr;bool dying=false;float interference=0;Vector pos;
CObject* cobject(){return object;}bool is_dying(){return dying;}
float get_scanner_interference(){return interference;}Vector const& get_position(){return pos;}};
bool mouseBlocked=false,G_bNnScreenUp=false;
bool HudIsMousePickBlocked(){return mouseBlocked || G_bNnScreenUp;}

constexpr unsigned kWin3DVisible=2;
struct WinControl {
    bool selected=false,hidden=false;float offset[3]={},Offset[3]={},AttachPosition[3]={};
    unsigned Flags=2;WinControl* Parent=nullptr;
    virtual intptr_t SetProperty(int msg,uintptr_t a,uintptr_t){if(msg==0xc)selected=a!=0;if(msg==1){hidden=a!=0;Flags=hidden?0:2;}return 0;}
    void SetOffset(float x,float y,float z){Offset[0]=offset[0]=x;Offset[1]=offset[1]=y;Offset[2]=offset[2]=z;}
    void SetOrientation(float const*){}
};
struct NnButtonControl:WinControl {
    unsigned char flags=2;
    void SetFlags331(unsigned char v){flags=v;}unsigned char GetFlags331(){return flags;}
};
struct Camera {
    int view[4]={0,0,1919,1079};
    float XScale=1200,YScale=-1200,ScreenCenterX=960,ScreenCenterY=540;
    int const* GetViewport(){return view;}
} fixtureCamera;
Camera* GetCamera=&fixtureCamera;
Camera* Win3DGetCamera(){return GetCamera;}
bool auxiliaryMinimized=false;
bool AreAuxiliaryHudWindowsMinimized(){return auxiliaryMinimized;}
bool overlay=false,missionPopup=false;
bool NnScreenHidesFlightHud(){return G_bNnScreenUp && !missionPopup;}
void HudShowPanelButton(WinControl* button,bool visible){button->SetProperty(1,!visible,0);}
constexpr int kGameOptInterfaceGroup=0,kGameOptHud=1;
bool GetGameOption(int){return true;}
bool IsLetterboxVisible(){return overlay;}
bool IsSpaceInitInProgress(){return false;}
bool GetClientMouseCursorDrawFlag(){return true;}
CShip playerShip;IObjRW playerObject;IObjRW* livePlayer=&playerObject;
IObjRW* GetPlayerObjRW(){return livePlayer;}
unsigned loadRevision=0;
unsigned GetGameSessionLoadRevision(){return loadRevision;}
struct Blip {bool hostile=false,marked=false;};
int contactCount=0,polls=0;bool hostileContact=false;
int CollectContacts(IObjRW*,CShip const*,CEScanner*,float range,RadarProjection::Layout const&,
                    bool,int,float,Blip* blips,MissionRadar::View const&) {
    ++polls;
    if(range<=0)return 0;
    for(int i=0;i<contactCount;++i)blips[i].hostile=hostileContact&&i==contactCount-1;
    return contactCount;
}
unsigned savedRange=0;
unsigned GetSavedRadarRange(unsigned fallback){return savedRange?savedRange-1:fallback;}
void SetSavedRadarRange(unsigned v){savedRange=v+1;}
bool radarOn=false;
bool radarTop=false;
bool GetSavedRadarTopView(){return radarTop;}
void SetSavedRadarTopView(bool top){radarTop=top;}
unsigned autoMode=0;
unsigned GetSavedRadarAutoMode(){return autoMode;}
bool GetSavedRadarEnabled(){return radarOn;}
bool radarSuppressed=false;
bool GetSavedRadarSuppressed(){return radarSuppressed;}
void SetSavedRadarEnabled(bool v,bool suppress=false){radarOn=v;radarSuppressed=suppress;}
struct HUD_Radar:WinControl {
    RadarDeployment::State deployment;
    RadarDeployment::AutoState autoState;
    unsigned autoMode=0,autoRevision=~0u;float autoPoll=0;
    float ranges[3]={.25f,.5f,1.f},missileBlinkPhase=0;bool showSolars=true;int maxContacts=96;
    void UpdateAutoVisibility(float);
    WinControl* toggleButton=nullptr;WinControl* background=nullptr;
    MissionRadar::View missionRadar;WinControl* rangeButtons[3]={};int rangeIndex=2;unsigned defaultRangeIndex=2;bool enabled=true;
    WinControl* projectionButtons[2]={};
    float centerX=.5f,centerY=.845f,radius=.30f,ellipse=.32f,elevation=.94f;
    bool CanShow()const;
    bool IsOpen()const;
    bool MessageAnchor(float&,float&)const;
    void UpdateButtons();intptr_t SetProperty(int,uintptr_t,uintptr_t)override;
};
HUD_Radar* ActiveRadar=nullptr;
'''
checks=r'''
int main(){
    playerShip.ObjectClass=CObject::ClassShip;playerObject.object=&playerShip;
    CSolar solar;solar.ObjectClass=CObject::ClassSolar;
    assert(!IsParentedSolar(nullptr)&&!IsParentedSolar(&solar));
    solar.parent.value=123;assert(IsParentedSolar(&solar));
    solar.ObjectClass=0x503;assert(!IsParentedSolar(&solar)); // Ship is not a child solar.
    HUD_Radar radar;NnButtonControl nearButton,midButton,farButton,toggle,view1,view2;WinControl bg;
    radar.projectionButtons[0]=&view1;radar.projectionButtons[1]=&view2;
    float anchorX=0,anchorY=0;
    radarOn=true;assert(!RadarIsEnabled()&&!RadarMessageAnchor(anchorX,anchorY));
    ActiveRadar=&radar;radarOn=false;
    assert(!RadarIsEnabled()&&!RadarMessageAnchor(anchorX,anchorY));
    radar.rangeButtons[0]=&nearButton;radar.rangeButtons[1]=&midButton;radar.rangeButtons[2]=&farButton;
    radar.toggleButton=&toggle;radar.background=&bg;
    radar.UpdateButtons();assert(nearButton.hidden&&midButton.hidden&&farButton.hidden&&bg.hidden&&!toggle.hidden);
    assert(toggle.Offset[0]==-.189f && toggle.Offset[1]==-.37f && toggle.Offset[2]==0);
    radar.SetProperty(0x26,reinterpret_cast<uintptr_t>(&nearButton),0);assert(radar.rangeIndex==2);
    assert(radar.SetProperty(0x26,reinterpret_cast<uintptr_t>(&toggle),0));assert(radarOn&&bg.hidden);
    radar.deployment.Step(true,.175f);radar.UpdateButtons();
    assert(!bg.hidden&&bg.offset[2]==-1.f);
    float const openingY=bg.offset[1];
    assert(nearButton.hidden&&midButton.hidden&&farButton.hidden); // No controls until the model finishes opening.
    radar.SetProperty(0x26,reinterpret_cast<uintptr_t>(&nearButton),0);assert(radar.rangeIndex==2);
    radar.deployment.Step(true,.35f);
    assert(RadarIsEnabled()&&RadarMessageAnchor(anchorX,anchorY));
    assert(std::isfinite(anchorX)&&std::isfinite(anchorY));
    radar.UpdateButtons();assert(!nearButton.hidden&&!midButton.hidden&&!farButton.hidden&&!nearButton.selected&&!midButton.selected&&farButton.selected);
    assert(!view1.hidden&&!view2.hidden&&view1.offset[0]<view2.offset[0]&&view2.offset[0]<nearButton.offset[0]);
    assert(!GetSavedRadarTopView());
    radar.SetProperty(0x26,reinterpret_cast<uintptr_t>(&view2),0);assert(GetSavedRadarTopView());
    auto topY=bg.offset[1];
    radar.SetProperty(0x26,reinterpret_cast<uintptr_t>(&view1),0);assert(!GetSavedRadarTopView());
    assert(topY>bg.offset[1]); // Small safe-edge adjustment for the bottom-anchored circle.
    assert(openingY<bg.offset[1]); // Native HUD Y grows upwards: opening rises from below.
    auxiliaryMinimized=true;radar.UpdateButtons();assert(!bg.hidden&&!toggle.hidden&&!nearButton.hidden);
    auxiliaryMinimized=false;radar.UpdateButtons();assert(!bg.hidden);
    G_bNnScreenUp=true;missionPopup=true;radar.UpdateButtons();
    assert(!bg.hidden&&!nearButton.hidden&&!toggle.hidden);
    radar.SetProperty(0x26,reinterpret_cast<uintptr_t>(&toggle),0);assert(radarOn);
    missionPopup=false;radar.UpdateButtons();assert(bg.hidden&&toggle.hidden);
    G_bNnScreenUp=false;
    overlay=true;radar.UpdateButtons();assert(bg.hidden&&toggle.hidden);
    radar.SetProperty(0x26,reinterpret_cast<uintptr_t>(&view2),0);assert(!GetSavedRadarTopView()&&view2.hidden);
    overlay=false;radar.UpdateButtons();
    auto const originalRadius=radar.radius;
    auto select=[&](NnButtonControl& button,int index){
        radar.SetProperty(0x26,reinterpret_cast<uintptr_t>(&button),0);
        assert(radar.rangeIndex==index && button.selected);
        assert(int(nearButton.selected)+int(midButton.selected)+int(farButton.selected)==1);
    };
    select(nearButton,0);select(farButton,2);select(midButton,1);select(midButton,1);
    assert(savedRange==2);
    radar.missionRadar.range=10000;
    select(nearButton,0);assert(DisplayRange(nullptr,radar.missionRadar,radar.ranges[0])==2500);
    select(midButton,1);assert(DisplayRange(nullptr,radar.missionRadar,radar.ranges[1])==5000);
    select(farButton,2);assert(DisplayRange(nullptr,radar.missionRadar,radar.ranges[2])==10000);
    assert(savedRange==2);
    radar.missionRadar.range=0;radar.UpdateButtons();assert(radar.rangeIndex==1&&midButton.selected);
    assert(radar.radius==originalRadius); // Range buttons never resize the circle.
    radar.SetProperty(0x26,reinterpret_cast<uintptr_t>(&toggle),0);
    assert(!radarOn&&!bg.hidden&&nearButton.hidden&&midButton.hidden&&farButton.hidden&&!radar.deployment.Running(radarOn));
    radar.deployment.Step(false,.35f);radar.UpdateButtons();
    assert(bg.hidden&&!toggle.hidden&&!radar.deployment.Visible());
    radar.SetProperty(0x26,reinterpret_cast<uintptr_t>(&toggle),0);
    radar.deployment.Step(true,.35f);radar.UpdateButtons();
    // Existing HUD restores another player's saved range and clears to its INI default.
    savedRange=1;radar.UpdateButtons();assert(radar.rangeIndex==0&&nearButton.selected);
    savedRange=0;radar.UpdateButtons();assert(radar.rangeIndex==2&&farButton.selected);
    radar.SetProperty(0x26,0,0);assert(radar.rangeIndex==2);
    radar.enabled=false;radar.UpdateButtons();assert(nearButton.hidden&&midButton.hidden&&farButton.hidden);
    radar.SetProperty(0x26,reinterpret_cast<uintptr_t>(&nearButton),0);assert(radar.rangeIndex==2);
    radar.enabled=true;GetCamera=nullptr;radar.UpdateButtons();assert(nearButton.hidden);
    GetCamera=&fixtureCamera;
    // 1366 x 768 window. The adjacent panel starts at x=916 on the reference HUD.
    fixtureCamera.view[2]=1365;fixtureCamera.view[3]=767;
    fixtureCamera.XScale=990;fixtureCamera.YScale=-990;
    fixtureCamera.ScreenCenterX=683;fixtureCamera.ScreenCenterY=384;
    for (bool top:{false,true}) {
        SetSavedRadarTopView(top);radar.UpdateButtons();
        float const a=683+nearButton.offset[0]*990, b=683+midButton.offset[0]*990, c=683+farButton.offset[0]*990;
        float const halfWidth=990*RadarProjection::RangeButtonHalfWidth;
        assert(a>809 && a<814 && c<884 && c+halfWidth<902);
        assert(a+2*halfWidth<b && b+2*halfWidth<c && std::fabs(b-a-(c-b))<.01f);
    }
    fixtureCamera.XScale=1200;fixtureCamera.YScale=-1200;
    for(bool top:{false,true}) for(int width:{1024,1920,3440}) {
        SetSavedRadarTopView(top);
        fixtureCamera.view[0]=50;fixtureCamera.view[1]=30;fixtureCamera.view[2]=width+49;fixtureCamera.view[3]=1109;
        fixtureCamera.ScreenCenterX=50+width*.5f;fixtureCamera.ScreenCenterY=570;
        radar.UpdateButtons();assert(!nearButton.hidden&&!midButton.hidden&&!farButton.hidden);
        RadarProjection::Layout l;
        assert(RadarProjection::MakeLayout({50,30,width+49,1109},.5f,.845f,.30f,.32f,.94f,l,top));
        float const px=fixtureCamera.ScreenCenterX+nearButton.offset[0]*fixtureCamera.XScale;
        float const mx=fixtureCamera.ScreenCenterX+farButton.offset[0]*fixtureCamera.XScale;
        float const y=fixtureCamera.ScreenCenterY+nearButton.offset[1]*fixtureCamera.YScale;
        float const tx=fixtureCamera.ScreenCenterX+toggle.offset[0]*fixtureCamera.XScale;
        assert(tx<l.x && px>l.x && mx>px && mx+27<fixtureCamera.view[2]);
        assert(std::fabs(y-(l.y+l.radius*(top?.55f:l.ellipse)))<.001f);
        if(top) assert(px>l.x+l.radius && y<1109-80); // Beside circle, clear of status bars.
    }
    radar.SetProperty(0x26,reinterpret_cast<uintptr_t>(&toggle),0);
    assert(!radarOn&&nearButton.hidden&&midButton.hidden&&farButton.hidden&&!bg.hidden&&!toggle.hidden);
    assert(!RadarIsEnabled()&&!RadarMessageAnchor(anchorX,anchorY));
    mouseBlocked=true;radar.SetProperty(0x26,reinterpret_cast<uintptr_t>(&toggle),0);assert(!radarOn);
    mouseBlocked=false;radar.enabled=false;radar.UpdateButtons();assert(toggle.hidden);
    // Only tagged mining solars bypass the native targetability restriction.
    CSolar rock;rock.ObjectClass=CObject::ClassSolar;IObjRW contact;contact.object=&rock;
    contact.pos={100,0,0};CEScanner scanner;Vector origin;
    assert(!MiningInRange(&contact,&scanner,origin,1000)); // Decoration/cloud, no tag.
    rock.arch.bRadarMining=true;assert(MiningInRange(&contact,&scanner,origin,1000));
    assert(!MiningInRange(&contact,&scanner,origin,50)); // Zoom remains range-limited.
    contact.interference=.95f;assert(!MiningInRange(&contact,&scanner,origin,1000));
    contact.interference=0;rock.arch.bRadarHidden=true;assert(!MiningInRange(&contact,&scanner,origin,1000));
    rock.arch.bRadarHidden=false;rock.parent.value=1;assert(!MiningInRange(&contact,&scanner,origin,1000));
    rock.parent.value=0;contact.dying=true;assert(!MiningInRange(&contact,&scanner,origin,1000));
    contact.dying=false;rock.ObjectClass=0x503;assert(!MiningInRange(&contact,&scanner,origin,1000));
    assert(!MiningInRange(nullptr,&scanner,origin,1000));
    rock.ObjectClass=CObject::ClassSolar;rock.arch.bRadarMining=false;rock.valuable=true;
    assert(!ValuableInRange(&contact,&scanner,origin,1000)); // capability absent
    scanner.arch.valuableRange=200;
    assert(ValuableInRange(&contact,&scanner,origin,1000));
    assert(MiningInRange(&contact,&scanner,origin,1000)); // valuable non-targetable solar
    assert(!ValuableInRange(&contact,&scanner,origin,99)); // radar zoom
    contact.pos.x=201;assert(!ValuableInRange(&contact,&scanner,origin,1000));
    contact.pos.x=100;scanner.owner.interference=.6f;
    assert(!ValuableInRange(&contact,&scanner,origin,1000));
    scanner.owner.interference=0;contact.interference=.6f;
    assert(!ValuableInRange(&contact,&scanner,origin,1000));
    contact.interference=0;scanner.working=false;
    assert(!ValuableInRange(&contact,&scanner,origin,1000));
    scanner.working=true;rock.arch.bRadarHidden=true;
    assert(!MiningInRange(&contact,&scanner,origin,1000));
    rock.arch.bRadarHidden=false;rock.valuable=false;
    assert(!ValuableInRange(&contact,&scanner,origin,1000));
    HUD_Radar automatic;
    autoMode=0;radarOn=false;contactCount=200;hostileContact=true;
    automatic.UpdateAutoVisibility(.21f);assert(!automatic.IsOpen()&&polls==0);
    autoMode=1;hostileContact=false;
    automatic.UpdateAutoVisibility(.21f);assert(automatic.IsOpen()); // Neutral contacts count in any-target mode.
    autoMode=2;
    automatic.UpdateAutoVisibility(.21f);assert(!automatic.IsOpen());
    hostileContact=true;
    automatic.UpdateAutoVisibility(.21f);assert(automatic.IsOpen()); // Enemy beyond displayed maxContacts still counts.
    int const pollCount=polls;
    automatic.UpdateAutoVisibility(.01f);assert(polls==pollCount); // Polls are throttled.
    contactCount=0;automatic.UpdateAutoVisibility(.21f);assert(automatic.IsOpen());
    for(int i=0;i<8;++i)automatic.UpdateAutoVisibility(.21f);
    assert(!automatic.IsOpen()); // Grace period expires, allowing the close animation.
    contactCount=1;automatic.UpdateAutoVisibility(.21f);assert(automatic.IsOpen());
    automatic.autoState.Close();automatic.UpdateAutoVisibility(.21f);assert(!automatic.IsOpen());
    contactCount=0;automatic.UpdateAutoVisibility(.21f);
    contactCount=1;automatic.UpdateAutoVisibility(.21f);assert(automatic.IsOpen());
    automatic.toggleButton=&toggle;
    automatic.SetProperty(0x26,reinterpret_cast<uintptr_t>(&toggle),0);
    assert(!automatic.IsOpen() && radarSuppressed);
    ++loadRevision;
    automatic.UpdateAutoVisibility(.21f);assert(!automatic.IsOpen());
    contactCount=0;automatic.UpdateAutoVisibility(.21f);assert(!radarSuppressed);
    contactCount=1;automatic.UpdateAutoVisibility(.21f);assert(automatic.IsOpen());
    ++loadRevision;
    assert(!automatic.IsOpen()); // No stale auto opening before the first scan.
    automatic.UpdateAutoVisibility(.21f);assert(automatic.IsOpen());
    autoMode=0;automatic.UpdateAutoVisibility(.21f);assert(!automatic.IsOpen());
    radarOn=true;automatic.UpdateAutoVisibility(.21f);assert(automatic.IsOpen()); // Manual on still works.
    radarOn=false;autoMode=2;playerShip.EquipManager.scanner.working=false;
    automatic.UpdateAutoVisibility(.21f);assert(!automatic.IsOpen());
    playerShip.EquipManager.scanner.working=true;automatic.UpdateAutoVisibility(.21f);assert(automatic.IsOpen());
    livePlayer=reinterpret_cast<IObjRW*>(static_cast<intptr_t>(-0xc));++loadRevision;
    automatic.UpdateAutoVisibility(.21f);assert(!automatic.IsOpen()); // Native unavailable-player sentinel.
    livePlayer=nullptr;automatic.UpdateAutoVisibility(.21f);assert(!automatic.IsOpen());
    livePlayer=&playerObject;GetCamera=nullptr;automatic.UpdateAutoVisibility(.21f);assert(!automatic.IsOpen());
    GetCamera=&fixtureCamera;automatic.UpdateAutoVisibility(.21f);assert(automatic.IsOpen());
    overlay=true;automatic.UpdateAutoVisibility(.21f);assert(!automatic.IsOpen());
    overlay=false;hostileContact=false;contactCount=0;autoMode=2;
    playerShip.EquipManager.scanner.working=false;
    automatic.missionRadar.range=10000;
    automatic.missionRadar.contacts.push_back({31,8500,0,0,1750,4000});
    automatic.UpdateAutoVisibility(.21f);assert(automatic.IsOpen());
    automatic.rangeIndex=1;
    for(int i=0;i<8;i++)automatic.UpdateAutoVisibility(.21f);
    assert(!automatic.IsOpen());
    puts("PASS: live radar auto modes, hostile filtering, delayed close, manual suppression, load reset, scanner and player guards");
    puts("PASS: mining opt-in/interference/parent filters, central toggle, input blocking, three range buttons, selected state, temporary mission range and constant circle size");
}
'''
code=stub+''.join(function(sig) for sig in ['bool IsParentedSolar(', 'Archetype::Solar const* SolarArch(', 'bool ValuableInRange(',
    'bool MiningInRange(', 'bool HUD_Radar::CanShow() const', 'bool HUD_Radar::IsOpen() const', 'bool HUD_Radar::MessageAnchor(',
    'bool RadarMessageAnchor(', 'bool RadarIsEnabled(', 'float DisplayRange(', 'std::vector<RadarDanger::Zone> ProjectZones(',
    'void HUD_Radar::UpdateAutoVisibility(',
    'void HUD_Radar::UpdateButtons(', 'intptr_t HUD_Radar::SetProperty('])+checks
(out/'check.cpp').write_text(code)
vc=Path('C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/MSVC/14.51.36231')
sdk=Path('C:/Program Files (x86)/Windows Kits/10');version='10.0.26100.0'
env=dict(os.environ)
env['INCLUDE']=';'.join(str(p) for p in [vc/'include']+[sdk/'Include'/version/x for x in ('ucrt','shared','um')])
env['LIB']=';'.join(str(p) for p in [vc/'lib/x86']+[sdk/'Lib'/version/x/'x86' for x in ('ucrt','um')])
subprocess.run([str(vc/'bin/Hostx64/x86/cl.exe'),'/nologo','/std:c++17','/W4','/WX','/EHsc','/MT','check.cpp','/Fecheck.exe'],cwd=out,env=env,check=True)
subprocess.run([str(out/'check.exe')],cwd=out,check=True)
