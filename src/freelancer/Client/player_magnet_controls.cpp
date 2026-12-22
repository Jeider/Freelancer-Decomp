#include "player_magnet_controls.h"
#include "player_magnet.h"
#include "magnet_rotation_drag.h"
#include "../../Common/cargo_loading_native.h"
#include "common_iface.h"
#include "client_environment.h"
#include "game_options.h"
#include "globals.h"
#include "hud_command_dispatch.h"
#include "hud_status_core.h"
#include "hud_skills.h"
#include "hud_target.h"
#include "hud_tilt.h"
#include "hud_widescreen.h"
#include "input_manager.h"
#include "menu_universe_base.h"
#include "nn_modal.h"
#include "nn_text_control.h"
#include "player_behavior.h"
#include "nomad_config.h"
#include "space_camera.h"
#include "space_letterbox.h"
#include "space_state.h"
#include "texture_shapes.h"
#include "win3d_engine_submit.h"
#include "win3d_immediate.h"
#include "win3d_render.h"
#include "wire_controls.h"
#include <cwchar>

namespace PlayerMagnetControls
{
namespace
{
using namespace MagnetRotation;
Drag drag;
bool ownsLeft=false;
bool rotationGuides=false;
unsigned draggedTarget=0;
int hovered=-1;
constexpr int Segments=64;
constexpr float Colors[3][3]={{1,.25f,.2f},{.25f,1,.3f},{.25f,.6f,1}};

bool Visible()
{
    return g_client.current_state==GetSpaceState() && !IsSpaceInitInProgress() && GetPlayerObjRW() &&
        GetGameOption(kGameOptInterfaceGroup) && GetGameOption(kGameOptHud) &&
        GetGameOption(kGameOptNeuronet) && GetClientMouseCursorDrawFlag() &&
        !G_bNnScreenUp && !IsLetterboxVisible() && !IsClientLocationInTransition() &&
        !IsClientServerTickPaused() && G_ModalCaptureCount==0 && !HudGetInputFocus() &&
        ClientInputIsActive() && GetForegroundWindow()==g_client.window;
}
struct Frame
{
    CETractor* tractor=nullptr;
    M basis;
    V center;
    double radius=0;
    unsigned target=0;
};
bool ReadFrame(Frame& f)
{
    f.tractor=PlayerMagnet::ActiveTractor();
    if (!f.tractor) return false;
    Transform pose;Vector minimum,maximum;
    if (!TractorMagnet::GetHeldPose(*f.tractor,pose,minimum,maximum)) return false;
    auto transform=CargoLoadingMath::frame(pose);
    f.basis=transform.r;
    f.center=transform.point((CargoLoadingMath::v(minimum)+CargoLoadingMath::v(maximum))*.5);
    f.radius=(std::max)(8.,(CargoLoadingMath::v(maximum)-CargoLoadingMath::v(minimum)).length()*.6+2);
    f.target=TractorMagnet::GetTarget(*f.tractor);
    return f.target!=0;
}
bool Project(FSpaceCamera* camera,V point,Point& out)
{
    float world[]={float(point.x),float(point.y),float(point.z)},x=0,y=0,z=0;
    if (!camera->Project(&x,&y,&z,world)) return false;
    out={x,y};return std::isfinite(x) && std::isfinite(y);
}
Point Cursor()
{
    int x=0,y=0,z=0;GetClientSoftwareCursor(&x,&y,&z);return {double(x),double(y)};
}
bool OverHud(Point cursor)
{
    if (!Win3DGetCamera()) return true;
    float ray[3];
    Win3DUnprojectScreenRayDir(Win3DGetCamera(),float(cursor.x),float(cursor.y),ray);
    return Win3DAnyCaptured() || Win3DPick(ray)!=nullptr;
}
int Pick(FSpaceCamera* camera,Frame const& f,Point cursor,double& angle)
{
    double nearest=27;
    int found=-1;
    for (int axis=0;axis<3;++axis)
        for (int i=0;i<Segments;++i)
        {
            double start=2*Pi*i/Segments,end=2*Pi*(i+1)/Segments;
            Point a,b;
            if (!Project(camera,RingPoint(f.center,f.basis,axis,f.radius,start),a) ||
                !Project(camera,RingPoint(f.center,f.basis,axis,f.radius,end),b)) continue;
            double fraction=0,distance=SegmentDistance(cursor,a,b,fraction);
            if (distance<nearest) {nearest=distance;found=axis;angle=start+(end-start)*fraction;}
        }
    return found;
}
bool CursorAngle(FSpaceCamera* camera,Frame const& f,Point cursor,double& angle)
{
    float ray[3];camera->Unproject(ray,float(cursor.x),float(cursor.y));
    auto* eye=camera->GetPosition();
    return PlaneAngle({eye[0],eye[1],eye[2]},{ray[0],ray[1],ray[2]},f.center,drag.basis,drag.axis,angle);
}
enum class Action { Align, RotationGuides };
class ActionButton final:public PatternWireButtonControl
{
    Action action;
    unsigned target=0;
    bool usable=false;
public:
    explicit ActionButton(Action value):action(value) {}
    void Refresh(bool show,unsigned id)
    {
        usable=show && id!=0;
        if (!usable || id!=target)
        {
            Win3DRemoveCapture(this);ButtonState&=~1u;WireState&=~7u;
        }
        target=id;SetProperty(1,!show,0);
        SetProperty(0xc,action==Action::RotationGuides && rotationGuides,0);
        unsigned char const grey[4]={128,128,128,255};
        SetProperty(0x33,reinterpret_cast<uintptr_t>(grey),!usable);
        unsigned long const textColour=usable ? 0xfffffffful : 0xff808080ul;
        if (auto* label=dynamic_cast<NnTextControl*>(FindChild("ActionText")))
            label->SetProperty(0x33,reinterpret_cast<uintptr_t>(&textColour),1);
    }
    bool MouseEvent(FWin3DMouseEvent const* event) override
    {
        // A disabled action still consumes clicks, like a blocked hardware skill.
        if (!usable) return true;
        return WireButtonControl::MouseEvent(event);
    }
    void Activate() override
    {
        Frame f;
        if (!usable || !(Flags&kWin3DVisible) || !Visible() || HudIsMousePickBlocked() ||
            !ReadFrame(f) || target!=f.target) return;
        Cancel();
        if (action==Action::Align) TractorMagnet::AlignSide(*f.tractor);
        else
        {
            rotationGuides=!rotationGuides;
            SetProperty(0xc,rotationGuides,0);
        }
    }
    void Draw() override
    {
#ifdef FREELANCER_WIDESCREEN_SUPPORT
        FWidescreenHudShiftScope const shift(WidescreenHudShiftPixelsFor(this),true);
        HudTilt::DrawScope const tilt(this);
#endif
        if (Visible()) PatternWireButtonControl::Draw();
    }
};
}

void Cancel()
{
    drag.Reset();draggedTarget=0;hovered=-1;
    // A press already consumed by this gesture still owns its eventual release.
}
void Reset()
{
    Cancel();
    rotationGuides=false;
}
void Tick()
{
    if (ownsLeft && !(GetClientMouseButtons()&1u)) {ownsLeft=false;Cancel();}
    Frame f;
    if (!rotationGuides || !Visible() || !ReadFrame(f)) {Cancel();return;}
    if (drag.axis>=0 && f.target!=draggedTarget) Cancel();
    if (drag.axis<0 && !ownsLeft)
    {
        Point cursor=Cursor();double angle=0;
        auto* camera=GetActiveSpaceCamera();
        hovered=camera && !OverHud(cursor) ? Pick(camera,f,cursor,angle) : -1;
    }
}
// Hover only highlights the ring. Flight is blocked after an actual drag press.
bool BlocksMouseFlight() {return ownsLeft || (rotationGuides && drag.axis>=0);}
bool ConsumeMouseEvent(FMouseEvent const& event)
{
    if (!event.bMove && event.ButtonIndex==0 && !event.Record.Byte18 && ownsLeft)
    {
        ownsLeft=false;Cancel();return true;
    }
    Frame f;
    auto* camera=GetActiveSpaceCamera();
    if (!rotationGuides || !camera || !Visible() || !ReadFrame(f))
    {
        Cancel();return ownsLeft && (event.bMove || event.ButtonIndex==0);
    }
    Point cursor=Cursor();
    if (drag.axis>=0 && f.target!=draggedTarget) Cancel();
    if (event.bMove && drag.axis>=0)
    {
        double angle=0;bool hasAngle=CursorAngle(camera,f,cursor,angle);
        drag.Move(cursor,hasAngle,angle,(GetKeyState(VK_SHIFT)&0x8000)!=0);
        Transform desired=CargoLoadingMath::native(CargoLoadingMath::T{drag.Orientation(),{}});
        TractorMagnet::SetOrientation(*f.tractor,desired.Rotation);
        return true;
    }
    if (!event.bMove && event.ButtonIndex==0 && event.Record.Byte18 && !ownsLeft && !OverHud(cursor))
    {
        double angle=0;int axis=Pick(camera,f,cursor,angle);
        if (axis<0) return false;
        drag.Reset();drag.axis=axis;drag.basis=f.basis;drag.previous=cursor;
        drag.plane=CursorAngle(camera,f,cursor,drag.previousAngle);
        Point a,b;
        if (Project(camera,RingPoint(f.center,f.basis,axis,f.radius,angle-.05),a) &&
            Project(camera,RingPoint(f.center,f.basis,axis,f.radius,angle+.05),b))
            drag.tangent={(b.x-a.x)/.1,(b.y-a.y)/.1};
        else drag.tangent={100,0};
        ownsLeft=true;draggedTarget=f.target;hovered=axis;
        return true;
    }
    return ownsLeft && (event.bMove || event.ButtonIndex==0);
}
void Draw(CETractor& tractor,FSpaceCamera* camera)
{
    Frame f;
    if (!rotationGuides || !Visible() || !ReadFrame(f) || f.tractor!=&tractor) return;
    auto* shape=G_EffectShapeDB.Find("line");if (!shape) return;
    auto* eye=camera->GetPosition();
    FWin3DFuzzyLine line={};line.Texture=shape->Texture;line.SideScale=1;
    for (int i=0;i<3;++i) line.EyePos[i]=eye[i];
    Win3DApplyCamera(AsCamera(camera));
    Win3DDisable(kWin3DDepthTest);Win3DSetDepthWrite(0);Win3DDisable(kWin3DCullFace);
    for (int axis=0;axis<3;++axis)
    {
        bool selected=axis==(drag.axis>=0 ? drag.axis : hovered);
        line.Width=float(3*f.radius*(selected ? .026 : .014));
        for (int i=0;i<3;++i) line.Color[i]=selected ? (Colors[axis][i]+1)*.5f : Colors[axis][i];
        M const& basis=drag.axis==axis ? drag.basis : f.basis;
        for (int i=0;i<Segments;++i)
        {
            V a=RingPoint(f.center,basis,axis,f.radius,2*Pi*i/Segments);
            V b=RingPoint(f.center,basis,axis,f.radius,2*Pi*(i+1)/Segments);
            line.Start[0]=float(a.x);line.Start[1]=float(a.y);line.Start[2]=float(a.z);
            line.End[0]=float(b.x);line.End[1]=float(b.y);line.End[2]=float(b.z);
            Win3DDrawFuzzyLine(&line);
        }
    }
    Win3DEnable(kWin3DDepthTest);Win3DSetDepthWrite(1);Win3DEnable(kWin3DCullFace);Win3DDisable(kWin3DBlend);
}
bool InitHud(WinControl* host)
{
    float zero[3]={},half[3]={.09f,.014f,0};
    bool ru=_stricmp(NomadLegacyLanguage(),"ru")==0;
    unsigned long white=0xffffffff;
    for (auto action:{Action::Align,Action::RotationGuides})
    {
        bool align=action==Action::Align;
        auto* button=new ActionButton(action);
        if (!button->Create(host,nullptr)) {delete button;return false;}
        button->SetName(align ? "MagnetAlign" : "MagnetRotationGuides");
        button->Init("ui_item_select",zero,half,0,0,0,0,0xf);
        auto* label=static_cast<NnTextControl*>(button->CreateTextControl("ActionText","SubHeader",
            zero,nullptr,.18f,.02f,1,0,1,0,1));
        if (!label) return false;
        label->SetText(align ?
            (ru ? L"\u0411\u043e\u043a\u043e\u043c \u043a \u043a\u043e\u0440\u0430\u0431\u043b\u044e" : L"Face ship sideways") :
            (ru ? L"\u041e\u0441\u0438 \u0432\u0440\u0430\u0449\u0435\u043d\u0438\u044f" : L"Rotation guides"));
        label->SetProperty(1,0,0);
        label->Flags&=~(kWin3DPickable|kWin3DActive);label->SetOffset(-.09f,.008f,0);
        label->SetProperty(0x33,reinterpret_cast<uintptr_t>(&white),1);
        button->Refresh(false,0);
    }
    auto* hint=static_cast<NnTextControl*>(host->CreateTextControl("MagnetRotateHint","SubHeader",
        zero,nullptr,.26f,.02f,1,0,1,0,1));
    if (!hint) return false;
    hint->Flags&=~(kWin3DPickable|kWin3DActive);
    hint->SetProperty(0x33,reinterpret_cast<uintptr_t>(&white),1);hint->SetProperty(1,1,0);
    return true;
}
void UpdateHud(WinControl* host,bool visible,float rowY)
{
    bool show=visible && Visible() && PlayerMagnet::ActiveTractor()!=nullptr;
    Frame f;bool usable=show && ReadFrame(f);
    float const top=rowY+HudSkills::HalfHeight;
    float y=top+.025f;
    for (auto* name:{"MagnetAlign","MagnetRotationGuides"})
    {
        if (auto* button=dynamic_cast<ActionButton*>(host->FindChild(name)))
        {
            if (show) button->SetOffset(HudSkills::Right-.09f,y,0);
            button->Refresh(show,usable ? f.target : 0);
        }
        y+=.036f;
    }
    auto* hint=dynamic_cast<NnTextControl*>(host->FindChild("MagnetRotateHint"));
    if (!hint) return;
    hint->SetProperty(1,!usable || !rotationGuides,0);if (!usable || !rotationGuides) return;
    hint->SetOffset(HudSkills::Right-.26f,top+.098f,0);
    bool ru=_stricmp(NomadLegacyLanguage(),"ru")==0;
    wchar_t text[96];
    if (drag.axis>=0) swprintf_s(text,L"%lc: %.0f\u00b0  |  Shift: x0.25",L"XYZ"[drag.axis],drag.angle*180/Pi);
    else if (hovered>=0) swprintf_s(text,ru ? L"%lc: \u0442\u044f\u043d\u0438\u0442\u0435 \u043a\u043e\u043b\u044c\u0446\u043e \u043c\u044b\u0448\u044c\u044e" : L"%lc: drag this ring",L"XYZ"[hovered]);
    else swprintf_s(text,ru ? L"\u041b\u041a\u041c: \u043f\u043e\u0432\u043e\u0440\u043e\u0442 X / Y / Z" : L"Drag a ring: X / Y / Z");
    hint->SetText(text);
}
void DrawHud(WinControl* host)
{
    for (auto* name:{"MagnetAlign","MagnetRotationGuides","MagnetRotateHint"})
        if (auto* control=host->FindChild(name)) control->Draw();
}
}
