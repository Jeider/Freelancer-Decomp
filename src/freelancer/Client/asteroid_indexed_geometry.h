#pragma once
#include <cstddef>
#include <cstring>
namespace AsteroidDecorIndices {
// Sprite corners recur within eight recent vertices. In-place output never
// advances beyond unread input; normals, UVs, colour and alpha remain exact.
inline unsigned Compact(unsigned char* data,unsigned stride,unsigned count,unsigned short* indices)
{
    unsigned used=0;
    for(unsigned i=0;i<count;++i){
        auto* source=data+size_t(i)*stride;unsigned found=used;
        for(unsigned j=used>8?used-8:0;j<used;++j)
            if(!std::memcmp(data+size_t(j)*stride,source,stride)){found=j;break;}
        if(found==used){std::memmove(data+size_t(used)*stride,source,stride);++used;}
        indices[i]=static_cast<unsigned short>(found);
    }
    return used;
}
}
