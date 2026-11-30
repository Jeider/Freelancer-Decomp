// CPU slots stay stable for replica keys. Only drawable proxies occupy the GPU
// stream; a native body or a dead/excluded rock costs no instance vertices.
template<class Mesh, class Pipeline>
bool UpdateAsteroidPlacements(Mesh& mesh,Pipeline* ex,bool full)
{
    mesh.DrawIndices.resize(mesh.Instances.size(),SIZE_MAX);
    auto& updates=mesh.DirtyDraws;updates.clear();
    auto& dirty=mesh.DirtySlots;
    for(size_t slot:dirty){
        size_t draw=mesh.DrawIndices[slot];
        if(mesh.Instances[slot].CentreRadius[3]>0){
            if(draw==SIZE_MAX){
                draw=mesh.DrawInstances.size();mesh.DrawIndices[slot]=draw;
                mesh.DrawInstances.push_back(mesh.Instances[slot]);mesh.DrawSlots.push_back(slot);
            }else mesh.DrawInstances[draw]=mesh.Instances[slot];
            updates.push_back(draw);
        }else if(draw!=SIZE_MAX){
            size_t last=mesh.DrawInstances.size()-1;
            if(draw!=last){
                mesh.DrawInstances[draw]=mesh.DrawInstances[last];
                mesh.DrawSlots[draw]=mesh.DrawSlots[last];
                mesh.DrawIndices[mesh.DrawSlots[draw]]=draw;updates.push_back(draw);
            }
            mesh.DrawInstances.pop_back();mesh.DrawSlots.pop_back();mesh.DrawIndices[slot]=SIZE_MAX;
        }
    }
    dirty.clear();
    size_t count=mesh.DrawInstances.size();
    if(!count)return true;
    if(count>mesh.PlacementCapacity||!mesh.Placement){
        size_t capacity=((count+511)/512)*512;
        // Reserve headroom in the existing staging vector, without another copy.
        mesh.DrawInstances.resize(capacity);
        decltype(mesh.Placement) replacement=nullptr;
        auto result=ex->CreateExVertexBuffer(unsigned(capacity*sizeof(FMeshInstance)),mesh.DrawInstances.data(),&replacement);
        mesh.DrawInstances.resize(count);
        if(result!=GR_OK)return false;
        if(mesh.Placement)ex->DestroyExVertexBuffer(mesh.Placement);
        mesh.Placement=replacement;mesh.PlacementCapacity=capacity;return true;
    }
    auto upload=[&](size_t first,size_t end){
        return ex->UpdateExVertexBuffer(mesh.Placement,unsigned(first*sizeof(FMeshInstance)),
            unsigned((end-first)*sizeof(FMeshInstance)),mesh.DrawInstances.data()+first)==GR_OK;
    };
    if(full)return upload(0,count);
    if(updates.size()>64){
        size_t first=count,last=0;
        for(size_t draw:updates)if(draw<count){first=(std::min)(first,draw);last=(std::max)(last,draw+1);}
        return first==count||upload(first,last);
    }
    std::sort(updates.begin(),updates.end());
    updates.erase(std::unique(updates.begin(),updates.end()),updates.end());
    // Removed tail slots are outside the next draw, so never upload them.
    updates.erase(std::lower_bound(updates.begin(),updates.end(),count),updates.end());
    if(updates.empty())return true;
    // Sparse edits patch short runs. Bound Lock calls for mass motion: copying a
    // few unchanged poses is cheaper than hundreds of driver synchronizations.
    size_t runs=1;
    for(size_t i=1;i<updates.size();++i)if(updates[i]>updates[i-1]+4)++runs;
    if(runs>8)return upload(updates.front(),updates.back()+1);
    size_t first=updates.front(),last=first;
    for(size_t i=1;i<updates.size();++i){
        if(updates[i]>last+4){if(!upload(first,last+1))return false;first=updates[i];}
        last=updates[i];
    }
    return upload(first,last+1);
}
