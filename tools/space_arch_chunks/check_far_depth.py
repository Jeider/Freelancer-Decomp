"""Offline checks for installed Arch geometry and the RP9 distant solar queue."""
from pathlib import Path
import json
import re
import arch_release as arch
from arch_beds import SOLARS as records

OUT = Path(__file__).resolve().parents[2]/'out/space_arch_chunks/review/far_depth'


def models():
    receipt = json.loads((arch.OUT/'installation.json').read_text())
    shader = arch.GAME/'DATA_EXTRA/SHADERS/rock_relief.hlsli'
    assert arch.sha(shader.read_bytes()) == receipt['shader']
    assert arch.sha((arch.OUT/'rocks.blend').read_bytes()) == receipt['source']
    ini = (arch.DATA/arch.SOLARS).read_bytes()
    result = dict(shader=receipt['shader'], ini_original=receipt['static_after'],
                  ini_current=arch.sha(ini), models={}, dependencies={})
    # solararch.ini also belongs to other installations. Verify these entries
    # directly, including the [LOD] that follows each merged Root.
    src = ini.decode('latin1').replace('\r', '').lower()
    for rel, expected in arch.BASE['inputs'].items():
        if Path(rel) not in arch.FILES.values():
            assert arch.sha(arch.safe(arch.DATA/rel).read_bytes()) == expected, rel
            result['dependencies'][rel] = expected
    for key, name in dict(arch.NAMES, **{'1a': 'space_arch_chunk1a'}).items():
        solar = records[name]
        lod = solar.get('lodranges')
        if key in ('tekagi', 'palace'):
            start = src.index('nickname = '+name+'\n')
            block = src[start:src.index('[solar]', start)]
            lod = re.search(r'\[lod\]\s+obj = root\s+lodranges = ([0-9, ]+)', block)[1]
            assert solar['type'] == 'satellite'
            assert 'solar/asteroids_mod/ku_tgk/ast_ku_tgk.mat' in solar['material_library']
        ranges = [int(x) for x in lod.split(',')]
        if key == '1a':
            assert ranges == arch.RANGES['1b']
            assert Path(solar['da_archetype']) == arch.MODEL
            model = arch.sha((arch.DATA/arch.MODEL).read_bytes())
        else:
            assert ranges == arch.RANGES[key], name
            row = receipt['files'][key]
            path = arch.DATA/arch.FILES[key]
            assert path == arch.DATA/row['file']
            recipe = {k:row[k] for k in ('salt', 'renamed', 'resources', 'pages')}
            assert arch.verify(path, key, recipe) == row
            if key in receipt['rims']:
                assert arch.check_rim(key, path) == receipt['rims'][key]
            model = row['model']
        result['models'][name] = dict(file=solar['da_archetype'], sha256=model, lod=ranges)
        print(name, ranges, model[:12])
    (OUT/'models.json').write_text(json.dumps(result, indent=2))


def cpu():
    import sys
    import subprocess
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root/'tools/nebula_control'))
    from build_asf_hq import compiler_env
    client = root/'src/freelancer/Client'
    source = (client/'space_scene_obj_draw.cpp').read_text(encoding='utf-8')
    fog = (client/'nebula_fog_shape.h').read_text(encoding='utf-8')
    helpers = fog[fog.index('inline bool NebulaFogSolarHull'):]
    helpers += source[source.index('    bool FarSolarHull'):source.index('#endif', source.index('    bool FarSolarHull'))]
    drain = source[source.index('    void DrainBucket('):source.index('    void DrainBucket2Special')]
    order = ['Bucket == 2 ? FarSolarNearPlane', 'GetRenderState(D3DRS_ZFUNC, &SavedZFunc)',
             'if (bToggleDepthRs)', 'SetRenderState(D3DRS_ZENABLE, 0)', 'SetRenderState(D3DRS_ZWRITEENABLE, 0)',
             'bool const SolarDepth = SolarNear > 0.0f && FarSolarHull(Go, Type)',
             'if (SolarDepth)', 'Win3DSetPerspective(', 'SetRenderState(D3DRS_ZFUNC, 4)',
             'SetRenderState(D3DRS_ZENABLE, 1)', 'SetRenderState(D3DRS_ZWRITEENABLE, 1)',
             'Nodes[I]->Draw(Cam)', 'MaterialBatcher->FlushAll(1u)', 'DrawNode();',
             'if (SolarDepth)', 'CameraApplyPerspective(Cam)', 'SetRenderState(D3DRS_ZFUNC, SavedZFunc)',
             'if (SolarNear > 0.0f)', 'ClearBuffers(2u, nullptr)', 'if (bToggleDepthRs)',
             'SetRenderState(D3DRS_ZENABLE, 1)', 'SetRenderState(D3DRS_ZWRITEENABLE, 1)']
    pos = 0
    for call in order:
        pos = drain.index(call, pos) + len(call)
    assert drain.count('ClearBuffers(') == 1
    test = """
#include <vector>
#include <cassert>
#include <algorithm>
struct Vector { float x,y,z; };
struct ICamera {
    float eye[3] = {2500, 100, -500};
    float view[9] = {1,0,0,0,1,0,0,0,1};
    float* GetPosition() { return eye; }
    float* GetViewTransform() { return view; }
    float GetZNear() { return 3.6f; }
};
struct IObjInspect {};
struct FClientGameobj : IObjInspect {
    bool Object = true;
    int ManagerKind = 2;
    unsigned type = 0x10;
    Vector center = {2500, 100, -21500};
    float radius = 6000;
    float Slot178(Vector& out) { out=center; return radius; }
    void get_type(unsigned& out) { out=type; }
};
struct FZItem { virtual ~FZItem() = default; };
struct FZItemGameObject : FZItem { IObjInspect* Object; };
""" + helpers + """
int main() {
    ICamera camera;
    FClientGameobj batch, rock, planet;
    FZItem effect;
    FZItemGameObject a,b,c;
    a.Object=&batch; b.Object=&rock; c.Object=&planet;
    rock.type=0x4000;
    planet.type=1;
    assert(!FarSolarHull(nullptr, 0x10));
    for(unsigned type:{1u,2u,4u,8u,0x200u,0x800u}) assert(!FarSolarHull(&planet,type));
    for(unsigned type:{0x10u,0x4000u,0x20000000u}) assert(FarSolarHull(&batch,type));
    assert(FarSolarNearPlane(&camera,{})==0);
    assert(FarSolarNearPlane(&camera,{&effect,&c})==0);
    batch.ManagerKind=1;
    assert(FarSolarNearPlane(&camera,{&a})==0);
    batch.ManagerKind=2; batch.Object=false;
    assert(FarSolarNearPlane(&camera,{&a})==0);
    batch.Object=true;
    assert(FarSolarNearPlane(&camera,{&a,&effect,&b,&c})==1024);
    rock.center={23000,100,-7500};
    assert(FarSolarNearPlane(&camera,{&b,&c,&a})==500);
    assert(FarSolarNearPlane(&camera,{&a,&effect,&b})==500);
    rock.radius=7200;
    assert(FarSolarNearPlane(&camera,{&a,&b})==camera.GetZNear());
    camera.view[8]=0; camera.view[6]=-1;
    rock.radius=19500;
    assert(FarSolarNearPlane(&camera,{&b})==500);
}
"""
    compiler, env = compiler_env()
    (OUT/'bounds.cpp').write_text(test)
    subprocess.run([compiler/'cl.exe', '/nologo', '/EHsc', '/std:c++17', 'bounds.cpp'],
                   cwd=OUT, env=env, check=True)
    subprocess.run([OUT/'bounds.exe'], cwd=OUT, check=True)
    result = dict(draw=arch.sha((client/'space_scene_obj_draw.cpp').read_bytes()),
                  near_plane='passed', hull_types='passed', state_order=order)
    (OUT/'cpu.json').write_text(json.dumps(result, indent=2))
    print('PASS far plane, solid masks and render-state source order')


def prepare():
    import arch_sightline
    import check_tekagi
    check_tekagi.OUT = OUT
    check_tekagi.detail_source()
    (OUT/'inputs.json').write_bytes((arch_sightline.PROBE/'inputs.json').read_bytes())
    arch_sightline.PROBE = OUT
    arch_sightline.prepare()


def measure():
    from PIL import Image
    import numpy as np
    def rgb(name, plane, state='on'):
        path = OUT/f'depth_{plane}_series_{name}_{state}.png'
        return np.asarray(Image.open(path).convert('RGB'), dtype=np.int16)

    stats = {}
    for case in ('ruins', 'rock', 'base', 'palace'):
        reference = rgb(case, 10000)
        mask = (reference != reference[0, 0]).any(-1)
        assert mask.sum() > 1000
        row = dict(visible=int(mask.sum()))
        for mode, image in [('off', rgb(case, 3.6, 'off')), ('camera', rgb(case, 3.6)),
                            ('far', rgb(case, 1024))]:
            assert np.array_equal(mask, (image != image[0, 0]).any(-1))
            delta = abs(image - reference).max(-1)[mask]
            row[mode] = dict(changed=int((delta > 0).sum()), strong=int((delta > 8).sum()),
                             percent=round(100 * float((delta > 0).mean()), 4))
        print(case, row)
        assert row['far']['strong'] < row['off']['strong'] and row['far']['changed'] <= row['camera']['changed']
        stats[case] = row
    assert np.array_equal(rgb('near', 3.6), rgb('near', 1024))
    (OUT/'gpu.json').write_text(json.dumps(stats, indent=2))


if __name__ == '__main__':
    import sys
    if not __debug__:
        raise RuntimeError('Checks require assertions')
    OUT.mkdir(parents=True, exist_ok=True)
    for task in sys.argv[1:]:
        {'models': models, 'cpu': cpu, 'prepare': prepare, 'measure': measure}[task]()

