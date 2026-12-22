"""Replay both ASF HQ fields across the exclusion wall with the cloud bank probe."""
from pathlib import Path
import shutil
import tempfile

import numpy as np

from banks import BANKS, CONFIG, DATA, ROOT, SHADER, bench, crow, job, ref, rheinland, sampling

OUT = ROOT / 'out/global_exclusion/shell/asf_hq/currents/volume'


def fields():
    for name in ('SPECIAL/ASF_HQ/asf_hq.ini', 'SPECIAL/MSN8_ASF_HQ/m8_asf_hq.ini'):
        system = ref.sections(ref.read(DATA/'UNIVERSE'/name))
        nebula, = [v for k, v in system if k == 'nebula']
        zones = {v['nickname'].lower(): v for k, v in system if k == 'zone'}
        source = ref.path(DATA, nebula['file'])
        text = ref.read(source)
        exclusion = dict(ref.sections(text))['exclusion zones']
        yield dict(id=source.stem, basename=source.stem, text=text,
                   context=dict(star=None, volumetric=True), zone=zones[nebula['zone'].lower()],
                   pockets=[zones[exclusion['exclusion'].lower()]])


def check(probe, env, config, case):
    ref.constants(case, *config, {})
    assert case['shader'] == BANKS and case['style'] == 'asf_currents'
    settings = case['settings']
    assert float(settings['real_background']) == 0 and float(settings['exclusion_object_fog']) == 1
    field = dict(ref.sections(case['text']))
    fog = float(field['fog']['distance'])
    far = float(field['exclusion zones']['fog_far'])
    pocket, = case['pockets']
    radius = float(pocket['size'])
    edge = radius * float(pocket['edge_fraction'])
    density = fog / far * float(settings['exclusion_density_scale'])
    base = crow.volume_constants(probe, case, 3, (1360, 768))
    key = np.fromstring(settings['key_light_dir'], sep=',')
    key /= np.linalg.norm(key)
    frames = []
    # Looking inward along +Z from the wall. None of these cameras can use
    # the clear-core skip. Require enough samples to reach the opposite bank.
    distances = [7200, 8000, 8640, 9000, 12000]
    for distance in distances:
        assert radius-edge <= distance <= radius+fog
        frame = rheinland.view(base, case, np.array([0, 0, -distance]))
        frame[25,:3] = key
        frame[27,:3] = key * [1, 1+frame[12,3], 1]
        frame[45,3] = density - 1
        frame[53,3] = radius * 1.001 + 1
        assert frame[10,1] > distance + radius
        frames.append(frame)
    tag = case['id']
    inputs = np.stack(frames + [frames[1]]).reshape(len(frames)+1, -1)
    images = sampling.render(env, inputs, tag, ROOT/SHADER.parent, True)
    assert np.array_equal(images[1],images[-1])
    volume = np.fromfile(probe/'volume.bin','<f2').reshape(len(images), -1, 4)
    assert np.isfinite(volume).all()
    for i, distance in enumerate(distances):
        trans = volume[i,:,3]
        assert images[i].std() > 1 and np.median(trans) < 0.6
        print(tag, distance, 'median sky transmission', round(float(np.median(trans)),4))
        shutil.copyfile(probe/f'volume.bin_{i+1}.png',OUT/f'{tag}_{distance}.png')


if __name__ == '__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    job.OUT = job.hidden.OUT = OUT
    config = crow.profile(ROOT/CONFIG)
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        probe = Path(folder)
        ref.OUT = sampling.PROBE = bench.PROBE = probe
        for part in ('inputs','textures','cache'):
            (probe/part).mkdir()
        env = bench.build_probe(flight=True,flight_shader=BANKS)
        for case in fields():
            check(probe,env,config,case)
