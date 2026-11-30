#pragma once
#define TEST_MAGNET_CONTROLS
#include "../hardware_skills/fixture.h"
#include "hud_skills.h"
#include "magnet_rotation_drag.h"
#include "player_magnet_controls.h"
#include <cwchar>

struct Vector {float x=0,y=0,z=0;};
class Matrix {public:float E[3][3]={{1,0,0},{0,1,0},{0,0,1}};};
class Transform {public:Matrix Rotation;Vector Translation;};
#include "cargo_native_test.h"

struct {int current_state=1,window=1;} g_client;
int GetSpaceState(){return 1;}
bool IsClientLocationInTransition(){return false;}
bool IsClientServerTickPaused(){return false;}
int G_ModalCaptureCount=0;
void* HudGetInputFocus(){return nullptr;}
bool ClientInputIsActive(){return true;}
int GetForegroundWindow(){return 1;}
unsigned mouseButtons=0;
unsigned GetClientMouseButtons(){return mouseButtons;}
constexpr int VK_SHIFT=16;
short GetKeyState(int){return 0;}
int mouseX=0,mouseY=0;
void GetClientSoftwareCursor(int* x,int* y,int* z){*x=mouseX;*y=mouseY;*z=0;}
struct FMouseEvent {bool bMove=false;int ButtonIndex=0;struct {bool Byte18=false;} Record;};
struct FSpaceCamera {
    float eye[3]={0,0,0};
    float* GetPosition(){return eye;}
    bool Project(float* x,float* y,float* z,float const* p){*x=p[0]*10;*y=p[1]*10;*z=p[2];return true;}
    void Unproject(float* ray,float x,float y){ray[0]=x/10;ray[1]=y/10;ray[2]=-100;}
} spaceCamera;
FSpaceCamera* GetActiveSpaceCamera(){return &spaceCamera;}
FSpaceCamera* Win3DGetCamera(){return &spaceCamera;}
FSpaceCamera* AsCamera(FSpaceCamera* camera){return camera;}
void Win3DUnprojectScreenRayDir(FSpaceCamera* camera,float x,float y,float* ray){camera->Unproject(ray,x,y);}
bool Win3DAnyCaptured(){return false;}
Win3D* Win3DPick(float*){return nullptr;}
namespace PlayerMagnet {
    CETractor* activeTractor=nullptr;
    CETractor* ActiveTractor(){return activeTractor;}
}
namespace TractorMagnet {
    int alignCalls=0,turnCalls=0;
    bool GetHeldPose(CETractor const& t,Transform& pose,Vector& lo,Vector& hi){
        pose.Translation={0,0,-100};lo={-5,-5,-5};hi={5,5,5};return t.holding;
    }
    bool AlignSide(CETractor&){++alignCalls;return true;}
    bool SetOrientation(CETractor&,Matrix const&){++turnCalls;return true;}
}
struct FWin3DFuzzyLine {void* Texture=nullptr;float SideScale=0,EyePos[3]={},Width=0,Color[3]={},Start[3]={},End[3]={};};
struct Shapes {struct Shape {void* Texture=this;} shape;Shape* Find(char const*){return &shape;}} G_EffectShapeDB;
constexpr int kWin3DDepthTest=1,kWin3DCullFace=2,kWin3DBlend=3;
bool depthTest=true;
int lines=0;
float smallestWidth=1000;
void Win3DApplyCamera(FSpaceCamera*){}
void Win3DDisable(int cap){if(cap==kWin3DDepthTest)depthTest=false;}
void Win3DEnable(int cap){if(cap==kWin3DDepthTest)depthTest=true;}
void Win3DSetDepthWrite(int){}
void Win3DDrawFuzzyLine(FWin3DFuzzyLine const* line){
    assert(!depthTest);++lines;smallestWidth=(std::min)(smallestWidth,line->Width);
}
