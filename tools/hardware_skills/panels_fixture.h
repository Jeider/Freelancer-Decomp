#pragma once
#include "fixture.h"
#include "hud_interface_ids.h"
#include "targeting_window_state.h"

struct FVector {float X=0,Y=0,Z=0;};
enum class TargetingProjection {Vanilla,Fit,Top,Right};
unsigned projectionPreference=0;
bool savedOpen=false;
unsigned GetSavedTargetingProjection(){return projectionPreference;}
double GetClientAccumulatedTime(){return 1.0;}
void SetSavedTargetingProjection(unsigned p){projectionPreference=p;}
void SetSavedTargetingWindowOpen(bool open){savedOpen=open;}

using HudTargetBase=WinControl;
struct HudTarget:HudTargetBase,ButtonMover,ButtonScaler {
    NnButtonControl anchor;
    WinControl target,scan,formation,toggle,comm,background;
    WinControl* CommButton=&comm;
    WinControl* TradeButton=nullptr;
    WinControl* ViewPanel=&background;
    WinControl* ToggleButton=&toggle;
    FVector HomePosition{-.296f,-.367f,0};
    WinControl* ContactListButton=&anchor;
    WinControl* TargetButton=&target;
    WinControl* ScanButton=&scan;
    WinControl* FormationButton=&formation;
    bool bExpanded=true;
    int Mode=0;
    unsigned objectId=0;
    unsigned TargetingObjectId()const{return objectId;}
    void Slot12(){assert(false);} // Switching lists must leave the panel open.
    bool OnEvent(unsigned);
    int GetMode(bool);
    void UpdateViewControls();
    void Draw()override;
    struct {void* target(){return this;}} ViewObject;
    bool TargetingBlinkEnabled()const{return true;}
    int viewDraws=0;
    void DrawTargetingView(FVector,float,float,TargetingProjection){++viewDraws;}
};
bool TargetingOwnsContent(HudTarget*){return true;}
void TargetingUpdateHostButtons(HudTarget*){} // Called directly on the panel in the test.

struct HUD_Targeting:WinControl,ButtonMover,ButtonScaler {
    static constexpr int ProjectionCount=4;
    HudTarget host;
    WinControl reservation,panel;
    NnButtonControl slide,close,views[4];
    WinControl* teamSlot=&reservation;
    WinControl* windowButton=nullptr;
    WinControl* openButton=&slide;
    WinControl* closeButton=&close;
    WinControl* background=&panel;
    WinControl* projections[4]={&views[0],&views[1],&views[2],&views[3]};
    struct {WinControl* button=nullptr;} subtargetButtons[2];
    TargetingWindowState windowState;
    unsigned blinkingTarget=0;
    double blinkStart=0;
    TargetingProjection projection=TargetingProjection::Vanilla;
    FVector center{-.152f,-.300f,-1},viewCenter{};
    static constexpr float ViewHalfWidth=.084f,ViewHalfHeight=.06f;
    bool mockVisible=true,collapsed=true;
    HudTarget* Source()const{return const_cast<HudTarget*>(&host);}
    bool CanShow(){return mockVisible && !NnScreenHidesFlightHud();}
    bool IsAnimating(){return mockMoving||mockScaling;}
    void ReconcileVisibility(){if(!IsAnimating())collapsed=!windowState.open;}
    bool CreateWindowButton();
    FVector IconHome()const;
    void UpdateHostButtons();
    void UpdateButtons();
    void SetWindowOpen(bool);
    void Draw()override;
    intptr_t SetProperty(int,uintptr_t,uintptr_t)override;
};
