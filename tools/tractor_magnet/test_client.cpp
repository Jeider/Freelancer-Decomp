// Real client mode + real Common controller, with only the engine boundaries doubled.
int main()
{
    int environment=1;
    IVP_Core source,target;
    source.Environment=target.Environment=&environment;
    for(int i=0;i<3;++i) source.MWorldFCore.rows[i].k[i]=target.MWorldFCore.rows[i].k[i]=1;
    IVP_Real_Object sourceBody{&source},targetBody{&target};
    CShip ship;ship.BodyPtr=&sourceBody;
    CSimple cargo;cargo.Id=2;cargo.BodyPtr=&targetBody;cargo.hasBounds=true;
    CETractor tractor;tractor.owner=&ship;ship.EquipManager.items={&tractor};
    INI_Reader config;config.key="magnet_force";config.values={"200"};assert(TractorMagnet::Read(tractor.arch,config));
    config.key="magnet_offset";config.values={"0","0","-100"};assert(TractorMagnet::Read(tractor.arch,config));
    IObjRW pilot,load;pilot.Object=&ship;load.Object=&cargo;player=&pilot;mockDatabase.objects={&pilot,&load};
    auto position=[&](float z){cargo.WorldPosition={0,0,z};target.MWorldFCore.vv={{0,0,z}};};

    position(-110);
    PlayerMagnet::Toggle(tractor);
    assert(PlayerMagnet::IsActive(tractor) && linkedBeams==1);
    FSpaceCamera camera;
    auto draw=[&]{drawnBeams.clear();return PlayerMagnet::beam->BuildGeometry(&camera);};
    auto same=[](Vector a,Vector b){
        return std::abs(a.x-b.x)<.001f && std::abs(a.y-b.y)<.001f && std::abs(a.z-b.z)<.001f;
    };
    assert(draw() && drawnBeams.size()==1);
    assert(same(drawnBeams[0].source,{0,0,0}) && same(drawnBeams[0].tip,{0,0,-100}));
    PlayerMagnet::Tick(.025f,false);
    assert(TractorMagnet::GetTarget(tractor)==cargo.Id);
    int resets=PlayerMagnetControls::resets;
    assert(draw() && drawnBeams.size()==2);
    assert(same(drawnBeams[1].source,{0,0,-100}) && same(drawnBeams[1].tip,{0,0,-110}));
    assert(drawnBeams[1].radius==0 && same(drawnBeams[1].target,drawnBeams[1].tip));

    // The endpoint follows the rendered mass centre, including a local offset
    // and rotation; it must not stick to the physics pose or model origin.
    IVP_SurfaceManager surface;surface.center={2,3,4};cargo.SurfaceManager=&surface;
    cargo.Orientation.E[0][0]=0;cargo.Orientation.E[0][2]=1;
    cargo.Orientation.E[2][0]=-1;cargo.Orientation.E[2][2]=0;
    cargo.WorldPosition={10,20,-108};
    tractor.world.Translation={7,-2,3};
    assert(draw() && drawnBeams.size()==2);
    assert(same(drawnBeams[0].tip,{7,-2,-97}) && same(drawnBeams[1].source,drawnBeams[0].tip));
    assert(same(drawnBeams[1].tip,{14,23,-110}));
    cargo.WorldPosition={600,-250,-300};
    assert(draw() && same(drawnBeams[1].tip,{604,-247,-302}));
    FVector origin;
    float visibleRadius=PlayerMagnet::beam->GetWorldPos(&origin);
    Vector endpoint=drawnBeams[1].tip;
    assert(visibleRadius>=std::sqrt(endpoint.x*endpoint.x+endpoint.y*endpoint.y+endpoint.z*endpoint.z));
    load.dying=true;
    assert(draw() && drawnBeams.size()==1);
    load.dying=false;
    mockDatabase.objects={&pilot};
    assert(draw() && drawnBeams.size()==1);
    mockDatabase.objects.push_back(&load);
    cargo.SurfaceManager=nullptr;cargo.Orientation=Matrix{};tractor.world.Translation={};

    // A sudden separation releases physics, but keeps mode/beam/rotation preference.
    position(-150);TractorMagnet::Update(tractor);PlayerMagnet::Tick(.025f,false);
    assert(!TractorMagnet::GetTarget(tractor) && PlayerMagnet::IsActive(tractor) && linkedBeams==1);
    assert(PlayerMagnetControls::resets==resets);
    assert(draw() && drawnBeams.size()==1);
    position(-110);PlayerMagnet::Tick(.025f,false);
    assert(TractorMagnet::GetTarget(tractor)==cargo.Id);
    assert(draw() && drawnBeams.size()==2);

    // The same Stop + Installing transition used by the wagon must not regrab
    // the seating cargo or disable the mode. The next loose object is captured.
    TractorMagnet::Stop(tractor);CargoLoading::installing=&cargo;
    PlayerMagnet::Tick(.025f,false);
    assert(!TractorMagnet::GetTarget(tractor) && PlayerMagnet::IsActive(tractor));
    assert(draw() && drawnBeams.size()==1);
    CSimple next;next.Id=3;next.BodyPtr=&targetBody;next.hasBounds=true;next.WorldPosition=cargo.WorldPosition;
    IObjRW nextLoad;nextLoad.Object=&next;mockDatabase.objects.push_back(&nextLoad);
    PlayerMagnet::Tick(.025f,false);assert(TractorMagnet::GetTarget(tractor)==next.Id);

    // Temporary travel suspends forces and visuals; return resumes the mode.
    ship.cruise=true;PlayerMagnet::Tick(.025f,false);
    assert(PlayerMagnet::IsActive(tractor) && !TractorMagnet::GetTarget(tractor));
    assert(!draw() && drawnBeams.empty());
    ship.cruise=false;PlayerMagnet::Tick(.025f,false);
    assert(TractorMagnet::GetTarget(tractor)==next.Id);
    assert(draw() && drawnBeams.size()==2);
    letterbox=true;
    assert(!draw() && drawnBeams.empty());
    letterbox=false;

    PlayerMagnet::Toggle(tractor);PlayerMagnet::Tick(.025f,false);
    assert(!PlayerMagnet::IsActive(tractor) && !TractorMagnet::GetTarget(tractor) && linkedBeams==0);
    PlayerMagnet::Toggle(tractor);
    ship.EquipManager.items.clear();PlayerMagnet::Tick(.025f,false);
    assert(!PlayerMagnet::ActiveTractor() && linkedBeams==0);
    TractorMagnet::Stop(tractor);TractorMagnet::Forget(&tractor.arch);
    puts("PASS: two magnet beam segments, rendered mass centre, regrab, mounting, travel and manual off");
}
