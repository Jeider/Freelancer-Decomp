#pragma once
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <initializer_list>

constexpr unsigned char kToolTipAnchorAbove=2;
struct FVector {float X=0,Y=0,Z=0;};
struct FMatrix {float values[9];};
struct FSpaceCamera {
    int Viewport[4]={0,0,1280,1024};
    float ScreenCenterX=640,ScreenCenterY=512,XScale=1280,YScale=-1280,ZNear=.1f;
    float World[9]={1,0,0,0,1,0,0,0,1};
} camera;
FSpaceCamera* GetWin3DSceneCamera(){return &camera;}
struct Math {void TransformMatrix(FVector& out,FMatrix const&,FVector const& in){out=in;}} math;
Math* G_ToolTipMath=nullptr;
Math* Acquire3DMathEngine(){return &math;}
void Win3DTransformByMatrix(FVector& out,FMatrix const&,FVector const& in){out=in;}
void Win3DScreenToNearPlane(FSpaceCamera* c,FVector& out,float x,float y){
    out.X=(x-c->ScreenCenterX)/c->XScale*c->ZNear;
    out.Y=(y-c->ScreenCenterY)/c->YScale*c->ZNear;out.Z=-c->ZNear;
}
float cursorRay[3]={0,0,-1};
void Win3DGetMouseRay(float* ray){memcpy(ray,cursorRay,sizeof(cursorRay));}
struct Font {int width=180,height=18;};
void FontStringSetScale(Font*,float,float){}
void FontStringGetExtent(Font* f,int* out){out[0]=f->width;out[1]=f->height;}
struct FToolTipHoverInfo {unsigned char bLive=0;float WorldPos[3]={},HalfExtents[3]={};};
struct NnToolTipControl {
    Font Text;float Position[3]={0,0,-1},OffsetY_=-42,TextScale=.0011f;
    void SetPosition(float const* p){memcpy(Position,p,sizeof(Position));}
    void RepositionAfterCaption(FToolTipHoverInfo const* info);
};
