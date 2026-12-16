"""Run production free-look input transitions with mocked device/HUD boundaries."""
import os
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[2]
out = root / 'src/obj/cockpit_handoff_check'
out.mkdir(parents=True, exist_ok=True)
source = (root / 'src/freelancer/Client/cockpit_free_look.cpp').read_text()

def function(signature, source=source):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]

stub = r'''
#include "../../freelancer/Client/cockpit_free_look_state.h"
#include <cassert>
#include <cstdio>
using CockpitFreeLook::State;
State Look;
bool Captured=false,LockedCapture=false,OwnLeftButton=false,EatReleaseFrame=false,EatMoveFrame=false,SavedFlightLock=false;
int SavedX=0,SavedY=0,x=100,y=200;
int& G_CursorX=x;
int& G_CursorY=y;
struct {unsigned Flags=0;} G_Mouse;
constexpr unsigned kMouseClampToSurface=0x10;
bool camera=true,input=true,hover=false,flightLock=false;
bool letterbox=false,transition=false;
struct IObjRW {bool lane=false;void is_using_tradelane(bool* out){*out=lane;}} ship;
void* GetPlayerObjRW(){return &ship;}
bool IsLetterboxVisible(){return letterbox;}
bool IsClientLocationInTransition(){return transition;}
unsigned buttons=0;
int clears=0;
int G_RenderSurfaceWidth=800,G_RenderSurfaceHeight=600,kGameOptInverseMouse=0;
float G_CockpitHeadTurnX=30,G_CockpitHeadTurnY=25;
struct FMouseEvent {bool bMove=false;int ButtonIndex=0;struct {int Byte18=0;} Record;};
bool CameraAvailable(){return camera;}
bool InputAvailable(){return input;}
void GetClientSoftwareCursor(int* a,int* b,int* c){*a=x;*b=y;*c=0;}
void SetClientSoftwareCursor(int a,int b){x=a;y=b;}
unsigned GetClientMouseButtons(){return buttons;}
bool IsMouseFlightLockRequested(){return flightLock;}
bool IsMouseFlightLocked(){return flightLock && !Look.enabled;}
void SetMouseFlightLockRequested(bool value){flightLock=value;}
int GetGameOption(int){return 0;}
void ClearMouseFlightSteering(){++clears;}
bool CanBeginAtCursor(){return Look.enabled && !Look.waitingForRelease && input && !hover;}
void Reset();
'''
checks = r'''
int main(){
    for(bool initialLock : {false,true}) for(bool exitByReset : {false,true}){
        Look={};Captured=LockedCapture=OwnLeftButton=EatReleaseFrame=EatMoveFrame=false;
        camera=input=true;hover=true;buttons=0;flightLock=initialLock;
        Toggle();assert(Look.enabled && SavedFlightLock==initialLock);
        MouseFrame(true,0,0);hover=false;
        flightLock=true;MouseFrame(true,10,0);assert(Captured && LockedCapture);
        // Space must not alter the flight mode saved on entry.
        flightLock=false;MouseFrame(true,0,0);assert(!Captured);
        Look.currentYaw=.2f;
        if(exitByReset)Reset();else Toggle();
        assert(!Look.enabled && !Captured && flightLock==initialLock);
        CockpitHeadMotion::State head;head.yaw=.2f;
        assert(!Look.Step(head,30,25,1.f/60));assert(head.yaw==.2f);
        assert(!MouseFrame(true,7,3));
        FMouseEvent move;move.bMove=true;assert(!ConsumeMouseEvent(move));
        FMouseEvent press;press.Record.Byte18=1;assert(!ConsumeMouseEvent(press));
        FMouseEvent release;assert(!ConsumeMouseEvent(release));
        if(initialLock)assert(x==400 && y==300);
    }
    // Lost camera during a swallowed LMB press: consume its matching release
    // once, then let fresh presses/movement reach normal steering.
    Look={};flightLock=false;buttons=0;hover=false;
    Toggle();MouseFrame(true,0,0);
    FMouseEvent down;down.Record.Byte18=1;buttons=1;
    assert(ConsumeMouseEvent(down));assert(Captured && OwnLeftButton);
    camera=false;MouseFrame(true,0,0);assert(!Look.enabled && !Captured);
    buttons=0;MouseFrame(true,0,0);FMouseEvent up;assert(ConsumeMouseEvent(up));
    camera=true;MouseFrame(true,0,0);
    assert(!ConsumeMouseEvent(down));assert(!ConsumeMouseEvent(up));

    // Keep an existing drag across lane entry, or start looking inside the lane.
    for(bool inLane : {false,true}) for(bool handsFree : {false,true}){
        CockpitHeadMotion::State head;
        ship.lane=inLane;
        flightLock=handsFree;
        x=100;y=200;
        Toggle();
        MouseFrame(true,0,0);
        if(!handsFree){
            buttons=1;
            assert(ConsumeMouseEvent(down));
        }
        int const handoffs=clears;
        for(bool riding : {inLane,true,true,false}){
            ship.lane=riding;
            int const oldX=x,oldY=y;
            x+=10;y-=5;
            assert(MouseFrame(true,10,-5)==!handsFree);
            assert(HidesCursor()==!handsFree && BlocksMouseFlight());
            FMouseEvent move;move.bMove=true;
            assert(ConsumeMouseEvent(move)==!handsFree);
            if(handsFree){
                assert(x==oldX+10 && y==oldY-5);
                assert(!ConsumeMouseEvent(down) && !ConsumeMouseEvent(up));
                FMouseEvent right=down;right.ButtonIndex=1;
                assert(!ConsumeMouseEvent(right));
                right.Record.Byte18=0;
                assert(!ConsumeMouseEvent(right));
            }else{
                assert(x==oldX && y==oldY);
            }
            auto const before=head;
            assert(UpdateHead(head,1.f/60));
            assert(head.yaw<before.yaw && head.pitch>before.pitch);
            assert(Captured && LockedCapture==handsFree && clears==handoffs);
        }
        flightLock=false;
        buttons=0;
        MouseFrame(true,0,0);
        if(!handsFree) assert(ConsumeMouseEvent(up));
        assert(!Captured && Look.enabled);
        if(handsFree) assert(x==140 && y==180);
        Toggle();
        assert(flightLock==handsFree);
    }
    // Promote an LMB drag to Space. The original button-up still belongs to
    // the drag. At the window edge the pointer stops, the head keeps moving.
    flightLock=false;
    Toggle();MouseFrame(true,0,0);
    buttons=1;assert(ConsumeMouseEvent(down) && HidesCursor());
    flightLock=true;
    buttons=0;
    x=810;y=-15;
    assert(!MouseFrame(true,20,-20) && !HidesCursor());
    assert(ConsumeMouseEvent(up));
    assert(!ClampOrRelease(20,-20) && x==799 && y==0);
    float const yaw=Look.targetYaw;
    x+=10;
    assert(!MouseFrame(true,10,0) && Look.targetYaw<yaw);
    assert(!ClampOrRelease(10,0) && x==799);
    Toggle();
    assert(x==799 && y==0 && !BlocksMouseFlight());
    x+=10;
    assert(ClampOrRelease(10,0));
    x=100;y=200;
    // Cinematics and actual location changes still take over the camera.
    for(bool cinematic : {false,true}){
        CockpitHeadMotion::State head;
        flightLock=true;
        Toggle();
        MouseFrame(true,0,0);
        assert(Captured);
        letterbox=cinematic;
        transition=!cinematic;
        assert(!UpdateHead(head,1.f/60));
        assert(!Look.enabled && !Captured);
        letterbox=transition=false;
    }
    puts("PASS: visible Space cursor, HUD clicks, window edges, LMB drag, tradelane entry/exit, cinematic and location reset");
}
'''
body = '\n'.join(function(s) for s in ('bool HidesCursor()', 'bool BlocksMouseFlight()',
    'void ReleaseCursor()', 'void EndDrag()',
    'void BeginDrag(', 'void Toggle()', 'void Reset()', 'void Suspend()',
    'bool MouseFrame(', 'bool ConsumeMouseEvent(', 'bool UpdateHead('))
body += '\nnamespace CockpitFreeLook {\n' + function('bool HandsFree()') + '\n}\n'
body += function('bool ClampOrRelease(', (root / 'src/freelancer/Client/input_manager.cpp').read_text())
(out / 'check.cpp').write_text(stub + body + checks)
vc = Path('C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/MSVC/14.51.36231')
sdk = Path('C:/Program Files (x86)/Windows Kits/10'); version = '10.0.26100.0'
env = dict(os.environ)
env['INCLUDE'] = ';'.join(str(p) for p in [vc/'include'] + [sdk/'Include'/version/x for x in ('ucrt','shared','um')])
env['LIB'] = ';'.join(str(p) for p in [vc/'lib/x86'] + [sdk/'Lib'/version/x/'x86' for x in ('ucrt','um')])
subprocess.run([str(vc/'bin/Hostx64/x86/cl.exe'), '/nologo', '/std:c++17', '/W4', '/WX', '/EHsc', '/MT',
                'check.cpp', '/Fecheck.exe'], cwd=out, env=env, check=True)
subprocess.run([str(out/'check.exe')], cwd=out, check=True)
