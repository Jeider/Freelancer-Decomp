#pragma once
// Pythonlancer/text/static.py owns all Russian/English captions.
namespace CargoRouteIds {
constexpr unsigned Title=238441, Description=238442, Moor=238443, Unmoor=238444;
constexpr unsigned Contract=238445, Pickup=238446, Deliver=238447, Approach=238448;
constexpr unsigned Inspecting=238449, Moored=238450, Granted=238451, Unavailable=238452;
constexpr unsigned Progress=238453, Accept=238454, Close=238455, Objective=238456;
constexpr unsigned Complete=238457, Failed=238458, RestoreError=238459;
constexpr unsigned Terminal=238460, Launch=238461;
constexpr unsigned LaunchIntoSpace=238276; // Shared with the courier launch objective.
constexpr unsigned Payment=238467, Berth=238468;
constexpr unsigned Dispatcher=238270;
constexpr unsigned RadioInstruction=239454, MagnetHint=239469;
constexpr unsigned ChooseContract=239480;
constexpr unsigned Ships=239481, Transport=239482, LongTransport=239483, Train=239484;
constexpr unsigned Capacity=239485, TransportInfo=239486, TrainInfo=239487, ShipUnavailable=239488;
constexpr unsigned Search=239500, Distance=239501, Local=239502, Nearby=239503, Regional=239504, LongHaul=239505;
constexpr unsigned AllCargo=239506, AllWork=239507, FullLoad=239508, ManyStops=239509;
constexpr unsigned Sort=239510, Nearest=239511, BestPay=239512, Largest=239513, FewestStops=239514;
constexpr unsigned NoMatches=239515, Reset=239516, TripStats=239517, PayPerStop=239518, SearchHint=239519;
constexpr unsigned ClearMark=239531;
constexpr unsigned ReturnTrip=239532;
}
