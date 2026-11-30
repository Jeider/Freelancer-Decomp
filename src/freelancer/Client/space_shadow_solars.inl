// Included in space_scene_obj_draw.cpp's private RP9 namespace.
// Registration owns the hierarchy walk. Static transforms are not polled or hashed.
struct FShadowSolar
{
    FClientGameobj* Object = nullptr;
    std::vector<void*> Fixed, Live;
    bool Selected = false, Seen = false, Prepared = false, LiveOnly = false;
};

std::map<FClientGameobj*, FShadowSolar> G_ShadowSolars;
std::vector<void*> G_ShadowFixed, G_ShadowLive;
unsigned G_ShadowSceneRevision = 1, G_ShadowSolarPrepares = 0;
bool G_ShadowListsDirty = true, G_ShadowPreparePending = false;

void CollectSolarShadowParts(void* Instance, bool Moving, FShadowSolar& Solar, unsigned Depth = 0)
{
    if (!Instance || Instance == G_InvalidEngineHandle || Depth > 64) return;
    IEngine* Engine = DALib::Engine;
    const unsigned long* Joint = Engine->GetInstanceRelative(Instance);
    // Fixed=0, prismatic=1, revolute=2. A moving ancestor moves its entire branch.
    Moving = Moving || (Joint && Joint[0] != 0);
    (Moving ? Solar.Live : Solar.Fixed).push_back(Instance);
    void* Child = Engine->GetRelatedInstance(Instance, 1, G_InvalidEngineHandle);
    while (Child != G_InvalidEngineHandle)
    {
        CollectSolarShadowParts(Child, Moving, Solar, Depth + 1);
        Child = Engine->GetRelatedInstance(Instance, 1, Child);
    }
}

void PrepareShadowSolar(FShadowSolar& Entry)
{
    Entry.Fixed.clear();
    Entry.Live.clear();
    Entry.Prepared = true;
    ++G_ShadowSolarPrepares;
    auto* Solar = static_cast<CSolar*>(Entry.Object->Object);
    if (Solar && DALib::Engine)
    {
        bool Moving = Entry.LiveOnly || !Solar->ContinualAnims.empty() || Solar->GateAnimState != 4;
        CollectSolarShadowParts(reinterpret_cast<void*>(static_cast<intptr_t>(Entry.Object->get_index())),
                                Moving, Entry);
    }
    if (Entry.Selected) G_ShadowListsDirty = true;
}

void RegisterShadowSolar(FClientGameobj* Object)
{
    if (!Object || Object->ManagerKind != 2 || !Object->Object) return;
    unsigned Type = 0;
    Object->get_type(Type);
    // Planets use analytical eclipses; physical asteroids stay in the moving pass.
    if ((Type & 0x4a0fu) || IsServerAsteroidType(Type)) return;
    auto Result = G_ShadowSolars.emplace(Object, FShadowSolar{});
    if (!Result.second) return;
    Result.first->second.Object = Object;
    PrepareShadowSolar(Result.first->second);
}

void ForgetShadowSolar(FClientGameobj* Object)
{
    auto Found = G_ShadowSolars.find(Object);
    if (Found == G_ShadowSolars.end()) return;
    if (Found->second.Selected)
    {
        G_ShadowListsDirty = true;
        ++G_ShadowSceneRevision;
        // Do not retain dead component handles until the next list rebuild.
        G_ShadowFixed.clear();
        G_ShadowLive.clear();
    }
    G_ShadowSolars.erase(Found);
}

void ChangeShadowSolar(FClientGameobj* Object, bool Moving)
{
    auto Found = G_ShadowSolars.find(Object);
    if (Found == G_ShadowSolars.end()) return;
    auto& Entry = Found->second;
    Entry.LiveOnly = Entry.LiveOnly || Moving;
    if (!Entry.Prepared) return;
    Entry.Prepared = false;
    Entry.Fixed.clear();
    Entry.Live.clear();
    G_ShadowPreparePending = true;
    if (Entry.Selected)
    {
        ++G_ShadowSceneRevision;
        G_ShadowListsDirty = true;
        G_ShadowFixed.clear();
        G_ShadowLive.clear();
    }
}

void BeginShadowSolarSelection()
{
    for (auto& Item : G_ShadowSolars)
    {
        auto& Entry = Item.second;
        // Damage callbacks can precede actual detach/destruction. Rebuild once,
        // after simulation has completed, before using any component handles.
        if (G_ShadowPreparePending && !Entry.Prepared) PrepareShadowSolar(Entry);
        Entry.Seen = false;
    }
    G_ShadowPreparePending = false;
}

void FinishShadowSolarSelection()
{
    for (auto& Item : G_ShadowSolars)
    {
        auto& Entry = Item.second;
        if (Entry.Selected == Entry.Seen) continue;
        Entry.Selected = Entry.Seen;
        G_ShadowListsDirty = true;
        if (!Entry.Fixed.empty()) ++G_ShadowSceneRevision;
    }
    if (!G_ShadowListsDirty) return;
    G_ShadowFixed.clear();
    G_ShadowLive.clear();
    for (auto const& Item : G_ShadowSolars)
    {
        auto const& Entry = Item.second;
        if (!Entry.Selected) continue;
        G_ShadowFixed.insert(G_ShadowFixed.end(), Entry.Fixed.begin(), Entry.Fixed.end());
        G_ShadowLive.insert(G_ShadowLive.end(), Entry.Live.begin(), Entry.Live.end());
    }
    G_ShadowListsDirty = false;
}

void ResetShadowSolarSelection()
{
    for (auto& Item : G_ShadowSolars) Item.second.Selected = Item.second.Seen = false;
    G_ShadowFixed.clear();
    G_ShadowLive.clear();
    G_ShadowListsDirty = true;
    ++G_ShadowSceneRevision;
}
