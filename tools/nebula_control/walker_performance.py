"""Replay Walker with captured camera/light constants, synthetic depth and the game's sky reuse."""
import json
import os
from pathlib import Path
import re
import struct
import sys
import tempfile

import numpy as np
from PIL import Image

import walker
from walker import ROOT, GAME, CONFIG, SHADER, job, digest

CAPTURES = walker.OUT.parent / 'performance'
OUT = CAPTURES if sys.argv[-1] in ('measure', 'check') else walker.OUT.parent / 'quality'
PROBE = OUT / 'probe'
TOOLS = ROOT / 'tools/nebula_control'
PYTHONLANCER = GAME / 'Assets/Pythonlancer'
TEMPLATE = PYTHONLANCER / 'templates/nebula/om15_orange_nebula.py'
job.OUT = job.hidden.OUT = OUT


def build_probe(flight=False, compare=False, badlands=False, flight_shader='nebula_volume.hlsl',
                composite_registers=28):
    # Keep the device, noise, rendering and timestamp tests shared with the object-fog probe.
    # Older flight recordings end at c27. Explicitly zero the surface layer for those
    # recordings so a previous raymarch's c28 cannot become a coverage parameter.
    assert composite_registers in (28, 29)
    code = (TOOLS / 'check_omega15_volume.cpp').read_text()
    code = code[:code.index(' double previous=1;')]
    code = code[:code.index(' const unsigned W=')] + '''
    float c[112][4],p[29][4]={};
    FILE* file=fopen(argv[1],"rb");
    Require(file && fread(c,sizeof(c),1,file)==1 && fread(p,sizeof(p),1,file)==1,"captured constants");
    fclose(file);
    const unsigned W=unsigned(.5f/p[2][0]+.5f),H=unsigned(.5f/p[2][1]+.5f);
    const unsigned LW=unsigned(p[1][0]),LH=unsigned(p[1][1]);
    ''' + code[code.index(' auto*api='):]
    # The captured data already contains the client's histogram remap and composite constants.
    code = code[:code.index(' const float coverage=')] + code[code.index(' IDirect3DVolumeTexture9*volume='):]
    code = code[:code.index('  else {float p[28]')] + '  else {' + code[code.index('Check(d->SetPixelShaderConstantF(0,&p'):]
    surface = (TOOLS / 'object_volume_cases.inl').read_text()
    code += surface[surface.index('auto rawVolume='):surface.index('auto pack=')]
    tests = (TOOLS / 'foreground_volume_cases.inl').read_text()
    code += tests[tests.index('    IDirect3DTexture9* sky='):tests.index('    begin->Release();')]
    code += '''
    Check(d->SetTexture(0,sky));
    Check(d->SetRenderTarget(0,back));
    Check(d->Clear(0,nullptr,D3DCLEAR_TARGET,0xff03020b,1,0));
    Check(d->BeginScene());pass(true);pass(false);Check(d->EndScene());
    Check(D3DXSaveSurfaceToFileA(argv[4],D3DXIFF_PNG,back,nullptr,nullptr));
    printf("Transmission %.7f\\n",transmission().first);
    // Shift the projection by one output pixel. World rays match after registration,
    // but their sampling pattern remains fixed to the screen.
    c[1][0]+=1.f/W;
    p[4][0]=c[1][0];
    Check(d->Clear(0,nullptr,D3DCLEAR_TARGET,0xff03020b,1,0));
    Check(d->BeginScene());pass(true);pass(false);Check(d->EndScene());
    std::string moved=std::string(argv[4])+".move.png";
    Check(D3DXSaveSurfaceToFileA(moved.c_str(),D3DXIFF_PNG,back,nullptr,nullptr));
    return 0;
}
'''
    if flight:
        code = code[:code.index('    auto renderPair=')] + (TOOLS / 'walker_flight.inl').read_text()
        code = code.replace('"nebula_volume.hlsl"', '"' + flight_shader + '"')
        if flight_shader == 'nebula_walker_ice.hlsl':
            header = ROOT / 'src/freelancer/Client/nebula_faceted_noise.h'
            code = f'#include "{header.as_posix()}"\n' + code
            code = code.replace('    FILE* frames =', (TOOLS / 'tau37_noise.inl').read_text() + '\n    FILE* frames =')
    elif compare:
        code = code[:code.index('    for(unsigned percent:')] + (TOOLS / 'walker_integrator.inl').read_text()
        if badlands:
            code = code.replace('Require(argc==6,', 'Require(argc==7,')
            code = code.replace('"nebula_volume.hlsl"', '"nebula_badlands.hlsl"')
            code = code.replace('"nebula_volume_four.hlsl"', '"nebula_badlands_four.hlsl"')
            code = code.replace('    auto renderPair=', (TOOLS / 'lines_volume.inl').read_text() + '\n    auto renderPair=')
            code = '#define MEASURE_LINES_SHADOWS\n' + code
    code = code.replace('sizeof(p)', f'{composite_registers} * sizeof(p[0])')
    code = code.replace('&p[0][0],28)', '&p[0][0],29)')
    (PROBE / 'gpu.cpp').write_text(code)
    prod = (ROOT / 'src/freelancer/Client/nebula_volume.cpp').read_text(encoding='utf-8-sig')
    noise = prod[prod.index('    unsigned int Hash(unsigned int X)'):prod.index('    // Coverage (the fraction')]
    (PROBE / 'nebula_noise_fixture.h').write_text('const unsigned long kNoiseSize=64;\n'
        'float Clamp(float x,float a,float b){return std::max(a,std::min(b,x));}\n' + noise)
    compiler, env = job.base.compiler_env()
    env['INCLUDE'] = ';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper()) + ';C:/DXSDK_Jun10/Include'
    env['PATH'] = str(ROOT / 'bin') + os.pathsep + env['PATH']
    env['TMP'] = env['TEMP'] = str(PROBE)
    job.run('compile', [compiler / 'cl.exe', '/nologo', '/std:c++17', '/O2', '/EHsc', '/MT',
        '/DNOMINMAX', '/D_CRT_SECURE_NO_WARNINGS', '/I' + str(ROOT / 'src/RP9'), PROBE / 'gpu.cpp',
        '/Fo' + str(PROBE / 'gpu.obj'), '/Fe' + str(PROBE / 'gpu.exe'), '/link', 'd3d9.lib',
        'user32.lib', 'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'], env)
    return env


def replay(camera, scale, steps, width, height, env, palette=None, *, quality=None):
    data = json.loads(camera.read_text())
    c = list(struct.unpack('<448f', bytes.fromhex(data['GRaymarchConstants'])))
    packed = bytes.fromhex(data['GCompositeConstants'])
    assert len(packed) in (28 * 16, 29 * 16)
    p = list(struct.unpack('<116f', packed.ljust(29 * 16, b'\0')))
    assert c[40:42] == [64, 10000] and c[68] == 1328 and c[415] == 0
    c[27] = 0  # renderPair sets the sky reuse flag only on its second pass
    w, h = int(width * scale), int(height * scale)
    c[40] = steps
    c[313] *= c[145] / h
    c[144:146] = [w, h]
    c[10:12] = p[8:10] = [.5 / width, .5 / height]
    p[4:8] = [w, h, 1 / w, 1 / h]
    p[22:24] = c[10:12]
    key = f'{data["frame"]}_{width}_{w}_{steps}'
    if palette is not None:
        # Replace only the RGB entries from the production profile. The camera, sun,
        # density and exclusion geometry still come from the captured frame.
        constants, fog = palette
        for index in (18, 19, 20, 21, 22, 87):
            i = 4 * index
            c[i:i+3] = constants[i:i+3]
        p[92:95] = p[96:99] = fog
        key += '_brown'
    if quality:
        jitter, blur, density = quality
        c[43], p[15] = jitter, blur
        # Cloud extinction also sets the optical depth of powder, AO and shadow probes.
        ratio = density / 2.82
        c[45] *= ratio
        c[87] *= ratio
        c[95] *= ratio
        for i in (29, 30, 31, 32, 33, 34, 81, 82, 83):
            c[i*4 + 1] *= ratio
        key += f'_{jitter:g}_{blur:g}_{density:g}'
    path = PROBE / 'input.bin'
    path.write_bytes(struct.pack('<564f', *c, *p))
    image = OUT / (key + '.png')
    job.run(key, [PROBE / 'gpu.exe', path, str(ROOT / SHADER.parent) + '/', PROBE / 'cache', image, '3'], env)
    log = (OUT / (key + '.log')).read_text()
    timings = [float(ms) for ms in re.findall(r'reuse ([0-9.]+) ms', log)]
    assert len(timings) == 3
    return dict(frame=data['frame'], width=width, scale=scale, steps=steps, grid=[w, h],
                ms=timings, transmission=float(log.split('Transmission ')[-1]), image=image.name)


def measure():
    (PROBE / 'cache').mkdir(parents=True, exist_ok=True)
    env = build_probe(composite_registers=29)
    cases = []
    for camera in sorted(OUT.glob('camera_*.json')):
        for width, height in ((1360, 768), (2560, 1440)):
            for scale, steps in ((.40, 64), (.32, 48), (.30, 48), (.28, 56), (.30, 40)):
                case = replay(camera, scale, steps, width, height, env)
                with Image.open(OUT / case['image']) as image:
                    rgb = np.asarray(image.convert('RGB'), dtype=np.int16)
                if scale == .40:
                    baseline, reference = case, rgb
                diff = np.abs(rgb - reference)
                case['mae'] = float(diff.mean())
                case['p99'] = float(np.percentile(diff, 99))
                case['delta_t'] = case['transmission'] - baseline['transmission']
                cases.append(case)
                print(case, flush=True)
    job.save('measurement.json', dict(cases=cases, shader=digest(ROOT / SHADER),
        scope='D3D9. Captured Walker constants. Synthetic sky plus 0/15/50 percent geometry, two passes, median GPU ms.'))


def cloud_text():
    # Use only the selected Pythonlancer template, with the live exclusion list in memory.
    sys.path.insert(0, str(PYTHONLANCER))
    from templates.nebula.om15_orange_nebula import Omega15LargeNebulaTemplate
    live = walker.reference.read(GAME / 'DATA/SOLAR/NEBULA_MOD/GENERATED/gen_om15_neb1_nebula.ini')
    exclusions = live.split('[Exclusion Zones]')[1].split('[Exterior]')[0].strip()
    text = Omega15LargeNebulaTemplate().format({'exclusions': exclusions})
    for key in ('color', 'puff_colora', 'puff_colorb'):
        live = re.sub('^' + key + ' = .+$', re.search('^' + key + ' = .+$', text, re.M)[0],
                      live, count=1, flags=re.M)
    # The source palette can be newer than the user's last DATA generation.
    def scene(source):
        return [(key, values) for key, values in walker.reference.sections(source) if key != 'volumetric']
    assert scene(live) == scene(text)
    return text


def motion(settings, constants, fog_rgb, env):
    profile = tuple(float(settings[key]) for key in
                    ('resolution_scale', 'step_count', 'jitter', 'upsample_blur', 'cloud_density'))
    _, _, _, blur, density = profile
    tests = [(.30, 40, 1, .78, 2.82), (.40, 64, 1, .78, 2.82),
             (.45, 72, .62, blur, density), (.50, 64, .5, blur, density),
             (.50, 80, .62, blur, density), (.50, 80, 1, .78, density), profile]
    cases = []
    for frame, width, height in ((37361, 1360, 768), (19715, 1360, 768), (37361, 2560, 1440)):
        camera = CAPTURES / f'camera_{frame}.json'
        for scale, steps, jitter, blur, density in dict.fromkeys(tests):
            case = replay(camera, scale, int(steps), width, height, env, (constants, fog_rgb),
                          quality=(jitter, blur, density))
            path = OUT / case['image']
            with Image.open(path) as a, Image.open(str(path) + '.move.png') as b:
                # Ignore the edges of the viewport when registering the two images.
                x = np.asarray(a.convert('RGB'), dtype=np.float32)[8:-8, 8:-9]
                y = np.asarray(b.convert('RGB'), dtype=np.float32)[8:-8, 9:-8]
                diff = np.abs(x - y)
                case.update(jitter=jitter, blur=blur, density=density, rms=float(np.sqrt((diff**2).mean())),
                            p99=float(np.percentile(diff, 99)), contrast=float(x[:,:,0].std()))
            cases.append(case)
    job.save('motion.json', dict(profile=profile, cases=cases, config=digest(ROOT / CONFIG),
        template=digest(TEMPLATE), scope='Sky-only one-pixel pan, aligned RGB RMS in 8-bit values. Synthetic depth for timestamps.'))


def check():
    walker.OUT = OUT
    walker.BUILD = GAME  # objects() verifies the installed executable by hash
    template = digest(TEMPLATE)
    text = cloud_text()
    walker.preview(text)
    walker.objects(text)
    result = job.read('optics/checks.json')
    settings = result['case']['settings']
    scale, steps = float(settings['resolution_scale']), int(settings['step_count'])
    fog = next(d for name, d in walker.reference.sections(text) if name == 'fog')
    fog_rgb = [float(x) / 255 for x in fog['color'].split(',')]
    constants = struct.unpack('<452f', (PROBE / 'objects/inputs/omega15.bin').read_bytes())
    env = build_probe(composite_registers=29)
    if OUT != CAPTURES:
        assert template == digest(TEMPLATE)
        motion(settings, constants, fog_rgb, env)
        return
    cases = []
    for base in job.read('measurement.json')['cases']:
        if (base['scale'], base['steps']) != (scale, steps):
            continue
        width = base['width']
        camera = OUT / ('camera_%s.json' % base['frame'])
        case = replay(camera, scale, steps, width, 768 if width == 1360 else 1440, env, (constants, fog_rgb))
        assert abs(case['transmission'] - base['transmission']) < .00001
        for name, item in (('before', base), ('after', case)):
            with Image.open(OUT / item['image']) as image:
                rgb = np.asarray(image.convert('RGB'))
                case[name] = rgb.mean(axis=(0, 1)).round(2).tolist()
        cases.append(case)
    assert cases and digest(TEMPLATE) == template
    job.save('colour.json', dict(cases=cases, config=digest(ROOT / CONFIG), template=template))


def replace_config(dest, old, new):
    # Replace the complete file between reads. Never truncate the active settings.
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as stream:
        temp = Path(stream.name)
        stream.write(new)
    try:
        assert temp.read_bytes() == new and dest.read_bytes() == old
        temp.replace(dest)
    finally:
        temp.unlink(missing_ok=True)


def install(previous_folder=CAPTURES, report='motion.json',
            fields=b'resolution_scale|upsample_blur|step_count|jitter|cloud_density'):
    previous = json.loads((previous_folder / 'installation.json').read_text())['installed']
    for name, value in previous.items():
        assert digest(job.base.safe(GAME / name, GAME)) == value, name
    checks = job.read('optics/checks.json')
    quality = job.read(report)
    assert checks['passed'] and checks['binary'] == digest(GAME / walker.CLIENT[0])
    assert quality['template'] == digest(TEMPLATE)
    assert quality['config'] == job.read('preview.json')['config'] == digest(ROOT / CONFIG)
    assert job.read('preview.json')['shader'] == digest(ROOT / SHADER) == digest(GAME / SHADER)
    for name, value in checks['guards'].items():
        assert digest(Path(name)) == value, name
    for name, value in checks['sources'].items():
        assert digest(ROOT / name) == value, name
    dest = job.base.safe(GAME / CONFIG, GAME)
    old = dest.read_bytes()
    profile = walker.profile(old)
    source = (ROOT / CONFIG).read_bytes()
    tuned = walker.profile(source)
    keys = rb'(?m)^(' + fields + rb') = [^\r\n]+\r\n'
    assert re.sub(keys, b'', profile) == re.sub(keys, b'', tuned) and old.count(profile) == 1
    new = old.replace(profile, tuned)
    assert walker.reference.sections(new.decode()) == walker.reference.sections(source.decode())
    installed = dict(previous)
    installed['bin/RP9.dll'] = digest(GAME / 'bin/RP9.dll')
    replace_config(dest, old, new)
    try:
        assert dest.read_bytes() == new
        installed[str(CONFIG)] = digest(dest)
        job.save('installation.json', dict(installed=installed, template=quality['template'],
            generated_ini_changed=False, game_launched=False, profile='walker'))
        walker.verify()
    except BaseException:
        if dest.read_bytes() == new:
            replace_config(dest, new, old)
        raise

    pending = []
    for directory, dirs, names in os.walk(job.base.safe(PROBE, OUT), followlinks=False):
        for name in dirs:
            job.base.safe(Path(directory) / name, PROBE)
        for name in names:
            file = job.base.safe(Path(directory) / name, PROBE)
            if file.suffix.lower() in ('.exe', '.obj', '.bin'):
                info = file.stat()
                pending.append((file, info.st_size, info.st_mtime_ns))
    for file, size, stamp in pending:
        info = file.stat()
        assert (info.st_size, info.st_mtime_ns) == (size, stamp), file
        file.unlink()
    print('Removed probe binaries', len(pending))


if __name__ == '__main__':
    action = sys.argv[1]
    if action in ('measure', 'check', 'quality'):
        OUT.mkdir(exist_ok=True)
        job.hidden.run_hidden(action, __file__)
        (measure if action == 'measure' else check)()
    elif action == 'install':
        install()
    else:
        raise SystemExit('Expected measure, check, quality or install')
