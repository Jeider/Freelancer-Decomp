#pragma once

#include <atomic>
#include <vector>
#include <windows.h>

// The game list and live light flags stay with the client. A grid contains
// only the integer XZ data used by FUN_00537d20 and indices into that list.
struct FLightGridPoint
{
    int X, Z, Range;

    bool operator==(FLightGridPoint const& Other) const
    {
        return X == Other.X && Z == Other.Z && Range == Other.Range;
    }
};

class FSpaceLightGrid
{
    struct Node
    {
        int X, Z, Half;
        unsigned short Child[4], Head;
    };
    struct Entry
    {
        unsigned Index;
        unsigned short Next, First;
    };

    // Node zero is the root. Both pools have the retail 256 usable slots.
    Node Nodes[257] = {};
    Entry Entries[257] = {};
    unsigned short NodeCount = 0, EntryCount = 0;

    void Insert(Node& Cell, unsigned Index, unsigned short First)
    {
        FLightGridPoint const& Point = Points[Index];
        if (Point.Range > Cell.Half)
        {
            if (EntryCount == 256) return;
            Entries[++EntryCount] = {Index, Cell.Head, First};
            Cell.Head = EntryCount;
            return;
        }

        int const X = Point.X - Cell.X;
        int const Z = Point.Z - Cell.Z;
        int const R = Point.Range;
        // Order affects both pool exhaustion and equal-range light selection.
        if ( X < R &&  Z < R) InsertChild(Cell, 1, Index, First);
        if ( X < R && -Z < R) InsertChild(Cell, 3, Index, First);
        if (-X < R &&  Z < R) InsertChild(Cell, 0, Index, First);
        if (-X < R && -Z < R) InsertChild(Cell, 2, Index, First);
    }

    void InsertChild(Node& Parent, unsigned Side, unsigned Index, unsigned short First)
    {
        auto& Child = Parent.Child[Side];
        if (!Child)
        {
            if (NodeCount == 256) return;
            Child = ++NodeCount;
            int const Half = Parent.Half / 2;
            Nodes[Child] = {Parent.X + (Side & 1 ? -Half : Half),
                            Parent.Z + (Side & 2 ? Half : -Half), Half, {}, 0};
        }
        Insert(Nodes[Child], Index, First);
    }

    void Visit(Node const& Cell, int X, int Z, int R, unsigned* Seen, unsigned* Out, int& Count) const
    {
        for (auto Id = Cell.Head; Id; Id = Entries[Id].Next)
        {
            auto const& Item = Entries[Id];
            // All copies of one light were inserted together. First is the
            // zero-based entry count at that time, even for sparse input IDs.
            unsigned& Word = Seen[Item.First / 32];
            unsigned const Bit = 1u << (Item.First % 32);
            if (Word & Bit) continue;
            Word |= Bit;
            Out[Count++] = Item.Index;
        }
        int const Dx = X - Cell.X;
        int const Dz = Z - Cell.Z;
        // Most small queries only intersect one quadrant at this depth.
        if (Dx < R)
        {
            if (Dz < R && Cell.Child[1]) Visit(Nodes[Cell.Child[1]], X, Z, R, Seen, Out, Count);
            if (-Dz < R && Cell.Child[3]) Visit(Nodes[Cell.Child[3]], X, Z, R, Seen, Out, Count);
        }
        if (-Dx < R)
        {
            if (Dz < R && Cell.Child[0]) Visit(Nodes[Cell.Child[0]], X, Z, R, Seen, Out, Count);
            if (-Dz < R && Cell.Child[2]) Visit(Nodes[Cell.Child[2]], X, Z, R, Seen, Out, Count);
        }
    }

public:
    std::vector<FLightGridPoint> Points;
    std::atomic<bool> Ready{true};

    void Build()
    {
        Nodes[0] = {0, 0, 0x186a0, {}, 0};
        NodeCount = EntryCount = 0;
        for (unsigned I = 0; I < Points.size() && EntryCount < 256; ++I)
            Insert(Nodes[0], I, EntryCount);
    }

    int Collect(float const* Pos, float Radius, unsigned* Out) const
    {
        if (!EntryCount) return 0;
        unsigned Seen[8] = {};
        int Count = 0;
        Visit(Nodes[0], int(Pos[0]), int(Pos[2]), int(Radius), Seen, Out, Count);
        return Count;
    }
};

class FSpaceLightPreparation
{
    FSpaceLightGrid Grids[2];
    FSpaceLightGrid* Active = &Grids[0];
    FSpaceLightGrid* Spare = &Grids[1];
    PTP_WORK Work = nullptr;
    bool Pending = false;

    static void CALLBACK Prepare(PTP_CALLBACK_INSTANCE, void* Context, PTP_WORK)
    {
        auto& Self = *static_cast<FSpaceLightPreparation*>(Context);
        auto* Grid = Self.Spare;
        Grid->Build();
        Grid->Ready.store(true, std::memory_order_release);
    }

public:
    std::vector<FLightGridPoint> Input;

    ~FSpaceLightPreparation() { Reset(); }

    void Reset()
    {
        if (Work)
        {
            WaitForThreadpoolWorkCallbacks(Work, TRUE);
            CloseThreadpoolWork(Work);
            Work = nullptr;
        }
        Pending = false;
        Input.clear();
        Active->Points.clear();
        Active->Build();
        Spare->Ready.store(true, std::memory_order_relaxed);
    }

    void Start(bool Parallel)
    {
        // A new game list with identical integer positions and ranges can
        // reuse the tree. Live pointers are refreshed by the caller every tick.
        if (Pending && Input == Spare->Points) return;
        Pending = false;
        if (Input == Active->Points) return;

        if (Parallel && Input.size() >= 64 && Spare->Ready.load(std::memory_order_acquire))
        {
            if (!Work) Work = CreateThreadpoolWork(Prepare, this, nullptr);
            if (Work)
            {
                Spare->Points.swap(Input);
                Spare->Ready.store(false, std::memory_order_release);
                Pending = true;
                SubmitThreadpoolWork(Work);
                return;
            }
        }
        Active->Points.swap(Input);
        Active->Build();
    }

    FSpaceLightGrid const& Current()
    {
        if (Pending)
        {
            Pending = false;
            if (Spare->Ready.load(std::memory_order_acquire))
                std::swap(Active, Spare);
            else
            {
                // A draw arrived early. Use exactly this tick's snapshot,
                // leaving the other buffer exclusively with its writer.
                Active->Points = Spare->Points;
                Active->Build();
            }
        }
        return *Active;
    }
};
