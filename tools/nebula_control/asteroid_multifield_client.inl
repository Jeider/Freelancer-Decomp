void CheckMultipleClientFields() {
 namespace P=ProceduralAsteroids;
 ProceduralAsteroidClientEnter(16);
 unsigned seed=0,models=0,revision=0;
 for(unsigned zone=101;zone<=113;++zone)assert(!ProceduralAsteroidClientRecipe(zone,seed,models,revision));
 IChatServer chat;G_ChatServer=&chat;requests.clear();ProceduralAsteroidClientTick(16);
 assert(requests.size()==13);std::set<unsigned> tokens;
 for(auto const& request:requests){
  auto p=request;p.header.kind=P::Begin;p.header.epoch=1;p.header.models=3;p.header.seed=p.header.zone*17;
  assert(tokens.insert(p.header.token).second);
  ProceduralAsteroidClientReceive(P::Channel,P::Bytes(p),&p);
 }
 // Interleaved snapshots finish in reverse order, independently.
 for(auto it=requests.rbegin();it!=requests.rend();++it){
  auto p=*it;p.header.kind=P::End;p.header.epoch=1;p.header.models=3;p.header.seed=p.header.zone*17;
  ProceduralAsteroidClientReceive(P::Channel,P::Bytes(p),&p);
 }
 G_ChatServer=nullptr;
 for(unsigned zone=101;zone<=113;++zone){assert(ProceduralAsteroidClientRecipe(zone,seed,models,revision));assert(seed==zone*17&&models==3);}
 auto key=P::Id(0,0,0,0);
 FClientGameobj bodies[3];
 auto send=[&](unsigned zone,unsigned flags,unsigned object){
  auto& f=Fields.at(zone);P::Packet p;p.header=f.State.recipe;p.header.kind=P::Delta;++p.header.revision;p.header.count=1;
  auto rock=P::Generate(key,p.header.seed,3);auto& e=p.entries[0];e.key=key;e.flags=flags;e.object=object;
  memcpy(e.position,rock.position,12);memcpy(e.rotation,rock.rotation,16);
  ProceduralAsteroidClientReceive(P::Channel,P::Bytes(p),&p);
 };
 for(unsigned i=0;i<3;++i){auto& b=bodies[i];b.id=901+i;
  auto rock=P::Generate(key,(101+i)*17,3);memcpy(&b.pos.x,rock.position,12);
  b.matrix.q={rock.rotation[3],rock.rotation[0],rock.rotation[1],rock.rotation[2]};
  ProceduralAsteroidClientObserve(&b);send(101+i,P::Active,b.id);
 }
 assert(Objects.size()==3);ProceduralAsteroidClientTick(16);
 ProceduralAsteroidClientBeginVisuals();ProceduralAsteroidClientDrawn(&bodies[0]);ProceduralAsteroidClientCommitVisuals();
 assert(ProceduralAsteroidClientNativeVisual(101,key));
 assert(!ProceduralAsteroidClientNativeVisual(102,key)&&!ProceduralAsteroidClientNativeVisual(103,key));
 std::vector<P::Key> changes;ProceduralAsteroidClientChanges(101,changes);assert(!changes.empty());
 auto pending=[&](unsigned zone){auto const& v=Fields.at(zone).Changes;return std::find(v.begin(),v.end(),key)!=v.end();};
 assert(pending(102)&&pending(103));
 send(102,P::Dead,0);
 for(unsigned zone=101;zone<=103;++zone){auto rock=P::Generate(key,zone*17,3);assert(ProceduralAsteroidClientResolve(zone,rock)==(zone!=102));}
 assert(ProceduralAsteroidClientOwns(&bodies[1])&&!ProceduralAsteroidClientOwns(&bodies[0]));
 // Reset just one snapshot; other object ownership and destruction survive.
 auto p=requests.front();p.header.kind=P::Begin;p.header.epoch=2;p.header.models=3;p.header.seed=101*17;
 ProceduralAsteroidClientReceive(P::Channel,P::Bytes(p),&p);p.header.kind=P::End;
 ProceduralAsteroidClientReceive(P::Channel,P::Bytes(p),&p);
 assert(Objects.count(903)&&!Objects.count(901));assert(Fields.at(102).State.entries.at(key).flags&P::Dead);
 assert(Fields.at(103).State.recipe.epoch==1);
 // A neighbouring layer cannot consume another field's update queue.
 ZoneStub zones[2];zones[0].id=102;zones[1].id=103;FCliAsteroid fields[2];FFarField caches[2];double eye[3]={};
 for(int i=0;i<2;++i){fields[i].Zone=&zones[i];assert(UpdateLocalMeshes(&fields[i],caches[i],eye));}
 assert(caches[0].LocalSlots.count(key)==0&&caches[1].LocalSlots.count(key)==1);
 auto prior=Fields.at(103).Live.at(key).position[0];bodies[2].pos.x+=200;
 ProceduralAsteroidClientTick(16);assert(UpdateLocalMeshes(&fields[0],caches[0],eye));
 assert(pending(103));assert(UpdateLocalMeshes(&fields[1],caches[1],eye));
 auto slot=caches[1].LocalSlots.at(key);assert(caches[1].Meshes[slot.model].Instances[slot.index].CentreRadius[0]==prior+200);
 for(auto& cache:caches)for(auto& mesh:cache.Meshes)delete mesh.Placement;
 ProceduralAsteroidClientEnter(123);assert(Fields.empty()&&Objects.empty()&&Retired.empty());
 assert(!ProceduralAsteroidClientRecipe(101,seed,models,revision));
 puts("PASS 13 client fields: interleaved snapshots, unique requests, same-key isolation, native handoff, push/death, independent placement updates and system reset");
}
