"""Preserve edited HPs and rig/animation inputs as JSON, without game model copies.

Read-only with respect to CMPs and the game. Raw leaf bytes round-trip exactly;
HP float values are also decoded for inspection. Geometry stays in Blender/JSON.
"""
import argparse
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools'))
from design_archive import atomic_json, digest, safe_path
from generate_station_lods import Node, read_tree, write_tree, child

REGISTRY = ROOT/'assets/design/retained_models.json'
OUT = 'out/ship_design/source_preservation/authoring_controls'


def encode(node):
    data = dict(name=node.name)
    if node.blob is not None:
        data['hex'] = node.blob.hex()
    else:
        data['children'] = [encode(n) for n in node.children]
    return data


def decode(data):
    node = Node(data['name'], bytes.fromhex(data['hex']) if 'hex' in data else None)
    node.children = [decode(n) for n in data.get('children', [])]
    return node


def text(blob):
    return blob.split(b'\0', 1)[0].decode('ascii')


def extract(source):
    header, nodes = read_tree(source.read_bytes())
    cmpnd = child(nodes[0], 'Cmpnd')
    components = {}
    hardpoints = []
    for component in cmpnd.children:
        if component.name.lower() == 'cons':
            continue
        file = text(child(component, 'File name').blob)
        owner = text(child(component, 'Object name').blob)
        components[file] = owner
        part = child(nodes[0], file)
        hp_node = next((n for n in part.children if n.name.lower() == 'hardpoints'), None)
        if hp_node is None:
            continue
        for kind in hp_node.children:
            for hp in kind.children:
                values = {}
                for value in hp.children:
                    if value.blob is not None and value.name.lower() in ('position', 'orientation', 'axis', 'min', 'max'):
                        values[value.name] = list(struct.unpack('<'+'f'*(len(value.blob)//4), value.blob))
                hardpoints.append(dict(owner=owner, source_submodel=file, kind=kind.name,
                                       name=hp.name, values=values, tree=encode(hp)))
    controls = [encode(n) for n in nodes[0].children if n.name.lower() in ('cmpnd', 'animation')]
    result = dict(schema=1, source=dict(path=str(source), sha256=digest(source)),
                  components=components, hardpoints=hardpoints, control_trees=controls,
                  coordinates='Native component-local; use Cmpnd/Cons and animation to transform. Keep semantic owners; remap export-private filenames on new exports.')
    # Exercise JSON and the real UTF serializer/parser, in memory only.
    restored = json.loads(json.dumps(result))
    restored_nodes = [decode(t) for t in restored['control_trees']]
    restored_nodes += [decode(hp['tree']) for hp in restored['hardpoints']]
    _, roundtrip = read_tree(write_tree(header, restored_nodes))
    assert [encode(n) for n in roundtrip] == [encode(n) for n in restored_nodes]
    result['validation'] = dict(hardpoints=len(hardpoints), utf_leaf_roundtrip_exact=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    registry = json.loads(REGISTRY.read_text(encoding='utf8'))
    for model in registry['models']:
        record = model.get('hardpoint_provenance', model['hardpoint_source'])
        source = safe_path(ROOT, record['path'])
        if digest(source) != record['sha256']:
            raise RuntimeError('HP source changed; review user edits first: '+str(source))
        data = extract(source)
        relative = OUT+'/'+model['model']+'.json'
        target = safe_path(ROOT, relative)
        if args.verify:
            assert json.loads(target.read_text(encoding='utf8')) == data, relative
            assert model['hardpoint_source']['sha256'] == digest(target), relative
        else:
            atomic_json(target, data)
            model['hardpoint_provenance'] = record
            model['hardpoint_source'] = dict(path=relative, sha256=digest(target), bytes=target.stat().st_size)
            model['external_release_assets'] = [dict(path=r['source'], sha256=r['sha256'], bytes=r['bytes'])
                                                for r in model.pop('pinned_native_files', [])] or model.get('external_release_assets', [])
            model['notes'] = 'Editable scene plus JSON hardpoints/rig are archived. Successful CMP/SUR/damage outputs are referenced in FL_MOD, not duplicated in this source archive. Preserve later manual HP edits independently of the Blender scene.'
        print(model['model'], data['validation'])
    if not args.verify:
        registry['other_topics'] = 'Keep editable Blender/art/construction inputs; omit compiled game models and their binary backups. Working files and FL_MOD are untouched.'
        atomic_json(REGISTRY, registry)


if __name__ == '__main__':
    main()
