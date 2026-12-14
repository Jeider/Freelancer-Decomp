"""Edge motion audit. Replay the same camera path with four substeps per ray interval."""
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

from edge import OUT, ROOT, GAME, DATA, EDGE, SHADER, CONFIG, fields, bench, job, ref, rheinland, crow, digest


def render(probe, env, folder, label, frames, depths=None):
    w, h = frames[0,36,:2].astype(int)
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
    reference = probe/label
    reference.mkdir()
    for shader in folder.glob('*.hlsl*'):
        shutil.copyfile(shader,reference/shader.name)
    (reference/'SMAA').mkdir()
    shutil.copyfile(folder/'SMAA/SMAA.hlsl',reference/'SMAA/SMAA.hlsl')
    # Private reference shader only. Keep the same filtering footprint as the actual ray.
    shader = (source/SHADER).read_text()
    line = 'Jitter = lerp(Jitter, Phase, MacroShadow.z);'
    assert shader.count(line) == 1
    (reference/SHADER.name).write_text(shader.replace(line, 'Jitter = MacroShadow.w;'))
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
        for k in range(4):
            frames[:,80,3] = (k+.5)/4
            truth += .25*render(probe,env,reference,label+'_ref',frames)
        for name,part in [('forward',slice(0,7)),('lateral',slice(7,14))]:
            key = case[i]['id']+'_'+name
            result[key] = motion(actual[part],truth[part])
            print(label,key,result[key],flush=True)
    depths = {}
    if source == ROOT:
        # Keep the new bank lighting on both sides, disabling only the puff term
        # on the comparison side. Test opaque planes before and within the ramp.
        distances = [150, 650, 1000, 1500]
        cameras = np.repeat(near,len(distances),axis=0)
        (reference/SHADER.name).write_text(shader)
        edge = (source/EDGE).read_text()
        line = next(s for s in edge.splitlines() if 'float Puff =' in s)
        (reference/EDGE.name).write_text(edge.replace(line,'    float Puff = 0.0;'))
        front = render(probe,env,folder,'planes',cameras,distances*2)
        clear = render(probe,env,reference,'planes_clear',cameras,distances*2)
        delta = clear[...,3] - front[...,3]
        assert np.min(delta) >= -0.001
        for j,d in enumerate(distances):
            change = delta[j::len(distances)]
            depths[d] = dict(mean=float(change.mean()),peak=float(change.max()))
            if d == 150:
                assert np.max(np.abs(change)) < 0.001
            else:
                assert np.all(change.mean(axis=(1,2)) > 0)
        # Isolate the strand contribution at the same camera and object depths.
        # The near light must leave transmittance and the clear cockpit unchanged.
        disabled = next(s for s in shader.splitlines() if 'Filaments += EdgeNearThreads(' in s)
        (reference/SHADER.name).write_text(shader.replace(disabled, ''))
        (reference/EDGE.name).write_text(edge)
        plain = render(probe,env,reference,'planes_plain',cameras,distances*2)
        assert np.max(np.abs(front[...,3]-plain[...,3])) < .001
        for j,d in enumerate(distances):
            green = front[j::len(distances),:,:,1] - plain[j::len(distances),:,:,1]
            depths[d]['thread_p95'] = np.percentile(green,95,axis=(1,2)).tolist()
            if d == 150:
                assert np.max(np.abs(green)) < .001
            if d >= 1000:
                assert min(depths[d]['thread_p95']) > .001
        print('Puff extinction and strand light',depths,flush=True)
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
