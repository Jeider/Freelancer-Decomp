#pragma once
#include "button_mover.h"
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>

struct FVector {float X=0,Y=0,Z=0;};
struct FMatrix {float D[3][3]={{1,0,0},{0,1,0},{0,0,1}};};
struct FTransform {FMatrix Rotation;FVector Translation;};
class WinControl {
public:
    FTransform frame;
    struct {void* EngineInstance;} MeshHolder{&frame};
    float Offset[3]={};
    void SetOffset(float x,float y,float z){Offset[0]=x;Offset[1]=y;Offset[2]=z;frame.Translation={x,y,z};}
    void SetProperty(int message,uintptr_t value,uintptr_t){
        assert(message==6);
        auto* position=reinterpret_cast<float const*>(value);
        SetOffset(position[0],position[1],position[2]);
    }
};
struct Engine {
    float const* GetInstanceTransform(void* instance){return reinterpret_cast<float const*>(instance);}
    void SetInstanceMatrix(void* instance,FTransform const* matrix){*static_cast<FTransform*>(instance)=*matrix;}
    void UpdateInstance(void*,int,void*){}
} mockEngine;
namespace DALib {Engine* Engine=&mockEngine;}
struct I3DMathEngine {
    void Scale(FMatrix& out,FMatrix const& in,float scale){
        for(int row=0;row<3;++row)for(int col=0;col<3;++col)out.D[row][col]=in.D[row][col]*scale;
    }
} mockMath;
I3DMathEngine* Acquire3DMathEngine(){return &mockMath;}
double frameTime=1./60;
double GetClientFrameTimeCapped(){return frameTime;}
constexpr float AnimSeconds=.3f;

// Only the UI/engine boundary is replaced. The mover, scaler and both panels'
// completion callbacks below are compiled directly from production sources.
struct PanelFixture:ButtonMover,ButtonScaler {
    enum class Motion {None,OpeningSlide,OpeningScale,ClosingScale,ClosingSlide};
    Motion motion=Motion::None;
    WinControl panel,icon;
    WinControl* ViewPanel=&panel;
    WinControl* background=&panel;
    WinControl* slideIcon=&icon;
    WinControl* openButton=&icon;
    FVector center{.152f,-.300f,-1};
    FVector IconHome()const{return {center.X,-.370f,0};}
    bool open=false,collapsed=true;
    struct {void Opened(){}} windowState;
    PanelFixture(){panel.SetOffset(center.X,center.Y,-1);}
};
struct HUD_Health:PanelFixture {
    void OnMoveFinished()override;
    void OnScaleFinished()override;
};
struct HUD_Targeting:PanelFixture {
    void OnMoveFinished()override;
    void OnScaleFinished()override;
};
