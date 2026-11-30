#pragma once
#include <algorithm>
#include <array>

// Retail orders layers as signed bytes. There are only 256 possibilities;
// a frame must not allocate tree nodes to rediscover them.
class RoomDrawLayers
{
    std::array<signed char,256> Values{};
    unsigned Count=0;
public:
    const signed char* begin() const { return Values.data(); }
    const signed char* end() const { return Values.data()+Count; }
    void insert(signed char value) {
        auto* last=Values.data()+Count;
        auto* pos=std::lower_bound(Values.data(),last,value);
        if(pos!=last && *pos==value)return;
        std::move_backward(pos,last,last+1);
        *pos=value;++Count;
    }
};
