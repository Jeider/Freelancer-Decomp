bool Near(float A,float B) {return std::fabs(A-B)<0.00001f;}
void Compare(Win3D* A,Win3D* B) {
    auto* X=A->AsWinControl();auto* Y=B->AsWinControl();
    assert(X->MeshPath==Y->MeshPath && Near(X->Width,Y->Width) && Near(X->Height,Y->Height));
    for(int I=0;I<3;++I) {
        assert(Near(X->Position[I],Y->Position[I]));
        assert(Near(X->Offset[I],Y->Offset[I]));
        assert(Near(X->HalfExtents[I],Y->HalfExtents[I]));
    }
}
void TestManifest() {
    WinControl host;
    UpdateManifest(&host);
    assert(!host.ChildHead);
    host.SetOffset(0,0,-1);
    routeStatus.stage=1;
    manifest.count=4;
    manifest.items[0]={1,238463,11,1,false};
    manifest.items[1]={1,238463,12,1,false};
    manifest.items[2]={2,238464,11,3,false};
    manifest.items[3]={3,238465,13,8,true};
    UpdateManifest(&host);
    auto row=[&](unsigned i) {
        auto name="CargoManifest"+std::to_string(i);
        return static_cast<NnTextControl*>(host.FindChild(name.c_str()));
    };
    assert(row(0)->Text==L"IDS238463  -  IDS238447" && row(1)->Text==L"   1   IDS111");
    assert(row(3)->Text==L"IDS238464  -  IDS238447" && row(4)->Text==L"   3   IDS111");
    assert(row(5)->Text==L"IDS238465  -  IDS238446" && row(6)->Text==L"   8   IDS113");
    assert(row(0)->color>row(3)->color);
    for(unsigned i=0;i<7;++i) {
        auto* label=row(i);
        assert(label->Flags&kWin3DVisible);
        assert(!(label->Flags&(kWin3DActive|kWin3DPickable)));
        assert(Near(label->Position[2]+label->Offset[2],-1));
        assert(Near(label->Offset[0]+label->Width,HudSkills::Right));
        assert((label->color&255)==((label->color>>8)&255) && (label->color&255)==((label->color>>16)&255));
        if(i)assert(row(i-1)->Offset[1]-label->Offset[1]>=label->Height-.00001f);
    }
    auto* first=row(0);
    manifest.count=1;manifest.items[0]={3,238465,13,2,true};routeStatus.stage=3;
    UpdateManifest(&host);
    assert(first==row(0) && row(0)->Text==L"IDS238465  -  IDS238446" && row(1)->Text==L"   2   IDS113");
    assert(!(row(2)->Flags&kWin3DVisible) && !(row(6)->Flags&kWin3DVisible));
    letterbox=true;UpdateManifest(&host);letterbox=false;
    assert(!(row(0)->Flags&kWin3DVisible));
    manifest={};UpdateManifest(&host);
    assert(!(row(2)->Flags&kWin3DVisible));
    std::puts("PASS: localized manifest, counts, no input capture, reuse, hide stale rows and letterbox.");
}
int main() {
    TestManifest();
    NnMissionVendor Bar;
    assert(Bar.Create(nullptr,nullptr));
    assert(BaseLookups==1 && Reveals==1 && CancelCount==1);
    CancelCount=Reveals=BaseLookups=0;
    ContractWindow Cargo;
    assert(Cargo.Create(nullptr,nullptr));
    assert(BaseLookups==0 && Reveals==0 && CancelCount==0 && FocusCount==0);
    assert((Cargo.Flags&kWin3DVisible)==0);
    // Compare both windows with the same number of visible offers.
    Cargo.OfferCount=1;Cargo.RefreshRows();
    unsigned Compared=0;
    for(auto* C=Bar.ChildHead;C;C=C->NextSibling) {
        auto* Other=Cargo.FindChild(C->Name.c_str());assert(Other);
        if(C->Name=="MissionVendorVideoFrame" || C->Name=="MissionVendorAcceptButton" || C->Name=="MissionVendorAcceptText")continue;
        Compare(C,Other);++Compared;
    }
    assert(Compared>=40);
    assert(Near(Cargo.FindChild("MissionVendorAcceptText")->Offset[2],BoardZ));
    assert(Near(Cargo.FindChild("MissionVendorTitle")->Offset[2],BoardZ));
    auto* Button=Cargo.AcceptButton;
    auto* Caption=Cargo.FindChild("MissionVendorAcceptText")->AsWinControl();
    assert(Caption->TextIds==0x3e9); // The bar's localized accept caption.
    auto* Frame=Cargo.FindChild("MissionVendorVideoFrame")->AsWinControl();
    float FrameHalf[3];assert(WinControlHalfExtentsFromMesh(FrameHalf,&Frame->MeshHolder));
    float FrameBottom=Frame->Offset[1]-FrameHalf[1]*Frame->Orientation[4];
    assert(Button->Offset[1]+Button->HalfExtents[1] < FrameBottom-0.008f);
    assert(Button->Offset[1] > Bar.AcceptButton->Offset[1]);
    assert(Near(FrameHalf[0]*Frame->Orientation[0],MapSize/2+0.008f));
    assert(Near(FrameHalf[1]*Frame->Orientation[4],MapSize/2+0.008f));
    assert(Cargo.FullText->Offset[1] < Button->Offset[1]-Button->HalfExtents[1]);
    assert(MapX-MapSize/2 > Cargo.SummaryScroll->Offset[0]+Cargo.SummaryScroll->Width);
    assert(MapY+MapSize/2 < Cargo.Title->Offset[1]);
    Response.result=CargoRoute::Result::Ready;Response.canAccept=1;
    Response.reward=80000;Response.title=CargoRouteIds::Title;Response.description=CargoRouteIds::Description;
    Response.routeCount=3;Response.routeSystems[0]=1;Response.routeSystems[1]=2;Response.routeSystems[2]=3;
    Cargo.Open(10);
    assert((Cargo.Flags&3)==3 && FocusCount==1 && CancelCount==1 && Capture==&Cargo);
    assert(Cargo.Selected==0 && Cargo.SummaryDests[0]->Text==L"IDS:238441");
    assert(Cargo.FullText->Text==L"IDS:238442" && Cargo.SummaryRewards[0]->Text==L"80000");
    for(int I=1;I<5;++I)assert((Cargo.SummaryBoxes[I]->Flags&3)==0);
    assert((Button->Flags&3)==3 && (Cargo.MissionReward->Flags&3)==0);
    auto* Map=static_cast<SiriusMap*>(Cargo.FindChild("CargoContractSiriusMap"));
    assert(Map && Map->FindChild("System_1") && !Map->FindChild("System_2") && Map->FindChild("System_3"));
    Drawn.clear();Map->Draw();
    auto QuadsWithGreen=[](float Green) {
        std::vector<size_t> Quads;
        for(size_t I=0;I<Drawn.size();I+=4)
            if(Near(Drawn[I].Green,Green))Quads.push_back(I);
        return Quads;
    };
    auto Legs=QuadsWithGreen(0.52f);
    auto Stripes=QuadsWithGreen(0.94f);
    assert(QuadsWithGreen(0.65f).size()==1 && Legs.size()==2 && Stripes.size()>2);
    assert(QuadsWithGreen(0.97f).size()==2); // Only the two discovered systems get a bright core.
    auto Width=[](size_t I) {
        float Dx=Drawn[I].X-Drawn[I+3].X,Dy=Drawn[I].Y-Drawn[I+3].Y;
        return std::sqrt(Dx*Dx+Dy*Dy);
    };
    assert(Near(Width(0),0.002f) && Near(Width(Legs[0]),0.0048f) && Near(Width(Legs[1]),0.0048f));
    assert(Flushes==2 && Scissors.size()==2 && Scissors[0].Enabled && !Scissors[1].Enabled);
    assert(Scissors[0].X==int(std::floor((MapX-MapSize/2+1)*500)));
    assert(Scissors[0].Y==int(std::floor((1-MapY-MapSize/2)*500)));
    assert(Scissors[0].Width>=160 && Scissors[0].Width<=161);
    assert(Scissors[0].Height>=160 && Scissors[0].Height<=161);
    for(auto const& V:Drawn) {
        assert(V.X>MapX-MapSize/2 && V.X<MapX+MapSize/2);
        assert(V.Y>MapY-MapSize/2 && V.Y<MapY+MapSize/2);
    }
    auto* Star=Map->FindChild("System_1");
    auto* Ship=Map->FindChild("RouteStartShip")->AsWinControl();
    auto* Finish=Map->FindChild("RouteFinishDiamond")->AsWinControl();
    assert(Ship->MeshPath.find("NNM_SM_INFO_POSITION.3db")!=std::string::npos);
    assert(Finish->MeshPath.find("NAV_waypointdiamond.3db")!=std::string::npos);
    assert(Ship->MaterialPath==SpaceObjectsMaterial && Finish->MaterialPath==SpaceObjectsMaterial);
    assert(Ship->Flags&kWin3DVisible && Finish->Flags&kWin3DVisible);
    assert(Near(Ship->Offset[0],Star->Offset[0]) && !Near(Ship->Offset[1],Star->Offset[1]));
    assert(Near(Finish->Offset[0],Map->FindChild("System_3")->Offset[0]));
    assert(Near(Finish->Offset[1],Map->FindChild("System_3")->Offset[1]));
    assert(Near(2*0.01766f*Star->Orientation[0],0.032f));
    // At a later frame the first stripe has advanced in the direction of the first leg.
    auto First=Drawn[Stripes.front()];
    float LegX=Drawn[Legs.front()+1].X-Drawn[Legs.front()].X;
    float LegY=Drawn[Legs.front()+1].Y-Drawn[Legs.front()].Y;
    BoardTime=0.25;Drawn.clear();Map->Draw();
    auto Later=Drawn[QuadsWithGreen(0.94f).front()];
    float Length=std::hypot(LegX,LegY);
    assert(Near(Later.X-First.X,LegX/Length*0.01f) && Near(Later.Y-First.Y,LegY/Length*0.01f));
    MouseRay[0]=Star->Offset[0]/-BoardZ;MouseRay[1]=Star->Offset[1]/-BoardZ;
    Map->Update();assert(Map->FindChild("SystemName")->AsWinControl()->TextIds==101);
    MouseRay[0]=0;MouseRay[1]=0;Map->Update();
    assert(Map->FindChild("SystemName")->AsWinControl()->TextIds==0);
    Cargo.SetProperty(0x2c,PointerArg(Cargo.IconFrames[0]),0);assert(Cargo.Hovered==0);
    Cargo.SetProperty(0x2d,PointerArg(Cargo.IconFrames[0]),0);assert(Cargo.Hovered==-1);
    Cargo.SetProperty(0x26,PointerArg(Cargo.SummaryBoxes[0]),0);assert(Cargo.Selected==0 && Reveals==0);
    Response.canAccept=0;Cargo.Update();assert((Button->Flags&3)==2 && (Caption->Flags&3)==2);
    Cargo.OnEvent(0xf);assert(Accepts==0 && FocusCount==1);
    Cargo.OnEvent(0x10);assert(FocusCount==0 && CancelCount==0 && !Capture && !Cargo.bCaptured);
    Cargo.Open(10);Cargo.SetProperty(0x26,PointerArg(Cargo.CloseButton),0);
    assert(FocusCount==0 && !Capture && !Cargo.bCaptured);
    Cargo.Open(10);assert(Capture==&Cargo);++Revision;Cargo.Update();assert(FocusCount==0 && !Capture && !Cargo.bCaptured);
    Cargo.Open(10);Response.result=CargoRoute::Result::OutOfRange;Cargo.Update();assert(FocusCount==0 && !Capture && !Cargo.bCaptured);
    Response.result=CargoRoute::Result::Ready;Response.canAccept=1;
    Cargo.Open(10);assert(Map->FindChild("System_1")==Star); // Cached, not duplicated on every reopen.
    Cargo.SetProperty(0x26,PointerArg(Button),0);assert(Accepts==1 && !Capture && FocusCount==0 && !Cargo.bCaptured);
    Cargo.SetProperty(0x26,PointerArg(Button),0);assert(Accepts==1);
    Cargo.Open(10);Cargo.OnEvent(0xf);assert(Accepts==2 && !Capture && !Cargo.bCaptured);
    assert(BaseLookups==0 && Reveals==0);

    // Close route points fill the map; texture and icons use the same uniform zoom.
    Universe::Systems[0].Position={8,7};
    Universe::Systems[1].Position={9,8};
    Universe::Systems[2].Position={10,7};
    Map->Refresh(Response);
    auto* Third=Map->FindChild("System_3");
    assert(Map->FindChild("System_1")==Star && !Map->FindChild("System_2"));
    assert(Near(Third->Offset[0]-Star->Offset[0],MapSize*0.78f));
    assert(Near((Third->Offset[0]+Star->Offset[0])/2,MapX));
    auto* Back=Map->FindChild("SiriusBackground");
    float Zoom=Back->Orientation[0]*2*0.311882f/MapSize;
    assert(Zoom>5 && Zoom<7);
    assert(Near(Zoom,Back->Orientation[4]*2*0.275877f/MapSize));
    float NativeX=(8.f/15*200000-100000)/224000;
    assert(Near(Back->Offset[0]+NativeX*MapSize*Zoom,Star->Offset[0]));
    Drawn.clear();Map->Draw();
    assert(QuadsWithGreen(0.52f).size()==2 && Near(Width(4),0.0048f)); // Width does not grow with zoom.

    // Refocusing a cached map moves known icons and hides those outside the new view.
    Response.routeCount=1;Response.routeSystems[0]=2;
    Universe::Systems[2].Position={14,14};
    Map->Refresh(Response);
    assert(!(Third->Flags&kWin3DVisible) && !Map->FindChild("System_2"));
    assert(std::isfinite(Back->Orientation[0]));
    assert((Ship->Flags&kWin3DVisible) && (Finish->Flags&kWin3DVisible));
    assert(Near(Finish->Offset[0],MapX) && Near(Finish->Offset[1],MapY) && !Finish->ToolTipIds);
    Drawn.clear();Map->Draw();
    assert(QuadsWithGreen(0.94f).empty());
    Response.routeCount=2;Response.routeSystems[0]=1;Response.routeSystems[1]=2;
    Map->Refresh(Response);
    assert((Finish->Flags&kWin3DVisible) && !Map->FindChild("System_2"));
    MouseRay[0]=Finish->Offset[0]/-BoardZ;MouseRay[1]=Finish->Offset[1]/-BoardZ;
    Map->Update();assert(!Map->FindChild("SystemName")->AsWinControl()->TextIds);
    Response.routeCount=0;Map->Refresh(Response);
    assert(!(Ship->Flags&kWin3DVisible) && !(Finish->Flags&kWin3DVisible));
    assert(Near(Back->Offset[0],MapX) && Near(Back->Offset[1],MapY));
    assert(Near(Back->Orientation[0]*2*0.311882f,MapSize));
    assert(Third->Flags&kWin3DVisible);

    HasScissor=false;Response.routeCount=1;Map->Refresh(Response);
    assert(Near(Back->Orientation[0]*2*0.311882f,MapSize));
    HasScissor=true;
    ReadBismarck();
    Response.routeSystems[0]=1;
    Cargo.Open(10);
    auto* Return=Cargo.FindChild("RouteMapBack");
    assert(Map->IsLocal() && (Return->Flags&kWin3DVisible) && !(Star->Flags&kWin3DVisible));
    auto* Landmark=Map->FindChild("Local_42");
    assert(Landmark && !Map->FindChild("Local_41"));
    assert(Return->Offset[0]-Return->HalfExtents[0] > MapX+MapSize/2+0.008f);
    assert(Return->Offset[1]>MapY && Return->Offset[1]<Cargo.CloseButton->Offset[1]);
    assert(Return->AsWinControl()->MeshPath=="interface\\NeuroNet\\icons\\NN_Map.3db");
    assert(OfferTrip.count==2 && Bismarck.Loads==0);
    Drawn.clear();Map->Draw();
    size_t Segments=0;
    for(auto const& Lane:Bismarck.Lanes)Segments+=Lane.Rings.size()-1;
    assert(Segments>0 && QuadsWithGreen(0.65f).size()==Segments);
    auto Local=QuadsWithGreen(0.52f);
    assert(Local.size()==3 && !QuadsWithGreen(0.94f).empty());
    // Measure the actual projected lines relative to both terminal markers.
    auto const& Start=OfferTrip.stops[0].position;
    auto const& End=OfferTrip.stops[1].position;
    float Scale=(Finish->Offset[0]-Ship->Offset[0])/(End.x-Start.x);
    assert(std::fabs(Scale-MapSize/224000.f)<1e-10f);
    assert(Scale>0 && Near(Finish->Offset[1]-Ship->Offset[1],(Start.z-End.z)*Scale));
    auto CheckPoint=[&](size_t A,size_t B,float X,float Z) {
        assert(Near((Drawn[A].X+Drawn[B].X)/2,Ship->Offset[0]+(X-Start.x)*Scale));
        assert(Near((Drawn[A].Y+Drawn[B].Y)/2,Ship->Offset[1]+(Start.z-Z)*Scale));
    };
    CheckPoint(Local[0],Local[0]+3,Start.x,Start.z);
    CheckPoint(Local[0]+1,Local[0]+2,38000,-10000);
    CheckPoint(Local[1],Local[1]+3,38000,-10000);
    CheckPoint(Local[1]+1,Local[1]+2,16000,-38000);
    CheckPoint(Local[2],Local[2]+3,16000,-38000);
    CheckPoint(Local[2]+1,Local[2]+2,End.x,End.z);
    auto Aim=[](Win3D* Item) {
        MouseRay[0]=Item->Offset[0]/-BoardZ;MouseRay[1]=Item->Offset[1]/-BoardZ;
    };
    Aim(Finish);Map->Update();
    assert(Map->FindChild("SystemName")->AsWinControl()->TextIds==OfferTrip.stops[1].name);
    Cargo.SetProperty(0x26,PointerArg(Return),0);
    assert(!Map->IsLocal() && (Star->Flags&kWin3DVisible) && !(Return->Flags&kWin3DVisible));
    assert(!(Landmark->Flags&kWin3DVisible));
    FWin3DMouseEvent Click{-1,2};
    Aim(Star);Cargo.MouseEvent(&Click);assert(Map->IsLocal());
    assert(Map->FindChild("Local_42")==Landmark && (Landmark->Flags&kWin3DVisible));
    Cargo.OnEvent(0x10);assert(!Map->IsLocal() && Capture==&Cargo);
    HasScissor=false;
    Aim(Star);Cargo.MouseEvent(&Click);assert(Map->IsLocal());
    Drawn.clear();Map->Draw();
    for(auto const& V:Drawn) {
        assert(std::fabs(V.X-MapX)<=MapSize/2+0.00001f);
        assert(std::fabs(V.Y-MapY)<=MapSize/2+0.00001f);
    }
    HasScissor=true;
    Cargo.Close();

    // A trip terminating in another system starts there at its entrance gate.
    Response.routeCount=2;Response.routeSystems[1]=3;OfferTrip.stops[1].system=3;
    Cargo.Open(10);assert(!Map->IsLocal());
    Aim(Third);Cargo.MouseEvent(&Click);
    assert(Map->IsLocal() && Other.Loads==0 && Ship->Offset[0]<Finish->Offset[0]);
    Drawn.clear();Map->Draw();assert(QuadsWithGreen(0.52f).size()==1);
    Cargo.OnEvent(0x10);Cargo.OnEvent(0x10);
    assert(Accepts==2 && !Capture && !FocusCount && !Reveals);
    Response.offer=11;Response.alternative=22;Response.title=238472;Response.reward=10000;
    Response.routeCount=1;OfferTrip.stops[1].system=1;
    Second=Response;Second.alternative=0;Second.offer=22;Second.title=238441;Second.reward=80000;
    Second.routeCount=3;Second.routeSystems[1]=2;Second.routeSystems[2]=3;
    SecondTrip=OfferTrip;SecondTrip.stops[1].system=3;
    Cargo.Open(10);
    assert(Cargo.OfferCount==2 && Cargo.Selected==0 && Map->IsLocal());
    assert(Cargo.SummaryDests[0]->Text==L"IDS:238472" && Cargo.SummaryDests[1]->Text==L"IDS:238441");
    Cargo.SetProperty(0x26,PointerArg(Cargo.SummaryBoxes[1]),0);
    assert(Cargo.Selected==1 && !Map->IsLocal() && Accepts==2);
    Cargo.SetProperty(0x26,PointerArg(Cargo.IconFrames[0]),0);
    assert(Cargo.Selected==0 && Map->IsLocal());
    Cargo.SetProperty(0x26,PointerArg(Cargo.IconFrames[1]),0);
    Aim(Third);Cargo.MouseEvent(&Click);assert(Map->IsLocal());
    Cargo.SetProperty(0x26,PointerArg(Return),0);
    assert(Cargo.Selected==1 && !Map->IsLocal());
    Cargo.SetProperty(0x26,PointerArg(Button),0);
    assert(Accepts==3 && AcceptedOffer==22 && !Capture);
    Second.alternative=33;
    MinerOffer=Second;MinerOffer.offer=33;MinerOffer.alternative=0;MinerOffer.title=238475;
    MinerOffer.routeCount=2;MinerTrip=SecondTrip;MinerTrip.stops[1].system=2;
    Cargo.Open(10);
    assert(Cargo.OfferCount==3 && Cargo.SummaryDests[2]->Text==L"IDS:238475");
    Cargo.SetProperty(0x26,PointerArg(Cargo.SummaryBoxes[2]),0);
    assert(Cargo.Selected==2 && !Map->IsLocal());
    Cargo.SetProperty(0x26,PointerArg(Button),0);
    assert(Accepts==4 && AcceptedOffer==33 && !Capture);
    MinerOffer.alternative=44;
    GasOffer=MinerOffer;GasOffer.offer=44;GasOffer.alternative=0;GasOffer.title=238477;
    GasOffer.reward=30000;GasTrip=MinerTrip;
    Cargo.Open(10);
    assert(Cargo.OfferCount==4 && Cargo.SummaryDests[3]->Text==L"IDS:238477");
    Cargo.SetProperty(0x26,PointerArg(Cargo.SummaryBoxes[3]),0);
    assert(Cargo.Selected==3 && !Map->IsLocal());
    Cargo.SetProperty(0x26,PointerArg(Button),0);
    assert(Accepts==5 && AcceptedOffer==44 && !Capture);
    Response.alternative=0;Response.canAccept=0;
    Cargo.Open(10);assert(Cargo.OfferCount==1 && !(Cargo.IconFrames[1]->Flags&kWin3DVisible));
    Cargo.Close();
    printf("PASS: four selectable contracts, local and sector, return preserves selection, accept by ID.\n");
    printf("PASS: Bismarck %zu lane segments, terminal -> B01 -> B06 -> Bremen, gate arrival, click, Back and Esc.\n",Segments);
    printf("PASS: %u unchanged native bar controls; map frame, button clearance, route zoom, texture alignment, clipping, doubled lines, hidden systems, hover and window lifecycle.\n",Compared);
}
