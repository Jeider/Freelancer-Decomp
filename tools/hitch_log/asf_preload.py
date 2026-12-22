"""Build offline preload hints from M12 and measure observed synchronous loads."""
from collections import Counter, defaultdict
from pathlib import Path
import csv
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from audit_station_components import DATA, sections, val

OUT = ROOT / 'out/global_exclusion/shell/asf_hq/timing/runtime'
LOGS = Path(os.environ['LOCALAPPDATA']) / 'Freelancer-Decomp/Diagnostics'
SYSTEMS = {'asf_hq': 'ASF_HQ/asf_hq.ini', 'asf_prom': 'ASF_PROMETHEUS/asf_prom.ini'}
M12 = DATA / 'MISSIONS/M12'


def by_name(items, kind):
    result = {}
    for item in items:
        if item['section'] == kind:
            name = val(item, 'nickname').lower()
            # M12 repeats the same delay trigger for several activators.
            if name in result and result[name] == item:
                continue
            assert name and name not in result, (kind, name)
            result[name] = item
    return result


def argument(text, index=0):
    return text.split(',')[index].strip().lower()


def hints():
    mission = sections(M12 / 'm12.ini')
    ships = by_name(mission, 'msnship')
    pilots = by_name(mission, 'npc')
    archetypes = by_name(sections(M12 / 'npcships.ini'), 'npcshiparch')
    solars = by_name(mission, 'msnsolar')
    triggers = {}
    definitions = defaultdict(list)
    for item in mission:
        if item['section'] != 'trigger':
            continue
        name = val(item, 'nickname').lower()
        if any(triggers[k] == item for k in definitions[name]):
            continue
        key = name if not definitions[name] else name + '#' + str(len(definitions[name])+1)
        definitions[name].append(key)
        triggers[key] = item
    effects = sections(ROOT / 'DATA_EXTRA/FX/vis_effects.ini')
    groups = {}
    for name, trigger in triggers.items():
        fields = trigger['values']
        group = {'activate': [argument(x) for x in fields.get('act_acttrig', [])]}
        fleet = Counter()
        for line in fields.get('act_spawnship', []):
            ship = ships[argument(line)]
            npc = pilots[val(ship, 'npc').lower()]
            template = val(npc, 'npc_ship_arch').lower()
            # A global NPCShipArch may be supplied outside this mission's table.
            if template not in archetypes:
                group.setdefault('external_npc_ship_arch', []).append(template)
                continue
            arch = archetypes[template]
            fleet[val(arch, 'ship_archetype'), val(ship, 'loadout') or val(arch, 'loadout')] += 1
        if fleet:
            group['ships'] = [dict(ship=k[0], loadout=k[1], spawns=n) for k,n in fleet.items()]
        for line in fields.get('act_spawnsolar', []):
            obj = solars[argument(line)]
            group.setdefault('solars', []).append(dict(solar=val(obj, 'archetype'), loadout=val(obj, 'loadout')))
        for line in fields.get('act_ethercomm', []):
            group.setdefault('voice', []).append([argument(line), argument(line, 3)])
        if 'act_playsound' in fields:
            group['snd'] = [argument(x) for x in fields['act_playsound']]
        groups[name] = group

    systems = {}
    for system, file in SYSTEMS.items():
        blocks = sections(DATA / 'UNIVERSE/SPECIAL' / file)
        objects = [b for b in blocks if b['section'] == 'object']
        assert objects
        entry = [n for n,t in triggers.items() if val(t, 'cnd_systementer').lower() == system]
        assert entry
        # Reachability is an upper bound. Never walk into another system.
        reached = set()
        todo = entry.copy()
        while todo:
            name = todo.pop()
            if name in reached or name not in triggers:
                continue
            dest = val(triggers[name], 'cnd_systementer').lower()
            if dest and dest != system:
                continue
            reached.add(name)
            for target in groups[name]['activate']:
                todo.extend(definitions.get(target, []))
        shaders = set()
        for item in effects:
            if val(item, 'system').lower() != system or val(item, 'enabled').lower() == 'false':
                continue
            if val(item, 'shader'):
                shaders.add((val(item, 'shader'), 'PSMain'))
                if float(val(item, 'wall_resolution', '1')) < 1:
                    shaders.add((val(item, 'shader'), 'PSOpen'))
            if val(item, 'interior_shader'):
                shaders.add((val(item, 'interior_shader'), 'PSMain'))
        systems[system] = dict(objects=len(objects),
            encounter_lines=sum(len(b['values'].get('encounter', [])) for b in blocks),
            preload_blocks=sum(b['section']=='archetype' for b in blocks),
            entry=entry, possible_triggers=sorted(reached), effect_pixels=sorted(shaders))
        print(system, len(objects), 'objects,', len(reached), 'reachable triggers,', len(shaders), 'effect PS')
    return dict(schema=1, mission='m12', systems=systems, triggers=groups,
                ambiguous={k:v for k,v in definitions.items() if len(v)>1})


def observe(log, messages):
    stages = defaultdict(list)
    with log.open(encoding='utf8', errors='replace', newline='') as stream:
        for row in csv.DictReader(stream):
            if row['category'] in ('sound_load', 'sound_decode', 'shader', 'texture', 'model_load',
                                   'preload', 'voice_acquire', 'diagnostic'):
                stages[row['category']].append(row)
    decode = defaultdict(list)
    for row in stages['sound_decode']:
        decode[row['thread'],row['frame']].append(row)
    sounds = defaultdict(list)
    for row in stages['sound_load']:
        start, end = float(row['start_ms']), float(row['end_ms'])
        nested = [float(d['duration_ms']) for d in decode[row['thread'],row['frame']]
                  if float(d['start_ms']) >= start and float(d['end_ms']) <= end]
        sounds[row['resource'].lower()].append((float(row['duration_ms']), sum(nested), int(row['frame'])))
    ranked = []
    for path, loads in sounds.items():
        duration, decoded, frame = max(loads)
        ranked.append(dict(path=path, events=len(loads), total_ms=round(sum(x[0] for x in loads),3),
                           peak_ms=duration, peak_decode_ms=round(decoded,3), peak_frame=frame))
    ranked.sort(key=lambda x: -x['total_ms'])
    voices = [r for r in stages['voice_acquire'] if Path(r['resource']).stem.lower() in messages]
    categories = {}
    for key in ('shader','texture','model_load','voice_acquire','sound_load','sound_decode'):
        rows = stages[key]
        if not rows:
            categories[key] = dict(events=0)
            continue
        peak = max(rows, key=lambda x:float(x['duration_ms']))
        categories[key] = dict(events=len(rows), peak_ms=float(peak['duration_ms']), resource=peak['resource'])
    print(log.name, len(voices), 'M12 voice events matched,', len(ranked), 'sound paths')
    print(ranked[:2])
    return dict(categories=categories, matched_m12_voice_events=len(voices), sounds=ranked,
                preload=stages['preload'], diagnostics=stages['diagnostic'])


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    data = hints()
    messages = {msg for group in data['triggers'].values() for _,msg in group.get('voice',[])}
    print(len(messages), 'distinct EtherComm messages')
    logs = ['hitches_20261222_034445_23808_0.csv','hitches_20261222_035618_25948_0.csv']
    observed = {name: observe(LOGS / name, messages) for name in logs}
    for name, report in [('m12_preload_hints', data), ('asset_stalls', observed)]:
        (OUT / (name + '.json')).write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
