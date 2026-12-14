"""Replay Crow on real D3D9 shaders with known camera motion and a synthetic silhouette."""
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np

import crow
import edge_motion
from crow import ROOT, GAME, CONFIG, SHADER, SIG13, ref, bench, job, sampling, digest

OUT = ROOT / 'out/graphics_settings/nebula_crow/stability'
job.OUT = job.hidden.OUT = OUT
COMPOSITE = SHADER.parent / 'nebula_composite.hlsl'
CAL = 'gen_li_cal_neb1_nebula'
CAL_SYS = GAME / 'DATA/UNIVERSE/SYSTEMS_MOD/LI_CALIFORNIA/li_cal.ini'
DATA = GAME / 'DATA/SOLAR/NEBULA_MOD/GENERATED'
EYES = [np.array([55000., 0., -11500.]), np.array([35000., 0., 44100.])]


def setup(probe, source, field, size=(1360, 768), quality=3, tweaks=None, fog=None):
    text = ref.read(DATA / (field+'.ini'))
    system = crow.SYSTEM if field == SIG13 else CAL_SYS
    star = next(v['star'] for k,v in ref.sections(ref.read(system)) if k=='object' and 'star' in v)
    stars = {v['nickname'].lower():v for k,v in ref.sections(ref.read(GAME/'DATA/SOLAR/stararch.ini'))
             if 'nickname' in v}
    common, styles, overrides = crow.profile(source/CONFIG)
    if tweaks:
        styles['crow_exclusion'].update(tweaks)
    if fog:
        overrides[field]['fog_colour'] = fog
    case = dict(id=field, basename=field, text=text, context=dict(star=star, volumetric=True))
    ref.constants(case, common, styles, overrides, stars)
    assert case['style'] == 'crow_exclusion' and case['shader'] == SHADER.name
    return crow.volume_constants(probe, case, quality, size)


def render(probe, env, source, frames, name, silhouette=False):
    data = np.asarray(frames).reshape(len(frames), -1)
    if silhouette:
        env = dict(env, FL_NEBULA_SILHOUETTE='1')
    return sampling.render(env, data, name, source/SHADER.parent, True)


def contour(probe, env, source, base, label):
    # Compare against the appropriate complete plane for each full-resolution pixel.
    # Neither a sky pixel nor a point on the fixed plane should flash as the edge moves.
    frame = crow.camera(base, EYES[0])
    images = render(probe,env,source,[frame]*10,label,True)
    y,x = np.indices(images[0].shape[:2],dtype='i')
    w,h = np.rint(.5/frame[114,:2]).astype(int)
    edge = w//2 + (y+16)//3 - h//6 - 16
    result = {}
    for side,target in [('sky',images[0]),('face',images[1])]:
        samples = []
        for i,image in enumerate(images[2:]):
            distance = x - edge - i if side=='sky' else edge + i - x - 1
            area = (distance>=0) & (distance<6)
            samples.append(np.abs(image[area]-target[area]))
        errors = np.asarray(samples)
        result[side] = [float(errors.mean()),float(np.percentile(errors,99)),float(errors.max())]
    print(label, result,flush=True)
    return result


def moving(probe, env, source, bases, label):
    # Four depths per interval in a private reference copy, same step footprint and LOD.
    original = source/SHADER.parent
    reference = probe/'reference'
    reference.mkdir(exist_ok=True)
    for f in original.glob('*.hlsl*'):
        shutil.copyfile(f,reference/f.name)
    (reference/'SMAA').mkdir(exist_ok=True)
    shutil.copyfile(original/'SMAA/SMAA.hlsl',reference/'SMAA/SMAA.hlsl')
    shader = (original/SHADER.name).read_text()
    line = 'Jitter = lerp(Jitter, Phase, MacroShadow.z);'
    assert shader.count(line)==1
    (reference/SHADER.name).write_text(shader.replace(line, 'Jitter = MacroShadow.w;'))
    frames = np.asarray([crow.camera(base, eye+v*step)
                         for base,eye in zip(bases,EYES)
                         for v in (np.array([0,0,1]),np.array([.8,.6,0]))
                         for step in range(0,84,12)])
    raw = edge_motion.render(probe,env,original,label,frames)
    truth = np.zeros_like(raw)
    for i in range(4):
        frames[:,80,3] = (i+.5)/4
        truth += .25*edge_motion.render(probe,env,reference,label+'_ref',frames)
    stats = []
    for i in range(0,len(raw),7):
        a,b = raw[i:i+7],truth[i:i+7]
        stats.append(edge_motion.motion(a,b))
    print(label, np.round([item['bands'] for item in stats],4),flush=True)
    return stats


def palettes(probe, env, source, bases, label):
    # Hold the star, camera and cloud shape still to isolate the field palette.
    frames = []
    for i,base in enumerate(bases):
        c = base.copy()
        c[26] = bases[0][26]
        for eye in (EYES[0], np.array([29000.,-728.,13700.])):
            frames.append(crow.camera(c,eye))
    result = []
    for i,im in enumerate(render(probe,env,source,frames,label),1):
        shutil.copyfile(probe/f'volume.bin_{i}.png',OUT/f'{label}_{i}.png')
        result.append(np.round(im[::4,::4].mean((0,1), dtype=float),2).tolist())
    print(label, result,flush=True)
    return result


def study(probe, env):
    sig = setup(probe,GAME,SIG13)
    cal = setup(probe,GAME,CAL)
    result = dict(halo=contour(probe,env,GAME,sig,'installed_edge'))
    variants = [sig,cal]
    for fog in ('0.145, 0.35, 0.50','0.16, 0.365, 0.47','0.16, 0.405, 0.57'):
        variants.append(setup(probe,GAME,SIG13,fog=fog))
    result['palette'] = palettes(probe,env,GAME,variants,'palette')
    for label,tweaks in [
        ('installed',{}),
        ('steps',dict(step_count=112, step_distribution=1.38)),
        ('soft',dict(warp=.69,erosion=.33,cloud_softness=.53,step_distribution=1.35)),
        ('round',dict(warp=.73,erosion=.36,cloud_softness=.50,step_distribution=1.4,step_count=108))]:
        bases = [setup(probe,GAME,k,tweaks=tweaks) for k in (SIG13,CAL)]
        result[label] = moving(probe,env,GAME,bases,label)
    job.save('study.json',result)


def preview(probe, env):
    sig = setup(probe,ROOT,SIG13)
    cal = setup(probe,ROOT,CAL)
    contour(probe,env,ROOT,sig,'updated_edge')
    palettes(probe,env,ROOT,[sig,cal],'preview')
    env['FL_NEBULA_TIMING'] = '1'
    for label,source in (('current',GAME),('new',ROOT)):
        base = setup(probe,source,SIG13)
        contour(probe,env,source,base,label+'_timed')


def verify(probe, env):
    names = crow.fields()
    files = [source/f for source in (ROOT,GAME) for f in (CONFIG,SHADER,COMPOSITE)]
    files += [DATA/(name+'.ini') for name in names]
    files.extend([crow.SYSTEM,CAL_SYS,ROOT/'src/freelancer/Client/nebula_volume.cpp',
                  ROOT/'tools/nebula_control/walker_flight.inl',Path(__file__)])
    guards = {str(f): digest(f) for f in files}
    assert digest(ROOT/SHADER)==digest(GAME/SHADER)
    overrides = crow.profile(ROOT/CONFIG)[2]
    sigma = overrides[SIG13]
    intro = overrides[crow.INTRO[0]]
    assert sigma['fog_colour'] == intro['fog_colour']
    assert float(sigma['vein_emission']) == float(intro['vein_emission']) == 11
    for name in names:
        setup(probe,ROOT,name)
    bases = [setup(probe,ROOT,k) for k in (SIG13,CAL)]
    result = dict(guards=guards,fields=names)
    result['flight'] = moving(probe,env,ROOT,bases,'flight')
    for before, after in zip(job.read('study.json')['installed'], result['flight']):
        assert after['bands'] < before['bands']
    result['colours'] = palettes(probe,env,ROOT,bases,'colours')
    for w,h,q in ((1360,768,3),(1360,768,1),(1360,768,2),(2560,1440,3)):
        label = f'quality_{q}_{h}'
        current = setup(probe,GAME,SIG13,(w,h),q)
        trial = setup(probe,ROOT,SIG13,(w,h),q)
        assert np.array_equal(current[36,:2],trial[36,:2])
        for branch,source,frame in [('before',GAME,current),('filter',ROOT,current),('after',ROOT,trial)]:
            if branch == 'filter' and q < 3:
                continue
            key = label+'_'+branch
            timings = dict(env, FL_NEBULA_TIMING='1') if q==3 else env
            result[key] = contour(probe,timings,source,frame,key)
            if q==3:
                log = (OUT/(key+'.log')).read_text().splitlines()
                times = [float(line.split()[-1]) for line in log if 'sky_ms' in line]
                assert len(times)==10
                result[key]['ms'] = float(np.median(times[2:]))
            if branch == 'before':
                before = np.fromfile(probe/'volume.bin',dtype='<f2')
            if branch == 'filter':
                assert np.array_equal(before,np.fromfile(probe/'volume.bin',dtype='<f2'))
        assert result[label+'_after']['sky'][0] < result[label+'_before']['sky'][0]
        assert result[label+'_after']['face'][0] < result[label+'_before']['face'][0]
    assert guards=={str(f):digest(f) for f in files}
    job.save('checks.json',result)


def tint(probe, env):
    values = [setup(probe,ROOT,SIG13,tweaks=dict(vein_emission=i)) for i in (13.5,11,9.5)]
    palettes(probe,env,ROOT,values,'strength')
    moving(probe,env,ROOT,[values[1]],'gentle')


def run(action):
    assert shutil.disk_usage(ROOT).free > 2**30
    with tempfile.TemporaryDirectory(dir=OUT) as directory:
        probe = Path(directory)
        sampling.PROBE = ref.OUT = bench.PROBE = probe
        for part in ('inputs','textures','cache'):
            (probe/part).mkdir()
        env = bench.build_probe(flight=True)
        action(probe,env)


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True,parents=True)
    action = sys.argv[1]
    job.hidden.run_hidden(action,__file__)
    run({'study':study,'preview':preview,'verify':verify,'tint':tint}[action])
