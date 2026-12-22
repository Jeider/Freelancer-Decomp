"""Survey installed asteroid libraries and extract selected MIPS verbatim."""
import hashlib
import json
import struct

from layered_1a import BASE, DATA, native

SOLAR = DATA/'SOLAR'
OUT = BASE/'15_materials'
# First row is drawn from the actual library of Space Arch Chunk 1A.
SAMPLES = [
    ('ASTEROIDS_MOD/KU_TGK/ast_ku_tgk.mat', [
        'rock3c.tga','rock_dark.tga','asteroid_rock_01.tga','rock_detail.tga2','rock_detail.tga']),
    ('ASTEROIDS_MOD/CO_CUR/ast_co_cur.mat', ['mat_ccur_a.tga','mat_ccur_b.tga','cur_detail_ast']),
    ('ASTEROIDS_MOD/LI_CAL/ast_li_cal.mat', ['mat_lcal_a.tga','mat_lcal_b.tga']),
    ('ASTEROIDS_MOD/OM15/ast_om15.mat', ['mat_o15_a.tga','mat_o15_d.tga']),
    ('ASTEROIDS_MOD/TAU37/ast_tau37.mat', ['mat_t37_d.tga','tau_detail.tga']),
    ('ast_badlands.mat', ['bad_obsidian.tga']),
    ('ASTEROIDS_MOD/TAU29/ast_tau29.mat', ['mat_t29_a.tga','mat_t29_a.tga2','mat_t29_a.tga3','mat_t29_b']),
    ('ast_rock.mat', ['detailmap_crater_mid.tga']),
]


def main():
    raw = OUT/'mips'
    raw.mkdir(exist_ok=True, parents=True)
    paths = sorted([*SOLAR.glob('ast*.mat'), *(SOLAR/'ASTEROIDS_MOD').rglob('*.mat'),
                    SOLAR/'solar_mat_misc01.mat', SOLAR/'solar_mat_misc02.mat'])
    catalog = []
    selected = {}
    for path in paths:
        body = path.read_bytes()
        _, roots = native.mesh.read_tree(body)
        library = path.relative_to(SOLAR).as_posix()
        for key,node in native.mesh.walk(roots):
            parts = key.lower().split('/')
            if parts[-1] != 'mips' or not node.blob.startswith(b'DDS '):
                continue
            name = parts[-2]
            height,width = struct.unpack_from('<2I',node.blob,12)
            checksum = hashlib.sha256(node.blob).hexdigest()
            item = dict(path=str(path),name=name,sha256=checksum,width=width,height=height)
            catalog.append(item)
            if name in dict(SAMPLES).get(library, []):
                filename = name+'.dds'
                file = raw/filename
                if file.exists():
                    assert hashlib.sha256(file.read_bytes()).hexdigest() == checksum
                else:
                    file.write_bytes(node.blob)
                selected[name] = dict(file=filename, **item)
    tiles = [selected[name] for library, names in SAMPLES for name in names]
    data = dict(libraries=[str(p) for p in paths], samples=tiles, catalog=catalog)
    (OUT/'sources.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
    print(len(paths), 'libraries,',len(catalog),'MIPS,',len({t['sha256'] for t in tiles}),'unique samples')
    for i,t in enumerate(tiles):
        print(i, t['name'], t['width'], t['height'], t['sha256'][:9])


if __name__ == '__main__':
    main()

