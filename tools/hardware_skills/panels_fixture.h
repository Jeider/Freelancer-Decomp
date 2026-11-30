#pragma once
#include "fixture.h"
#include "hud_interface_ids.h"
#include "targeting_window_state.h"

struct FVector {float X=0,Y=0,Z=0;};
enum class TargetingProjection {Vanilla,Fit,Top,Right};
unsigned projectionPreference=0;
bool savedOpen=false;
unsigned GetSavedTargetingProjection(){return projectionPreference;}
void SetSavedTargetingProjection(unsigned p){projectionPreference=p;}
void SetSavedTargetingWindowOpen(bool open){savedOpen=open;}

struct HudTarget:WinControl,ButtonMover,ButtonScaler {
    WinControl anchor,target,scan,formation,toggle;
    WinControl* ToggleButton=&toggle;
    FVector HomePosition{-.296f,-.367f,0};
    WinControl* ContactListButton=&anchor;
    WinControl* TargetButton=&target;
    WinControl* ScanButton=&scan;
    WinControl* FormationButton=&formation;
    bool bExpanded=true;
    struct {void* target(){return this;}} ViewObject;
    int viewDraws=0;
    void DrawTargetingView(FVector,float,float,TargetingProjection){++viewDraws;}
};

struct HUD_Targeting:WinControl,ButtonMover,ButtonScaler {
    static constexpr int ProjectionCount=4;
    HudTarget host;
    WinControl reservation,close,panel,views[4];
    NnButtonControl slide;
    WinControl* teamSlot=&reservation;
    WinControl* windowButton=nullptr;
    WinControl* openButton=&slide;
    WinControl* closeButton=&close;
    WinControl* background=&panel;
    WinControl* projections[4]={&views[0],&views[1],&views[2],&views[3]};
    struct {WinControl* button=nullptr;} subtargetButtons[2];
    TargetingWindowState windowState;
    TargetingProjection projection=TargetingProjection::Vanilla;
    FVector center{-.152f,-.300f,-1},viewCenter{};
    static constexpr float ViewHalfWidth=.084f,ViewHalfHeight=.06f;
    bool mockVisible=true,collapsed=true;
    HudTarget* Source()const{return const_cast<HudTarget*>(&host);}
    bool CanShow(){return mockVisible;}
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
