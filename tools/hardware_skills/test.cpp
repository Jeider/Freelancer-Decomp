// This follows the production controls, querying live hardware again on each click.
WinControl* child(Win3D* parent,char const* name){
    for(auto* c=parent->ChildHead;c;c=c->NextSibling)if(!strcmp(c->Name,name))return static_cast<WinControl*>(c);
    assert(false);return nullptr;
}
bool shown(WinControl* c){return (c->Flags&kWin3DVisible)!=0;}
std::wstring label(WinControl* c){return static_cast<NnTextControl*>(child(c,"SkillCounter"))->text;}
void caption(WinControl* c,wchar_t const* expected,bool grey){
    auto* text=static_cast<NnTextControl*>(child(c,"SkillCounter"));
    assert(shown(text)&&text->text==expected&&text->tinted);
    assert(text->overrideColour==(grey?0xff808080ul:text->TextColour));
    assert(!(text->Flags&(kWin3DPickable|kWin3DActive)));
}
bool near(float a,float b){return std::fabs(a-b)<.00001f;}
void deleteTree(Win3D* p){while(p->ChildHead)deleteTree(p->ChildHead);p->Destroy();delete p;}
void refresh(HUD_Status& host,WinControl* panel){panel->Update();HudSkills::UpdateHostButton(&host);}

int main(){
    HUD_Status host;
    mockStatus=&host;
    assert(HudSkills::InitHostButton(&host));
    host.SetOffset(0,0,-1);
    auto* panel=dynamic_cast<WinControl*>(HudSkills::CreatePanel());assert(panel);
    assert(!panel->Parent && !strcmp(panel->Name,"HUD_Skills"));
    assert(!(panel->Flags&kWin3DPickable));
    auto* menu=child(&host,"SkillsWindow");
    assert(PlayerMagnetControls::initialized);
    auto* cloak=child(panel,"HardwareCloak");auto* repair=child(panel,"HardwareRepairDroid");
    refresh(host,panel);assert(!shown(cloak)&&!shown(repair)&&!shown(menu));
    IObjRW pilot;CEqObj ship;pilot.Object=&ship;mockPlayer=&pilot;
    CECloakingDevice device;CERepairDroid droid,key;key.arch.RepairRate=0;
    ship.EquipManager.items={&key};refresh(host,panel);assert(!shown(cloak)&&!shown(repair)&&!shown(menu));
    ship.EquipManager.items={&key,&droid};refresh(host,panel);
    assert(shown(menu)&&!menu->selected&&!shown(cloak)&&!shown(repair));
    menu->Activate();refresh(host,panel);assert(menu->selected);
    assert(!shown(cloak)&&shown(repair)&&shown(menu));assert(near(repair->Offset[0],HudSkills::Right-HudSkills::HalfWidth));
    assert(label(repair)==L"100%");assert(!child(repair,"SkillIcon")->tinted);
    assert(!(child(repair,"SkillIcon")->Flags&kWin3DPickable));
    assert(!(child(repair,"SkillCounter")->Flags&(kWin3DPickable|kWin3DActive)));
    ship.EquipManager.items={&key,&droid,&device};refresh(host,panel);
    assert(shown(cloak)&&shown(repair));assert(cloak->Offset[0]>repair->Offset[0]);
    assert(repair->Offset[0]+HudSkills::HalfWidth<cloak->Offset[0]-HudSkills::HalfWidth);
    auto* magnet=child(panel,"HardwareMagnet");
    for (auto* button:{cloak,repair,magnet}) assert(dynamic_cast<PatternWireButtonControl*>(button));
    CETractor tractor;ship.EquipManager.items.push_back(&tractor);
    refresh(host,panel);assert(!shown(magnet));
    tractor.force=200;refresh(host,panel);assert(shown(magnet)&&magnet->Offset[0]<repair->Offset[0]);
    caption(magnet,L"OFF",true);caption(cloak,L"OFF",true);caption(repair,L"100%",true);
    caption(magnet,L"OFF",true);assert(!magnet->tinted); // Grey OFF does not disable an available action.
    magnet->Activate();
    assert(PlayerMagnet::calls==1&&tractor.active&&!tractor.holding&&calls==0); // Search starts without a selected/held target.
    refresh(host,panel);assert(magnet->selected&&label(magnet)==L"ON");
    caption(magnet,L"ON",false);
    language="ru";refresh(host,panel);
    caption(magnet,L"\u0412\u043a\u043b",false);caption(cloak,L"\u0412\u044b\u043a\u043b",true);
    tractor.holding=true;refresh(host,panel);magnet->Activate();
    assert(PlayerMagnet::calls==2&&!tractor.holding&&!tractor.active);
    refresh(host,panel);caption(magnet,L"\u0412\u044b\u043a\u043b",true);
    language="en";refresh(host,panel);caption(magnet,L"OFF",true);
    tractor.force=0;refresh(host,panel);assert(!shown(magnet));
    ship.EquipManager.items.pop_back();
    assert(cloak->HalfExtents[1]>cloak->HalfExtents[0]);
    for(auto* skill:{cloak,repair,magnet}){
        auto* glyph=static_cast<NnButtonControl*>(child(skill,"SkillIcon"));
        float halfX=0,halfY=0;
        if(glyph->MontageTile)halfX=halfY=glyph->MontageTile->Scale*.70710678118f;
        else{
            auto const* bounds=static_cast<MeshBounds*>(glyph->MeshHolder.EngineInstance);
            assert(bounds);halfX=bounds->halfX*glyph->Orientation[0];halfY=bounds->halfY*glyph->Orientation[4];
            assert(near(glyph->Orientation[0],glyph->Orientation[4])); // Preserve native proportions.
        }
        float const y=glyph->Position[1]+glyph->Offset[1]-skill->Position[1]-skill->Offset[1];
        assert(halfX<skill->HalfExtents[0]);
        assert(y+halfY<skill->HalfExtents[1]);
        assert(y-halfY>HudSkills::CounterY);
        assert(HudSkills::CounterWidth<2*skill->HalfExtents[0]);
    }
    assert(!static_cast<NnButtonControl*>(child(cloak,"SkillIcon"))->MontageTile);
    assert(!static_cast<NnButtonControl*>(child(repair,"SkillIcon"))->MontageTile);
    assert(near(static_cast<NnButtonControl*>(child(magnet,"SkillIcon"))->MontageTile->Scale*.70710678118f,.0155f));
    auto* icon=child(cloak,"SkillIcon");
    assert(near(icon->Position[0]+icon->Offset[0],cloak->Position[0]+cloak->Offset[0]));
    assert(near(icon->Position[1]+icon->Offset[1],cloak->Position[1]+cloak->Offset[1]+HudSkills::CloakIconY));
    assert(near(icon->Position[2]+icon->Offset[2],cloak->Position[2]+cloak->Offset[2]));
    assert(near(cloak->Offset[1]+HudSkills::CounterY,-.124f)); // Keep the expanded baseline in place.
    assert(HudSkills::CounterY-HudSkills::CounterHeight>-HudSkills::HalfHeight);
    assert(near(icon->Orientation[0]*cloakBounds.radius,HudSkills::CloakIconRadius));
    caption(cloak,L"OFF",true);assert(!cloak->tinted);
    cloak->Activate();assert(calls==1&&lastId==device.id&&lastOn==1);
    device.active=true;device.duration=2.2f;refresh(host,panel);
    caption(cloak,L"3",false);assert(cloak->selected);cloak->Activate();assert(calls==2&&lastOn==0);
    device.duration=-1;refresh(host,panel);assert(label(cloak)==L"\u221e");
    device.FadeTarget=1;refresh(host,panel);assert(label(cloak)==L"...");
    caption(cloak,L"...",false);
    cloak->Activate();assert(calls==2);
    device.FadeTarget=0;device.active=false;device.cooldown=7.4f;refresh(host,panel);
    assert(label(cloak)==L"8"&&!cloak->selected&&cloak->tinted);cloak->Activate();assert(calls==2);
    caption(cloak,L"8",false);
    cloak->ShowToolTip();assert(tooltip.caption.find(L"Cooldown: 8 s")!=std::wstring::npos);
    for(float shift:{0.f,240.f,560.f}){
        mockShift=shift;mockCurrentShift=shift;cloak->ShowToolTip();
        assert(mockCurrentShift==shift&&tooltip.bLive==kToolTipAnchorAbove);
        assert(near(tooltip.WorldPos[0],cloak->Position[0]+cloak->Offset[0]+shift/mockCamera.XScale));
        assert(near(tooltip.WorldPos[1],cloak->Position[1]+cloak->Offset[1]+HudSkills::HalfHeight));
    }
    mockShift=mockCurrentShift=0;
    unsigned const tooltipId=tooltip.Ids;
    device.cooldown=6;refresh(host,panel);cloak->ShowToolTip();assert(tooltip.Ids!=tooltipId);
    auto* wire=static_cast<WireButtonControl*>(cloak);
    wire->WireState|=1;refresh(host,panel);assert(wire->WireState&1); // Disabled hover survives refresh.
    wire->ButtonState|=1;wire->captured=true;refresh(host,panel);
    assert(!wire->captured&&!(wire->ButtonState&1));
    language="ru";cloak->ShowToolTip();assert(tooltip.caption.find(L"\u041f\u0435\u0440\u0435\u0437\u0430\u0440\u044f\u0434\u043a\u0430")!=std::wstring::npos);
    language="en";device.cooldown=0;device.destroyed=true;refresh(host,panel);
    assert(shown(cloak)&&cloak->tinted);caption(cloak,L"OFF",true);cloak->Activate();assert(calls==2);
    device.destroyed=false;
    for(float hp:{100.f,49.9f,0.f,-1.f,200.f}){
        droid.hp=hp;refresh(host,panel);int old=calls;repair->Activate();
        assert(calls==old+(hp>0?1:0));
    }
    droid.hp=25;droid.active=true;refresh(host,panel);assert(label(repair)==L"25%"&&repair->selected);
    caption(repair,L"25%",false);
    repair->Activate();assert(lastOn==0&&lastId==droid.id);
    droid.maxHp=0;refresh(host,panel);assert(label(repair)==L"0%");droid.maxHp=100;
    droid.hp=std::numeric_limits<float>::quiet_NaN();refresh(host,panel);assert(label(repair)==L"0%");
    int old=calls;repair->Activate();assert(calls==old);droid.hp=100;
    // Queued click following removal or a ship swap with identical local equipment IDs.
    refresh(host,panel);CEqObj train;train.Id=101;train.EquipManager.items={&device,&droid};
    pilot.Object=&train;repair->Activate();assert(calls==old);
    refresh(host,panel);repair->Activate();assert(calls==old+1);
    train.EquipManager.items.clear();repair->Activate();assert(calls==old+1);
    refresh(host,panel);assert(!shown(cloak)&&!shown(repair));
    pilot.Object=&ship;refresh(host,panel);old=calls;
    NeuroNetMissionMessage message;
    G_bNnScreenUp=true;G_NnMissionMessage=&message;
    refresh(host,panel);
    assert(shown(cloak)&&shown(repair)&&shown(menu));
    assert(!(cloak->Flags&kWin3DPickable)&&!(menu->Flags&kWin3DPickable));
    cloak->Activate();menu->Activate();assert(calls==old);
    G_bNnScreenUp=false;G_NnMissionMessage=nullptr;
    refresh(host,panel);
    assert((cloak->Flags&kWin3DPickable)&&(menu->Flags&kWin3DPickable));
    for(bool* hide:{&init,&letterbox,&G_bNnScreenUp,&blocked}){
        *hide=true;cloak->Activate();assert(calls==old);*hide=false;
    }
    for(auto& opt:options){opt=false;refresh(host,panel);assert(!shown(cloak)&&!shown(repair)&&!shown(menu));opt=true;}
    refresh(host,panel);device.cooldown=3;refresh(host,panel);
    FWin3DMouseEvent click;assert(cloak->MouseEvent(&click));assert(calls==old);
    // Hardware remains drawable during the host's expand/collapse animation.
    panel->Draw();assert(cloak->draws>0&&repair->draws>0);
    assert(HudSkills::CourierY-.03f>HudSkills::ExpandedRowY+HudSkills::HalfHeight);
    assert(near(HudSkills::CourierX+HudSkills::CourierWidth,HudSkills::Right));
    // Menu visibility follows real hardware, independently of the outer panel.
    refresh(host,panel);assert(shown(menu));
    menu->ShowToolTip();
    assert(tooltip.Ids==HudIds::SpecialEquipment&&tooltip.IdsAlt==HudIds::SpecialEquipment);
    assert(tooltip.caption.empty()); // The tooltip resolves the localized IDS itself.
    auto* wireCloak=static_cast<WireButtonControl*>(cloak);
    wireCloak->ButtonState|=1;wireCloak->captured=true;
    menu->Activate();refresh(host,panel);
    assert(!shown(cloak)&&!shown(repair)&&shown(menu)&&!menu->selected);
    assert(!wireCloak->captured&&!(wireCloak->ButtonState&1));
    assert(!PlayerMagnetControls::visible);
    int previousCalls=calls;cloak->Activate();assert(calls==previousCalls);
    ship.EquipManager.items.clear();refresh(host,panel);assert(!shown(menu));
    menu->Activate(); // Queued click cannot reopen a menu with no hardware.
    ship.EquipManager.items={&device,&droid,&tractor};tractor.force=200;tractor.active=true;
    refresh(host,panel);assert(shown(menu)&&!shown(cloak));
    menu->Activate();refresh(host,panel);assert(shown(cloak)&&menu->selected&&tractor.active);
    assert(PlayerMagnetControls::visible);
    auto checkRow=[&](float y){
        assert(near(PlayerMagnetControls::rowY,y));
        for(auto* skill:{cloak,repair,magnet}){
            assert(shown(skill)&&near(skill->Offset[1],y));
            float const x=skill->Offset[0],w=skill->HalfExtents[0],h=skill->HalfExtents[1];
            CheckHudBounds(1,x-w,x+w,y-h,y+h);
            auto* counter=child(skill,"SkillCounter");
            assert(near(counter->Position[1]+counter->Offset[1],y+HudSkills::CounterY));
        }
        assert(near(icon->Position[1]+icon->Offset[1],y+HudSkills::CloakIconY));
        cloak->ShowToolTip();
        assert(near(tooltip.WorldPos[1],y+HudSkills::HalfHeight));
    };
    for(int expanded:{0,1}){
        host.bExpanded=expanded;refresh(host,panel);
        checkRow(expanded?-.114f:-.314f);
        assert(cloak->Offset[1]-cloak->HalfExtents[1]>menu->Offset[1]+menu->HalfExtents[1]);
        assert(near(menu->Offset[0],.449f));
        assert(near(menu->Offset[1],expanded?-.171f:-.371f));
        assert(near(host.RepairButton->Offset[0],expanded?.304f:.344f));
        assert(near(host.UseBatteryButton->Offset[0],expanded?.355f:.396f));
    }
    // Native status keeps bExpanded unchanged until the last stage finishes.
    // Exercise both slide directions, their endpoints and repeated Update/Draw
    // layout passes: no jump to the expanded row or cumulative drift is allowed.
    for(int expanded:{0,1}){
        host.bExpanded=expanded;
        host.mockScaling=true;refresh(host,panel);assert(!shown(menu)&&shown(cloak));
        checkRow(-.114f);
        panel->Draw();host.mockScaling=false;host.mockMoving=true;
        for(int step=0;step<=4;++step){
            float slide=(expanded?4-step:step)/4.f;
            float y=-.371f-.029f*slide;
            host.RepairButton->SetOffset(.341f,y,0); // Native mover's current sample.
            for(int pass=0;pass<2;++pass){
                refresh(host,panel);
                checkRow(-.314f+.200f*slide);
                assert(shown(menu)&&near(menu->Offset[0],.449f)&&near(menu->Offset[1],y));
                assert(near(host.RepairButton->Offset[0],.344f)&&near(host.RepairButton->Offset[1],y));
                assert(near(host.UseBatteryButton->Offset[0],.396f)&&near(host.UseBatteryButton->Offset[1],y));
                assert(near(host.RepairCountText->Offset[0],.354f));
                assert(near(host.BatteryCountText->Offset[0],.406f));
                assert(near(host.RepairCountText->Offset[1],-.360f-.040f*slide));
                assert(near(host.BatteryCountText->Offset[1],host.RepairCountText->Offset[1]));
            }
        }
        host.mockMoving=false;host.bExpanded=!expanded;refresh(host,panel);
        assert(shown(menu)&&near(menu->Offset[0],.449f));
        assert(near(menu->Offset[1],expanded?-.371f:-.171f)&&shown(cloak));
    }
    // Both teardown orders: neither root stores pointers to the other's controls.
    host.Destroy();mockStatus=nullptr;assert(!host.ChildHead);
    delete panel;assert(near(sharedTile.Scale,.02f));
    HUD_Status next;mockStatus=&next;assert(HudSkills::InitHostButton(&next));
    panel=dynamic_cast<WinControl*>(HudSkills::CreatePanel());assert(panel);
    refresh(next,panel);
    assert(!child(&next,"SkillsWindow")->selected&&!shown(child(panel,"HardwareCloak")));
    delete panel;HudSkills::UpdateHostButton(&next);assert(!shown(child(&next,"SkillsWindow")));
    next.Destroy();mockStatus=nullptr;
    puts("PASS: independent Skills root, menu discovery/toggle, status animation, hardware states/activation, captions/icon fit, stale clicks and both teardown orders");
}
