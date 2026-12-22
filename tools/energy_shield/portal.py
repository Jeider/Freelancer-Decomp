"""Exercise the surface renderer on the actual ASF hardpoints outside the game."""
from pathlib import Path
import argparse
import functools
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / 'out/global_exclusion/shell/asf_hq/hardpoints'
sys.path.insert(0, str(ROOT/'tools/nebula_control'))
sys.path.insert(0, str(ROOT/'tools/procedural_ships'))
from build_asf_hq import compiler_env
from style_audit import DATA, load, mesh, sections
import bake_compound as bake


def check_field():
    system = list(sections(DATA/'UNIVERSE/SPECIAL/ASF_HQ/asf_hq.ini'))
    field, = [v for k,v in system if k == 'nebula']
    assert field.get('volumetric',['true'])[0] not in ('false','0')
    source = DATA/field['file'][0]
    nebula = dict(sections(source))
    shell = nebula['exclusion zones']
    zone, = [v for k,v in system if k == 'zone' and v['nickname'] == shell['exclusion']]
    radius = float(zone['size'][0])
    edge = radius*float(zone['edge_fraction'][0])
    assert zone['shape'] == ['SPHERE'] and radius == 9000 and edge == 1800
    assert float(shell['max_alpha'][0]) == .5 and float(shell['shell_scalar'][0]) == 1
    assert 'shell_shader' not in shell
    extra = ROOT/'DATA_EXTRA'
    profiles = list(sections(extra/'VOLUMETRIC/volumetric.ini'))
    main, = [v for k,v in profiles if k == 'nebula']
    mesh_name = Path(shell['zone_shell'][0]).name
    assert mesh_name + ', @order_field' in main['exclusion_shader']
    assert main['render_in_exclusion'] == ['1']
    currents, = [v for k,v in profiles if k == 'nebulastyle' and v['name'] == ['asf_currents']]
    assert currents['bank_clouds'] == ['1'] and float(currents['drift_scale'][0]) > 0
    assert float(currents['bank_vortex'][0].split(',')[0]) > radius
    for path in (source,source.with_name('m8_asf_hq_nebula.ini')):
        field = dict(sections(path))
        assert 'style' not in field.get('volumetric',{})
        profile, = [v for k,v in profiles if k == 'nebulaoverride' and v['file'] == [path.stem]]
        for key in ('enabled','extend_far_plane','replace_object_fog','replace_fog_overlay','exclusion_object_fog'):
            assert profile[key] == ['1']
        assert profile['style'] == ['asf_currents']
        assert profile['asteroid_spawn'] == profile['real_background'] == ['0']
        assert float(profile['max_march_distance'][0]) >= 2*radius + float(field['fog']['distance'][0])
        for key in ('cloud_colour_a','cloud_colour_b','fog_colour'):
            assert key not in profile and key not in currents
        print(path.stem, profile['style'], field['fog']['color'], field['clouds']['puff_colora'], field['clouds']['puff_colorb'])

    # Where the old centre test would reject a particle on a radial approach.
    outer = float(nebula['fog']['distance'][0])
    delta = float(shell['fog_far'][0]) - outer
    cutoff = (outer*edge + delta*radius)/(edge + delta)
    streams = {}
    for kind, values in sections(extra/'FX/vis_effects.ini'):
        if values.get('system') != ['asf_hq']:
            continue
        if kind == 'viseffect':
            assert values['inside_wall'] == ['order_field']
            if values['shader'] == ['cloud_funnel.hlsl']:
                streams[values['nickname'][0]] = values
        elif kind == 'exclusionshell':
            assert values['nickname'] == ['order_field'] and float(values['reference_radius'][0]) == radius
            if values['shader'] == ['energy_wall.hlsl']:
                outer_radius = float(values['radius'][0])
                inner_radius = outer_radius - float(values['wall'][0].split(',')[0])
                assert inner_radius == radius and outer_radius == radius + 2400
                assert values['volume_boundary']==['true']
                limit = outer_radius + float(profile['max_march_distance'][0])
                assert list(map(float,values['fade'][0].split(',')[:2])) == [limit,limit]
                print('Energy wall',inner_radius,outer_radius)
            if values['shader'] == ['energy_medium.hlsl']:
                assert float(values['radius'][0]) == radius + 2400
                assert float(values['wall'][0].split(',')[0]) == 2400
                assert list(map(float,values['fade'][0].split(',')[:2])) == [radius,radius+2400]
    jet = streams['orderbase_flamer']
    assert jet['axis'] == ['z'] and 'mirror' not in jet
    blend = float(jet['edge'][0].split(',')[0])
    assert [float(p.split(',')[0]) for p in jet['point'][:2]] == [-blend, blend]
    assert all(float(p.split(',')[1])>0 for p in jet['point'])
    print(f'PASS ASF HQ, {mesh_name}, volume fog, native mine reach, old centre cutoff {cutoff:.1f} m',flush=True)


def scene(prom=False):
    def entries(path):
        return {v['nickname'][0].lower(): v for _,v in sections(DATA/path) if 'nickname' in v}

    system = 'ASF_PROMETHEUS/asf_prom.ini' if prom else 'ASF_HQ/asf_hq.ini'
    objects = entries('UNIVERSE/SPECIAL/'+system)
    solars = entries('SOLAR/solararch.ini')
    equipment = entries('EQUIPMENT/select_equip.ini')
    loadouts = entries('SOLAR/loadouts.ini')
    ships = entries('SHIPS/shiparch.ini')
    models = bytearray()
    fx = {}

    @functools.cache
    def geometry(name):
        info = equipment.get(name) or solars.get(name) or ships[name]
        path = info['da_archetype'][0]
        groups, mats, stats = load(dict(model=path, materials=info.get('material_library', [])))
        root = mesh.read_tree((DATA/path).read_bytes())[1][0]
        if name == 'orderbase_attach_root':
            root = bake.one(root, 'asf_hq_shell.3db')
        pieces = []
        for g in groups:
            data = g['corners'].reshape(-1,8)
            mat = mats[g['material']]
            im = mat['image']
            if im:
                uv = ((data[:,6:8] % 1)*im.size).astype(int)
                rgb = np.asarray(im)[uv[:,1],uv[:,0],:3]*mat['colour']
            else:
                rgb = np.array([139,153,163])
            pieces.append((data,rgb,'Et' in mat['kind']))
        return pieces, bake.hardpoints(root)

    def emit(name, pose):
        rot, origin = pose
        pieces, hp = geometry(name)
        for data, rgb, lit in pieces:
            v = np.empty(len(data), dtype=[('xyz','<f4',3),('bgra','u1',4)])
            v['xyz'] = data[:,:3] @ rot.T + origin
            normals = data[:,3:6] @ rot.T
            key = np.maximum(0,normals @ [.57,.64,.51])
            fill = np.maximum(0,normals @ [-.6,.33,-.72])
            if prom:
                light = [.32,.17,.34] + np.outer(key,[1.38,.50,1.30]) + np.outer(fill,[.95,.20,.36])
            else:
                light = [.20,.25,.4] + np.outer(key,[1.15,1.32,1.68]) + np.outer(fill,[.39,.51,.66])
            if lit:
                light += [1.1,1.2,1.35]
            v['bgra'][:,:3] = np.clip(rgb*light,0,255)[:,::-1]
            v['bgra'][:,3] = 255
            models.extend(v.tobytes())
        return hp

    for nick, obj in objects.items():
        if prom:
            if nick == 'asf_prom_01' or nick.startswith('asf_prom_01_col_'):
                continue
            if obj.get('parent') != ['asf_prom_01']:
                continue
        elif obj.get('parent') != ['m13_asf_hq_01']:
            continue
        pose = (bake.euler(*np.fromstring(obj['rotate'][0],sep=',')),np.fromstring(obj['pos'][0],sep=','))
        hp = emit(obj['archetype'][0].lower(),pose)
        if 'loadout' not in obj:
            continue
        anchors = {key:bake.compose(pose,value) for key,value in hp.items()}
        for item in loadouts[obj['loadout'][0]]['equip']:
            name, anchor = item.lower().split(', ')
            world = anchors[anchor]
            if 'particles' in equipment[name]:
                fx.setdefault(equipment[name]['particles'][0],[]).append(world)
                continue
            child_hp = equipment[name]['hp_child'][0].lower()
            attach = geometry(name)[1][child_hp]
            child_pose = bake.compose(world,bake.inverse(attach))
            child = emit(name,child_pose)
            if prom and name in ('attached_connector','attached_dyson_generator'):
                for key,value in child.items():
                    if key.startswith('hptube'):
                        anchors[key] = bake.compose(child_pose,value)
    if prom:
        import prometheus
        return prometheus.scene(entries, geometry, emit, models, objects, loadouts, equipment, solars, ships, fx)
    poses = fx['orderbase_shield'] + fx['orderbase_out'] + fx['orderbase_flamer']
    assert len(poses) == 4 and np.allclose(poses[2][0][:,2],-poses[3][0][:,2])
    assert np.allclose(poses[2][0][:,2],-poses[0][0][:,1])
    for rotation, position in poses[1:]:
        assert np.allclose(position,poses[0][1])
    station_bytes = len(models)

    # M12 uses the developer's ASF HQ positions. Compare them with the
    # actual spawns and bound the whole hull even if the ship turns.
    markers = entries('UNIVERSE/SPECIAL/ASF_HQ/asf_hq_dev.ini')
    mission = entries('MISSIONS/M12/m12.ini')
    npc = entries('MISSIONS/M12/npcships.ini')
    def position(name):
        return np.fromstring(markers[name]['pos'][0],sep=',')

    trigger = mission['tobush_exit_mines']['cnd_distvec'][0].split(',')
    assert list(map(float,trigger[2:])) == [0,0,0,9000]
    spawns = {}
    for event in ('assault_spawn_bship','assault_spawn_ships'):
        for line in mission[event]['act_spawnship']:
            parts = line.split(',')
            spawns[parts[0]] = list(map(float,parts[2:]))
    centre = position('ku_assault1')
    ships['ku_destroyer'] = next(v for k,v in sections(DATA/'SHIPS/shiparch.ini')
                                 if k == 'ship' and v['nickname'] == ['ku_destroyer'])
    for name in ('ku_assault1','ku_assault2','ku_assault3',
                 'ku_cr_assault1','ku_cr_assault2','ku_cr_assault3','ku_cr_assault4'):
        start = position(name)
        assert spawns[name] == [*start,1,0,0,0]
        pilot = mission[name]['npc'][0]
        arch = mission[pilot]['npc_ship_arch'][0]
        model = npc[arch]['ship_archetype'][0]
        points = np.vstack([v[:,:3] for v,_,_ in geometry(model)[0]])
        reach = np.linalg.norm(points,axis=1).max()
        if name.startswith('ku_assault'):
            end = position(name+'_target1')
            goto = mission['ol_ka'+name[-1]+'_target1']['gotovec'][0].split(',')
            assert list(map(float,goto[1:4])) == list(end)
            assert np.linalg.norm(end) < np.linalg.norm(start)
        clearance = 9000 - np.linalg.norm(start) - reach
        assert clearance > 1000
        print(f'M12 {name}: turning clearance {clearance:.1f} m',flush=True)
        emit(model,(np.eye(3),start))
    fleet_bytes = len(models) - station_bytes
    emit('rh_elite',(bake.euler(0,180,0),np.zeros(3)))
    header = b''.join(np.r_[r.flatten(),p].astype('<f4').tobytes() for r,p in poses)
    header += np.r_[centre,position('player_assault_demo')].astype('<f4').tobytes()
    return header + station_bytes.to_bytes(4,'little') + fleet_bytes.to_bytes(4,'little') + models


def record(exe, geometry, shot, seconds):
    fps = 60
    frames = seconds * fps
    print(f'Rendering {shot}, {frames} frames',flush=True)
    encoded = exe.parent / (shot + '.mp4')
    with geometry.open('rb') as model, subprocess.Popen(
            [exe,OUT,shot,str(frames),str(fps)],cwd=ROOT,stdin=model,stdout=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW) as renderer:
        try:
            subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-f','rawvideo','-s','1440x900',
                            '-pix_fmt','bgra','-framerate',str(fps),'-i','pipe:0','-an',
                            '-vf','scale=out_color_matrix=bt709,format=yuv420p','-colorspace','bt709',
                            '-color_primaries','bt709','-color_trc','bt709',
                            '-c:v','libx264','-preset','fast','-crf','15','-g',str(fps),
                            '-movflags','+faststart',encoded],stdin=renderer.stdout,check=True)
        finally:
            renderer.stdout.close()
        if renderer.wait():
            raise RuntimeError(f'{shot} render failed with code {renderer.returncode}')
    count = subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-count_frames',
                                     '-show_entries','stream=nb_read_frames','-of','csv=p=0',encoded])
    assert int(count) == frames
    if shot == 'outbound':
        # A patch on the fighter's aft hull during the fast retreat. A
        # world-locked caustic used to jump by 25 grey levels per frame.
        patch = subprocess.check_output(['ffmpeg','-loglevel','error','-i',encoded,'-frames:v','150',
                                         '-vf','crop=64:58:718:645','-pix_fmt','gray','-f','rawvideo','-'])
        light = np.frombuffer(patch,'u1').reshape(150,58,64).mean(axis=(1,2))
        jitter = np.percentile(abs(np.diff(light)),95)
        print(f'Hull brightness change p95 {jitter:.2f} levels/frame',flush=True)
        assert jitter < 6
    # The private build directory has its own Windows access list. Publish
    # with the same inherited permissions as the stills in the gallery.
    ready = OUT/(shot+'.ready.mp4')
    shutil.copyfile(encoded,ready)
    ready.replace(OUT/encoded.name)
    print(f'PASS {shot}: decoded {frames} frames at {fps} fps',flush=True)


def gallery():
    if shutil.which('ffmpeg'):
        subprocess.run(['ffmpeg','-v','error','-y','-i','convergence.png','-i','diffuse.png','-i','core.png',
                        '-filter_complex','[0:v]crop=530:480[a];[1:v]crop=530:480[b];[2:v]crop=530:480[c];'
                        '[a][b][c]hstack=inputs=3','-frames:v','1','compare.png'],cwd=OUT,check=True)
    html = (HERE/'portal.html').read_text(encoding='utf-8')
    lines = []
    for line in html.splitlines():
        if 'data-info=' in line and 'href="' in line:
            path = line.split('href="',1)[1].split('"',1)[0]
            if not (OUT/path).is_file():
                continue
        lines.append(line)
    (OUT/'index.html').write_text('\n'.join(lines)+'\n',encoding='utf-8')


def field_constants(work,src,prom=False,timing=False):
    from asf_hq_banks import fields, crow, ref, rheinland, CONFIG
    for part in ('inputs','textures','cache'):
        (work/part).mkdir()
    ref.OUT=work
    config = crow.profile(ROOT/CONFIG)
    if prom:
        import prometheus
        case = prometheus.field(config)
    else:
        case = next(fields())
    ref.constants(case,*config,{})
    if prom:
        assert case['style']=='tau4' and case['settings']['bank_clouds']=='1'
    settings=case['settings']
    size = (2560,1440) if timing else (1440,900)
    frame=rheinland.view(crow.volume_constants(work,case,3,size),case,np.array([0.,0.,-12000.]))
    key=np.fromstring(settings['key_light_dir'],sep=',')
    key/=np.linalg.norm(key)
    frame[25,:3]=key
    frame[27,:3]=key*[1,1+frame[12,3],1]
    fog = dict(ref.sections(case['text']))['exclusion zones']
    frame[45,3]=float(settings['exclusion_density_scale'])*3000/float(fog['fog_far'])-1
    frame[53,3]=float(case['pockets'][0]['size'])*1.001+1
    frame[78,1]=.954/frame[36,1]
    speed=float(settings['drift_scale'])
    prod=(src/'nebula_volume.cpp').read_text(encoding='utf-8-sig')
    start=prod.index('float NebulaVolume::ExteriorWallVisibility(')
    end=prod.index('void NebulaVolume::NoteOpaqueSphere(',start)
    (work/'portal_wall.inl').write_text(prod[start:end])
    noise=prod[prod.index('    unsigned int Hash(unsigned int X)'):prod.index('    // Coverage (the fraction')]
    (work/'portal_noise.inl').write_text('const unsigned long kNoiseSize=64;\n'
        'float Clamp(float x,float a,float b){return std::max(a,std::min(b,x));}\n'+noise+
        prod[prod.index('    const double kDriftDir'):prod.index(';',prod.index('    const double kDriftMul'))+1])
    assert frame[103,3]==0 and frame.shape==(140,4)
    return frame.astype('<f4').tobytes()+np.float32(speed).tobytes()


def main():
    global OUT
    clips = {'currents':16, 'crossing':12, 'assault':10, 'orbit':12, 'outbound':20, 'hull':10, 'entry':20, 'core':12, 'station':20, 'envelope':12, 'funnels':12, 'liquid':15}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prometheus', action='store_true', help='preview the Prometheus system')
    parser.add_argument('--timing',action='store_true',help='time GPU passes at 2560x1440 without readback')
    parser.add_argument('--lighting', action='store_true', help='check hull lighting or compare on/off GPU times with --timing')
    parser.add_argument('--exclusion', action='store_true', help='compare all exclusion passes on/off with --timing')
    parser.add_argument('--distance-lod', action='store_true', help='compare distance LOD with full detail at the same time and position')
    parser.add_argument('--flow', action='store_true', help='check continuous streams and near-core visibility')
    prom_clips = {'generators':10,'approach':16}
    parser.add_argument('--video', nargs='*', choices=[*clips,*prom_clips], help='record all or selected shots')
    args = parser.parse_args()
    if args.exclusion and (not args.timing or args.lighting):
        parser.error('use --exclusion with --timing alone or with --prometheus')
    if args.distance_lod and (not args.timing or args.lighting or args.exclusion):
        parser.error('use --distance-lod with --timing alone or with --prometheus')
    if args.flow and (args.timing or args.lighting or args.video is not None):
        parser.error('run flow checks separately')
    if args.lighting and args.video is not None:
        parser.error('run lighting checks separately from video')
    if args.timing and args.video is not None:
        parser.error('run GPU timings separately from video')
    if args.prometheus:
        import prometheus
        OUT = prometheus.OUT
        clips = prom_clips
        if args.video and set(args.video)-clips.keys():
            parser.error('use --prometheus --video for the Prometheus approach')
    else:
        if args.video and set(args.video).intersection(prom_clips):
            parser.error('approach and generators require --prometheus')
        check_field()
    if args.distance_lod:
        OUT = OUT.parent/'timing/distance_lod'
        if args.prometheus:
            prometheus.OUT = OUT
    elif args.exclusion:
        OUT = OUT.parent/'timing/exclusion'
    elif args.timing and args.lighting:
        OUT = OUT.parent/'timing/hull_light'
    elif args.timing:
        OUT = OUT.parent/'timing'
    elif args.lighting:
        OUT = OUT.parent/'lighting/mist'
    if args.flow:
        OUT = OUT.parent/'flow'
        if args.prometheus:
            prometheus.OUT = OUT
    OUT.mkdir(exist_ok=True,parents=True)
    src = ROOT/'src/freelancer/Client'
    code = (src/'effect_surface.cpp').read_text(encoding='utf-8')
    compiler, env = compiler_env()
    sdk = Path('C:/DXSDK_Jun10')
    env['INCLUDE'] += ';' + str(sdk/'Include')
    env['LIB'] += ';' + str(sdk/'Lib/x86')
    with tempfile.TemporaryDirectory(dir=OUT) as work:
        work = Path(work)
        field=field_constants(work,src,args.prometheus,args.timing)
        (work/'surface.inl').write_text(code[code.index('struct FEffectSurface'):code.rindex('#endif')])
        particles = (src/'particle_effect.cpp').read_text(encoding='utf-8-sig')
        shell = (src/'nebula_shell.inl').read_text(encoding='utf-8-sig')
        volume = (src/'nebula_volume.cpp').read_text(encoding='utf-8-sig')
        # Replay the production visibility test after the volume pass clears GEntryCount.
        assert 'GEntryCount = 0;' in volume[volume.index('void NebulaVolume::Draw(ICamera*'):]
        (work/'portal_controller.inl').write_text(
            'namespace NebulaShell {\n' +
            shell[shell.index('    bool FindEnclosingShell('):shell.index('    void Draw(FNebulaEffect')] +
            '}\nnamespace NebulaVolume {\n' +
            volume[volume.index('    FVolumeEntry* FindEntry('):volume.index('    // The volume draws the nebula at full strength')] +
            '}\n' + volume[volume.index('bool NebulaVolume::ReplacesObjectFog('):volume.index('bool NebulaVolume::UsesVolumeForObjectSurfaces(')] +
            particles[particles.index('unsigned char FParticleEffect::UpdateVisibility('):particles.index('unsigned char ParticleEffectUpdateVisibility(')])
        fade = (src/'nebula_object_fade.inl').read_text(encoding='utf-8')
        (work/'portal_fade.inl').write_text(fade[fade.index('void SetObjectFadeRange()'):fade.index('void ShutdownObjectFade()')])
        exe = work/'portal.exe'
        runtime = os.environ.copy()
        options = ['/DPROMETHEUS'] if args.prometheus else []
        if args.exclusion:
            profile = (ROOT/'DATA_EXTRA/FX/vis_effects.ini').read_text(encoding='utf-8')
            key = 'volume_boundary = true\n'
            assert profile.count(key) == 2 and 'benchmark_skip_exclusion' not in profile
            test = work/'vis_effects.ini'
            test.write_text(profile.replace(key, key+'benchmark_skip_exclusion = true\n'), encoding='utf-8')
            runtime['PORTAL_TEST_PROFILE'] = str(test)
            options.append('/DPORTAL_EXCLUSION')
        if args.timing:
            options.append('/DPORTAL_TIMING')
        if args.distance_lod:
            options.append('/DPORTAL_DISTANCE_LOD')
        if args.lighting:
            options.append('/DPORTAL_LIGHTING')
        if args.flow:
            options.append('/DPORTAL_FLOW')
        result = subprocess.run([compiler/'cl.exe','/nologo','/std:c++17','/O2','/EHsc','/MT',*options,'/I'+str(work),
                        '/I'+str(src),HERE/'portal.cpp','/link','d3d9.lib','d3dx9.lib','user32.lib'],
                       env=env,cwd=work,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            print(result.stdout.decode('mbcs','ignore'),flush=True)
            result.check_returncode()
        models = field+scene(args.prometheus)
        subprocess.run([exe,OUT],cwd=ROOT,env=runtime,input=models,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        if args.video is not None:
            geometry = work/'scene.bin'
            geometry.write_bytes(models)
            for shot in args.video or clips:
                record(exe, geometry, shot, clips[shot])
    if args.timing or args.lighting or args.flow:
        return
    if args.prometheus:
        prometheus.gallery()
    else:
        gallery()


if __name__ == '__main__':
    main()
