"""Read the M12 scene and the standalone Prometheus design, with no game writes."""
from pathlib import Path
import json

import numpy as np
from scipy.spatial.transform import Rotation

from asf_hq_banks import ref
from style_audit import DATA, mesh, sections
import bake_compound as bake

HERE = Path(__file__).resolve().parent
EXTRA = HERE.parents[1]/'DATA_EXTRA'
OUT = HERE.parents[1]/'out/global_exclusion/shell/asf_prom/generators'
SYSTEM = 'UNIVERSE/SPECIAL/ASF_PROMETHEUS/'


def field(config):
    system = ref.sections(ref.read(DATA/SYSTEM/'asf_prom.ini'))
    nebula, = [v for k,v in system if k == 'nebula']
    zones = {v['nickname'].lower():v for k,v in system if k == 'zone'}
    source = ref.path(DATA,nebula['file'])
    text = ref.read(source)
    parts = dict(ref.sections(text))
    exclusion = parts['exclusion zones']
    pocket = zones[exclusion['exclusion'].lower()]
    assert pocket['shape'].lower() == 'sphere' and float(pocket['size']) == 8000
    assert float(pocket['edge_fraction']) == .2 and float(exclusion['fog_far']) == 15000
    assert parts['fog']['color'] == '90, 0, 70' and float(parts['fog']['distance']) == 3000
    main, = [v for k,v in sections(EXTRA/'VOLUMETRIC/volumetric.ini') if k == 'nebula']
    assert Path(exclusion['zone_shell']).name+', @prom_field' in main['exclusion_shader']
    profile = config[2][source.stem]
    assert profile['style'] == 'tau4' and profile['asteroid_spawn'] == '0'
    assert all(profile[k]=='1' for k in ('enabled','extend_far_plane','replace_object_fog',
                                        'replace_fog_overlay','exclusion_object_fog'))
    wall,medium = [v for kind,v in sections(EXTRA/'FX/vis_effects.ini')
                   if kind == 'exclusionshell' and v.get('system') == ['asf_prom']]
    for layer in (wall,medium):
        assert layer['system'] == ['asf_prom'] and layer['nickname'] == ['prom_field']
        assert float(layer['reference_radius'][0]) == 8000
        assert float(layer['radius'][0]) == 8500 and float(layer['wall'][0].split(',')[0]) == 1500
    assert float(profile['max_march_distance'])+8500 == float(wall['fade'][0].split(',')[0])
    field = zones['zone_m13_asf_prom_mines01']
    centre = np.fromstring(field['pos'],sep=',')
    assert set(np.fromstring(field['size'],sep=',')) == {20000}
    assert np.linalg.norm(centre)-20000 > 8500
    return dict(id=source.stem, basename=source.stem, text=text,
                context=dict(star=None,volumetric=True),zone=zones[nebula['zone'].lower()],pockets=[pocket])


def scene(entries,geometry,emit,models,objects,loadouts,equipment,solars,ships,fx):
    markers = entries(SYSTEM+'asf_prom_dev.ini')
    mission = entries('MISSIONS/M12/m12.ini')
    npc = entries('MISSIONS/M12/npcships.ini')

    def position(name):
        return np.fromstring(markers[name]['pos'][0],sep=',')

    root = objects['asf_prom_01']
    assert root['archetype'] == ['hidden_connect'] and root['loadout'] == ['orderbase_side_fx']
    origin = np.fromstring(root['pos'][0],sep=',')
    rotation = bake.euler(*np.fromstring(root['rotate'][0],sep=','))
    model = solars['hidden_connect']['da_archetype'][0]
    hp = bake.hardpoints(mesh.read_tree((DATA/model).read_bytes())[1][0])
    poses = []
    effects = []
    for line in loadouts['orderbase_side_fx']['equip']:
        item,anchor = line.lower().split(', ')
        effects.append(equipment[item]['particles'][0])
        poses.append(bake.compose((rotation,origin),hp[anchor]))
    assert effects == ['orderbase_out','orderbase_flamer','orderbase_flamer']
    assert all(np.allclose(p,0) for r,p in poses)
    assert np.allclose(poses[0][0][:,1],[-1,0,0])
    assert poses[1][0][0,2] > .999 and poses[2][0][0,2] < -.999
    effects_mod = entries('FX/effects_mod.ini')
    for name in ('dyson_tube_lightning','dyson_lightning'):
        assert effects_mod[name]['vis_effect'] == ['dyson_lightning']
        assert effects_mod[name]['effect_type'] == ['EFT_EQUIP_ATTACHED_INSANELY_LARGE']
    info = entries('FX/effect_types.ini')['eft_equip_attached_insanely_large']
    assert float(info['priority'][0])==.1 and float(info['radius'][0])==100000
    assert all(v['archetype']==['space_industriala'] for v in objects.values()
               if v.get('loadout')==['nomad_tube_tube_connect01'])
    assert len(fx['dyson_tube_lightning'])==12 and len(fx['dyson_lightning'])==60
    generators = []
    for i,first in enumerate(fx['dyson_tube_lightning']):
        group = [first]+fx['dyson_lightning'][5*i:5*i+5]
        assert all(np.allclose(p,first[1]) for r,p in group)
        assert len({tuple(r[:,0].round(4)) for r,p in group})==6
        generators.extend(group)
    centres = [p.round(2).tolist() for r,p in fx['dyson_tube_lightning']]
    assert len({tuple(p) for p in centres})==12
    print('PASS 12 generators, 72 HpTubeFx poses and both VisEffect mappings',flush=True)
    for kind,layer in sections(EXTRA/'FX/vis_effects.ini'):
        if kind == 'viseffect' and layer.get('system') == ['asf_prom']:
            if layer['nickname']==['dyson_lightning']:
                assert layer['owner']==['space_industriala']
                assert layer['suppress']==['true'] and 'shader' not in layer
            else:
                assert layer['inside_wall']==['prom_field']
                assert layer['nickname'][0] in effects and layer['owner']==['hidden_connect']
    # Cross-check the developer's markers with the actual capital group and solar.
    for event,distance in [('prom_inside_battlespace',10000),('prom_enter_battle',6500)]:
        assert list(map(float, mission[event]['cnd_distvec'][0].split(',')[2:])) == [0,0,0,distance]
    station_bytes = len(models)
    fleet = {}

    def add(name,arch,start,q):
        assert np.allclose(start,position(name))
        pose = Rotation.from_quat([*q[1:],q[0]]).as_matrix(),start
        emit(arch,pose)
        verts = np.vstack([v[:,:3] for v,_,_ in geometry(arch)[0]])
        reach = float(np.linalg.norm(verts,axis=1).max())
        end = position(name+'b') if name+'b' in markers else start
        far = max(np.linalg.norm(start),np.linalg.norm(end))
        clearance = 7000 - far - reach
        assert clearance > 0
        fleet[name] = dict(arch=arch,position=start.tolist(),end=end.tolist(),
                           radius=round(reach,2),margin=round(float(clearance),2))

    for line in mission['prom_spawn_caps']['act_spawnship']:
        parts = line.lower().split(',')
        name = parts[0]
        pilot = mission[name]['npc'][0].lower()
        kind = mission[pilot]['npc_ship_arch'][0].lower()
        arch = npc[kind]['ship_archetype'][0].lower()
        assert arch in ships
        add(name,arch,np.array(parts[2:5],float),np.array(parts[5:],float))
    for name in ('logos','logos_shieldgen','logos_control_tower','logos_reactor'):
        info = mission[name]
        assert name in mission['prom_spawn_caps']['act_spawnsolar']
        add(name,info['archetype'][0],np.fromstring(info['position'][0],sep=','),
            np.fromstring(info['orientation'][0],sep=','))
    fleet_bytes = len(models)-station_bytes
    start,near = position('prom_goinsde1'),position('prom_goinsde2')
    direction = (start-near)/np.linalg.norm(start-near)
    mines = position('zone_m13_asf_prom_mines01')
    v = mines-near
    along = v@direction
    exit_point = near+direction*(along-np.sqrt(20000**2-v@v+along**2))
    report = dict(anchors=[r.round(6).tolist() for r,p in poses],fleet=fleet,generators=centres,
                  mine_edge=round(float(np.linalg.norm(mines)-20000),1),
                  route_exit=round(float(np.linalg.norm(exit_point)),1),
                  nav=round(float(np.linalg.norm(near)),1),station_triangles=station_bytes//48)
    print('M12',len(fleet),'hulls and targets. Min turn clearance',min(x['margin'] for x in fleet.values()),flush=True)
    (OUT/'scene.json').write_text(json.dumps(report,indent=2))
    emit('rh_elite',(bake.euler(0,180,0),np.zeros(3)))
    header = b''.join(np.r_[r.flatten(),p].astype('<f4').tobytes() for r,p in poses)
    header += np.r_[near,direction,position('logos')].astype('<f4').tobytes()
    header += b''.join(np.r_[r.flatten(),p].astype('<f4').tobytes() for r,p in generators)
    return header + station_bytes.to_bytes(4,'little') + fleet_bytes.to_bytes(4,'little') + models


def gallery():
    html = (HERE/'prometheus/index.html').read_text(encoding='utf-8')
    for clip in ('approach.mp4','generators.mp4'):
        if not (OUT/clip).is_file():
            html = '\n'.join(line for line in html.splitlines() if f'href="{clip}"' not in line)
    (OUT/'index.html').write_text(html,encoding='utf-8')
