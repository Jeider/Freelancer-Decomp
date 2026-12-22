"""Read the installed Tekagi batch and compare the shader at the supplied viewpoint."""
import json
from pathlib import Path
import struct
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares

from ku_tgk_1a import native, DATA, MODEL, MAT, SOURCE, lod_mesh, materials, sha
from debris_audit import sections

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'out/space_arch_chunks/review/ku_tgk'
KU = DATA/'UNIVERSE/SYSTEMS_MOD/KU_TAGAKI/ku_tgk.ini'
ORIGIN = np.array([21000.,-400,24500])
SOLARS = {r['nickname']:r for t,r in sections(DATA/'SOLAR/solararch.ini') if t=='solar'}
BATCH = DATA/SOLARS['batch_tekagi_debris_structure0']['da_archetype']
# Silhouettes in the 2560 x 1440 frame. Ignore obscured edges.
TARGETS = {'1a':[762,542,1893,None], '1b':[None,None,1798,None],
           '3a':[273,523,364,600], '3b':[797,580,826,632], '3c':[1084,487,1153,573],
           '3d':[826,524,910,579], '3e':[2094,487,2185,569]}


def pose(groups,position,angles):
    rot = Rotation.from_euler('xyz',angles,degrees=True).as_matrix()
    for group in groups:
        mesh = group['corners'].astype(float)
        mesh[:,:,:3] = mesh[:,:,:3]@rot.T+position-ORIGIN
        mesh[:,:,3:6] = mesh[:,:,3:6]@rot.T
        group['corners'] = mesh
    return groups


def scene_meshes():
    scene = {}
    for kind,obj in sections(KU):
        if kind!='object' or not obj.get('nickname','').startswith('ku_tgk_ruins_1'):
            continue
        name = obj['archetype']
        if name!='batch_tekagi_debris_structure0' and not name.startswith('space_arch_chunk3'):
            continue
        groups,_,warnings = lod_mesh(DATA/SOLARS[name]['da_archetype'])
        assert not warnings
        pose(groups,np.fromstring(obj['pos'],sep=','),np.fromstring(obj.get('rotate','0,0,0'),sep=','))
        mesh = np.vstack([g['corners'] for g in groups])
        if name=='batch_tekagi_debris_structure0':
            scene['1a'] = mesh[mesh[:,:,0].max(axis=1)<3000]
            scene['1b'] = mesh[mesh[:,:,0].min(axis=1)>3000]
            assert len(scene['1a'])==289 and len(scene['1b'])==224
        else:
            scene[name[-2:]] = mesh
    # Confirm the complete positioned triangle soup against the preserved sources.
    for key,path,position,yaw in [('1a',SOURCE,ORIGIN,-70),
            ('1b',DATA/'SOLAR/MISC/arch_ast2.3db',[27093,800,19698],-60)]:
        from scipy.spatial import cKDTree
        original = pose(lod_mesh(path)[0],position,[0,yaw,0])
        src = np.vstack([g['corners'] for g in original])
        dist,idx = cKDTree(src[:,:,:3].mean(1)).query(scene[key][:,:,:3].mean(1))
        assert dist.max()<.002 and len(set(idx))==len(src)
        assert np.allclose(scene[key][:,:,:3],src[idx,:,:3],atol=.002,rtol=0)
        assert np.allclose(scene[key][:,:,6:],src[idx,:,6:],atol=.0001,rtol=0)
    return scene


def basis(camera):
    az,el,bank = camera[3:6]
    return Rotation.from_euler('YXZ',[az,-el,bank],degrees=True).as_matrix()


def fit(scene):
    points = {k:np.unique(m[:,:,:3].reshape(-1,3),axis=0) for k,m in scene.items()}
    def loss(camera):
        residuals = []
        for key,bounds in TARGETS.items():
            v = (points[key]-camera[:3])@basis(camera)
            f = camera[-1]
            p = [1280,720]+v[:,:2]*[f,-f]/-v[:,2:]
            rect = [*p.min(0),*p.max(0)]
            residuals.extend(i-j for i,j in zip(rect,bounds) if j is not None)
        return residuals
    result = least_squares(loss,[-3400,1050,3900,-41,14.,0.,1380])
    print('Camera',result.x,'max error',abs(result.fun).max())
    assert abs(result.fun).max()<2.5
    return result.x,result.fun


def detail_source():
    # Compile the exact noise and slope construction from this checkout.
    src = (ROOT/'src/RP9/RP9RockNormals.inl').read_text()
    noise = src[src.index('namespace'):src.index('void FDirectX9::ExRockMaterialConstants')]
    fill = src[src.index('    const unsigned Size = 512;'):src.index('    ExLogf(kExFdumpNotice')]
    begin = fill.index('    if (FAILED(D3DXCreateTexture')
    end = fill.index('    std::vector<float> Height')
    fill = fill[:begin]+fill[end:]
    code = noise+"""
IDirect3DTexture9* MakeDetail(IDirect3DDevice9* Device_)
{
    struct { IDirect3DTexture9* RockDetail=nullptr; } State;
    auto* E=&State;
    if(FAILED(D3DXCreateTexture(Device_,512,512,0,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&E->RockDetail))) exit(5);
"""+fill+"""
    return E->RockDetail;
}
"""
    (OUT/'rock_detail.inl').write_text(code)


def save_inputs(scene,camera):
    _,roots = native.mesh.read_tree(MAT.read_bytes())
    maps = {p.split('/')[-2].lower():n.blob for p,n in native.mesh.walk(roots) if p.endswith('/MIPS')}
    before = [(scene['1a'],maps['rock3c.tga'],maps['rock_detail.tga2'])]
    new = pose(lod_mesh(DATA/MODEL)[0],ORIGIN,[0,-70,0])
    bindings = {**materials(MAT),**materials(DATA/MODEL)}
    trial = [(g['corners'],bindings[g['material']]['blob'],b'') for g in new]
    # An unclassified CMP gets a material-based profile with R=0, tiling 6.
    # The standalone arch_ast1.3db gets a full object scope, R>2000.
    _,tree = native.mesh.read_tree((DATA/MODEL).read_bytes())
    ref = next(n.blob for p,n in native.mesh.walk(tree) if p.endswith('Level0/VMeshPart/VMeshRef'))
    radius = struct.unpack_from('<f',ref,56)[0]
    assert radius>2000
    cases = [('current',before,2.4,6,1),('flat',before,0,6,1),
             ('rescaled',before,2.4,radius*.1,1),
             ('soft',before,.35,6,1),('balanced',before,.35,radius*.1,1),
             ('trial',trial,2.4,radius*.1,8),('trial_soft',trial,.35,radius*.1,8),
             ('trial_flat',trial,0,6,1)]
    rot = basis(camera)@np.diag([1,1,-1])
    sun = -np.array([24046.5,200.,22099.])
    sun = sun/np.linalg.norm(sun)@rot
    with (OUT/'scene.bin').open('wb') as out:
        def block(blob):
            out.write(struct.pack('<I',len(blob)))
            out.write(blob)
        # Native-pixel crop with origin (704,400) and size 1248 x 960.
        f = camera[-1]
        out.write(struct.pack('<8fI',f/624,f/480,-48/624,160/480,*sun,0,len(cases)*2))
        for name,groups,strength,tiling,lod in cases:
            for light_only in (False,True):
                block((name+('_light' if light_only else '')+'.png').encode())
                out.write(struct.pack('<I',len(groups)))
                for mesh,base,detail in groups:
                    style = [strength,4500*lod,5850*lod,tiling,3,0,0,.136,0,1,0,0,
                             300*lod,350*lod,500*lod,2500*lod]
                    out.write(struct.pack('<20f',*style,bool(detail),light_only,1.3,0))
                    block(base)
                    block(detail)
                    v = mesh.copy()
                    v[:,:,:3] = (mesh[:,:,:3]-camera[:3])@rot
                    v[:,:,3:6] = mesh[:,:,3:6]@rot
                    out.write(struct.pack('<I',len(v)))
                    out.write(v.astype('<f4').tobytes())
    return radius


if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    scene = scene_meshes()
    camera,residuals = fit(scene)
    detail_source()
    radius = save_inputs(scene,camera)
    inputs = [BATCH,DATA/MODEL,MAT,DATA.parent/'DATA_EXTRA/SHADERS/rock_relief.hlsli',
              ROOT/'src/RP9/RP9RockNormals.inl',KU]
    report = dict(assets={str(p):sha(p.read_bytes()) for p in inputs},radius=radius,
                  camera=camera.tolist(),residuals=residuals.tolist(),origin=ORIGIN.tolist(),
                  triangles={name:len(m) for name,m in scene.items()})
    (OUT/'inputs.json').write_text(json.dumps(report,indent=2))

