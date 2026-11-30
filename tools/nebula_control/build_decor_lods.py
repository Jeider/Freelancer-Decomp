"""Embed indexed, reviewed native single-mesh LODs for all decorative skins."""
import json, struct
from pathlib import Path
import numpy as np
import native_asteroid_lods as a
from check_native_asteroid_lods import load_levels
from build_asteroid_lods import fnv,literal

OUT=a.TOP/'decor';HEADER=a.ROOT/'src/freelancer/Client/asteroid_decor_data.h'
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((a.OUT/'manifest.json').read_text(encoding='utf-8'))
    text=['// Generated from verified native LOD files by build_decor_lods.py.','#pragma once','#include <cstdint>',
          'namespace AsteroidDecorData {','struct Vertex {float pos[3],normal[3],uv[2];};',
          'struct Level {Vertex const* vertices;unsigned short const* indices;unsigned verticesCount,indicesCount;float pixels;};',
          'struct Model {std::uint64_t hash;unsigned count;Level levels[7];};']
    models=[];seen={};records={}
    for rel,r in manifest['models'].items():
        if rel.endswith('.cmp'):continue
        path=Path(r.get('installed_trial_path') or r['path'])
        assert a.digest(path.read_bytes())==r['sha256']
        _,_,parts=load_levels(path)
        if len(parts)!=1 or any(len(g)!=1 for g in parts[0]['levels']):continue
        levels=[np.ascontiguousarray(gs[0]['corners'].reshape(-1,gs[0]['corners'].shape[-1])[:,:8],dtype='<f4') for gs in parts[0]['levels']]
        fingerprint=fnv(levels[0].tobytes())
        record={'path':str(path),'sha256':r['sha256'],'fingerprint':hex(fingerprint)};records[rel]=record
        if fingerprint in seen:record['shared_with']=seen[fingerprint];continue
        seen[fingerprint]=rel;entries=[];counts=[]
        for level,corners in enumerate(levels):
            raw=[row.tobytes() for row in corners];unique=list(dict.fromkeys(raw));lookup={v:i for i,v in enumerate(unique)}
            indices=[lookup[v] for v in raw];assert len(unique)<65536
            assert b''.join(unique[i] for i in indices)==corners.tobytes()
            name=f'm{len(models)}l{level}'
            text.append('inline constexpr Vertex '+name+'v[]={')
            for v in unique:
                x=struct.unpack('<8f',v)
                text.append('{{'+','.join(literal(f) for f in x[:3])+'},{'+','.join(literal(f) for f in x[3:6])+'},{'+','.join(literal(f) for f in x[6:])+'}},')
            text+=['};','inline constexpr unsigned short '+name+'i[]={'+','.join(map(str,indices))+'};']
            pixels=0 if level==0 else r['radius']*935.307436/r['switch2'][level]
            entries.append('{'+f'{name}v,{name}i,{len(unique)},{len(indices)},{literal(pixels)}'+'}')
            counts.append({'vertices':len(unique),'indices':len(indices),'pixels':pixels})
        models.append('{'+f'{hex(fingerprint)}ull,{len(entries)},'+'{'+','.join(entries)+'}}');record['levels']=counts
    text+=['inline constexpr Model Models[]={'+','.join(models)+'};',
        'inline Model const* Find(void const* data,unsigned bytes){auto* p=static_cast<unsigned char const*>(data);std::uint64_t h=14695981039346656037ull;while(bytes--)h=(h^*p++)*1099511628211ull;for(auto const& m:Models)if(m.hash==h)return &m;return nullptr;}','}']
    HEADER.write_text('\n'.join(text)+'\n',encoding='utf-8')
    (OUT/'geometry.json').write_text(json.dumps({'models':records,'header_sha256':a.digest(HEADER.read_bytes())},indent=2),encoding='utf-8')
    print('PASS',len(records),'source models,',len(models),'unique indexed LOD chains;',HEADER.stat().st_size,'header bytes')
if __name__=='__main__':main()
