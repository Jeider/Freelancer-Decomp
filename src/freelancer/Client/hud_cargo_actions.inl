// Included by hud_target_panel.cpp. A cached, bottom-up list attached to HUD_Target.
namespace CargoActions {
using CargoLoadingTest::Command;
using CargoLoadingTest::ServiceResult;
struct Action {Command command;char const* name;unsigned caption,granted;};
Action const Actions[]={
    {Command::RequestLoading,"CargoRequestLoading",CargoLoadingIds::RequestLoading,CargoLoadingIds::LoadingGranted},
    {Command::RequestUnloading,"CargoRequestUnloading",CargoLoadingIds::RequestUnloading,CargoLoadingIds::UnloadingGranted}
};
struct RouteAction {CargoRoute::Command command;char const* name;unsigned caption;};
RouteAction const RouteActions[]={
    {CargoRoute::Command::Ships,"RouteShips",CargoRouteIds::Ships},
    {CargoRoute::Command::Query,"RouteContract",CargoRouteIds::Contract},
    {CargoRoute::Command::Pickup,"RoutePickup",CargoRouteIds::Pickup},
    {CargoRoute::Command::Deliver,"RouteDeliver",CargoRouteIds::Deliver}
};

class RouteButton final:public PatternWireButtonControl {
    HudTarget* host;
    RouteAction action;
    CargoRoute::Command command;
    unsigned target=0;
    bool usable=false;
public:
    RouteButton(HudTarget* parent,RouteAction value):host(parent),action(value),command(value.command) {}
    void Refresh(bool show,unsigned object,bool enabled) {
        if(!show || !enabled || target!=object) {Win3DRemoveCapture(this);ButtonState&=~1u;WireState&=~7u;}
        target=object;usable=show && enabled;command=action.command;
        unsigned caption=action.caption;
        SetProperty(1,!show,0);unsigned char grey[4]{128,128,128,255};
        SetProperty(0x33,reinterpret_cast<uintptr_t>(grey),!usable);
        if(auto* label=static_cast<NnTextControl*>(FindChild("ActionText"))) {
            wchar_t text[128]{};GetIdsStringWWithRawFallback(caption,text,128);label->SetText(text);
            unsigned long color=usable?0xfffffffful:0xff808080ul;
            label->SetProperty(0x33,reinterpret_cast<uintptr_t>(&color),1);
        }
    }
    bool MouseEvent(FWin3DMouseEvent const* event) override {return usable?WireButtonControl::MouseEvent(event):true;}
    void Activate() override {
        if(!usable || !(Flags&kWin3DVisible) || HudIsMousePickBlocked() || host->TargetingObjectId()!=target)return;
        if(command==CargoRoute::Command::Ships) {NnCargoShipOpen(target);return;}
        if(command==CargoRoute::Command::Query) {NnCargoContractOpen(target);return;}
        CargoRoute::Packet p;p.command=command;p.target=target;
        if(!CargoRouteRequest(p))return;
        unsigned ids=CargoRouteIds::Unavailable;
        if(p.result==CargoRoute::Result::OutOfRange)ids=CargoRouteIds::Approach;
        if(p.result==CargoRoute::Result::Granted)ids=CargoRouteIds::Granted;
        wchar_t text[256]{};GetIdsStringWWithRawFallback(ids,text,256);NnArrivalTextShowCaption(text);
    }
};

class Button final:public PatternWireButtonControl {
    HudTarget* host;
    Action action;
    unsigned target=0;
    bool usable=false;
public:
    Button(HudTarget* parent,Action value):host(parent),action(value) {}
    void Refresh(bool show,unsigned object,bool enabled,bool granted) {
        if (!show || !enabled || target!=object) {
            Win3DRemoveCapture(this);ButtonState&=~1u;WireState&=~7u;
        }
        target=object;usable=show && enabled;SetProperty(1,!show,0);
        unsigned char const grey[4]={128,128,128,255};
        SetProperty(0x33,reinterpret_cast<uintptr_t>(grey),!usable);
        if (auto* label=static_cast<NnTextControl*>(FindChild("ActionText"))) {
            wchar_t text[128]{};GetIdsStringWWithRawFallback(granted?action.granted:action.caption,text,128);
            label->SetText(text);label->SetProperty(1,!show,0);
            unsigned long color=usable?0xfffffffful:0xff808080ul;
            label->SetProperty(0x33,reinterpret_cast<uintptr_t>(&color),1);
        }
    }
    bool MouseEvent(FWin3DMouseEvent const* event) override {
        return usable?WireButtonControl::MouseEvent(event):true;
    }
    void Activate() override {
        if (!usable || !(Flags&kWin3DVisible) || HudIsMousePickBlocked() || host->TargetingObjectId()!=target) return;
        CargoLoadingTest::Packet p;p.command=action.command;p.serviceTarget=target;
        if (!PlayerCargoLoading::Service(p)) return;
        unsigned ids=action.granted;
        if (p.serviceResult==ServiceResult::OutOfRange) ids=CargoLoadingIds::ServiceRange;
        else if (p.serviceResult==ServiceResult::Complete) ids=CargoLoadingIds::ServiceComplete;
        else if (p.serviceResult!=ServiceResult::Granted) ids=CargoLoadingIds::ServiceUnavailable;
        wchar_t text[256]{};GetIdsStringWWithRawFallback(ids,text,256);NnArrivalTextShowCaption(text);
    }
};
class Panel final:public WinControl {
public:
    HudTarget* host;
    unsigned openedTarget=0;
    explicit Panel(HudTarget* parent):host(parent) {}
    bool Init() {
        if (!Create(host,nullptr)) return false;
        SetName("CargoActions");Flags&=~kWin3DPickable;
        NnCargoContractPrepare();
        float zero[3]{},half[3]={.115f,.014f,0};
        for (auto action:Actions) {
            auto* button=new Button(host,action);
            if (!button->Create(this,nullptr)) {delete button;return false;}
            button->SetName(action.name);button->Init("ui_item_select",zero,half,0,0,action.caption,0,0xf);
            auto* label=static_cast<NnTextControl*>(button->CreateTextControl("ActionText","SubHeader",
                zero,nullptr,.23f,.022f,1,0,1,0,1));
            if (!label) return false;
            label->SetOffset(-.115f,.009f,0);label->Flags&=~(kWin3DPickable|kWin3DActive);
            button->Refresh(false,0,false,false);
        }
        for(auto action:RouteActions) {
            auto* button=new RouteButton(host,action);
            if(!button->Create(this,nullptr)){delete button;return false;}
            button->SetName(action.name);button->Init("ui_item_select",zero,half,0,0,action.caption,0,0xf);
            auto* label=static_cast<NnTextControl*>(button->CreateTextControl("ActionText","SubHeader",zero,nullptr,.23f,.022f,1,0,1,0,1));
            if(!label)return false;
            label->SetOffset(-.115f,.009f,0);label->Flags&=~(kWin3DPickable|kWin3DActive);
            button->Refresh(false,0,false);
        }
        for (auto name:{"CargoQuotaUnload","CargoQuotaFirst","CargoQuotaSecond"}) {
            auto* label=static_cast<NnTextControl*>(CreateTextControl(name,"HudSmall",zero,nullptr,.25f,.022f,1,0,1,0,1));
            if (!label) return false;
            label->Flags&=~(kWin3DPickable|kWin3DActive);label->SetProperty(1,1,0);
        }
        SetProperty(1,1,0);return true;
    }
    void Refresh() {
        unsigned target=host->TargetingObjectId();
        if (openedTarget!=target) openedTarget=0;
        CargoLoadingTest::Packet p;p.command=Command::ServiceQuery;p.serviceTarget=target;
        bool service=target && PlayerCargoLoading::Service(p);
        CargoRoute::Packet route;route.target=target;
        CargoRoute::TerminalActions actions;
        route.buffer=reinterpret_cast<char*>(&actions);
        route.bufferSize=sizeof(actions);
        bool routeService=target && CargoRouteRequest(route) && route.result!=CargoRoute::Result::None;
        // A known route terminal owns its Hail range, including the out-of-range case.
        bool quota=route.accepted && !route.outcome && route.objective==target && route.remaining;
        if(routeService)service=route.result==CargoRoute::Result::Ready &&
            (actions.ships || actions.contracts || actions.pickup || actions.deliver || quota);
        if(!service)openedTarget=0;
        bool visible=(host->Flags&kWin3DVisible) && GetGameOption(kGameOptDrawButtonControls) &&
            !IsSpaceInitInProgress() && !IsLetterboxVisible();
        bool animating=host->ButtonMover::IsActive() || host->ButtonScaler::IsActive();
        // Native animation owns the toolbar while it moves. Do not revive its hidden buttons.
        if (service && visible && !animating) host->CommButton->SetProperty(1,0,0);
        else if(routeService && !service && !animating)host->CommButton->SetProperty(1,1,0);
        bool show=visible && service && openedTarget==target && !host->ButtonScaler::IsActive();
        SetProperty(1,!show,0);
        // The minimized toolbar puts Hail farther left, including during the slide.
        // Allow for the quota captions, which extend .005 beyond the buttons.
        constexpr float quotaInset=.12f;
        float x=host->CommButton->Offset[0]+.04f;
        if (!host->bExpanded || host->ButtonMover::IsActive())
            x=(std::max)(x,-.495f+quotaInset);
        float y=host->CommButton->Offset[1]+.052f;
        bool ready=p.serviceResult==ServiceResult::Ready;
        for (unsigned i=0;i<2;++i) {
            auto* button=static_cast<Button*>(FindChild(Actions[i].name));
            std::memcpy(button->AttachPosition,host->CommButton->AttachPosition,sizeof(button->AttachPosition));
            bool granted=i?p.unloadingGranted!=0:p.loadingGranted!=0;
            bool available=ready && !granted && (i?p.unloadRemaining!=0:p.demandRemaining[0]+p.demandRemaining[1]!=0);
            bool display=show && !routeService && available;
            button->SetOffset(x,y,0);
            button->Refresh(display,target,available,granted);
            if(display)y+=.036f;
        }
        bool const available[]={actions.ships,actions.contracts,actions.pickup,actions.deliver};
        static_assert(std::size(available)==std::size(RouteActions));
        for(unsigned i=0;i<std::size(RouteActions);++i) {
            auto* button=static_cast<RouteButton*>(FindChild(RouteActions[i].name));
            std::memcpy(button->AttachPosition,host->CommButton->AttachPosition,sizeof(button->AttachPosition));
            bool display=show && routeService && available[i];
            button->SetOffset(x,y,0);
            button->Refresh(display,target,available[i]);
            if(display)y+=.036f;
        }
        char const* names[]={"CargoQuotaUnload","CargoQuotaFirst","CargoQuotaSecond"};
        for (unsigned i=0;i<3;++i) {
            auto* label=static_cast<NnTextControl*>(FindChild(names[i]));
            std::memcpy(label->AttachPosition,host->CommButton->AttachPosition,sizeof(label->AttachPosition));
            bool display=routeService ? quota && !i : (i?p.demandRemaining[i-1]!=0:p.unloadRemaining!=0);
            label->SetProperty(1,!show || !display,0);
            if(!show || !display)continue;
            label->SetOffset(x-quotaInset,y+.008f,0);
            y+=.022f;
            wchar_t format[160]{},text[256]{};
            if(routeService) {
                GetIdsStringWWithRawFallback(CargoRouteIds::Progress,format,160);swprintf_s(text,format,route.remaining);
            } else if (!i) {
                GetIdsStringWWithRawFallback(CargoLoadingIds::UnloadRemaining,format,160);
                swprintf_s(text,format,p.unloadRemaining);
            } else {
                wchar_t good[128]{};auto* arch=Archetype::GetEquipment(p.demandCommodity[i-1]);
                if (arch) GetIdsStringWWithRawFallback(arch->IdsName,good,128);
                GetIdsStringWWithRawFallback(CargoLoadingIds::DemandRemaining,format,160);
                swprintf_s(text,format,good,p.demandRemaining[i-1],p.demandReserved[i-1]);
            }
            label->SetText(text);
        }
    }
    void Draw() override {
#ifdef FREELANCER_WIDESCREEN_SUPPORT
        FWidescreenHudShiftScope const shift(WidescreenHudShiftPixelsFor(host),true);
#endif
        HudTilt::DrawScope const tilt(host);
        if (Flags&kWin3DVisible) Win3D::Draw();
    }
};
Panel* panel(HudTarget* host) {return static_cast<Panel*>(host->FindChild("CargoActions"));}
void Refresh(HudTarget* host) {if (auto* p=panel(host)) p->Refresh();}
bool Hail(HudTarget* host,unsigned target) {
    auto* menu=panel(host);if (!menu) return false;
    CargoLoadingTest::Packet p;p.command=Command::ServiceQuery;p.serviceTarget=target;
    CargoRoute::Packet route;route.target=target;
    if(CargoRouteRequest(route) && route.result!=CargoRoute::Result::None) {
        if(route.result!=CargoRoute::Result::Ready) {menu->openedTarget=0;menu->Refresh();return true;}
    } else if(!PlayerCargoLoading::Service(p))return false;
    menu->openedTarget=menu->openedTarget==target?0:target;menu->Refresh();return true;
}
}
