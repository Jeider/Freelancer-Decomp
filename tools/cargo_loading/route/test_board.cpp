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
int main() {
    NnMissionVendor Bar;
    assert(Bar.Create(nullptr,nullptr));
    assert(BaseLookups==1 && Reveals==1 && CancelCount==1);
    CancelCount=Reveals=BaseLookups=0;
    ContractWindow Cargo;
    assert(Cargo.Create(nullptr,nullptr));
    assert(BaseLookups==0 && Reveals==0 && CancelCount==0 && FocusCount==0);
    assert((Cargo.Flags&kWin3DVisible)==0);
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
    assert(Button->Offset[1]+Button->HalfExtents[1] < MapY-MapSize/2-0.025f);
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
    assert(Drawn.size()==12); // One known connection and both route legs, including unknown system 2.
    for(auto const& V:Drawn) {
        assert(V.X>MapX-MapSize/2 && V.X<MapX+MapSize/2);
        assert(V.Y>MapY-MapSize/2 && V.Y<MapY+MapSize/2);
    }
    auto* Star=Map->FindChild("System_1");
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
    printf("PASS: %u unchanged native bar controls; captions/depth, map bounds, hidden systems, route legs, hover, accept, cancel, reopen, range/load closure.\n",Compared);
}
