int main() {
    assert(!PlayerRequiresExternalCamera());
    Archetype::EqObj personal,transport;transport.id=2;
    CObject object;object.arch=&personal;objects[1].Object=&object;
    IObjRW ship;watchedPlayer=&ship;
    assert(!PlayerRequiresExternalCamera());
    object.locomotive=true;assert(PlayerRequiresExternalCamera());object.locomotive=false;
    object.arch=&transport;CargoLoading::settings[2].boardingSolar=3;
    assert(PlayerRequiresExternalCamera());
    object.arch=&personal;assert(!PlayerRequiresExternalCamera());

    object.arch=&transport;CargoLoading::settings[2].boardingShip=4;
    transport.DockingSpheres={{"hpdockmountd"},{"hpdockmountb"}};
    ship.hardpoints={{"HpDockCamA",10.f},{"HpDockCamB",20.f},{"HpDockCamD",40.f}};
    Transform pose;
    assert(GetDockingCameraTransform(&ship,0,pose) && pose.Translation.x==40);
    assert(GetDockingCameraTransform(&ship,1,pose) && pose.Translation.x==20);
    ship.hardpoints.erase("HpDockCamD");
    assert(GetDockingCameraTransform(&ship,0,pose) && pose.Translation.x==10);
    ship.hardpoints.clear();assert(!GetDockingCameraTransform(&ship,0,pose));
    assert(!GetDockingCameraTransform(nullptr,0,pose));
    assert(!GetDockingCameraTransform(&ship,-1,pose));
    // Unrelated stations keep the native index-based camera assignment.
    CargoLoading::settings[2].boardingShip=0;
    ship.hardpoints={{"HpDockCamA",10.f},{"HpDockCamD",40.f}};
    assert(GetDockingCameraTransform(&ship,0,pose) && pose.Translation.x==10);
}
