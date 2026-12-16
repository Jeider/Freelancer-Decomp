"""Exercise the base walk panel's emote controls without starting Freelancer."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/train_courier'))
from check_transfer_docking import block
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env

client = ROOT / 'src/freelancer/Client'
source = (client / 'base_walk.cpp').read_text()
code = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include "base_walk_math.h"
#include "hud_interface_ids.h"
constexpr unsigned kWin3DActive=1, kWin3DVisible=2, kWin3DPickable=8;
struct FSpaceCamera { float HalfWidth, HalfHeight, XScale, YScale; };
struct WinControl {
    unsigned Flags=11, caption=0;
    float Offset[3]{}, HalfExtents[3]{};
    bool selected=false;
    virtual ~WinControl()=default;
    void SetOffset(float x,float y,float z){Offset[0]=x;Offset[1]=y;Offset[2]=z;}
    virtual intptr_t SetProperty(int msg,uintptr_t a,uintptr_t){
        if(msg==1) Flags=a ? Flags&~3u : Flags|3u;
        if(msg==0xc) selected=a!=0;
        return 0;
    }
};
using FBaseWalkButton=WinControl;
struct PatternWireButtonControl:WinControl {
    unsigned ButtonState=4, WireState=0x60;
    WinControl label;
    bool Create(WinControl*,void*){return true;}
    void SetName(char const*){}
    void Init(char const*,float const*,float const* half,int,int,int,int command,int edges){
        assert(!command&&edges==15);
        std::memcpy(HalfExtents,half,sizeof(HalfExtents));
    }
    WinControl* CreateTextControl(char const*,char const* style,float const*,void*,float width,
                                  float height,int,unsigned ids,int center,int,int){
        assert(!strcmp(style,"SubHeader")&&width==2*HalfExtents[0]&&height<2*HalfExtents[1]&&center);
        label.caption=ids;
        return &label;
    }
};
struct {bool bEnabled=true,bLooking=false,bWaitingForRelease=false; int Room=1,Player=1,MotionKind=0;} G_BaseWalk;
bool available=true, cursor=true;
int captures=0, plays=0;
void Win3DRemoveCapture(WinControl*){++captures;}
bool InputAvailable(){return available;}
bool WorldAvailable(int room,int player){return room&&player;}
bool GetClientMouseCursorDrawFlag(){return cursor;}
void ReleasePlayer(bool){G_BaseWalk.Player=0;}
void StopMotion(){G_BaseWalk.MotionKind=-1;}
void SetMotion(int motion){assert(G_BaseWalk.MotionKind==-1);++plays;G_BaseWalk.MotionKind=motion;}
'''
code += source[source.index('    struct FBaseEmote'):source.index('        bool CanShow() const')]
code += 'bool CanShow() const { return true; }\n'
for method in ('bool CreateEmotes(', 'bool CanUseEmotes(', 'void UpdateEmotes(',
               'void PlaceEmotes(', 'void RefreshSelection(', 'intptr_t SetProperty('):
    code += block(source, method) + '\n'
code += r'''
};
int main(){
    FBaseWalkPanel panel;
    assert(panel.CreateEmotes() && _countof(panel.EmoteButtons)==5);
    panel.UpdateEmotes();
    int const sizes[][2]={{800,600},{1366,768},{1920,1080},{3440,1440}};
    for(auto const& size:sizes){
        float scale=size[1]/.77f;
        FSpaceCamera camera{size[0]*.5f,size[1]*.5f,scale,-scale};
        panel.PlaceEmotes(camera);
        float bottom=0;
        for(auto* action:panel.EmoteButtons){
            float left=camera.HalfWidth+scale*(action->Offset[0]-action->HalfExtents[0]);
            float top=camera.HalfHeight-scale*(action->Offset[1]+action->HalfExtents[1]);
            assert(left>0 && left+scale*2*action->HalfExtents[0]<camera.HalfWidth);
            assert(top>bottom && action->Offset[2]==-1);
            bottom=top+scale*2*action->HalfExtents[1];
            assert(bottom<size[1]);
        }
    }
    unsigned ids[]={HudIds::BaseEmoteDance,HudIds::BaseEmoteSalute,HudIds::BaseEmoteStagger,
                    HudIds::BaseEmoteCrossArms,HudIds::BaseEmoteRaiseHands};
    for(int i=0;i<5;++i){
        auto* action=panel.EmoteButtons[i];
        assert(action->Flags&kWin3DVisible);
        assert(!(action->label.Flags&kWin3DPickable) && action->label.caption==ids[i]);
        auto sender=reinterpret_cast<uintptr_t>(action);
        assert(panel.SetProperty(0x27,sender,0)==1 && plays==2*i);
        for(int repeat=0;repeat<2;++repeat) assert(panel.SetProperty(0x26,sender,0)==1);
        panel.UpdateEmotes();
        assert(plays==2*i+2 && G_BaseWalk.MotionKind==3+i && action->selected);
    }
    auto* dance=panel.EmoteButtons[0];
    dance->ButtonState|=1;dance->WireState|=5;
    G_BaseWalk.bLooking=true;
    panel.UpdateEmotes();
    assert(captures==1 && !(dance->ButtonState&1) && !(dance->WireState&7));
    G_BaseWalk.bLooking=false;
    for(int reason=0;reason<5;++reason){
        G_BaseWalk.Player=reason!=0;available=reason!=1;cursor=reason!=2;
        G_BaseWalk.bEnabled=reason!=3;G_BaseWalk.Room=reason!=4;
        panel.UpdateEmotes();
        for(auto* action:panel.EmoteButtons){
            assert(!(action->Flags&kWin3DVisible));
            panel.SetProperty(0x26,reinterpret_cast<uintptr_t>(action),0);
        }
        assert(plays==10);
    }
    FBaseWalkMouseLook look;
    assert(look.Update(1,true,true)==EBaseWalkLookMode::None);
    assert(look.Update(1,true,false)==EBaseWalkLookMode::None);
    for(auto* action:panel.EmoteButtons) delete action;
    puts("PASS: base emote labels, layout, replay, selection, hidden clicks and mouse capture");
}
'''
out = ROOT / 'out/base_presence/emotes'
out.mkdir(parents=True, exist_ok=True)
compiler, env = compiler_env()
with tempfile.TemporaryDirectory(dir=out, prefix='buttons_') as folder:
    work = Path(folder)
    (work / 'buttons.cpp').write_text(code)
    subprocess.run([compiler / 'cl.exe', '/nologo', '/EHsc', '/std:c++17', '/I' + str(client),
                    'buttons.cpp', '/Febuttons.exe'], cwd=work, env=env, check=True)
    subprocess.run([work / 'buttons.exe'], cwd=work, check=True)
