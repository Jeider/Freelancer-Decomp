"""Offline Sigma-42. Hold the world rays fixed, offset the depth sampling pattern."""
from pathlib import Path
import tempfile
import json
import shutil

import numpy as np
import crow
import rheinland
from crow import CONFIG, GAME, ROOT, SHADER, bench, job, ref, sampling

OUT = ROOT / 'out/graphics_settings/nebula_exterior/world/sig42'
DATA = GAME / 'DATA'

def cases(probe):
    config = crow.profile(GAME / CONFIG)
    systems = ref.sections(ref.read(DATA/'UNIVERSE/universe.ini'))
    system = next(v for k,v in systems if k=='system' and v['nickname']=='sig42')
    ini = ref.sections(ref.read(DATA/'UNIVERSE'/system['file']))
    zones = {z['nickname'].lower():z for k,z in ini if k=='zone'}
    star = next((v['star'] for k,v in ini if k=='object' and 'star' in v),None)
    stars = {s['nickname'].lower():s for k,s in ref.sections(ref.read(DATA/'SOLAR/stararch.ini')) if 'nickname' in s}
    for k,n in ini:
        if k != 'nebula':
            continue
        path = DATA / n['file']
        case = dict(id=path.stem, basename=path.stem, text=ref.read(path),
                    context=dict(star=star,volumetric=True),zone=zones[n['zone'].lower()],pockets=[])
        ref.constants(case,*config,stars)
        assert case['shader']=='nebula_banks.hlsl'
        base = crow.volume_constants(probe,case,3,(1360,770))
        # Three low-res texels correspond to exactly ten display pixels on both axes.
        assert tuple(base[36,:2]) == (408,231) and base[80,2]==1
        yield rheinland.view(base,case,[0,0,1800])
        yield rheinland.view(base,case,[0,0,0])

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    job.OUT = job.hidden.OUT = OUT
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        probe = Path(folder)
        ref.OUT = bench.PROBE = sampling.PROBE = probe
        for part in ('inputs','textures','cache'):
            (probe/part).mkdir()
        env=bench.build_probe(flight=True,flight_shader='nebula_banks.hlsl')
        frames=list(cases(probe))
        folder=probe/'shaders'
        folder.mkdir()
        sources = ROOT / SHADER.parent
        for src in sources.glob('*.hlsl*'):
            shutil.copyfile(src, folder / src.name)
        (folder/'SMAA').mkdir()
        shutil.copyfile(sources/'SMAA/SMAA.hlsl', folder/'SMAA/SMAA.hlsl')
        comp = folder/'nebula_composite.hlsl'
        original = comp.read_text()
        test = Path(__file__).with_name('sig42_filter.hlsli').read_text() + '\n'
        sample = folder/'nebula_volume.hlsl'
        shader = sample.read_text()
        # The reference revisits each interval at eight depths.
        tline='float T = lerp(PrevT, NextT, Jitter);'
        assert shader.count(tline)==1
        sample.write_text(shader.replace(tline, """
        float Shift = MacroShadow.w < 0.0 ? March.w : frac(Jitter + Step * MacroShadow.w);
        float T = lerp(PrevT, NextT, Shift);"""))
        group=[]
        for initial in frames:
            for n in range(8):
                f = initial.copy()
                f[80,3]=-1
                f[10,3]=(n+.5)/8
                group.append(f.ravel())
        reference=sampling.render(env,group,'dense',folder,True)
        truth=[np.mean(reference[n:n+8],axis=0) for n in range(0,len(reference),8)]
        del reference
        report={}
        for name,rotation,steps,distribution in [
              ('base',0,88,1.32),('linear',0,88,1),('extra',0,112,1.32),
              ('quarter',.25,88,1.32),('half',.5,88,1.32),('gold',.381966,88,1.32),
              ('match',0,88,1.32),('matchlinear',0,88,1),('matchquarter',.25,88,1.32)]:
            if name=='match':
                comp.write_text(original[:original.index('// Interleaved rays use four')] + test + original[original.index('float4 FilterVolume('):])
            stats=[]
            group=[]
            for init in frames:
                for i,j in [(0,0),(1,0),(0,1)]:
                    f=init.copy()
                    f[80,3]=rotation
                    f[10,0]=steps
                    f[10,2]=distribution
                    f[1,:2]+=[i*3/408,j*3/231]
                    f[116]=f[1]
                    group.append(f.ravel())
            images=sampling.render(env,group,name,folder,True)
            for k in range(0,len(images),3):
                a,b,c=images[k:k+3]
                err=a-truth[k//3]
                stats.append([a.std(),sampling.rms(a[:,:-10]-b[:,10:]),sampling.rms(a[:-10]-c[10:]),sampling.rms(err),sampling.rms(np.diff(err,axis=1))])
                shutil.copyfile(probe/f'volume.bin_{k+1}.png',OUT/f'{name}_{k//3}.png')
            report[name]=np.mean(stats,axis=0).tolist()
            print(name,np.round(report[name],4),flush=True)
        (OUT/'sweep.json').write_text(json.dumps(report,indent=2))
        assert report['match'][1] < report['base'][1] and report['match'][2] < report['base'][2]
        assert abs(report['match'][0]/report['base'][0]-1)<.01

if __name__=='__main__':
    main()
