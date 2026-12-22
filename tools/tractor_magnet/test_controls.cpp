int main()
{
    using namespace PlayerMagnetControls;
    HUD_Status host;assert(InitHud(&host));
    IObjRW pilot;mockPlayer=&pilot;
    CETractor tractor;tractor.holding=tractor.active=true;PlayerMagnet::activeTractor=&tractor;
    UpdateHud(&host,true,HudSkills::ExpandedRowY);
    auto* align=dynamic_cast<PatternWireButtonControl*>(host.FindChild("MagnetAlign"));
    auto* guides=dynamic_cast<PatternWireButtonControl*>(host.FindChild("MagnetRotationGuides"));
    auto* hint=static_cast<NnTextControl*>(host.FindChild("MagnetRotateHint"));
    assert(align && guides && (guides->Flags&kWin3DVisible));
    assert(guides->Offset[0]==align->Offset[0]);
    assert(guides->Offset[1]-guides->HalfExtents[1]>align->Offset[1]+align->HalfExtents[1]);
    assert(!(hint->Flags&kWin3DVisible));
    // At a ring's edge, hidden rings neither render nor intercept mouse flight/fire.
    Frame frame;assert(ReadFrame(frame));mouseX=int(frame.radius*10);mouseY=0;
    FMouseEvent press;press.Record.Byte18=true;
    Tick();Draw(tractor,&spaceCamera);
    assert(!BlocksMouseFlight() && !ConsumeMouseEvent(press) && lines==0);
    align->Activate();assert(TractorMagnet::alignCalls==1 && !rotationGuides);

    guides->Activate();UpdateHud(&host,true,HudSkills::ExpandedRowY);Tick();Draw(tractor,&spaceCamera);
    assert(guides->selected && (hint->Flags&kWin3DVisible) && !BlocksMouseFlight());
    for(float y:{HudSkills::ExpandedRowY,-.214f,HudSkills::CollapsedRowY,HudSkills::ExpandedRowY}){
        UpdateHud(&host,true,y);
        float const top=y+HudSkills::HalfHeight;
        assert(std::fabs(align->Offset[1]-top-.025f)<.00001f);
        assert(std::fabs(guides->Offset[1]-top-.061f)<.00001f);
        assert(std::fabs(hint->Offset[1]-top-.098f)<.00001f);
        for(auto* button:{align,guides}){
            float const x=button->Offset[0],cy=button->Offset[1];
            float const w=button->HalfExtents[0],h=button->HalfExtents[1];
            CheckHudBounds(1,x-w,x+w,cy-h,cy+h);
        }
        CheckHudBounds(1,hint->Offset[0],hint->Offset[0]+hint->Width,hint->Offset[1]-hint->Height,hint->Offset[1]);
        auto* caption=static_cast<NnTextControl*>(align->FindChild("ActionText"));
        assert(std::fabs(caption->Position[1]+caption->Offset[1]-align->Offset[1]-.008f)<.00001f);
    }
    assert(lines==192 && smallestWidth>=float(3*frame.radius*.014)-.0001f && depthTest);
    // The interaction band is now 27 pixels (three times the former nine).
    double angle=0;
    assert(Pick(&spaceCamera,frame,{frame.radius*10+20,0},angle)>=0);
    assert(Pick(&spaceCamera,frame,{frame.radius*10+29,0},angle)<0);
    mouseButtons=1;assert(ConsumeMouseEvent(press) && BlocksMouseFlight());
    FMouseEvent move;move.bMove=true;mouseY+=15;
    assert(ConsumeMouseEvent(move) && TractorMagnet::turnCalls==1);

    // Breaking the hold while dragging cannot leak its button release into firing.
    tractor.holding=false;Tick();UpdateHud(&host,true,HudSkills::CollapsedRowY);
    assert(rotationGuides && (guides->Flags&kWin3DVisible) && (align->Flags&kWin3DVisible));
    assert(guides->tinted && align->tinted && !(hint->Flags&kWin3DVisible));
    auto* label=static_cast<NnTextControl*>(guides->FindChild("ActionText"));
    assert(label->overrideColour==0xff808080ul);
    FWin3DMouseEvent click;
    assert(guides->MouseEvent(&click) && align->MouseEvent(&click));
    guides->Activate();align->Activate();
    assert(rotationGuides && TractorMagnet::alignCalls==1);
    FMouseEvent release;assert(ConsumeMouseEvent(release));mouseButtons=0;
    assert(!BlocksMouseFlight());
    tractor.holding=true;Tick();UpdateHud(&host,true,HudSkills::CollapsedRowY);assert(guides->selected);
    assert(!guides->tinted && !align->tinted && label->overrideColour==0xfffffffful);
    guides->Activate();Tick();assert(!BlocksMouseFlight());
    int before=lines;Draw(tractor,&spaceCamera);assert(lines==before);
    assert(!ConsumeMouseEvent(press));
    guides->Activate();Reset();assert(!rotationGuides);
    // Mode off hides actions; searching without a held object shows them disabled.
    PlayerMagnet::activeTractor=nullptr;UpdateHud(&host,true,HudSkills::CollapsedRowY);
    assert(!(guides->Flags&kWin3DVisible) && !(align->Flags&kWin3DVisible));
    guides->Activate();assert(!rotationGuides);
    tractor.holding=false;PlayerMagnet::activeTractor=&tractor;UpdateHud(&host,true,HudSkills::CollapsedRowY);
    assert((guides->Flags&kWin3DVisible) && (align->Flags&kWin3DVisible));
    assert(guides->tinted && align->tinted && !(hint->Flags&kWin3DVisible));
    UpdateHud(&host,false,HudSkills::CollapsedRowY);
    assert(!(guides->Flags&kWin3DVisible) && !(align->Flags&kWin3DVisible));
    host.Destroy();
    puts("PASS: actions visible only in magnet mode, grey while searching, stacked layout, drag release and regrab");
}
