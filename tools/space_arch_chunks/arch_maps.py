"""Compress diffuse-only bakes and check all BC1 mip payloads."""
import json
from pathlib import Path
import struct
import subprocess
from ku_tgk_1a import safe,sha

OUT = Path(__file__).resolve().parents[2]/'out/space_arch_chunks/series/sill'


def compress():
    meta = json.loads((OUT/'sources.json').read_text())
    textures = {}
    for key in meta['counts']:
        directory = safe(OUT/key)
        report = json.loads((directory/'pages.json').read_text())
        assert report['geometry']==meta['beds']
        size = report['size']
        for name,page in report['pages'].items():
            png = safe(directory/(name+'.png'))
            dds = safe(directory/(name+'_upload.dds'))
            assert sha(png.read_bytes())==page['sha256'] and not page['overlaps']
            subprocess.run([safe(OUT.parent/'stone_bc1.exe'),png,dds],check=True)
            data = dds.read_bytes()
            assert data[:4]==b'DDS ' and data[84:88]==b'DXT1'
            mips = size.bit_length()
            assert struct.unpack_from('<II',data,12)==(size,size)
            assert struct.unpack_from('<I',data,28)[0]==mips
            assert len(data)==128+sum(max(1,size>>(2+i))**2*8 for i in range(mips))
            textures[key+'_'+name] = sha(data)
        print('BC1',key,flush=True)
    assert len(set(textures.values()))==len(textures)
    (OUT/'maps.json').write_text(json.dumps(textures,indent=2))


if __name__=='__main__':
    compress()
