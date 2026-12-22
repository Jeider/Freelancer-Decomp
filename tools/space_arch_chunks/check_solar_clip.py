"""Compile the actual local projection helper and exercise it against the Tekagi shot."""
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
from arch_uv2 import OUT as UV2, DATA, MODELS, sha, lod_mesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env
from arch_uv2_view import EYE, ROT, OFFSET
OUT = UV2.parents[1]/'review/solar_clip'
CLIENT = ROOT/'src/freelancer/Client'
DRAW = CLIENT/'space_scene_obj_draw.cpp'


def cpu():
    src = DRAW.read_text(encoding='utf8')
    mask = (CLIENT/'nebula_fog_shape.h').read_text(encoding='utf8')
    body = mask[mask.index('inline bool NebulaFogSolarHull'):]
    body += src[src.index('    float LocalSolarFarPlane('):src.index('    // The far queue mixes')]
    order = ['SortBuckets();','if (G_FieldEnclosure != 2 || KeepDistantScene)',
             'Far = LocalSolarFarPlane(Camera, Far);','G_DrawCtxZFar = Far;',
             'CameraSetNearFar(Cam, Camera->GetZNear(), Far);','RenderEx::NoteSolarSceneDepth(',
             'BeginPlanetAtmosphereScene(Camera->GetZNear(),Far)','DrainBucket2Special(Cam);',
             'DrainMeshAndAsteroids(Cam);','NebulaVolume::Draw(Camera, Camera->GetZNear(), Far);']
    pos = 0
    for line in order:
        pos = src.index(line,pos)+len(line)
    assert src.count('RenderEx::NoteSolarSceneDepth(')==1
    test = """
#include <algorithm>
#include <vector>
#include <cmath>
#include <cassert>
#include <cstdint>
#include <cstdio>
constexpr float kDefaultZFar = 250000.f;
struct ICamera {
    float eye[3] = {};
    float view[9] = {1,0,0,0,1,0,0,0,1};
    float* GetPosition() {return eye;}
    float* GetViewTransform() {return view;}
};
struct IObjInspect {};
struct FClientGameobj : IObjInspect {
    bool Object = true;
    int ManagerKind = 2;
    unsigned type = 0x10;
    float center[3] = {-102.296875f, -1709.1853f, 77.955566f};
    float matrix[12] = {1,0,0,0,1,0,0,0,1,0,0,-18000};
    float radius = 6165.09766f;
    intptr_t get_index() {return reinterpret_cast<intptr_t>(this);}
    void get_type(unsigned& out) {out=type;}
};
struct Engine {
    int GetInstanceExtent(void* p,int flags,float* radius,float* center) {
        assert(flags==0);
        auto* obj=static_cast<FClientGameobj*>(p);
        *radius=obj->radius;
        std::copy_n(obj->center,3,center);
        return 0;
    }
    float* GetInstanceTransform(void* p) {return static_cast<FClientGameobj*>(p)->matrix;}
};
namespace DALib {struct Engine instance; auto* Engine=&instance;}
struct FZItem {virtual ~FZItem() = default;};
struct FZItemGameObject : FZItem {IObjInspect* Object;};
struct Bucket {std::vector<FZItem*> Nodes;} G_Buckets[5];
""" + body + """
int main() {
    ICamera camera;
    FZItem effect;
    FClientGameobj rock,other;
    FZItemGameObject a,b;
    a.Object=&rock; b.Object=&other;
    auto plane=[&]{return LocalSolarFarPlane(&camera,21000.f);};
    assert(plane()==21000);
    G_Buckets[2].Nodes={&a};
    G_Buckets[0].Nodes={&effect,nullptr};
    assert(plane()==21000);
    G_Buckets[2].Nodes.clear();
    G_Buckets[0].Nodes.push_back(&a);
    for(unsigned type:{1u,2u,4u,8u,0x200u,0x800u}) {
        rock.type=type;
        assert(plane()==21000);
    }
    rock.type=0x10;
    rock.ManagerKind=1; assert(plane()==21000);
    rock.ManagerKind=2; rock.Object=false; assert(plane()==21000);
    rock.Object=true;
    for(float radius:{-1.f,0.f,1.f,1000.f,2999.f}) {
        rock.radius=radius;
        assert(plane()==21000);
    }
    rock.radius=6165.09766f;
    assert(std::abs(plane()-24151.142f)<0.01f);
    assert(LocalSolarFarPlane(&camera,30000.f)==30000);
    other.matrix[11]=-19000; other.type=0x4000;
    G_Buckets[1].Nodes={&b};
    assert(std::abs(plane()-25151.142f)<0.01f);
    std::swap(G_Buckets[1].Nodes,G_Buckets[0].Nodes);
    assert(std::abs(plane()-25151.142f)<0.01f);
    G_Buckets[0].Nodes.clear();
    rock.matrix[11]=-30000;
    assert(plane()==21000);
    rock.matrix[11]=0; rock.matrix[9]=18000;
    camera.view[8]=0;camera.view[6]=-1;
    rock.matrix[0]=0;rock.matrix[2]=1;rock.matrix[6]=-1;rock.matrix[8]=0;
    assert(std::abs(plane()-24307.053f)<0.01f);
    rock.matrix[0]=1;rock.matrix[2]=0;rock.matrix[6]=0;rock.matrix[8]=1;
    rock.matrix[9]=0;
    for(int i=0;i<3;i++) {
        assert(scanf_s("%f%f",&camera.eye[i],&camera.view[6+i])==2);
    }
    printf("%.6f",plane());
}
"""
    compiler,env = compiler_env()
    (OUT/'test.cpp').write_text(test,encoding='utf8')
    subprocess.run([compiler/'cl.exe','/nologo','/EHsc','/std:c++17','test.cpp'],cwd=OUT,env=env,check=True)
    inputs = ' '.join(map(str,np.column_stack([-OFFSET,-ROT[:,2]]).ravel()))
    plane = float(subprocess.check_output([OUT/'test.exe'],input=inputs,text=True,cwd=OUT))
    clip = json.loads((UV2/'coverage.json').read_text())['tekagi']
    assert abs(plane-clip['plane'])<.01
    report = json.loads((UV2/'installation.json').read_text())
    path = DATA/MODELS['tekagi']
    assert sha(path.read_bytes())==report['files']['tekagi']['after']
    v = np.vstack([g['corners'][:,:,:3] for g in lod_mesh(path,0)[0]]).reshape(-1,3)
    # Sweep through both splits using the installed vertices, with the
    # centre directly ahead and with the off-axis view from the shot.
    checked = 0
    old_cuts = 0
    for far in [21000,30000]:
        for view in (ROT[:,2],OFFSET/np.linalg.norm(OFFSET)):
            for position in np.linspace(far-9000,far+1500,211):
                offset = position*OFFSET/np.linalg.norm(OFFSET)
                furthest = float((v@view).max()+offset@view)
                if position<far-1000:
                    old_cuts += int(furthest>far)
                    depth = (offset+clip['center'])@view
                    limit = max(far,depth+clip['radius']+64)
                else:
                    limit = 250000
                assert furthest<limit
                checked += 1
    assert old_cuts>0
    result = dict(draw=sha(DRAW.read_bytes()),camera=clip,compiled_plane=plane,projection_order=order,
                  samples=checked,previous_cuts=old_cuts,remaining=0)
    (OUT/'cpu.json').write_text(json.dumps(result,indent=2))
    print('PASS local projection, classes, bounds, rotation, frame order, plane',plane,checked,old_cuts)


if __name__=='__main__':
    cpu()

