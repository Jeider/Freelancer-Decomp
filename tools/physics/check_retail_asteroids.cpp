// Standalone field lifecycle. Common, EngBase, INI parsing and physics are real.
#include "common_casteroid.h"
#include "common_cobjdb.h"
#include "common_ini.h"
#include "common_misc.h"
#include "common_physys.h"
#include "common_universe.h"
#include "DALib.h"
#include "retail_asteroid_mesh.h"
#include "retail_asteroid_network.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstdarg>
#include <string>
#include <algorithm>

static void __cdecl logMessage(int, char const* format, ...)
{
    va_list args;
    va_start(args, format);
    vfprintf(stderr, format, args);
    va_end(args);
    fputc('\n', stderr);
}

// Use the server's damage functions without a running server or players.
struct FMunitionImpact {
    struct Ammo { float HullDamage; } const* Munition;
    unsigned short SubObjId;
};
struct ExplosionDamageEvent {
    struct Blast { float HullDamage, Radius; } const* Explosion;
    Vector Position;
};
struct GameObject {
    CAsteroid* Object;
    CAsteroid* csimple() { return Object; }
    CAsteroid* cobject() { return Object; }
    bool is_damage_blocked(DamageList const&) { return false; }
    float get_invincible_timer() { return 1; }
    void munition_hit(FMunitionImpact const&, DamageList&);
    void explosion_hit(ExplosionDamageEvent const&, DamageList&);
    bool damage_hull(float, DamageList&);
};
struct MedAsteroid : GameObject {
    void munition_hit(FMunitionImpact const&, DamageList&);
    void explosion_hit(ExplosionDamageEvent const&, DamageList&);
    void apply_damage_list(DamageList&);
};
static bool HEALING_ON() { return false; }
static void TrainCourierProtectHull(CObject*, float&) {}
#include "damage.inl"

struct EmptyDB : IObjDB {
    IObjRW* GetNext(void*) override { return nullptr; }
    IObjRW* FindById(unsigned const*) override { return nullptr; }
    Universe::ISystem* GetZoneDb() override { return nullptr; }
};

using namespace CmnAsteroid;
static void load(CAsteroidField& field, char const* options, char const* zone = "rocks")
{
    FILE* file = nullptr;
    assert(fopen_s(&file, "fixture.ini", "w") == 0);
    fprintf(file, "[Field]\ncube_size = 400\nempty_cube_frequency = 0.5\n%s\n[Cube]\n", options);
    fputs("asteroid = test_rock, 0.6, 0.2, -0.2, 45, 10, 20\n"
          "asteroid = test_rock, 0.2, 0.8, 0.3, 45, 30, 0\n"
          "asteroid = test_rock, -0.3, -0.3, 0.8, 85, 0, 185\n"
          "asteroid = test_rock, -0.2, -0.1, -0.1, 115, 160, 25, mine\n"
          "asteroid = test_rock, -0.7, 0.4, -0.6, 75, 30, 80, instant_kill\n", file);
    fclose(file);
    field.set_zone(Universe::get_zone(field.SystemId, zone));
    assert(field.Zone);
    INI_Reader reader;
    assert(reader.open("fixture.ini", false));
    field.load(reader, 400);
    assert(field.ArchList.size() == 5);
}

static void shoot(CAsteroid* body, float damage)
{
    MedAsteroid object;
    object.Object = body;
    DamageList list;
    FMunitionImpact::Ammo ammo{damage};
    object.munition_hit({&ammo, SUBOBJ_ID_ROOT}, list);
    object.apply_damage_list(list);
}

static void checkField()
{
    CAsteroidSystem system;
    system.set_sys_id(1);
    EmptyDB db;
    auto* field = system.create_field();
    load(*field, "destructible = true");
    assert(field->Damage);
    Vector const pos{10200, 200, 10200}, dir{0, 0, 0};
    unsigned const id = compute_cube_id(pos);
    field->populate_asteroids(pos, dir);
    auto* cube = field->find_cube(id);
    assert(cube && cube->Asteroids.size() == 5);
    CAsteroid* bodies[6] = {};
    for (CObject* obj : cube->Asteroids)
    {
        CAsteroid* rock = static_cast<CAsteroid*>(obj);
        assert(rock->BodyPtr && rock->get_hit_pts() == 100);
        bodies[rock->AsteroidId] = rock;
    }
    puts("PASS five physical rocks from one shared model");
    for (unsigned slot : {4, 5})
    {
        shoot(bodies[slot], 120);
        assert(bodies[slot]->get_hit_pts() == 100);
    }
    Vector from = bodies[2]->WorldPosition, to = from;
    from.z -= 50;
    to.z += 50;
    PhySys::RayHit hits[8] = {};
    assert(PhySys::GetCollisionState(bodies[2]));
    assert(PhySys::FindRayCollisions(1, from, to, hits, 8) > 0 && hits[0].Object == bodies[2]);
    shoot(bodies[1], 40);
    shoot(bodies[1], -50);
    shoot(bodies[2], 100);
    shoot(bodies[2], 100);
    assert(field->Damage->Destroyed.size() == 1 && field->Damage->Retired == 0);
    assert(bodies[1]->get_hit_pts() == 60 && bodies[3]->get_hit_pts() == 100);
    unsigned const second = bodies[2]->Id;
    auto* client = CObject::Find(second, CObject::ClassAsteroid);
    auto* server = CObject::Find(second, CObject::ClassAsteroid);
    assert(client == bodies[2] && server == client);
    system.update(&db, 0.1f);
    assert(field->Damage->Retired == 1 && cube->Asteroids.size() == 4);
    assert(!PhySys::GetCollisionState(client) && PhySys::GetCollisionState(bodies[1]));
    assert(PhySys::FindRayCollisions(1, from, to, hits, 8) == 0);
    server->Release();
    client->Release();
    assert(!CObject::Find(second, CObject::ClassAsteroid));
    assert(PhySys::FindRayCollisions(1, from, to, hits, 8) == 0);
    puts("PASS physical ray blocked before hit, clear before and after wrapper release");
    puts("PASS one retirement, no duplicate, no damage to mines or instant-kill");

    system.update(&db, 3.1f);
    assert(cube->get_state() == CubeStateFar);
    unsigned farCount = 0;
    for (auto* event = field->get_changes(); event; event = event->Next)
    {
        assert(!event->bCubeActive && event->AsteroidId != 2);
        ++farCount;
    }
    assert(farCount == 4);
    field->flush_changes();
    field->populate_asteroids(pos, dir);
    cube = field->find_cube(id);
    assert(cube && cube->Asteroids.size() == 4);
    CAsteroid* first = static_cast<CAsteroid*>(cube->Asteroids.front());
    assert(first->AsteroidId == 1 && first->get_hit_pts() == 60);
    MedAsteroid object;
    object.Object = first;
    DamageList list;
    ExplosionDamageEvent::Blast explosion{80, 100};
    object.explosion_hit({&explosion, first->WorldPosition}, list);
    object.apply_damage_list(list);
    assert(first->get_hit_pts() == 0);
    system.update(&db, 3.1f);
    assert(field->Damage->Retired == 2 && cube->Asteroids.size() == 3);
    puts("PASS unload/re-entry, retained HP and blast while leaving");
}

static void checkIsolation()
{
    CAsteroidField legacy, first, second;
    for (auto* field : {&legacy, &first, &second})
        field->set_system(1);
    load(legacy, "");
    load(first, "destructible = true");
    load(second, "destructible = 1", "other");
    Vector const pos{10200, 200, 10200}, dir{0, 0, 0};
    legacy.populate_asteroids(pos, dir);
    first.populate_asteroids(pos, dir);
    second.populate_asteroids(pos, dir);
    auto const id = compute_cube_id(pos);
    auto* a = static_cast<CAsteroid*>(legacy.find_cube(id)->Asteroids.front());
    auto* b = static_cast<CAsteroid*>(first.find_cube(id)->Asteroids.front());
    auto* c = static_cast<CAsteroid*>(second.find_cube(id)->Asteroids.front());
    assert(a->Id != b->Id && b->Id != c->Id);
    assert(!std::memcmp(&a->WorldPosition, &b->WorldPosition, sizeof(Vector)));
    assert(!std::memcmp(&a->Orientation, &b->Orientation, sizeof(Matrix)));
    shoot(a, 1000);
    shoot(b, 1000);
    assert(a->get_hit_pts() == 100 && c->get_hit_pts() == 100 && b->get_hit_pts() == 0);
    assert(!legacy.Damage && first.Damage->Destroyed.size() == 1 && second.Damage->Destroyed.empty());
    puts("PASS three fields, identical poses, independent HP and opt-in per field");
}

static void checkLastRock()
{
    Vector const pos{10200, 200, 10200}, dir{0, 0, 0};
    unsigned const id = compute_cube_id(pos);
    for (unsigned pass = 0; pass < 2; ++pass)
    {
        CAsteroidSystem system;
        system.set_sys_id(1);
        EmptyDB db;
        auto* field = system.create_field();
        field->set_zone(Universe::get_zone(1, "rocks"));
        INI_Reader reader;
        assert(reader.open("enabled.bini", false));
        field->load(reader, 400);
        assert(field->Damage && field->Damage->Destroyed.empty());
        field->populate_asteroids(pos, dir);
        auto* cube = field->find_cube(id);
        assert(cube && cube->Asteroids.size() == 1);
        assert(field->get_changes() && field->get_changes()->bCubeActive);
        auto* last = static_cast<CAsteroid*>(cube->Asteroids.front());
        assert(last->get_hit_pts() == 100);
        shoot(last, 500);
        system.update(&db, 0.1f);
        assert(field->Damage->Retired == 1 && cube->Asteroids.empty());
        assert(!field->get_changes());
        system.update(&db, 3.1f);
        assert(!field->get_changes());
        field->flush_changes();
        assert(!field->find_cube(id));
        field->populate_asteroids(pos, dir);
        assert(field->find_cube(id) && field->find_cube(id)->Asteroids.empty());
        assert(!field->get_changes());
    }
    puts("PASS last rock, empty cube on re-entry, fresh rock after field reload");
}

static void checkDraw()
{
    // Index counts from the five original Cornwall slots. Also exercise a
    // missing mesh between two copies of the same archetype.
    for (unsigned middle : {48u, 0u})
    {
        std::vector<RetailAsteroids::IndexRange> slots;
        unsigned count = 0;
        for (unsigned size : {120u, 120u, middle, 108u, 120u})
        {
            slots.push_back({count, size});
            count += size;
        }
        for (unsigned mask = 0; mask < 32; ++mask)
        {
            std::vector<unsigned> expected, drawn;
            std::map<unsigned, float> hits;
            for (unsigned slot = 0; slot < slots.size(); ++slot)
            {
                if (mask & (1u << slot))
                    hits[slot + 1] = 0;
                else
                {
                    hits[slot + 1] = 35;
                    for (unsigned i = 0; i < slots[slot].Count; ++i)
                        expected.push_back(slots[slot].First + i);
                }
            }
            RetailAsteroids::draw_survivors(slots, count, hits, [&](unsigned start, unsigned length) {
                assert(start % 3 == 0 && length && length % 3 == 0 && start + length <= count);
                for (unsigned i = 0; i < length; ++i)
                    drawn.push_back(start + i);
            });
            assert(drawn == expected);
        }
    }
    puts("PASS all 32 Cornwall draw masks, with and without a missing mesh");
}

namespace NetworkFixture
{
    // Only the transport and player registry are stand-ins. Compile the
    // production request, publisher and receiver into this isolated process.
    struct FSrvAsteroidField {
        CAsteroidField* Field;
        unsigned Removed = 0, SystemId = 1;
        struct Subscriber {
            RetailAsteroids::Request Cursor;
            DWORD LastRequest = 0;
            bool Reply = false;
        };
        std::map<unsigned, Subscriber> Subscribers;
        int CubeSize = 0;
        void load(char const*);
        void publish_damage();
    };
    struct System { std::list<FSrvAsteroidField*> m_Fields; };
    static std::map<unsigned, System> GSrvAsteroidSystems;
    struct Session {
        unsigned system_id = 1;
        bool is_valid(unsigned player) { return player == 7; }
        Session& operator[](unsigned) { return *this; }
    } Players;
    bool SinglePlayer() { return false; }
    using CHAT_ID = unsigned;
    struct Transport {
        std::vector<unsigned char> Packet;
        void SendCommonChatMsg(unsigned player, unsigned channel, unsigned size, void const* data)
        {
            assert(player == 7 && channel == RetailAsteroids::Channel);
            auto bytes = static_cast<unsigned char const*>(data);
            Packet.assign(bytes, bytes + size);
        }
    } TransportInstance;
    auto* g_pChatClientInterface = &TransportInstance;
    struct ClientField { CAsteroidField* CmnField; };
    struct State {
        unsigned Token = 123, SilentThrough = 0;
        std::vector<RetailAsteroids::IndexRange> Slots;
        bool Synced = false;
        DWORD LastRequest = 0;
    };
    static std::map<ClientField*, State> GDestructibleFields;
#include "network.inl"

    void checkServerLoad(char const* file, bool enabled, unsigned count)
    {
        CAsteroidField field;
        field.set_system(1);
        field.set_zone(Universe::get_zone(1, "rocks"));
        FSrvAsteroidField server{&field};
        char path[256];
        auto length = GetFullPathNameA(file, sizeof(path), path, nullptr);
        assert(length && length < sizeof(path));
        server.load(path);
        assert(field.ArchList.size() == count && field.CubeSize == 400);
        assert(bool(field.Damage) == enabled);
        assert(field.EmptyFreq == (enabled ? 0.5f : 0.0f));
    }

    void check()
    {
        CAsteroidField local, remote;
        local.set_system(1);
        remote.set_system(1);
        load(local, "destructible = true");
        load(remote, "destructible = true");
        ClientField client{&local};
        auto& state = GDestructibleFields[&client];
        state.Slots.resize(5);
        FSrvAsteroidField server{&remote};
        GSrvAsteroidSystems[1].m_Fields.push_back(&server);
        auto& packet = TransportInstance.Packet;
        auto receive = [&]() {
            assert(CliAsteroidReceiveDamage(RetailAsteroids::Channel, unsigned(packet.size()), packet.data()));
        };
        RetailAsteroids::Request request;
        request.Token = 123;
        request.Zone = local.Zone->GetId();
        request.System = 2;
        RequestFieldDamage(7, sizeof(request), &request);
        request.System = 1;
        RequestFieldDamage(8, sizeof(request), &request);
        RequestFieldDamage(7, sizeof(request) - 1, &request);
        assert(server.Subscribers.empty());
        for (unsigned cube = 1; cube <= 70; ++cube)
            remote.Damage->record(cube, 1, 0);
        server.Removed = remote.Damage->Retired = 70;
        RequestFieldDamage(7, sizeof(request), &request);
        server.publish_damage();
        assert(!packet.empty());
        CliAsteroidReceiveDamage(RetailAsteroids::Channel, unsigned(packet.size()) - 1, packet.data());
        state.Token = 124;
        receive();
        assert(local.Damage->Destroyed.empty());
        state.Token = 123;
        receive();
        receive();
        assert(!state.Synced && state.SilentThrough == 70 && local.Damage->Destroyed.size() == 64);
        server.publish_damage();
        receive();
        assert(state.Synced && local.Damage->Destroyed.size() == 70);
        remote.Damage->record(200, 2, 0);
        server.Removed = remote.Damage->Retired = 71;
        server.publish_damage();
        receive();
        assert(local.Damage->remaining(200, 2) == 0 && state.SilentThrough == 70);
        assert(local.Damage->remaining(200, 1) == -1);
        packet.clear();
        server.publish_damage();
        assert(packet.empty());
        remote.Damage->record(201, 2, 0);
        server.Removed = remote.Damage->Retired = 72;
        server.publish_damage(); // lost page
        remote.Damage->record(202, 2, 0);
        server.Removed = remote.Damage->Retired = 73;
        server.publish_damage();
        receive();
        assert(!state.Synced && local.Damage->Destroyed.size() == 71);
        request.First = 71;
        server.Subscribers.at(7).LastRequest = GetTickCount() - 1500;
        RequestFieldDamage(7, sizeof(request), &request);
        server.publish_damage();
        receive();
        assert(state.Synced && local.Damage->Destroyed.size() == 73);
        Players.system_id = 2;
        server.publish_damage();
        assert(server.Subscribers.empty());
        GDestructibleFields.clear();
        GSrvAsteroidSystems.clear();
        puts("PASS late join, two pages, live change, stale token, duplicate, gap recovery, exit");
    }
}

int main(int argc, char** argv)
{
    _set_error_mode(_OUT_TO_STDERR);
    setvbuf(stdout, nullptr, _IONBF, 0);
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    assert(argc == 2);
    char dll[MAX_PATH];
    GetModuleFileNameA(GetModuleHandleA("Common.dll"), dll, MAX_PATH);
    puts(dll);
    assert(DALib::Startup(nullptr, "check_dacom.ini"));
    FDUMP = logMessage;
    DALib::OpenData(".");
    assert(Universe::Startup("universe.ini"));
    DALib::CloseData();
    DALib::OpenData(argv[1]);
    PhySys::Startup(1);
    assert(Archetype::LoadAsteroids("models.ini", nullptr) == 1);
    for (char const* flag : {"", "destructible = false", "destructible = 0"})
    {
        CAsteroidField field;
        field.set_system(1);
        load(field, flag);
        assert(!field.Damage);
        NetworkFixture::checkServerLoad("fixture.ini", false, 5);
    }
    puts("PASS missing, false and zero keep retail defaults");
    checkField();
    NetworkFixture::checkServerLoad("fixture.ini", true, 5);
    NetworkFixture::checkServerLoad("enabled.bini", true, 1);
    NetworkFixture::checkServerLoad("disabled.bini", false, 1);
    puts("PASS server reads text and BINI, keeps fractional occupancy only when enabled");
    checkIsolation();
    checkLastRock();
    checkDraw();
    NetworkFixture::check();
    Universe::Shutdown();
}
