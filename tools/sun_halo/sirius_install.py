"""Build, check and install only the Sirius A client, symbols, shader and light data."""
from pathlib import Path
import base64
import hashlib
import json
import os
import struct
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools/nebula_control'))
import exterior
from exterior import GAME, walker, job, CLIENT, digest

LIGHT_ONLY = '--light-only' in sys.argv
OUT = ROOT/'out/graphics_settings/sun_halo/sirius_a/halo'/('ring' if LIGHT_ONLY else 'core')
BUILD = OUT/'build'
for module in (exterior, walker, job, job.abi, job.base, job.hidden):
    module.OUT, module.BUILD = OUT, BUILD

SHADER = Path('DATA_EXTRA/SHADERS/sirius_a.hlsl')
SHARED = Path('DATA_EXTRA/SHADERS/sirius_light.hlsli')
LIGHT = Path('DATA_EXTRA/VOLUMETRIC/sirius_a.bin')
FILES = (SHARED, SHADER, LIGHT, CLIENT[1], CLIENT[0])


def build():
    OUT.mkdir(exist_ok=True, parents=True)
    job.save('before.json', hashes())
    walker.build()


SHADER_DIR = (ROOT/SHADER).parent


def light_data():
    # Keep the exact approved light curves and 64-cube noise from the standalone study.
    page = (OUT.parent/'index.html').read_text(encoding='utf-8')
    assets = json.loads(page.split('const assets=', 1)[1].split(';', 1)[0])
    data = bytearray(struct.pack('<4sII', b'SIR1', 512, 64))
    for key, count in [('profiles',512), ('cells',64**3)]:
        bgra = bytearray(base64.b64decode(assets[key], validate=True))
        assert len(bgra) == 4*count
        bgra[0::4], bgra[2::4] = bgra[2::4], bgra[0::4]
        data.extend(bgra)
    return bytes(data)


def inputs():
    return {str(f): digest(f) for f in [ROOT/SHARED, ROOT/SHADER, ROOT/LIGHT, SHADER_DIR/'common.hlsli',
            Path(__file__).with_name('sirius_gpu.cpp'), Path(__file__).with_name('sirius_cases.inl'),
            Path(__file__).with_name('native_visibility_stub.inl'), OUT.parent/'index.html',
            OUT.parent/'base.png', OUT.parent/'halo.png', OUT.parent/'motion.png']}


def verify_client():
    if LIGHT_ONLY:
        # A change in the radial light function needs only the include, with the
        # current disc and core passes still present in the installed client.
        current = hashes()
        for name in (SHADER, LIGHT, SHADER.with_name('common.hlsli')):
            assert digest(ROOT/name) == digest(GAME/name), name
        exe = (GAME/CLIENT[0]).read_bytes()
        for token in (b'SHADERS\\sirius_a.hlsl', b'PSCoreMask', b'PSCoreBlur'):
            assert token in exe, token
        return dict(files={str(rel): current[str(rel)] for rel in CLIENT})
    manifest = job.read('client.json')
    assert manifest['sources'] == walker.client_sources(), 'Client sources changed'
    for name, sha in manifest['dependencies'].items():
        assert digest(GAME/'bin'/name) == sha, name
    for name, sha in manifest['files'].items():
        assert digest(job.base.safe(BUILD/name, BUILD)) == sha, name
    exe = (BUILD/CLIENT[0]).read_bytes()
    for token in (b'sirius_A\0', b'SHADERS\\sirius_a.hlsl', b'VOLUMETRIC\\sirius_a.bin', b'PSDisc', b'PSHalo'):
        assert token in exe, token
    pdb = (BUILD/CLIENT[1]).read_bytes()
    rsds = exe.rindex(b'RSDS', 0, exe.lower().rindex(b'freelancer.pdb'))
    assert exe[rsds+4:rsds+20] in pdb
    assert digest(SHADER_DIR/'common.hlsli') == digest(GAME/'DATA_EXTRA/SHADERS/common.hlsli')
    return manifest


def check():
    import numpy as np
    from PIL import Image

    client_files = verify_client()['files']
    if LIGHT_ONLY:
        job.save('before.json', hashes())
    data = light_data()
    asset = job.base.safe(ROOT/LIGHT, ROOT)
    if asset.exists():
        assert asset.read_bytes() == data, 'Lighting source changed'
    else:
        asset.write_bytes(data)
    before = inputs()
    compiler, env = job.base.compiler_env()
    env['INCLUDE'] += ';C:/DXSDK_Jun10/Include'
    fxc = 'C:/Program Files (x86)/Windows Kits/10/bin/10.0.26100.0/x64/fxc.exe'
    with tempfile.TemporaryDirectory(dir=OUT, prefix='gpu_') as folder:
        tmp = job.base.safe(Path(folder), OUT)
        env['TEMP'] = env['TMP'] = folder
        client = ROOT/'src/freelancer/Client'
        source = (client/'star_sphere.cpp').read_text(encoding='utf-8')
        functions = ['float SolarOpticsStrength(', 'float SolarStructuredStrength(',
                     'bool SolarDiscBehindRetainedFog(', 'void DrawBasicSolarBillboard(',
                     'void StarGlowDrawBillboard(', 'int FStarSphere::Load(',
                     'void FStarSphere::DrawBillboard(', 'void FStarSphere::DrawSimple(',
                     'void FStarSphere::DrawFlare(']
        callbacks = '\n'.join(job.function(source, name) for name in functions)
        (tmp/'callbacks.inl').write_text(callbacks, encoding='utf-8')
        job.run('cases_compile', [compiler/'cl.exe', '/nologo', '/EHsc', '/MT', '/O2', '/std:c++17',
                '/utf-8', '/I'+folder, '/I'+str(client), '/TP', Path(__file__).with_name('sirius_cases.inl'),
                '/Fecases.exe'], env, tmp)
        job.run('cases', [tmp/'cases.exe'], env, tmp)
        for entry in ['VSMain','PSDisc','PSCoreMask','PSCoreBlur','PSHalo']:
            model = 'vs_3_0' if entry=='VSMain' else 'ps_3_0'
            job.run(entry, [fxc, '/nologo', '/T', model, '/E', entry, '/O3', '/WX',
                            '/Fo', entry+'.cso', '/Fc', OUT/(entry+'.asm'), ROOT/SHADER], env, tmp)
        job.run('gpu_compile', [compiler/'cl.exe', '/nologo', '/EHsc', '/MT', '/O2', '/std:c++17',
                Path(__file__).with_name('sirius_gpu.cpp'), '/Fecheck.exe', '/link',
                'd3d9.lib', 'user32.lib', 'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'], env, tmp)
        (tmp/'sirius_a.bin').write_bytes(data)
        def preview(name):
            with Image.open(OUT.parent/(name+'.png')) as im:
                return np.asarray(im.convert('RGBA'))[:,:,[2,1,0,3]].copy()
        base = preview('base')
        (tmp/'base.bgra').write_bytes(base.tobytes())
        job.run('gpu', [tmp/'check.exe'], env, tmp)
        for name in ['clear.png','horizon.png','sliver.png','before.png','after.png']:
            (OUT/name).write_bytes((tmp/name).read_bytes())
        def frame(name):
            return np.fromfile(tmp/(name+'.raw'),dtype=np.uint8).reshape(800,1280,4)[:,:,:3]
        disc, halo, depth = frame('disc'), frame('halo'), frame('depth')
        assert disc[400,640].min()==255 and disc[0,0].max()<8
        assert np.array_equal(depth[:400], base[:400,:,:3]), 'Foreground or cockpit leak'
        assert np.array_equal(depth[400:], halo[400:]), 'Background occluded the halo'
        change = np.abs(halo.astype(float)-base[:,:,:3])
        assert change[:400,:640].max()>10 and change[:400,640:].max()>10
        assert change[370:430,610:670].max()==0
        results = {}
        for name in ['halo','motion']:
            # Ignore UI and distant sky. The source and reference are 8-bit screen captures.
            area = np.s_[100:700,340:940,:3]
            error = np.abs(frame(name)[area].astype(float)-preview(name)[area])
            results[name] = dict(mean=float(error.mean()), peak=float(error.max()))
            print(name, results[name])
            assert error.mean()<0.8 and error.max()<=6
        assert np.abs(frame('motion').astype(float)-halo).max()>10
        # Compare the native disc to the approved base on the same radial curves.
        y,x = np.indices((800,1280))
        r = np.hypot(y+0.5-400,x+0.5-640)*(105.1/40/800)
        profiles = np.frombuffer(data,dtype=np.uint8,count=2048,offset=12).reshape(512,4)/255.
        def curve(radius, channel):
            return np.interp(radius*512-0.5,np.arange(512),profiles[:,channel])[:,:,None]
        def tint(start,end,inner,outer):
            f = np.clip((r-start)/(end-start),0,1)[:,:,None]
            f = f*f*(3-2*f)
            return (1-f)*np.array(inner)+f*np.array(outer)
        center = tint(0.10,0.58,[1,1,1],[1,.6,0])
        glow = tint(0,0.95,[1,.9,.7],[.7,.3,0])
        core = np.clip(center*1.44*curve(r/2,2)**3,0,1)
        # Compare the ring to the native radial difference, independent of the
        # smooth approximation used by the shader. Ignore the original dark dip.
        sys.path.insert(0,str(Path(__file__).parent))
        import sirius_preview
        native = base64.b64decode(sirius_preview.halo_profiles('glow2_ring'))
        native_green = np.frombuffer(native,dtype=np.uint8).reshape(512,4)[:,1]/255.
        u = r/2.5
        ring = np.interp(u*512-0.5,np.arange(512),np.maximum(0,native_green-profiles[:,1]))
        colour = np.array([1,.9,.7])-u[:,:,None]*np.array([.3,.6,.7])
        soft = glow*curve(u,1)**2
        expected = 1-(1-core)*(1-soft-colour*ring[:,:,None])
        err = np.abs(disc.astype(float)-expected*255)
        results['disc'] = dict(mean=float(err.mean()), peak=float(err.max()))
        print('disc', results['disc'])
        assert err.mean()<0.8 and err.max()<=5
        delta = disc.astype(float)-(1-(1-core)*(1-soft))*255
        assert np.abs(delta[u<0.685]).max()<1 and np.abs(delta[u>0.934]).max()<1
        peak = int(np.argmax(delta[400,640:,0]))
        print('Ring peak', peak, 'px, BGR', disc[400,640+peak])
        assert abs(peak-0.698*800*100/105.1)<3 and 20<=delta[400,640+peak,0]<=24
        results['ring'] = dict(peak_pixels=peak, blue_gain=float(delta[400,640+peak,0]))
        # Compare with and without the new passes, using identical depth and background.
        original, revised = frame('before'), frame('after')
        outer = r>=0.36
        assert np.array_equal(revised[outer], original[outer])
        assert np.array_equal(frame('clear')[outer], halo[outer])
        dark = np.array([21,12,10])
        assert np.all(frame('blocked')==dark), 'Fully occulted core leaked'
        assert np.all(frame('cockpit')[:400]==dark), 'Bloom painted the cockpit'
        edge = frame('horizon')[399::-1,640].astype(float)-dark
        sliver = frame('sliver')[400,641].astype(float)-dark
        print('Horizon falloff',edge[[0,5,15,50],1], 'sliver', sliver)
        assert edge[0,1]>edge[5,1]>edge[15,1]>edge[50,1]==0
        assert edge[0,1]>90 and edge[15,1]<28
        assert (frame('sliver')[400,681].astype(float)-dark)[1]>15 and sliver.max()<6
        gain = revised.astype(int)-original
        assert gain.max()>80 and gain.min()>=0 and gain[400,640].max()<10
        results['core'] = dict(ship_peak=int(gain.max()), ship_middle=int(gain[400,640].max()),
             outer_unchanged=True, full_eclipse=True, cockpit_protected=True,
             horizon_green=edge[[0,5,15,50],1].tolist())
    assert before == inputs()
    job.save('checks.json', dict(inputs=before, errors=results, depth=True, passed=True,
             files=client_files, game_launched=False))


def hashes():
    return {str(f): digest(GAME/f) if (GAME/f).exists() else None for f in FILES}


def guards():
    names = ['bin/RP9.dll', 'bin/nomad_legacy_engine.ini', 'DATA/SOLAR/stararch.ini',
             'DATA/UNIVERSE/SYSTEMS_MOD/SIGMA42/sig42.ini',
             'DATA_EXTRA/SHADERS/solar_rays.hlsl', 'DATA_EXTRA/SHADERS/solar_corona.hlsl']
    return {name: digest(GAME/name) for name in names}


def install():
    client = verify_client()
    checked = job.read('checks.json')
    assert checked['passed'] and checked['files'] == client['files']
    assert checked['inputs'] == inputs() and (ROOT/LIGHT).read_bytes() == light_data()
    before = job.read('before.json')
    assert before == hashes(), 'Installed files changed after the build'
    protected = guards()
    new, old = {}, {}
    targets = (SHARED,) if LIGHT_ONLY else FILES
    for rel in targets:
        dest = job.base.safe(GAME/rel, GAME)
        source = BUILD/rel if rel in CLIENT else ROOT/rel
        new[rel] = source.read_bytes()
        old[rel] = dest.read_bytes() if dest.exists() else None
        if rel in CLIENT:
            assert hashlib.sha256(new[rel]).hexdigest() == client['files'][str(rel)]
        else:
            assert hashlib.sha256(new[rel]).hexdigest() == checked['inputs'][str(source)]
    expected = before.copy()
    expected.update({str(f): hashlib.sha256(new[f]).hexdigest() for f in targets})

    # Only the dedicated client build directory. Never follow links, or clean changing files.
    pending = []
    build_files = () if LIGHT_ONLY else os.walk(job.base.safe(BUILD, OUT), followlinks=False)
    for directory, dirs, names in build_files:
        for name in dirs:
            job.base.safe(Path(directory)/name, BUILD)
        for name in names:
            path = job.base.safe(Path(directory)/name, BUILD)
            if path.suffix.lower() not in ('.log','.json'):
                info = path.stat()
                pending.append((path, info.st_size, info.st_mtime_ns))

    job.base.idle()
    assert before == hashes()
    written = []
    try:
        # Dependencies first, executable last. Keep the previous bytes only during verification.
        for rel in targets:
            if old[rel] == new[rel]:
                continue
            path = job.base.safe(GAME/rel, GAME)
            if old[rel] is None:
                with path.open('xb') as stream:
                    written.append(rel)
                    stream.write(new[rel])
            else:
                assert path.read_bytes() == old[rel]
                written.append(rel)
                path.write_bytes(new[rel])
            assert digest(path) == expected[str(rel)]
        assert hashes() == expected and guards() == protected
        job.save('installation.json', dict(game=str(GAME), before=before, installed=expected,
                 unchanged=protected, game_launched=False, generated_ini_changed=False,
                 profile='sirius_A', errors=checked['errors']))
    except BaseException:
        for rel in reversed(written):
            path = job.base.safe(GAME/rel, GAME)
            if old[rel] is None:
                path.unlink()
            else:
                path.write_bytes(old[rel])
        assert hashes() == before
        raise
    old.clear()
    new.clear()
    print('Installed and verified', *targets, sep='\n')
    for path, size, stamp in pending:
        safe = job.base.safe(path, BUILD)
        info = safe.stat()
        assert (info.st_size, info.st_mtime_ns) == (size, stamp), path
        safe.unlink()
    assert hashes() == expected
    job.save('cleanup.json', dict(files=len(pending), bytes=sum(t[1] for t in pending)))
    print('Cleaned temporary compiler files', len(pending))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    OUT.mkdir(exist_ok=True, parents=True)
    if sys.argv[1] == 'build':
        assert not LIGHT_ONLY, 'Use check and install for a light-only update'
        build()
    elif sys.argv[1] == 'check':
        check()
    elif sys.argv[1] == 'install':
        install()
    else:
        sys.exit('Expected build, check or install.')
