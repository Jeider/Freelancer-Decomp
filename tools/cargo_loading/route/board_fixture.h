// Recording boundary for the production board builders and cargo window.
// No game, renderer or server is started by this test.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <set>
#include <string>
#include <vector>
#include <cstdint>
#include "cargo_route_ids.h"
#include "cargo_loading_ids.h"
#include "cargo_route_bridge.h"

constexpr unsigned kWin3DActive=1, kWin3DVisible=2, kWin3DPickable=8;
constexpr unsigned VK_F4=0x73, VK_ESCAPE=27;
struct FWin3DMouseEvent {int Field0, Field1;};
struct FmtStr {
    unsigned Id=0;
    unsigned number=0;
    void append_int(unsigned value){number=value;}
    void begin_mad_lib(unsigned Value) {Id=Value;}
    void end_mad_lib() {}
};
struct MissionVendorProperties {
    unsigned MissionClass=0, IconTextureId=0;
    FmtStr Title, Description, Briefing;
};
struct WinControl;
struct UiScroll;
struct RichTextWin;
struct NnTextControl;
struct Win3D {
    Win3D* Parent=nullptr;
    Win3D* ChildHead=nullptr;
    Win3D* NextSibling=nullptr;
    unsigned Flags=7, DrawLayer=0;
    float Position[3]{}, Offset[3]{}, HalfExtents[3]{}, HitOffset[3]{}, AttachPosition[3]{};
    float Orientation[9]{1,0,0,0,1,0,0,0,1};
    std::string Name;
    char const* ClassName=nullptr;
    virtual ~Win3D()=default;
    virtual bool Create(Win3D* Up,void*) {
        Parent=Up;
        if(Up) {NextSibling=Up->ChildHead;Up->ChildHead=this;}
        Flags=7;return true;
    }
    virtual void Update() {for(auto* C=ChildHead;C;C=C->NextSibling)C->Update();}
    virtual void Draw() {}
    virtual intptr_t SetProperty(int,uintptr_t,uintptr_t) {return 0;}
    virtual bool OnEvent(unsigned) {return false;}
    virtual bool KeyEvent(unsigned,unsigned char*) {return false;}
    virtual void SetPosition(float const* P){memcpy(Position,P,sizeof(Position));}
    virtual bool MouseEvent(FWin3DMouseEvent const*) {return false;}
    WinControl* AsWinControl();
    void SetName(char const* Value) {Name=Value;}
    Win3D* FindChild(char const* Value) {
        for(auto* C=ChildHead;C;C=C->NextSibling)if(C->Name==Value)return C;
        return nullptr;
    }
    void SetOrientation(float const* Value) {memcpy(Orientation,Value,sizeof(Orientation));}
    void SetOffset(float X,float Y,float Z) {Offset[0]=X;Offset[1]=Y;Offset[2]=Z;}
    bool IsDescendantOf(Win3D* Up) {for(auto* P=Parent;P;P=P->Parent)if(P==Up)return true;return false;}
    void CaptureMouse();
    void* AsHudCmdHandler() {return this;}
    bool Registered=false;
    void RegisterEvent(unsigned id){assert(id==1 && !Registered);Registered=true;}
    void UnregisterEvent(unsigned id){assert(id==1 && Registered);Registered=false;}
};
struct WinControl : Win3D {
    unsigned char bCaptured=0;
    void CaptureMouse();
    void ReleaseMouse();
    std::string MeshPath, MaterialPath;
    void SetMesh(char const* Mesh,char const* Material) {
        MeshPath=Mesh;MaterialPath=Material?Material:"";
    }
    WinControl* MeshHolder=this;
    unsigned ToolTipIds=0, TextIds=0, color=0;
    float Width=0, Height=0;
    std::wstring Text;
    intptr_t SetProperty(int Msg,uintptr_t A,uintptr_t B) override {
        switch(Msg) {
        case 1: Flags=A==1?Flags&~3:Flags|3;break;
        case 2: Flags=A==0?Flags|1:Flags&~1;break;
        case 3: ToolTipIds=unsigned(A);break;
        case 4: MeshPath=reinterpret_cast<char const*>(A);break;
        case 6: memcpy(Offset,reinterpret_cast<float const*>(A),sizeof(Offset));break;
        case 0x1d: Text=reinterpret_cast<wchar_t const*>(A);break;
        case 0x1e: TextIds=unsigned(A);break;
        case 0x33: color=*reinterpret_cast<unsigned long const*>(A);break;
        }
        return 1;
    }
    WinControl* CreateShipViewControl(char const*,float const*,float const*,float const*,float const*,
                                      char const*,bool,bool,unsigned const*,unsigned const*);
    template<class T> T* Add(char const* Name,float const* Pos) {
        auto* C=new T;C->Create(this,nullptr);C->SetName(Name);
        memcpy(C->Offset,Pos,sizeof(C->Offset));return C;
    }
    WinControl* CreateStaticControl(char const* Name,char const* Mesh,float const* Pos,
        char const*,float const* Half,int,int,int,int,int,int,int,int,int,int,float const*) {
        auto* C=Add<WinControl>(Name,Pos);if(Mesh)C->SetMesh(Mesh,nullptr);memcpy(C->HalfExtents,Half,sizeof(C->HalfExtents));return C;
    }
    WinControl* CreateButtonControl(char const* Name,char const* Mesh,char const*,char const*,char const*,
        float const* Pos,char const*,float const* Half,int,int,int,int,int,int,int) {
        auto* C=Add<WinControl>(Name,Pos);C->MeshPath=Mesh;memcpy(C->HalfExtents,Half,sizeof(C->HalfExtents));return C;
    }
    WinControl* CreateWireButtonControl(char const* Name,char const*,float const* Pos,float const* Half,int,int,int,int,int) {
        auto* C=Add<WinControl>(Name,Pos);memcpy(C->HalfExtents,Half,sizeof(C->HalfExtents));return C;
    }
    WinControl* CreateTextControl(char const*,char const*,float const*,char const*,float,float,float,unsigned,int,int,int);
    UiScroll* CreateUIScroll(char const*,float const*,float,float,int,int,int,int);
    RichTextWin* CreateRichTextWin(char const*,float,float,float const*,bool);
};
WinControl* Win3D::AsWinControl() {return static_cast<WinControl*>(this);}
unsigned MouseButtons=0;
unsigned GetClientMouseButtons(){return MouseButtons;}
char const* NomadExeDirectory(){return ".\\";}
struct ShipViewControl : WinControl {
    float ViewOffset[3]{};
    void SetViewSize(float const* size){memcpy(HalfExtents,size,sizeof(HalfExtents));}
    bool LoadMesh(char const* path,char const* mat,bool fixed,bool dp){
        assert(!fixed && !dp);
        SetMesh(path,mat);++loads;return true;
    }
    unsigned ship=0,loads=0,starts=0,moves=0;
    float Ypr[3]{}, FovY=25.f;
    unsigned measured=0,centered=0;
    void MeasureHull(){assert((ship || !MeshPath.empty()) && loads>measured);++measured;}
    void CenterHullCamera(float margin){assert(measured==loads && margin==.08f);++centered;}
    bool LoadShip(unsigned const* id,bool fixed,bool dp){
        assert(!fixed && !dp);
        ++loads;ship=*id;return true;
    }
    void SetObjectYpr(float const* angles){memcpy(Ypr,angles,sizeof(Ypr));}
    void SetDragYpr(float const* angles){assert(!memcmp(Ypr,angles,sizeof(Ypr)));}
    bool HitTest(float const* ray){
        return std::abs(ray[0]*Offset[2]/ray[2]-Offset[0])<HalfExtents[0] &&
               std::abs(ray[1]*Offset[2]/ray[2]-Offset[1])<-HalfExtents[1];
    }
    void DragRotate(bool start){if(start)++starts;else ++moves;}
};
WinControl* WinControl::CreateShipViewControl(char const* name,float const*,float const* pos,float const*,
    float const* half,char const*,bool,bool,unsigned const*,unsigned const*) {
    auto* view=Add<ShipViewControl>(name,pos);
    memcpy(view->ViewOffset,pos,sizeof(view->ViewOffset));view->SetViewSize(half);return view;
}
struct NnTextControl : WinControl {
    struct MockFont {
        int ProbeString(int width,wchar_t const*,int len){return (std::min)(width,len);}
    } Face;
    struct FontData { MockFont* FontIface; int ScaleKey; wchar_t const* Text; } Font;
    FontData* GetFontString(){Font={&Face,int(Width*100),Text.c_str()};return &Font;}
    void SetIds(unsigned Id) {TextIds=Id;}
    void SetText(wchar_t const* value) {Text=value;}
};
struct UiScroll : WinControl {
    int last=0;
    intptr_t SetProperty(int message,uintptr_t a,uintptr_t b) override {
        if(message==0x37)last=static_cast<int>(b);
        return WinControl::SetProperty(message,a,b);
    }
};
struct RichTextWin : WinControl {};
using WireButtonControl=WinControl;
struct PatternWireButtonControl : WireButtonControl {
    unsigned ButtonState=0,WireState=0;
    virtual void Activate() {}
    void Init(char const*,float*,float*,int,int,unsigned,int,int) {}
};
struct ButtonMover {bool moving=false;bool IsActive() const {return moving;}};
struct ButtonScaler {bool scaling=false;bool IsActive() const {return scaling;}};
struct HudTarget : WinControl, ButtonMover, ButtonScaler {
    WinControl* CommButton=nullptr;
    unsigned target=0;
    bool bExpanded=true;
    unsigned TargetingObjectId() const {return target;}
};
namespace PlayerCargoLoading {bool Service(CargoLoadingTest::Packet&) {return false;}}
namespace HudTilt {struct DrawScope {explicit DrawScope(HudTarget*) {}};}
constexpr int kGameOptDrawButtonControls=0x14;
bool GetGameOption(int option) {return option==kGameOptDrawButtonControls;}
bool IsSpaceInitInProgress() {return false;}
bool HudIsMousePickBlocked() {return false;}
void NnArrivalTextShowCaption(wchar_t const*) {}
void DrawNnDropdownCaret(WireButtonControl*) {}
struct NnDropdownPopup : WinControl {
    std::vector<std::wstring> Items;
    bool Open(float,float,float,std::vector<std::wstring> const& items,int selected) {
        assert(selected>=0 && selected<int(items.size()));
        Items=items;
        return true;
    }
    bool IsOpen() const {return !Items.empty();}
    void Close(){Items.clear();}
};
NnDropdownPopup* CreateNnDropdownPopup(WinControl* owner) {
    return owner->Add<NnDropdownPopup>("FilterPopup",owner->Position);
}
Win3D* TestFocus=nullptr;
void Win3DSetKeyFocus(Win3D* win) {TestFocus=win;}
struct KeyRecord {unsigned Key;unsigned char Mods;} TestKey;
KeyRecord* HudCommandRecord(){return &TestKey;}
bool Win3DDispatchKey(KeyRecord* record){return TestFocus && TestFocus->KeyEvent(record->Key,&record->Mods);}
std::wstring TypedCharacters(unsigned Key){return {wchar_t(Key)};}
WinControl* WinControl::CreateTextControl(char const* Name,char const*,float const* Pos,char const*,
    float W,float H,float,unsigned Id,int,int,int) {
    auto* C=Add<NnTextControl>(Name,Pos);C->Width=W;C->Height=H;C->TextIds=Id;return C;
}
UiScroll* WinControl::CreateUIScroll(char const* Name,float const* Pos,float W,float H,int,int,int,int) {
    auto* C=Add<UiScroll>(Name,Pos);C->Width=W;C->Height=H;return C;
}
RichTextWin* WinControl::CreateRichTextWin(char const* Name,float W,float H,float const* Pos,bool) {
    auto* C=Add<RichTextWin>(Name,Pos);C->Width=W;C->Height=H;return C;
}
void Win3DDeleteTree(Win3D* C) {delete C;}
bool WinControlHalfExtentsFromMesh(float* Half,WinControl** C) {
    bool Map=(*C)->MeshPath.find("prettymap")!=std::string::npos;
    Half[0]=Map?0.311882f:0.01766f;Half[1]=Map?0.275877f:0.01766f;Half[2]=0;return true;
}
Win3D* Capture=nullptr;
void Win3D::CaptureMouse() {Capture=this;}
Win3D* Win3DGetCapture() {return Capture;}
void Win3DRemoveCapture(Win3D* C) {if(C==Capture)Capture=nullptr;}
void WinControl::CaptureMouse() {if(!bCaptured){bCaptured=1;Win3D::CaptureMouse();}}
void WinControl::ReleaseMouse() {if(bCaptured){bCaptured=0;Win3DRemoveCapture(this);}}
int FocusCount=0,CancelCount=0,Reveals=0,BaseLookups=0,Accepts=0;
struct IBehaviorManager {bool LockManeuversByte=false;};
struct CShip {
    bool launch=false, lane=false;
    IBehaviorManager behavior;
    bool is_launching(){return launch;}
    bool is_using_tradelane(){return lane;}
    IBehaviorManager* get_behavior_interface(){return &behavior;}
} ship;
struct IObjRW {} pilot;
IObjRW* GetPlayerObjRW(){return &pilot;}
IObjRW* WatchedObjRw(IObjRW* p){return p;}
CShip* PlayerShip(IObjRW*){return &ship;}
struct HUDItem {IObjRW* Target=&pilot;};
struct HUD_Maneuvers : HUDItem {
    float ThrottleRate=1;
    int requests=0;
    bool RequestManeuver(int id,bool flag) {
        assert(!FocusCount && id==0x13 && !flag);
        ++requests;
        return true;
    }
    void StopForMenu();
} maneuvers;
HUD_Maneuvers* GetHudManeuvers(){return &maneuvers;}
bool mouseFlying=true,boosting=true,reversing=true,engaged=false;
int strafe=2;
float throttle=1;
void ResetMouseFlightState(){mouseFlying=false;}
void SetPlayerAfterburner(bool on){boosting=on;}
void SetPlayerBrakeReverse(bool on){reversing=on;}
void SetPlayerStrafeBurst(int dir){strafe=dir;}
void SetPlayerEngageEngine(bool on){engaged=on;}
void SetPlayerThrottle(float value){throttle=value;}
void HudPushInputFocus(void*) {++FocusCount;}
void HudPopInputFocus(void*) {--FocusCount;}
void HudPushCancelHandler(void*,int) {CancelCount=1;}
void HudRemoveCancelHandler(void*,int) {CancelCount=0;}
unsigned Revision=1;
unsigned GetGameSessionLoadRevision() {return Revision;}
CargoRoute::Packet Response;
CargoRoute::Itinerary OfferTrip,SecondTrip,MinerTrip,GasTrip,FoundryTrip;
CargoRoute::Packet Second,MinerOffer,GasOffer,FoundryOffer,MarpingenOffer,SolarOffer;
unsigned AcceptedOffer=0;
unsigned ExtraCount=0;
unsigned selectedShip=0;
bool Exchanging=false;
bool CargoRouteRequest(CargoRoute::Packet& P) {
    if(P.buffer && P.bufferSize==sizeof(CargoRoute::BoardInfo)) {
        auto& info=*reinterpret_cast<CargoRoute::BoardInfo*>(P.buffer);
        P.buffer=reinterpret_cast<char*>(&info.trip);
        P.bufferSize=sizeof(info.trip);
        bool ok=CargoRouteRequest(P);
        info.cargoType=P.offer%2?239520:239521;
        info.workType=P.offer%2?239526:239528;
        info.peak=P.offer%2?2:4;
        info.capacity=4;
        return ok;
    }
    if(P.command==CargoRoute::Command::Ships) {
        auto& fleet=*reinterpret_cast<CargoRoute::ShipList*>(P.buffer);
        fleet.count=12;fleet.selected=selectedShip;
        fleet.preview={{105.f,-23.f,5.f},24.f,.08f};
        fleet.ships[0]={1,0,0,2,9001};fleet.ships[1]={2,0,0,4,9002};
        for(unsigned n=2;n<12;++n)fleet.ships[n]={3,100+n,(n-1)*2,(n-1)*4,9003};
        P.result=CargoRoute::Result::Ready;return true;
    }
    if(P.command==CargoRoute::Command::SelectShip) {
        if(Exchanging){P.result=CargoRoute::Result::Exchanging;return true;}
        selectedShip=P.offer;P.result=CargoRoute::Result::Granted;return true;
    }
    if(P.buffer && P.bufferSize==sizeof(CargoRoute::TerminalActions)) {
        auto& actions=*reinterpret_cast<CargoRoute::TerminalActions*>(P.buffer);
        actions.ships=!Exchanging;
        actions.exchanging=Exchanging;
        actions.selectedShip=selectedShip;
    }
    if(P.command==CargoRoute::Command::Accept) {++Accepts;AcceptedOffer=P.offer;P.result=CargoRoute::Result::Granted;}
    else {
        if(P.offer>=1000 && P.offer<1000+ExtraCount) {
            unsigned id=P.offer;
            if(P.buffer && P.bufferSize==sizeof(OfferTrip))*reinterpret_cast<CargoRoute::Itinerary*>(P.buffer)=OfferTrip;
            P=Response;
            P.offer=id;
            P.alternative=id+1<1000+ExtraCount?id+1:0;
            P.title=300000+id;
            P.description=400000+id;
            P.reward=id;
            return true;
        }
        if(P.offer && P.offer==SolarOffer.offer) {
            if(P.buffer && P.bufferSize==sizeof(SecondTrip))*reinterpret_cast<CargoRoute::Itinerary*>(P.buffer)=SecondTrip;
            P=SolarOffer;return true;
        }
        if(P.offer && P.offer==MarpingenOffer.offer) {
            if(P.buffer && P.bufferSize==sizeof(FoundryTrip))*reinterpret_cast<CargoRoute::Itinerary*>(P.buffer)=FoundryTrip;
            P=MarpingenOffer;return true;
        }
        if(P.offer && P.offer==FoundryOffer.offer) {
            if(P.buffer && P.bufferSize==sizeof(FoundryTrip))*reinterpret_cast<CargoRoute::Itinerary*>(P.buffer)=FoundryTrip;
            P=FoundryOffer;return true;
        }
        if(P.offer && P.offer==GasOffer.offer) {
            if(P.buffer && P.bufferSize==sizeof(GasTrip))*reinterpret_cast<CargoRoute::Itinerary*>(P.buffer)=GasTrip;
            P=GasOffer;return true;
        }
        if(P.offer && P.offer==MinerOffer.offer) {
            if(P.buffer && P.bufferSize==sizeof(MinerTrip))*reinterpret_cast<CargoRoute::Itinerary*>(P.buffer)=MinerTrip;
            P=MinerOffer;return true;
        }
        if(P.buffer && P.bufferSize==sizeof(OfferTrip))
            *reinterpret_cast<CargoRoute::Itinerary*>(P.buffer)=P.offer ? SecondTrip : OfferTrip;
        P=P.offer ? Second : Response;
    }
    return true;
}
float MouseRay[3]{0,0,-1};
void Win3DGetMouseRay(float* P) {memcpy(P,MouseRay,sizeof(MouseRay));}
double BoardTime=0;
double GetClientElapsedTime() {return BoardTime;}
struct Vertex {float X,Y,Z,Green;};
float CurrentGreen=0;
std::vector<Vertex> Drawn;
constexpr int kWin3DQuads=7,kWin3DTexture2D=1,kWin3DDepthTest=2;
void Win3DBegin(int) {} void Win3DEnd() {}
void Win3DVertex3f(float X,float Y,float Z) {Drawn.push_back({X,Y,Z,CurrentGreen});}
void Win3DColor4f(float,float G,float,float) {CurrentGreen=G;}
void Win3DEnable(int) {} void Win3DDisable(int) {}
void Win3DBindModelview(void*,float const*) {}
namespace DALib {void* Pipeline=nullptr;void* Data=nullptr;}
void GetFileSysPath(char* Dest,char const* File,void*) {strcpy(Dest,File);}
int _access(char const*,int) {return 0;}
unsigned GetPlayerStarSystemIdRetail() {return 1;}
unsigned CreateID(char const* Name) {return unsigned(atoi(Name));}
#include "../../../src/freelancer/Client/hud_skills.h"
CargoRoute::Manifest manifest;
CargoRoute::Packet routeStatus;
bool letterbox=false;
bool IsLetterboxVisible() {return letterbox;}
void GetIdsStringWWithRawFallback(unsigned id,wchar_t* out,int length) {
    swprintf_s(out,length,L"IDS%u",id);
}
namespace Archetype {
    struct Ship {unsigned Nickname;};
    Ship* GetShip(unsigned id) {static Ship hull;assert(id>=1 && id<=3);hull.Nickname=id;return &hull;}
    struct Commodity {unsigned IdsName;};
    Commodity* GetEquipment(unsigned id) {
        static Commodity good;
        good.IdsName=id+100;
        return &good;
    }
    struct Solar {unsigned ObjectType=4; char const* Companion="nnm_sm_sun";};
    Solar const* GetSolar(unsigned) {static Solar S;return &S;}
    char const* CliSolarShapeName(char const* S) {return S;}
}
struct ScissorRect {int Enabled,X,Y,Width,Height;};
std::vector<ScissorRect> Scissors;
int Flushes=0;
void Win3DFlushBeforeOverlayDraw() {++Flushes;}
void TextWinProjectPoint(float const* Point,float* X,float* Y) {
    *X=(Point[0]+1)*500;*Y=(1-Point[1])*500;
}
void __cdecl RecordScissor(void*,int Enabled,int X,int Y,int Width,int Height) {
    Scissors.push_back({Enabled,X,Y,Width,Height});
}
bool HasScissor=true;
void* GetModuleHandleA(char const* Name) {return HasScissor || !strcmp(Name,"Content.dll") ? reinterpret_cast<void*>(1):nullptr;}
extern "C" bool __cdecl CargoRoutePreview(unsigned, CargoRoute::Itinerary const*, CargoRoute::MapLine, void*);
void* GetProcAddress(void*,char const* Name) {
    if(!strcmp(Name,"CargoRoutePreview"))return reinterpret_cast<void*>(&CargoRoutePreview);
    return reinterpret_cast<void*>(&RecordScissor);
}
namespace Universe {
    struct FSystemObject {
        struct {char Data[64];} Nickname;
        Vector Pos{};
        int IdsName=0;
        unsigned ArchetypeId=0,BaseId=0,Goto=0,Visit=0;
    };
    struct FSystemConnection {unsigned ObjectId=0,GotoSystemId=0,Visit=0;};
    struct System {
        unsigned NicknameId,StridName,Visit;
        struct Pos {float x,y;} Position;
        FSystemConnection Link;
        unsigned GetVisit() {return Visit;}
        unsigned GetStridName() const {return StridName;}
        Pos* GetPos() {return &Position;}
        float GetNavMapScale() const {return 1.f;}
        unsigned GetObjectCount() const {return NicknameId==1 ? 2 : 0;}
        bool GetSystemObject(unsigned I,FSystemObject* Out) const {
            strcpy(Out->Nickname.Data,I ? "42" : "41");
            Out->Pos={30000,0,-30000};Out->IdsName=200+I;Out->Visit=I;
            return true;
        }
        int GetConnectionCount() {return 1;}
        void GetConnection(int,FSystemConnection* Out) {*Out=Link;}
    };
    using ISystem=System;
    System Systems[]={{1,101,1,{3,4},{11,2,1}},{2,102,0,{8,9},{12,3,1}},{3,103,1,{12,5},{13,1,1}}};
    int Cursor=0;
    System* GetFirstSystem() {Cursor=0;return Systems;}
    System* GetNextSystem() {return ++Cursor<3?Systems+Cursor:nullptr;}
    System const* get_system(unsigned Id) {for(auto const& S:Systems)if(S.NicknameId==Id)return &S;return nullptr;}
}
unsigned char SystemVisits[] = {0, 0, 0, 1};
void GetPlayerVisitFlagsRetail(unsigned Id,unsigned char* Visit,int,int) {
    if(Id<std::size(SystemVisits))*Visit=SystemVisits[Id];
}

template<class T> struct MetaNode {T* Data;};
template<class T> struct TMirrorPropertyBucket {
    struct ListType {bool traverse(MetaNode<T>*& N,bool) {
        static T Offer;static MetaNode<T> Node{&Offer};if(N)return false;N=&Node;return true;
    }} List;
};
struct FRoomRuntime {};
void* GetClientCurrentLocationRuntime() {++BaseLookups;return nullptr;}
unsigned GetRoomRuntimeBaseId(FRoomRuntime*) {return 1;}
TMirrorPropertyBucket<MissionVendorProperties>* GetClientLocationBaseMissionOffers(unsigned) {
    static TMirrorPropertyBucket<MissionVendorProperties> Bucket;return &Bucket;
}
unsigned GetPlayerShipArchetypeIdRetail() {return 1;}
int G_MissionVendorNoMissionsReason=0;
int MiscUtilLoadMaterialLibrary(char const*) {return 1;}
char const* kVideoScreenMesh="Interface\\NeuroNet\\MissionVendor\\MV_videoscreen.3db";
char const* kHeadlineIconMesh="headline";
char const* kMissionIconMeshes[7]={"headline","destroy","station","kill","capture","loot","cargo"};
int G_MissionVendorIconIds[7]{};
uintptr_t PointerArg(void const* P) {return reinterpret_cast<uintptr_t>(P);}
void FmtStrSprintf(FmtStr const* F,wchar_t* Text,int) {swprintf(Text,1024,L"IDS:%u",F->Id);}
void FormatReward(MissionVendorProperties const& O,wchar_t* Text) {swprintf(Text,1024,L"%u",O.IconTextureId);}
void SetFullText(RichTextWin* C,wchar_t const* T) {C->Text=T;}
struct NnMissionVendor : WinControl {
    float BasePosition[3]{};
    int MaterialGroup=-1,Selected=0,ScrollOffset=0,Field_0x374=0,OfferCount=0,Hovered=-1,Clicked=0;
    bool bNoMissions=false;
    FmtStr StatusText;
    MissionVendorProperties* Offers=nullptr;
    char const** IconPaths=nullptr;
    unsigned IconPathCount=0;
    WinControl *Background=nullptr,*CloseButton=nullptr,*Title=nullptr,*AcceptButton=nullptr;
    WinControl *SummaryIcons[5]{},*IconFrames[5]{},*SummaryBoxes[5]{},*SummaryDests[5]{},*SummaryTitles[5]{},*SummaryRewards[5]{};
    WinControl *MissionReject=nullptr,*MissionDest=nullptr,*MissionTitle=nullptr,*MissionReward=nullptr,*MissionIcon=nullptr;
    UiScroll* SummaryScroll=nullptr;
    RichTextWin* FullText=nullptr;
    bool Create(Win3D*,void*) override;
    bool CreateBoard(Win3D*,void*,MissionVendorProperties const*,int);
    void RefreshRows();void ShowSelected();
    void UpdateVideo() {}
    void RevealSelectedOffer() {++Reveals;}
    void LoadOffers() {
        OfferCount=1;Offers=new MissionVendorProperties[1];Offers[0].MissionClass=6;Selected=ScrollOffset=0;
    }
};
