int main() {
    Archetype::Root shell{Archetype::AClassCargoPod}, other{Archetype::AClassLootCrate};
    CLoot cargo;cargo.ObjectClass=CObject::ClassLoot;cargo.arch=&shell;
    FClientGameobj go;go.Object=&cargo;
    assert(LocalShadowEligible(&go));
    bool casts=false;for(int kind:Kinds)casts|=kind==go.ManagerKind;
    assert(casts);

    // Shadow eligibility alone does not reproduce the parent's envmap finish.
    CEqObj ship;ship.ObjectClass=CObject::ClassShip;
    FClientGameobj parent;parent.ManagerKind=1;parent.Object=&ship;
    assert(LocalShadowEligible(&parent)==LocalShadowEligible(&go));
    parent.ManagerKind=2;parent.type=0x100;
    assert(LocalShadowEligible(&parent)==LocalShadowEligible(&go));
    for(int draw=0;draw<100;++draw)assert(LocalShadowEligible(&go));

    Archetype::ICliObj native{""}, carrierFinish{"authored_carrier_reflection"}, ownFinish{"authored_shell_reflection"};
    Archetype::Root carrier{Archetype::AClassShip,&carrierFinish};
    shell.Companion=&native;
    assert(!std::strcmp(GameobjEnvmapMaterial(&go),""));
    cargo.source=&carrier;
    assert(!std::strcmp(GameobjEnvmapMaterial(&go),carrierFinish.envmap));
    shell.Companion=&ownFinish;
    assert(!std::strcmp(GameobjEnvmapMaterial(&go),carrierFinish.envmap));
    carrier.Companion=&native;
    assert(!std::strcmp(GameobjEnvmapMaterial(&go),""));
    cargo.source=nullptr;
    assert(!std::strcmp(GameobjEnvmapMaterial(&go),ownFinish.envmap));
    ship.arch=&carrier;carrier.Companion=&carrierFinish;
    assert(!std::strcmp(GameobjEnvmapMaterial(&parent),carrierFinish.envmap));
    shell.Companion=nullptr;
    assert(!std::strcmp(GameobjEnvmapMaterial(&go),""));

    cargo.arch=&other;assert(!LocalShadowEligible(&go));
    cargo.arch=nullptr;assert(!LocalShadowEligible(&go));
    assert(!std::strcmp(GameobjEnvmapMaterial(&go),""));
    cargo.arch=&shell;cargo.ObjectClass=CObject::ClassEquipmentObj;
    assert(!LocalShadowEligible(&go));
    cargo.ObjectClass=CObject::ClassLoot;
    for(int kind:{3,4,5,6,8,9,10}) {go.ManagerKind=kind;assert(!LocalShadowEligible(&go));}
    go.ManagerKind=7;go.Object=nullptr;assert(!LocalShadowEligible(&go));
    assert(!std::strcmp(GameobjEnvmapMaterial(&go),""));
    assert(!LocalShadowEligible(nullptr));

    // Existing ship/solar exclusions must remain intact.
    parent.ManagerKind=1;ship.CloakPercent=.5f;assert(!LocalShadowEligible(&parent));
    ship.CloakPercent=0;parent.opacity=.5f;assert(!LocalShadowEligible(&parent));
    parent.procedural=true;assert(LocalShadowEligible(&parent));
    parent.procedural=false;parent.opacity=1;parent.ManagerKind=2;
    for(unsigned type:{1u,2u,4u,0x4000u}) {parent.type=type;assert(!LocalShadowEligible(&parent));}
    std::puts("PASS: detached cargo selects its authored carrier envmap and shadow eligibility; ordinary loot and service equipment retain their paths");
}
