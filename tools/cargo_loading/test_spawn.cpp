int main() {
    State state;CShip player;T pose;
    // Missing launch-time prerequisites must not leak wagons on each heartbeat.
    baseAvailable=false;
    for(unsigned i=0;i<20;++i)assert(!prepareTransport(state,&player,pose,40,false));
    assert(!solarCreates && !wagonCreates);
    baseAvailable=true;failSolar=true;
    for(unsigned i=0;i<20;++i)assert(!prepareTransport(state,&player,pose,40,false));
    assert(solarCreates==20 && !liveSolars && !wagonCreates);
    // A created parked hull survives a wagon failure and is reused on retry.
    failSolar=false;failWagon=true;
    assert(!prepareTransport(state,&player,pose,40,false));
    assert(boarding(state) && !carrier(state) && liveSolars==1 && !liveWagons);
    failWagon=false;
    assert(prepareTransport(state,&player,pose,40,false));
    assert(carrier(state) && liveSolars==1 && liveWagons==1);
    auto oldHull=boarding(state);auto oldWagon=carrier(state);
    for(unsigned i=0;i<20;++i)assert(prepareTransport(state,&player,pose,40,false));
    assert(boarding(state)==oldHull && carrier(state)==oldWagon);
    assert(liveSolars==1 && liveWagons==1 && solarCreates==21 && wagonCreates==2);
    // An existing wagon from a previously partial attempt is also retained.
    State partial;partial.carrier.watch(&wagon);
    assert(prepareTransport(partial,&player,pose,40,false));
    assert(liveSolars==2 && liveWagons==1 && carrier(partial)==&wagon);
    // A transport without a trailer uses the parked hull itself as cargo owner.
    State transport;CargoLoading::settings.trailer=0;CargoLoading::settings.mounts.push_back({"HpCargo01"});
    assert(prepareTransport(transport,&player,pose,0,false));
    assert(boarding(transport)==carrier(transport) && liveSolars==3 && liveWagons==1);
    return 0;
}
