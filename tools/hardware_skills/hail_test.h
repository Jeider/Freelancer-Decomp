#pragma once
#include "nn_cargo_contract.h"
#include "cargo_loading_ids.h"
#include "cargo_route_ids.h"

// Supply a full stack of actions and quota lines for each type of Hail service.
namespace PlayerCargoLoading {
bool Service(CargoLoadingTest::Packet& p) {
    if(p.serviceTarget!=1)return false;
    p.serviceResult=CargoLoadingTest::ServiceResult::Ready;
    p.unloadRemaining=p.demandRemaining[0]=p.demandRemaining[1]=1;
    return true;
}
}
bool CargoRouteRequest(CargoRoute::Packet& p) {
    if(p.target!=2)return false;
    p.result=CargoRoute::Result::Ready;
    p.accepted=p.remaining=1;
    p.objective=p.target;
    if(p.buffer)*reinterpret_cast<CargoRoute::TerminalActions*>(p.buffer)={true,true,true,true};
    return true;
}
void NnCargoContractPrepare(){}
void NnCargoContractOpen(unsigned){}
void NnCargoShipOpen(unsigned){}
void NnArrivalTextShowCaption(wchar_t const*){}
void GetIdsStringWWithRawFallback(unsigned,wchar_t* text,int size){wcscpy_s(text,size,L"Test");}
namespace Archetype {
struct Equipment {unsigned IdsName=1;};
Equipment* GetEquipment(unsigned){static Equipment item;return &item;}
}
#include "hud_cargo_actions.inl"

void TestHail() {
    HudTarget host;
    auto* menu=new CargoActions::Panel(&host);
    assert(menu->Init());
    host.comm.AttachPosition[2]=-1;
    for(unsigned target:{1u,2u}){
        host.objectId=target;
        host.comm.SetOffset(-.445f,-.370f,0);
        assert(CargoActions::Hail(&host,target));
        for(bool expanded:{false,true})for(bool moving:{false,true}){
            host.bExpanded=expanded;
            host.mockMoving=moving;
            bool const top=expanded&&!moving;
            host.comm.SetOffset(top?-.431f:-.445f,moving?-.400f:top?-.171f:-.370f,0);
            host.Draw();
            assert(menu->Flags&kWin3DVisible);
            int buttons=0,quotas=0;
            for(auto* child=menu->ChildHead;child;child=child->NextSibling){
                if(!(child->Flags&kWin3DVisible))continue;
                auto* control=static_cast<WinControl*>(child);
                assert(control->Position[2]==-1);
                if(auto* label=dynamic_cast<NnTextControl*>(control)){
                    ++quotas;
                    float const x=label->Offset[0],y=label->Offset[1];
                    CheckHudBounds(-1,x,x+label->Width,y-label->Height,y);
                    assert(std::fabs(x-(top?-.511f:-.495f))<.00001f);
                }else{
                    ++buttons;
                    float const x=control->Offset[0],y=control->Offset[1];
                    float const w=control->HalfExtents[0],h=control->HalfExtents[1];
                    CheckHudBounds(-1,x-w,x+w,y-h,y+h);
                    auto* text=static_cast<NnTextControl*>(control->FindChild("ActionText"));
                    assert(text&&!text->text.empty());
                    float const left=text->Position[0]+text->Offset[0];
                    float const upper=text->Position[1]+text->Offset[1];
                    CheckHudBounds(-1,left,left+text->Width,upper-text->Height,upper);
                    assert(std::fabs(left-(x-w))<.00001f);
                }
            }
            assert(buttons==(target==1?2:4) && quotas==(target==1?3:1));
        }
        host.mockMoving=false;
        host.mockScaling=true;
        host.Draw();
        assert(!(menu->Flags&kWin3DVisible));
        host.mockScaling=false;
        host.Draw();
        assert(menu->Flags&kWin3DVisible);
        assert(CargoActions::Hail(&host,target)&&!(menu->Flags&kWin3DVisible));
    }
    puts("PASS: Hail actions, captions and quotas stay inside the HUD during both layouts and the slide");
}
