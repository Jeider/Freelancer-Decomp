"""Edge motion audit. Replay the same camera path with four substeps per ray interval."""
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

from edge import OUT, ROOT, GAME, DATA, EDGE, SHADER, CONFIG, fields, bench, job, ref, rheinland, crow, digest


def render(probe, env, folder, label, frames, depths=None):
    # The GPU target size is in composite register 1. Raymarch c36.xy can
    # be zero when every pixel is sampling the same reference phase.
    w, h = frames[0,113,:2].astype(int)
    source = probe/'frames.bin'
    output = probe/'volume.bin'
    with source.open('wb') as stream:
        for index, frame in enumerate(frames):
            depth = depths[index] if depths else 0
            np.append(frame,depth).astype('<f4').tofile(stream)
    job.run(label,[probe/'gpu.exe',source,str(folder)+'/',probe/'cache',output,'3'],env)
    raw = np.fromfile(output,dtype='<f2').reshape(len(frames),h,w,4)
    assert np.isfinite(raw).all()
    return raw.astype('f')


def motion(volume, truth):
    # Compare moving bands, separating changes in the actual clouds from ray sampling error.
    # Average 8x8 patches of the raw target so the four interleaved phases carry equal weight.
    error = (volume - truth)[..., :3] @ np.array([.2126,.7152,.0722],dtype='f')
    n,h,w = error.shape
    blocks = error[:,:h//8*8,:w//8*8].reshape(n,h//8,8,w//8,8).mean(axis=(2,4))
    return dict(bands=1000*crow.sampling.rms(np.diff(blocks,axis=0)),
                peak=float(1000*np.percentile(np.abs(np.diff(blocks,axis=0)),99)),
                raw=1000*crow.sampling.rms(np.diff(error,axis=0)))


def replay(probe, env, case, label, source):
    folder = source/SHADER.parent
    result = {}
    near = []
    for i in (0,3):
        base = crow.volume_constants(probe,case[i],3,(1360,768))
        frames = []
        for direction in ([0,0,1],[.8,.6,0]):
            for distance in range(0,84,12):
                offset = np.array([0,0,4100]) + np.array(direction)*distance
                frames.append(rheinland.view(base,case[i],offset))
        frames = np.asarray(frames)
        near.append(frames[0].copy())
        actual = render(probe,env,folder,label,frames)
        truth = np.zeros_like(actual)
        # c36.xy = 0 fixes the interleaved phase at 1/8. With noise off,
        # lerp from 1/2 to 1/8 gives 1/8, 3/8, 5/8 and 7/8 in turn.
        # This leaves the production shader and its footprint unchanged.
        frames[:,36,:2] = 0
        frames[:,10,3] = 0
        for weight in (1, 1/3, -1/3, -1):
            frames[:,80,2] = weight
            truth += .25*render(probe,env,folder,label+'_ref',frames)
        for name,part in [('forward',slice(0,7)),('lateral',slice(7,14))]:
            key = case[i]['id']+'_'+name
            result[key] = motion(actual[part],truth[part])
            print(label,key,result[key],flush=True)
    depths = {}
    if source == ROOT:
        # The cloud field no longer reads the retail 2D puff controls.
        distances = [150, 650, 1000, 1500, 2500, 4000]
        cameras = np.repeat(near,len(distances),axis=0)
        front = render(probe,env,folder,'planes',cameras,distances*2)
        cameras[:,103] = [0.85, 1, 1/3800, 1]
        atlas = render(probe,env,folder,'planes_atlas',cameras,distances*2)
        assert np.array_equal(front,atlas)
        transmission = front[...,3]
        assert transmission.min() >= 0 and transmission.max() <= 1
        means = transmission.mean(axis=(1,2)).reshape(2,len(distances))
        assert np.all(np.diff(means,axis=1) <= .001)
        assert np.all(means[:,0] > means[:,-1])
        for j,d in enumerate(distances):
            depths[d] = means[:,j].tolist()
        print('Mean transmission by distance',depths,flush=True)
    job.save(label+'.json',dict(shader=digest(source/SHADER),edge=digest(source/EDGE),
                               config=digest(source/CONFIG),motion=result,depths=depths))


def check(installed):
    assert shutil.disk_usage(ROOT).free > 2**30
    case = fields()
    stars = {s['nickname'].lower():s for k,s in ref.sections(ref.read(DATA/'SOLAR/stararch.ini'))
             if 'nickname' in s}
    source = GAME if installed else ROOT
    with tempfile.TemporaryDirectory(dir=OUT) as directory:
        probe = Path(directory)
        ref.OUT = bench.PROBE = probe
        for part in ('inputs','textures','cache'):
            (probe / part).mkdir()
        config = crow.profile(source/CONFIG)
        for c in case:
            ref.constants(c,*config,stars)
            assert c['status']=='ready' and c['shader']==EDGE.name
        env = bench.build_probe(flight=True,flight_shader=EDGE.name)
        replay(probe,env,case,'installed' if installed else 'local',source)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8',errors='replace')
    OUT.mkdir(exist_ok=True,parents=True)
    installed = 'installed' in sys.argv
    job.hidden.run_hidden('installed' if installed else 'local',__file__)
    check(installed)
