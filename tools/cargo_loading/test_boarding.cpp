bool CargoLoading::BlocksExit(CObject const*,Vector const& position,float radius) {
    if(!stationHull)return true;
    return exitHullOverlaps(stationHull,{position.x,position.y,position.z},radius);
}

void testBerth() {
    // Two long station beams share a large group sphere. Both leaf spheres
    // also overlap the exit point, but there is room between the beams.
    struct Beam {
        IVP_Compact_Ledge hull;
        IVP_Compact_Triangle faces[12];
        IVP_U_Float_Point points[8];
    };
    struct Berth {
        IVP_Compact_Ledgetree_Node nodes[3];
        Beam beams[2];
    } berth{};
    auto* nodes=berth.nodes;
    nodes[0].offset_right_node=2*sizeof(*nodes);
    nodes[0].radius=300;
    unsigned faces[][3]={{0,1,3},{0,2,3},{4,5,7},{4,6,7},{0,1,5},{0,4,5},
                         {2,3,7},{2,6,7},{0,2,6},{0,4,6},{1,3,7},{1,5,7}};
    for(int side=0;side<2;++side) {
        auto& beam=berth.beams[side];
        auto& node=nodes[side+1];
        float x=side?25.f:-25.f;
        node.radius=160;
        node.center[0]=x;
        node.offset_compact_ledge=int((char*)&beam.hull-(char*)&node);
        beam.hull.CPointOffset=int((char*)beam.points-(char*)&beam.hull);
        beam.hull.NTriangles=12;
        for(int i=0;i<8;++i)
            beam.points[i]={x+((i&1)?5.f:-5.f),(i&2)?100.f:-100.f,(i&4)?100.f:-100.f,0};
        for(int i=0;i<12;++i)
            for(int j=0;j<3;++j)beam.faces[i].CEdge[j].Data=faces[i][j];
    }
    assert(CargoLoading::exitHullOverlaps(nodes,{-25,0,0},1));
    assert(CargoLoading::exitHullOverlaps(nodes,{5,0,0},15));
    assert(!CargoLoading::exitHullOverlaps(nodes,{0,46,0},15));
    PhySys::blocked=true;
    CargoLoading::stationHull=nodes;
    CShip train,shuttle;
    shuttle.radius=10;
    assert(PlaceCargoExit(train,shuttle) && shuttle.WorldPosition.y==46);
    CargoLoading::stationHull=nullptr;
    PhySys::blocked=false;
}

void testCargoExit() {
    CShip train,shuttle;
    shuttle.radius=10;
    assert(PlaceCargoExit(train,shuttle));
    assert(shuttle.WorldPosition.y==46 && shuttle.WorldPosition.x==0);
    // Nothing above the roof is clear. Leave beside the locomotive on the first ring.
    PhySys::ceiling=30;
    assert(PlaceCargoExit(train,shuttle));
    assert(shuttle.WorldPosition.y==0 && shuttle.WorldPosition.x==55);
    train.Orientation={{{0,-1,0},{1,0,0},{0,0,1}}};
    assert(PlaceCargoExit(train,shuttle));
    assert(shuttle.WorldPosition.x==-46 && shuttle.WorldPosition.y==0);
    PhySys::blocked=true;
    assert(!PlaceCargoExit(train,shuttle) && shuttle.moves==3);
    PhySys::blocked=false;
}

int main(){
    testBerth();
    testCargoExit();
    CShip personal,transport;boardingObject.Object=&transport;
    personal.WorldPosition={230,0,0};
    assert(SpaceTransferBoardRange(&personal,3));
    personal.WorldPosition.x=231;assert(!SpaceTransferBoardRange(&personal,3));
    personal.WorldPosition={0,0,-230};assert(SpaceTransferBoardRange(&personal,3));
    personal.WorldPosition={160,160,0};assert(SpaceTransferBoardRange(&personal,3));
    personal.WorldPosition={170,170,0};assert(!SpaceTransferBoardRange(&personal,3));
    personal.WorldPosition={};transport.PhysicsSystemId=2;assert(!SpaceTransferBoardRange(&personal,3));
    transport.PhysicsSystemId=1;transport.radius=std::numeric_limits<float>::quiet_NaN();
    assert(!SpaceTransferBoardRange(&personal,3));transport.radius=80;
    personal.WorldPosition.x=std::numeric_limits<float>::infinity();assert(!SpaceTransferBoardRange(&personal,3));
    assert(!SpaceTransferBoardRange(nullptr,3) && !SpaceTransferBoardRange(&personal,4));
    boardingObject.Object=nullptr;assert(!SpaceTransferBoardRange(&personal,3));

    IObjRW player,ring,station;
    SystemManager system;system.SelfTarget.Iface=&player;
    ring.type=0x80;station.type=0x20;
    system.Timers.ring=&ring;system.Timers.station=&station;
    IBehaviorManager manager;manager.Sys=&system;Behavior behaviors[21];
    for(unsigned i=0;i<21;++i)manager.BehaviorDispatchTable[i]=&behaviors[i];
    // Both locomotive geometry and opt-in boarding settings identify a transport.
    for(int variant=0;variant<2;++variant){
        player.hull.locomotive=variant==0;CargoLoading::settings.boardingSolar=variant==1?77:0;
        IDirectiveInfo dock;
        pub::AI::DirectiveDockOp op;
        player.target=&ring;
        op.DockObjectId=101;
        assert(manager.external_player_evaluate(7)==EvalOk);
        assert(manager.set_current_directive(dock,&op) && manager.last==7);
        assert(manager.external_player_evaluate(10)==EvalSkip);
        manager.ManeuverMask=2u<<7;
        assert(manager.external_player_evaluate(7)==EvalSkip);
        manager.ManeuverMask=0;
        station.type=0x40;player.target=&station;op.DockObjectId=102;
        assert((manager.external_player_evaluate(7)==EvalOk)==player.hull.locomotive);
        assert(manager.set_current_directive(dock,&op)==player.hull.locomotive);
        station.type=0x800;
        assert(manager.external_player_evaluate(7)==EvalSkip && !manager.set_current_directive(dock,&op));
        station.type=0x20;player.target=&ring;
        // A selected ring cannot authorize a different destination or an absent one.
        op.DockObjectId=102;assert(!manager.set_current_directive(dock,&op));
        op.DockObjectId=103;assert(!manager.set_current_directive(dock,&op));
        assert(!manager.set_current_directive(dock,nullptr));
        player.target=&station;
        assert(manager.external_player_evaluate(7)==EvalSkip);
        op.DockObjectId=101;assert(manager.set_current_directive(dock,&op));
        player.target=nullptr;
        for(int action:{7,10}){
            IDirectiveInfo request;request.index=action;
            int previous=manager.changes;
            assert(manager.external_player_evaluate(action)==EvalSkip);
            assert(!manager.set_current_directive(request,nullptr) && manager.changes==previous);
            request.type=0;assert(manager.set_current_directive(request,nullptr));
            assert(manager.external_player_evaluate(2)==EvalOk);
            // NPCs retain normal docking/formation, including identical ship archetypes.
            player.player=false;request.type=1;
            assert(manager.external_player_evaluate(action)==EvalOk);
            assert(manager.set_current_directive(request,nullptr));player.player=true;
        }
    }
    player.hull.locomotive=false;CargoLoading::settings.boardingSolar=0;
    assert(manager.external_player_evaluate(7)==EvalOk && manager.external_player_evaluate(10)==EvalOk);
    IDirectiveInfo ordinary;assert(manager.set_current_directive(ordinary,nullptr));
    assert(!CargoLoading::IsTransport(nullptr));
    player.hull.ObjectClass=CObject::ClassSolar;CargoLoading::settings.boardingSolar=77;
    assert(!CargoLoading::IsTransport(&player.hull));
}
