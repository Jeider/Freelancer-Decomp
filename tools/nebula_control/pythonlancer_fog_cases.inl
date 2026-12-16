int main(int argc,char** argv)
{
 fogEnabled=argc==1 || strcmp(argv[1],"disabled");
 paintEnabled=argc==1 || strcmp(argv[1],"paint_disabled");
 compositeEnabled=argc==1 || strcmp(argv[1],"composite_disabled");
 for(auto* File:Generated)assert(PythonlancerNebulaFile(File));
 for(auto* File:Other)assert(!PythonlancerNebulaFile(File));
 assert(PythonlancerNebulaFile(".\\SOLAR\\NEBULA_MOD\\GENERATED\\gen_future_nebula.ini"));
 for(auto* File:{"solar/nebula_mod/generated/gen_x.ini/other.ini","solar/nebula_mod/generated/gen_../x.ini",
     "solar/nebula_mod/generated_old/gen_x.ini","solar/nebula_mod/manual/gen_x.ini","solar/nebula_mod/generated/gen_.ini"})
     assert(!PythonlancerNebulaFile(File));
 assert(!PythonlancerNebulaFile(nullptr));
 FNebulaEffect retail,ring,unknown;
 GNebulae={{&nebula},{&retail},{&ring,&ring}};
 assert(NebulaVolume::UsesMaterialFog(&nebula));
 assert(NebulaVolume::UsesMaterialFog(&retail)&&!NebulaVolume::UsesMaterialFog(&ring));
 assert(NebulaVolume::UsesPaintedAsteroidFog(&nebula)==paintEnabled);
 assert(NebulaVolume::UsesPaintedAsteroidFog(&retail)==paintEnabled);
 assert(!NebulaVolume::UsesPaintedAsteroidFog(&ring));
 assert(!NebulaVolume::UsesMaterialFog(&unknown)&&!NebulaVolume::UsesMaterialFog(nullptr));
 for(quality=0;quality<=3;++quality) {
  assert((NebulaFogShapeScope(&nebula)!=0)==(fogEnabled&&quality>=2));
  assert((NebulaFogShapeScope(&retail)!=0)==(fogEnabled&&quality>=2));
  assert(!NebulaFogShapeScope(&ring)&&!NebulaFogShapeScope(nullptr));
 }
 quality=3;FClientSolarGameobj solar;FSpaceCamera camera;
 solar.DrawStateA=unsigned(uintptr_t(&nebula));
 float immersion=1.f;memcpy(&solar.DrawStateB,&immersion,sizeof(float));
 for(unsigned type:{0x10u,0x20u,0x40u,0x80u,0x100u,0x400u,0x1000u,0x2000u,0x4000u,0x8000u,0x20000000u,SERVER_ASTEROID_TYPE}) {
  solar.type=solar.solar.TypeBits=type;assert(NebulaFogSolarHull(2,type));bucket=-1;
  EnqueueObject(&solar,&camera);assert(bucket==1);
  GameobjUpdateDrawLighting(&solar,&camera);assert(lastFogEnd==(fogEnabled?2500:20000));
 }
 for(unsigned type:{1u,2u,4u,8u,0x200u,0x800u})assert(!NebulaFogSolarHull(2,type));
 assert(!NebulaFogSolarHull(1,0x100));solar.type=solar.solar.TypeBits=0x100;
 // Retail/custom sources use the same camera fog/exclusion range as generated ones.
 solar.DrawStateA=unsigned(uintptr_t(&retail));
 G_FieldController=&retail;bucket=-1;EnqueueObject(&solar,&camera);assert(bucket==1);
 GameobjUpdateDrawLighting(&solar,&camera);assert(lastFogEnd==(fogEnabled?2500:20000));
 solar.DrawStateA=unsigned(uintptr_t(&nebula));
 G_FieldController=&nebula;quality=1;bucket=-1;EnqueueObject(&solar,&camera);assert(bucket==1);
 GameobjUpdateDrawLighting(&solar,&camera);assert(lastFogEnd==20000);
 solar.DrawStateA=solar.DrawStateB=0;
 quality=3;G_FieldEnclosure=0;bucket=-1;EnqueueObject(&solar,&camera);assert(bucket==0);G_FieldEnclosure=1;
 solar.pos={4035,0,0};assert(!NativeNebulaObject(&solar,&camera));
 solar.pos.x=4036;assert(NativeNebulaObject(&solar,&camera));
 G_SimplifyNebulaObjects=false;assert(!NativeNebulaObject(&solar,&camera));
 CheckObjectFade(&nebula,&retail,&ring,&camera);
 GNebulae.clear();assert(!NebulaFogShapeScope(&nebula));
 printf("PASS %u generated files, %u other source paths, mixed nebulae, quality/off gates, camera fog/exclusions, solar types and distance simplification\n",
     unsigned(sizeof(Generated)/sizeof(*Generated)),unsigned(sizeof(Other)/sizeof(*Other)));
 return 0;
}
