void CheckMultipleServerFields() {
 using namespace ProceduralAsteroids;
 files.clear();decorationsOnly=0;
 StarSystem system;system.SystemInfo->id=CreateID("ku_tgk");
 std::vector<Universe::IZone> zones(13);
 Field recipe;recipe.archetype=CreateID("rock");recipe.seed=801;recipe.count=30;recipe.fromPlayer=true;
 std::vector<Vector> players;
 auto zoneId=[](unsigned index){char name[80];sprintf(name,"Zone_ku_tgk_ast%u_asteroids",index+1);return CreateID(name);};
 for(unsigned i=0;i<zones.size();++i){auto& zone=zones[i];
  zone.id=zoneId(i);zone.system=system.SystemInfo->id;zone.radius=6000;zone.pos={i*12000.f,0,0};
  players.push_back(zone.pos);assert(Proc::Load(system,zone,{recipe,recipe,recipe},{},{}));
 }
 auto& fields=Proc::Worlds.at(system.SystemInfo->id);assert(fields.size()==13);
 auto active=[&](){unsigned count=0;for(auto const& field:fields)for(auto const& item:field.second.states)if(item.second.body.id)++count;return count;};
 for(int step=0;step<180;++step){auto before=active();Step(system,players,.1f);assert(active()<=before+32&&active()<=2048);}
 assert(active()==2048); // One system budget, not thirteen independent 2048 caps.
 // Same key in distinct fields: snapshot and mutation routes use the zone too.
 auto key=Id(0,0,0,0);auto& first=fields.at(zoneId(0));auto& second=fields.at(zoneId(1));
 auto one=Proc::Make(Generate(key,first.seed,3)),two=Proc::Make(Generate(key,second.seed,3));
 one.body.dead=true;first.states[key]=one;second.states[key]=two;
 Players[1].system_id=system.SystemInfo->id;
 for(unsigned zone:{zoneId(0),zoneId(1)}){
  Packet request;request.header.kind=Request;request.header.system=system.SystemInfo->id;request.header.zone=zone;request.header.token=zone;
  sent.clear();ServerProceduralAsteroidRequest(1,Bytes(request),&request);
  Replica replica;replica.token=zone;
  for(auto const& bytes:sent){Packet p;assert(Decode(bytes.data(),unsigned(bytes.size()),p));assert(p.header.zone==zone);replica.Accept(p);}
  assert(replica.ready);assert(bool(replica.entries.at(key).flags&Dead)==(zone==zoneId(0)));
 }
 // Unload/reload keeps every zone's own history and recipe.
 Step(system,{},.1f);Proc::Unload(system);system.clear();
 for(auto const& field:fields)assert(!field.second.owner);
 for(auto const& zone:zones)assert(Proc::Load(system,zone,{recipe,recipe,recipe},{},{}));
 assert(first.states.at(key).body.dead&&!second.states.at(key).body.dead);
 auto epoch=first.epoch;ResetServerProceduralAsteroids();
 for(auto const& field:fields)assert(field.second.states.empty()&&field.second.owner==&system);
 assert(first.epoch!=epoch);
 sent.clear();Packet wrong;wrong.header.kind=Request;wrong.header.system=system.SystemInfo->id;wrong.header.zone=999;wrong.header.token=1;
 ServerProceduralAsteroidRequest(1,Bytes(wrong),&wrong);assert(sent.empty());
 Proc::Unload(system);Proc::Worlds.clear();system.clear();
 puts("PASS 13 server fields: shared 32-spawn/2048-body budgets, authenticated per-zone snapshots, same-key death isolation, reload and reset");
}
