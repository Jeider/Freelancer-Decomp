// Recording boundary for the production board builders and cargo window.
// No game, renderer or server is started by this test.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include <cstdint>
#include "cargo_route_ids.h"
#include "cargo_route_bridge.h"

constexpr unsigned kWin3DActive=1, kWin3DVisible=2, kWin3DPickable=4;
struct FWin3DMouseEvent {};
struct FmtStr {
    unsigned Id=0;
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
    float Position[3]{}, Offset[3]{}, HalfExtents[3]{}, HitOffset[3]{};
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
    virtual bool MouseEvent(FWin3DMouseEvent const*) {return false;}
    WinControl* AsWinControl();
    void SetName(char const* Value) {Name=Value;}
    Win3D* FindChild(char const* Value) {
        for(auto* C=ChildHead;C;C=C->NextSibling)if(C->Name==Value)return C;
        return nullptr;
    }
    void SetOrientation(float const* Value) {memcpy(Orientation,Value,sizeof(Orientation));}
    bool IsDescendantOf(Win3D* Up) {for(auto* P=Parent;P;P=P->Parent)if(P==Up)return true;return false;}
    void CaptureMouse();
    void* AsHudCmdHandler() {return this;}
};
struct WinControl : Win3D {
    unsigned char bCaptured=0;
    void CaptureMouse();
    void ReleaseMouse();
    std::string MeshPath;
    WinControl* MeshHolder=this;
    unsigned ToolTipIds=0, TextIds=0;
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
        }
        return 1;
    }
    template<class T> T* Add(char const* Name,float const* Pos) {
        auto* C=new T;C->Create(this,nullptr);C->SetName(Name);
        memcpy(C->Offset,Pos,sizeof(C->Offset));return C;
    }
    WinControl* CreateStaticControl(char const* Name,char const* Mesh,float const* Pos,
        char const*,float const* Half,int,int,int,int,int,int,int,int,int,int,float const*) {
        auto* C=Add<WinControl>(Name,Pos);C->MeshPath=Mesh;memcpy(C->HalfExtents,Half,sizeof(C->HalfExtents));return C;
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
struct NnTextControl : WinControl {void SetIds(unsigned Id) {TextIds=Id;}};
struct UiScroll : WinControl {};
struct RichTextWin : WinControl {};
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
void HudPushInputFocus(void*) {++FocusCount;}
void HudPopInputFocus(void*) {--FocusCount;}
void HudPushCancelHandler(void*,int) {++CancelCount;}
void HudRemoveCancelHandler(void*,int) {--CancelCount;}
unsigned Revision=1;
unsigned GetGameSessionLoadRevision() {return Revision;}
CargoRoute::Packet Response;
bool CargoRouteRequest(CargoRoute::Packet& P) {
    if(P.command==CargoRoute::Command::Accept) {++Accepts;P.result=CargoRoute::Result::Granted;}
    else P=Response;
    return true;
}
float MouseRay[3]{0,0,-1};
void Win3DGetMouseRay(float* P) {memcpy(P,MouseRay,sizeof(MouseRay));}
struct Vertex {float X,Y,Z;};
std::vector<Vertex> Drawn;
constexpr int kWin3DQuads=7,kWin3DTexture2D=1,kWin3DDepthTest=2;
void Win3DBegin(int) {} void Win3DEnd() {}
void Win3DVertex3f(float X,float Y,float Z) {Drawn.push_back({X,Y,Z});}
void Win3DColor4f(float,float,float,float) {}
void Win3DEnable(int) {} void Win3DDisable(int) {}
void Win3DBindModelview(void*,float const*) {}
namespace Universe {
    struct FSystemConnection {unsigned ObjectId=0,GotoSystemId=0,Visit=0;};
    struct System {
        unsigned NicknameId,StridName,Visit;
        struct Pos {float x,y;} Position;
        FSystemConnection Link;
        unsigned GetVisit() {return Visit;}
        Pos* GetPos() {return &Position;}
        int GetConnectionCount() {return 1;}
        void GetConnection(int,FSystemConnection* Out) {*Out=Link;}
    };
    System Systems[]={{1,101,1,{3,4},{11,2,1}},{2,102,0,{8,9},{12,3,1}},{3,103,1,{12,5},{13,1,1}}};
    int Cursor=0;
    System* GetFirstSystem() {Cursor=0;return Systems;}
    System* GetNextSystem() {return ++Cursor<3?Systems+Cursor:nullptr;}
}
void GetPlayerVisitFlagsRetail(unsigned,unsigned char* Visit,int,int) {*Visit=0;}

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
