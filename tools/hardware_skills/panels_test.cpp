bool shown(WinControl const* c){return (c->Flags&kWin3DVisible)!=0;}
bool near(float a,float b){return std::fabs(a-b)<.00001f;}
int main()
{
    TestHail();
    HUD_Targeting p;
    assert(p.CreateWindowButton());
    assert(p.windowButton->Parent==&p);
    assert(near(p.windowButton->Offset[0],-.225f)&&near(p.windowButton->Offset[1],-.370f));
    p.windowState.targetId=100;
    // Preserve the old HUD_Target slot, including attachment during animation.
    for(bool expanded:{false,true})for(bool moving:{false,true})for(bool scaling:{false,true})
    {
        p.host.bExpanded=expanded;p.host.mockMoving=moving;p.host.mockScaling=scaling;
        p.host.toggle.SetOffset(-.3355f,-.367f,0);
        float const y=moving?-.3855f:expanded?-.171f:-.371f;
        p.host.anchor.SetOffset(expanded?-.295f:-.343f,y,0);
        p.host.scan.SetOffset(expanded?-.397f:-.411f,y,0);
        float const attach[]={.003f,.004f,-1.f};
        std::memcpy(p.host.anchor.AttachPosition,attach,sizeof(attach));
        p.host.UpdateViewControls();
        p.UpdateHostButtons();
        p.host.Draw();
        assert(shown(p.host.ContactListButton)==(expanded&&!moving&&!scaling));
        if(expanded&&!moving&&!scaling){
            assert(p.host.OnEvent(0x59)&&p.host.GetMode(false)==2);
            p.host.UpdateViewControls();
            p.UpdateHostButtons();
            p.host.Draw();
            assert(shown(p.host.ContactListButton)&&(p.host.anchor.Flags&kWin3DPickable));
            assert(p.host.anchor.Offset[0]>p.host.formation.Offset[0]+.028f);
            assert(p.host.OnEvent(0x54)&&p.host.GetMode(false)==0);
        }
        for(int i=0;i<3;++i){
            assert(p.teamSlot->Offset[i]==p.host.anchor.Offset[i]);
            assert(p.teamSlot->AttachPosition[i]==attach[i]);
        }
        assert(!shown(p.teamSlot)&&!(p.teamSlot->Flags&kWin3DActive));
        float const homeX=moving?-.2395f:(expanded||scaling)?-.225f:-.254f;
        assert(near(p.IconHome().X,homeX)&&near(p.IconHome().Y,-.370f));
        p.UpdateButtons();assert(shown(p.windowButton));
        int const before=p.windowButton->draws;
        p.Draw();assert(p.windowButton->draws==before+1&&mockLastDraw==p.windowButton);
    }
    NeuroNetMissionMessage message;
    auto* icon=static_cast<NnButtonControl*>(p.windowButton);
    icon->captured=true;
    icon->bits330=0x14;
    G_bNnScreenUp=true;
    G_NnMissionMessage=&message;
    p.UpdateButtons();
    assert(shown(icon)&&icon->selected&&!(icon->Flags&kWin3DPickable));
    assert(!icon->captured&&!(icon->bits330&0x14));
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(icon),0);
    assert(!p.windowState.open);
    message.Kind=4;
    p.UpdateButtons();assert(!shown(icon));
    message.Kind=kKindPopUp;menuOpen=true;
    p.UpdateButtons();assert(!shown(icon));
    menuOpen=false;G_NnMissionMessage=nullptr;
    p.UpdateButtons();assert(!shown(icon));
    G_bNnScreenUp=false;p.UpdateButtons();
    assert(shown(icon)&&(icon->Flags&kWin3DPickable));
    // The reserved slot has no action; only the new bottom control toggles Targeting.
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.teamSlot),0);assert(!p.windowState.open);
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.windowButton),0);assert(savedOpen&&p.windowState.open);
    assert(!p.windowButton->selected);
    assert(!shown(p.windowButton));
    G_bNnScreenUp=true;G_NnMissionMessage=&message;
    p.UpdateButtons();p.Draw();
    assert(p.host.viewDraws==1&&shown(p.closeButton)&&!(p.closeButton->Flags&kWin3DPickable));
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.closeButton),0);assert(p.windowState.open);
    G_bNnScreenUp=false;G_NnMissionMessage=nullptr;p.UpdateButtons();
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.windowButton),0);assert(p.windowState.open);
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.closeButton),0);assert(!savedOpen&&!p.windowState.open);
    p.windowState.targetId=0;p.windowState.locked=false;
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.windowButton),0);assert(!p.windowState.open);
    p.windowState.locked=true;
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.windowButton),0);assert(p.windowState.open);
    // Open/animating windows hide the bottom control completely; only X closes them.
    for(bool open:{false,true})for(bool moving:{false,true})for(bool scaling:{false,true})
    {
        p.collapsed=!open;p.mockMoving=moving;p.mockScaling=scaling;p.UpdateButtons();
        bool const toggle=!open&&!moving&&!scaling;
        assert(shown(p.windowButton)==toggle);
        int const slideBefore=p.openButton->draws;
        int const before=p.windowButton->draws;p.Draw();assert(p.windowButton->draws==before+int(toggle));
        assert(p.openButton->draws==slideBefore+int(moving&&!scaling));
        assert(!(p.openButton->Flags&kWin3DPickable));
    }
    p.mockVisible=false;p.UpdateButtons();assert(!shown(p.windowButton));
    int const before=p.windowButton->draws;p.Draw();assert(p.windowButton->draws==before);
    p.SetProperty(0x26,reinterpret_cast<uintptr_t>(p.windowButton),0);assert(p.windowState.open);
    puts("PASS: independent Targeting toggle, both panel animations, reserved Team slot, empty/locked target and global HUD hide");
}
