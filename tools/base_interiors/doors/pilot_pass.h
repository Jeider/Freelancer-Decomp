// Standalone recorder for the pilot's opaque draw in the actual room client.
#include "room_pilot.h"
#include "render/rendcomp.h"
#include "render/shading.h"

struct PilotPass : IRenderer2, IMaterialBatcher2
{
    void* Model = nullptr;
    int Draws = 0;
    int Flushes = 0;

    int DACOM_API RenderInstance(void* camera, void* model, float scale, unsigned long flags,
                                 void* matrix, void* extra) override
    {
        assert(camera == this && model == Model && scale == 1 && flags == 8);
        assert(!matrix && !extra && Draws == Flushes);
        ++Draws;
        return 4;
    }

    GENRESULT DACOM_API FlushBin(unsigned long index, unsigned char clear) override
    {
        assert(index == 0 && clear == 1 && Draws == Flushes + 1);
        ++Flushes;
        return GR_OK;
    }

    GENRESULT DACOM_API QueryInterface(char const*, void**) override { assert(false); return GR_GENERIC; }
    unsigned long DACOM_API AddRef() override { return 1; }
    unsigned long DACOM_API Release() override { return 1; }
    int DACOM_API QueryGeometry(void*, float, void*, void*, void*, void*, void*) override { assert(false); return -1; }
    int DACOM_API GetBounds(void*, float, void*) override { assert(false); return -1; }
    int DACOM_API GetCentroid(void*, float, void*) override { assert(false); return -1; }
    int DACOM_API NoOp(void*, void*, void*, void*, void*, void*, void*) override { assert(false); return -1; }
    int DACOM_API GetInstanceLodCount(void*, void*) override { assert(false); return -1; }
    int DACOM_API GetInstanceCurrentLod(void*, void*) override { assert(false); return -1; }
    int DACOM_API SetInstanceLod(void*, int) override { assert(false); return -1; }
    int DACOM_API GetArchetypeLodCount(void*, int*) override { assert(false); return -1; }
    int DACOM_API GetArchetypeCurrentLod(void*, int*) override { assert(false); return -1; }
    int DACOM_API SetArchetypeLod(void*, int) override { assert(false); return -1; }
    int DACOM_API GetArchetypeLodRange(void*, int, void*, void*) override { assert(false); return -1; }
    int DACOM_API SetArchetypeLodRange(void*, int, float, float) override { assert(false); return -1; }
    int DACOM_API GetInstanceLodRange(void*, int, void*, void*) override { assert(false); return -1; }
    int DACOM_API SetInstanceLodRange(void*, int, float, float) override { assert(false); return -1; }
    int DACOM_API QueryGeometryAtLod(void*, void*, void*, void*, void*, void*, void*) override { assert(false); return -1; }
    int DACOM_API SetArchetypeRootLodSelection(void*, void*, unsigned long) override { assert(false); return -1; }
    int DACOM_API SetInstanceRootLodSelection(void*, void*, void*) override { assert(false); return -1; }
    int DACOM_API GetArchetypeRootLodSelection(void*, void*, unsigned long*) override { assert(false); return -1; }
    int DACOM_API GetInstanceRootLodSelection(void*, void*, void*) override { assert(false); return -1; }
    GENRESULT DACOM_API ClearRules() override { assert(false); return -1; }
    GENRESULT DACOM_API AddRule(unsigned long, const char*) override { assert(false); return -1; }
    GENRESULT DACOM_API RemoveRule(unsigned long, const char*) override { assert(false); return -1; }
    GENRESULT DACOM_API SelectBin(unsigned long) override { assert(false); return -1; }
    GENRESULT DACOM_API SetBinSortKind(unsigned long, void*) override { assert(false); return -1; }
    GENRESULT DACOM_API SetBinOrder(unsigned long, long) override { assert(false); return -1; }
    GENRESULT DACOM_API FlushAll(unsigned char) override { assert(false); return -1; }
    GENRESULT DACOM_API Submit(IMaterial*, void*, unsigned long, unsigned long, unsigned long, unsigned long, unsigned long, void*, unsigned long) override { assert(false); return -1; }
    GENRESULT DACOM_API ClearBins() override { assert(false); return -1; }
    GENRESULT DACOM_API NoOp(void*) override { assert(false); return -1; }
    GENRESULT DACOM_API SetEvents(void*) override { assert(false); return -1; }
    GENRESULT DACOM_API GetEvents(void*) override { assert(false); return -1; }
    GENRESULT DACOM_API SetRecordTag(void*) override { assert(false); return -1; }
    GENRESULT DACOM_API GetRecordTag(void*) override { assert(false); return -1; }
    GENRESULT DACOM_API SetRecordTagContext(void*) override { assert(false); return -1; }
    GENRESULT DACOM_API GetRecordTagContext(void*) override { assert(false); return -1; }
};
