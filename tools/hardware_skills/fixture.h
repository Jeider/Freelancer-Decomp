#pragma once
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <string>
#include <vector>
#include "hud_tilt_math.h"

// Project all four corners using the Win3D field of view, HUD edge shift and tilt.
inline void CheckHudBounds(int side,float left,float right,float bottom,float top)
{
    struct Screen {float width,height;};
    Screen const screens[]={{640,480},{1280,1024},{1920,1080},{2560,1080},{5120,1440}};
    for(auto screen:screens){
        float const width=(std::min)(screen.width,screen.height*4/3);
        float const scale=width*.5f/std::tan(27.216f*.01745329252f);
        float const center=screen.width*.5f+side*std::floor((screen.width-width)*.5f);
        for(float angle:{0.f,24.f,50.f}){
            auto const tilt=HudTiltTransform::Make(screen.width,screen.height,side,angle);
            for(float x:{left,right})for(float y:{bottom,top}){
                float px=center+x*scale,py=screen.height*.5f-y*scale;
                tilt.Project(px,py);
                assert(px>=0 && px<screen.width && py>=0 && py<screen.height);
                assert(tilt.Unproject(px,py));
                assert(std::fabs(px-center-x*scale)<.01f && std::fabs(py-screen.height*.5f+y*scale)<.01f);
            }
        }
    }
}

#define FREELANCER_WIDESCREEN_SUPPORT
struct Win3D;
Win3D* mockLastDraw=nullptr;
constexpr unsigned char kToolTipAnchorAbove=2;
float mockShift=0,mockCurrentShift=0;
float WidescreenHudShiftPixelsFor(Win3D*){return mockShift;}
struct FWidescreenHudShiftScope {
    float previous;
    FWidescreenHudShiftScope(float value,bool):previous(mockCurrentShift){mockCurrentShift=value;}
    ~FWidescreenHudShiftScope(){mockCurrentShift=previous;}
};
struct MockCamera {float XScale=1000;} mockCamera;
MockCamera* GetWin3DSceneCamera(){return &mockCamera;}
namespace HudTilt {
    struct InputScope {explicit InputScope(Win3D*){}};
    struct DrawScope {explicit DrawScope(Win3D*){}};
    void ProjectTooltip(float*){}
}

constexpr unsigned char kWin3DActive=1, kWin3DVisible=2, kWin3DPickable=8;
constexpr int kGameOptInterfaceGroup=0, kGameOptHud=1, kGameOptNeuronet=2, kGameOptDrawButtonControls=3;
bool options[4]={true,true,true,true}, G_bNnScreenUp=false, init=false, letterbox=false, mockCursorVisible=true, blocked=false;
bool GetGameOption(int n){return options[n];}
bool IsSpaceInitInProgress(){return init;}
bool IsLetterboxVisible(){return letterbox;}
bool GetClientMouseCursorDrawFlag(){return mockCursorVisible;}
bool HudIsMousePickBlocked(){return blocked || G_bNnScreenUp;}
char const* language="en";
char const* NomadLegacyLanguage(){return language;}
struct FToolTipHoverInfo {unsigned Ids=0,IdsAlt=0;float WorldPos[3]={},HalfExtents[3]={};int bLive=0;std::wstring caption;};
FToolTipHoverInfo tooltip;
void ToolTipHoverInit(FToolTipHoverInfo*){}
void ToolTipHoverSetCaption(FToolTipHoverInfo* i,wchar_t const* s){i->caption=s;}
void NnToolTipFeedHover(FToolTipHoverInfo* i){assert(mockCurrentShift==0);tooltip=*i;}
void NnToolTipHideGlobal(){tooltip={};}
struct FButtonMontageTile {float Scale=.02f;};
FButtonMontageTile sharedTile;
// Native VMeshRef bounds from the installed flat 3DBs. These icons do not
// have montage entries; sphere normalization must be checked separately.
struct MeshBounds {float radius,halfX,halfY;};
MeshBounds cloakBounds{.0220363941f,.0155367702f,.0156272743f};
MeshBounds droidBounds{.0294447951f,.0212500002f,.0203821845f};
struct Mesh {void* EngineInstance=nullptr;};
bool ClientMeshHolderHasInstance(Mesh const* mesh){return mesh->EngineInstance!=nullptr;}
namespace DALib {
struct EngineType {
    void GetInstanceExtent(void* instance,int,float* radius,float* centre){
        assert(instance);*radius=static_cast<MeshBounds*>(instance)->radius;
        std::fill(centre,centre+3,0.f);
    }
} engine;
auto* Engine=&engine;
}
struct FWin3DMouseEvent {};
class HUDItem {
public:
    std::string Name; HUDItem* Next=nullptr;
    virtual ~HUDItem()=default;
    virtual bool Init(){return true;}
};
struct Win3D {
    Win3D* ChildHead=nullptr;Win3D* NextSibling=nullptr;Win3D* Parent=nullptr;
    char Name[64]={};unsigned char Flags=kWin3DActive|kWin3DVisible|kWin3DPickable;
    float Position[3]={};char const* ClassName="";
    virtual ~Win3D(){if(Parent){auto** p=&Parent->ChildHead;while(*p&&*p!=this)p=&(*p)->NextSibling;if(*p)*p=NextSibling;}}
    virtual void Destroy(){while(ChildHead){auto* c=ChildHead;c->Destroy();delete c;}}
    virtual void Draw(){if(Flags&kWin3DVisible)for(auto* c=ChildHead;c;c=c->NextSibling)c->Draw();}
    virtual void Update(){for(auto* c=ChildHead;c;c=c->NextSibling)c->Update();}
    virtual bool Create(Win3D* p,void*){
        Parent=p;if(p){NextSibling=p->ChildHead;p->ChildHead=this;SetPosition(p->Position);}return true;
    }
    virtual void SetPosition(float const* p){std::copy(p,p+3,Position);}
    virtual void Activate(){}
    virtual void ShowToolTip(){}
    virtual bool MouseEvent(FWin3DMouseEvent const*){return true;}
    void SetName(char const* s){strcpy_s(Name,s);}
};
class WinControl:public Win3D {
public:
    float Offset[3]={},AttachPosition[3]={},HalfExtents[3]={},Orientation[9]={1,0,0,0,1,0,0,0,1};Mesh MeshHolder;
    bool captured=false,selected=false,tinted=false;int draws=0;
    ~WinControl()override{Destroy();}
    void Draw()override{if(Flags&kWin3DVisible){++draws;mockLastDraw=this;for(auto* c=ChildHead;c;c=c->NextSibling)c->Draw();}}
    virtual intptr_t SetProperty(int n,uintptr_t a,uintptr_t b){
        if(n==1)Flags=static_cast<unsigned char>((Flags&~3)|(a?0:3));
        if(n==0xc)selected=a!=0;if(n==0x33)tinted=b!=0;return 0;
    }
    void SetPosition(float const* p)override{
        float next[3];for(int i=0;i<3;++i)next[i]=p[i]+AttachPosition[i];
        std::copy(next,next+3,Position);
        for(auto* c=ChildHead;c;c=c->NextSibling)c->SetPosition(Position);
    }
    void SetOffset(float x,float y,float z){
        float next[3]={x,y,z};
        for(auto* c=ChildHead;c;c=c->NextSibling)
            for(int i=0;i<3;++i)static_cast<WinControl*>(c)->AttachPosition[i]+=next[i]-Offset[i];
        std::copy(next,next+3,Offset);SetPosition(Parent?Parent->Position:Position);
    }
    void SetOrientation(float const* p){std::copy(p,p+9,Orientation);}
    void ReleaseMouse(){captured=false;}
    Win3D* FindChild(char const* name){
        for(auto* c=ChildHead;c;c=c->NextSibling)if(!strcmp(c->Name,name))return c;
        return nullptr;
    }
    WinControl* CreateButtonControl(char const*,char const*,void*,char const*,void*,float const*,void*,float const*,int,int,int,int,int,int,int);
    WinControl* CreateTextControl(char const*,char const*,float const*,void*,float,float,float,int,int,int,int);
};
void Win3DRemoveCapture(Win3D* c){static_cast<WinControl*>(c)->captured=false;}
constexpr int kKindPopUp=6;
struct NeuroNetMissionMessage : WinControl {int Kind=kKindPopUp;};
WinControl* G_NnMissionMessage=nullptr;
bool menuOpen=false;
bool NnMainButtonHasActivePanel(){return menuOpen;}
bool NnScreenHidesFlightHud();
struct NnButtonControl:WinControl {
    FButtonMontageTile* MontageTile=&sharedTile;
    unsigned char bits330=0;
    unsigned char bits331=0x0e;
    void Draw()override{
        // Native NnButtonControl skips inactive buttons unless draw-inactive is set.
        if(!(Flags&kWin3DVisible)||(!(bits331&0x10)&&!(Flags&kWin3DActive)))return;
        WinControl::Draw();
    }
    unsigned char GetFlags330(){return bits330;}void SetFlags330(unsigned char b){bits330=b;}
    void Init(char const* model,void*,char const*,void*,float const*,void*,float const* half,int,int,int,int,int,int,int){
        std::copy(half,half+3,HalfExtents);
        if(!_stricmp(model,"INTERFACE\\HUD\\EXTRA\\HUD_DefCloak.3db")){
            MontageTile=nullptr;MeshHolder.EngineInstance=&cloakBounds;
        }else if(!_stricmp(model,"Interface\\NeuroNet\\Inventory\\boosters.3db")){
            MontageTile=nullptr;MeshHolder.EngineInstance=&droidBounds;
        }
    }
};
struct NnTextControl:WinControl {
    float Width=0,Height=0;
    std::wstring text;
    unsigned long TextColour=0xffabcdeful,overrideColour=0;
    void SetText(wchar_t const* s){text=s;}
    intptr_t SetProperty(int n,uintptr_t a,uintptr_t b)override{
        if(n==0x33)std::memcpy(&overrideColour,reinterpret_cast<void const*>(a),sizeof(overrideColour));
        return WinControl::SetProperty(n,a,b);
    }
};
struct WireButtonControl:WinControl {
    unsigned char ButtonState=4,WireState=0;unsigned ToolTipIds=0;
    void Init(char const*,float const*,float const* half,int,int,unsigned tip,int,int){
        std::copy(half,half+3,HalfExtents);ToolTipIds=tip;
    }
    void Draw()override{if(Flags&kWin3DVisible)++draws;}
    bool MouseEvent(FWin3DMouseEvent const*)override{Activate();return true;}
};
struct PatternWireButtonControl:WireButtonControl {};
WinControl* WinControl::CreateButtonControl(char const* name,char const*,void*,char const*,void*,float const* pos,void*,float const* half,int,int,int,int,int,int,int){
    auto* p=new NnButtonControl;p->SetName(name);p->Create(this,nullptr);
    p->SetOffset(pos[0],pos[1],pos[2]);std::copy(half,half+3,p->HalfExtents);return p;
}
WinControl* WinControl::CreateTextControl(char const* name,char const*,float const*,void*,float w,float h,float,int,int,int,int){
    auto* p=new NnTextControl;p->Width=w;p->Height=h;p->SetName(name);p->Create(this,nullptr);return p;
}
struct ButtonMover {bool mockMoving=false;bool IsActive(){return mockMoving;}void Update(){}};
struct ButtonScaler {bool mockScaling=false;bool IsActive(){return mockScaling;}};
class HUD_Status:public WinControl,public ButtonMover,public ButtonScaler {
public:
    int bExpanded=1;
    WinControl* RepairButton=new WinControl;
    WinControl* RepairCountText=new WinControl;
    WinControl* UseBatteryButton=new WinControl;
    WinControl* BatteryCountText=new WinControl;
    HUD_Status(){for(auto* c:{RepairButton,RepairCountText,UseBatteryButton,BatteryCountText})c->Create(this,nullptr);}
};
HUD_Status* mockStatus=nullptr;
HUD_Status* GetHudStatus(){return mockStatus;}
namespace PlayerTurretHud {void Update(HUD_Status*,float const*,bool,float,float){}}
constexpr unsigned EquipTypeCloak=1,EquipTypeRepairDroid=2;
struct CEquip {
    unsigned type=0;unsigned short id=1;bool active=false,destroyed=false,disabled=false;float hp=100,maxHp=100;
    virtual ~CEquip()=default;
    bool IsActive()const{return active;}bool IsDestroyed()const{return destroyed;}
    bool IsDisabled()const{return disabled;}
    bool IsFunctioning()const{return active&&!destroyed&&!disabled&&hp>0;}
    unsigned short GetID()const{return id;}float GetMaxHitPoints()const{return maxHp;}float GetHitPoints()const{return hp;}
};
struct CERepairDroid:CEquip {
    struct Arch {float RepairRate=1;} arch;
    CERepairDroid(){type=EquipTypeRepairDroid;id=2;}
    static CERepairDroid* cast(CEquip* e){return dynamic_cast<CERepairDroid*>(e);}
    Arch* RepairDroidArch(){return &arch;}
};
struct CECloakingDevice:CEquip {
    struct Arch {struct Settings {bool enabled=true;} settings;Settings const& GetSettings(){return settings;}} arch;
    int FadeTarget=0,BaselineState=0;float duration=30,cooldown=0;
    CECloakingDevice(){type=EquipTypeCloak;}
    bool CanToggle(){return !destroyed&&!disabled&&FadeTarget==BaselineState&&cooldown<=0;}
    Arch* CloakArch(){return &arch;}float GetDurationRemaining(){return duration;}float GetCooldownRemaining(){return cooldown;}
};
struct CEquipTraverser {unsigned type;size_t i=0;explicit CEquipTraverser(unsigned t):type(t){}};
struct CObject {unsigned ObjectClass=0x503,Id=100;};
struct CEqObj:CObject {
    struct Manager {
        std::vector<CEquip*> items;
        CEquip* Traverse(CEquipTraverser& w){while(w.i<items.size()){auto* e=items[w.i++];if(e->type==w.type)return e;}return nullptr;}
        CEquip* FindFirst(unsigned type){CEquipTraverser w(type);return Traverse(w);}
    } EquipManager;
};
struct IObjAffect{};
struct IObjInspectImpl {CObject* Object=nullptr;};
struct IObjRW:IObjAffect,IObjInspectImpl {};
IObjRW* mockPlayer=nullptr;
void* GetPlayerObjRW(){return mockPlayer;}
unsigned GetPlayerConnectionId(){return 1;}
int calls=0,lastOn=-1;unsigned short lastId=0;
void CliShipActivateEquip(IObjAffect*,unsigned short const* id,int on,int){++calls;lastId=*id;lastOn=on;}

class CETractor:public CEquip {public:float force=0;bool holding=false,active=false;CETractor(){id=9;}};
namespace TractorMagnet {
enum class Result {Ready,NoTarget};
unsigned GetTarget(CETractor const& t){return t.holding ? 200:0;}
}
namespace PlayerMagnet {
int calls=0;
CETractor* Find(CEqObj* ship){
    if(ship)for(auto* item:ship->EquipManager.items)
        if(auto* t=dynamic_cast<CETractor*>(item))if(t->force>0)return t;
    return nullptr;
}
TractorMagnet::Result Availability(CETractor const& t){
    return t.force>0 ? TractorMagnet::Result::Ready:TractorMagnet::Result::NoTarget;
}
bool IsActive(CETractor const& t){return t.active;}
void Toggle(CETractor& t){++calls;t.active=!t.active;if(!t.active)t.holding=false;}
std::wstring Tooltip(CETractor const&,bool){return L"Gravity gun: attraction";}
}
namespace PlayerCargoLoading {
void UpdateHud(WinControl*,bool){}
void DrawHud(WinControl*){}
}
#ifndef TEST_MAGNET_CONTROLS
namespace PlayerMagnetControls {
bool initialized=false;
bool visible=false;
float rowY=0;
bool InitHud(WinControl*) {initialized=true;return true;}
void UpdateHud(WinControl*,bool show,float y){visible=show;rowY=y;}
void DrawHud(WinControl*){}
}
#endif
