void checkWaypoint() {
    RouteMission route;
    route.objectiveObject=terminal.id;
    FSystemInfo system{1};
    auto& points=G_BestPaths[1].Waypoints;
    // The local terminal need not be streamed while the player talks in the bar.
    FNNObjectiveNavMarker launch;
    launch.Ids=CargoRouteIds::LaunchIntoSpace;
    launch.Marker.Data[0]=system.SystemId;
    launch.Marker.Data[1]=0;
    std::memcpy(&launch.Marker.Data[2],&terminal.pos,sizeof(Vector));
    assert(launch.BuildDescription());
    points.resize(1);
    points[0].Marker=launch.Objective.Description;
    Vector position{};
    unsigned destination=0;
    assert(points[0].Marker.MadLibId==CargoRouteIds::LaunchIntoSpace);
    assert(BestPathWaypointResolvePosition(&points[0],&position,&destination));
    assert(destination==system.SystemId && !memcmp(&position,&terminal.pos,sizeof(Vector)));
    points.clear();

    auto rebuild=[&](std::list<FNnPathLeg> legs,unsigned target=0) {
        NnPath.Objectives.Clear();
        int const ids=CargoRouteIds::Objective;
        assert(route.BuildPathObjectives(&system,&legs,&NnPath.Objectives,ids,ids,ids,target,8,9,8,nullptr));
        points.clear();
        for(auto* item:NnPath.Objectives.Objectives) {
            auto* p=static_cast<FNNObjectiveType5*>(item);
            BuildType56(*p,p->RepInstance,p->SystemId,p->Marker);
            points.emplace_back();
            points.back().Marker=p->Objective.Description;
        }
    };

    // At the terminal the path planner returns zero legs, even on first offer.
    rebuild({});
    assert(points.size()==1 && !FindObjectToken(&points[0]));
    HudWaypointSelectBestPath(0);
    assert(Waypoint==&marker && marker.pos.z==NnPath.Position.z && !selected);
    pub::SpaceObj::liveSystem=1;
    rebuild({});
    assert(!FindObjectToken(&points[0]));
    pub::SpaceObj::hasRep=true;
    rebuild({});
    assert(FindObjectToken(&points[0])->Value==1047);
    updateTarget();
    assert(!selected && Waypoint==&marker);
    streamed=true;
    updateTarget();
    assert(selected==terminal.id && !Waypoint);
    selected=0;
    HudWaypointSelectBestPath(0);
    assert(selected==terminal.id);

    // No target stealing after a manual selection or on non-freight waypoints.
    selected=0;
    hud.SetWaypoint(&terminal.pos,true,0,0);
    updateTarget();
    assert(!selected && Waypoint==&marker);
    bUser=0;
    points[0].Marker.MadLibId=123;
    updateTarget();
    assert(!selected && Waypoint==&marker);
    points[0].Marker.MadLibId=CargoRouteIds::Objective;
    Player->target=&player;
    updateTarget();
    assert(!selected && !bActive);

    FNnPathLeg const lane{0,{5,0,0},{9,0,0},20,21};
    FNnPathLeg const end{1,lane.PointB,NnPath.Position,0,0};
    rebuild({lane,end});
    assert(points.size()==3 && FindObjectToken(&points[0])->Value==1020);
    assert(FindObjectToken(&points[1])->Value==1021 && FindObjectToken(&points[2])->Value==1047);
    system.SystemId=2;
    rebuild({end},33);
    assert(FindObjectToken(&points[0])->Value==1033);
    system.SystemId=1;
    route.objectiveObject=48;
    rebuild({});
    assert(points.size()==1 && FindObjectToken(&points[0])->Value==1048);
    NnPath.Objectives.Clear();
    points.clear();
    puts("PASS: close freight target, delayed object/rep/streaming, click, manual and story selection, lane, gate and next stop.");
}
