"""Refresh just the shared pir_elite_256.tga normal in the RP9 preload list."""
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import numpy as np
from PIL import Image
import generate

ROOT = generate.ROOT
OUT = ROOT / 'out/ship_design/li_elite/li_pir_elite/ingame_01'
GAME = Path('D:/Games/FL_MOD')
MAT = GAME / 'DATA/SHIPS/LIBERTY/li_pir_playerships.mat'
CACHE = GAME / 'DATA_EXTRA/SHIP_NORMALS'
INDEX = CACHE / 'profiles.txt'
TEXTURE = 'pir_elite_256.tga'
OLD = 'd755901e57087e836687dffb5e4f0e53.dds'
COMPRESS = ROOT / 'bin/ship_normal_compress.exe'


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def read_source():
    refs = [(MAT, off, size) for parts, off, size, small in generate.entries(MAT)
            if [x.lower() for x in parts[-3:]]==['texture library',TEXTURE,'mips']]
    assert len(refs)==1
    return generate.read(refs[0])


def decode(payload):
    assert payload[:4]==b'DDS ' and payload[84:88]==b'DXT5'
    h,w=struct.unpack_from('<II',payload,12)
    levels=struct.unpack_from('<I',payload,28)[0]
    assert (w,h,levels)==(512,512,10)
    assert len(payload)==128+sum(max(1,128>>i)**2*16 for i in range(levels))
    im=Image.open(io.BytesIO(payload)).convert('RGBA')
    return np.asarray(im,dtype=np.float32)[:,:,[3,1]]/255


def prepare():
    source = read_source()
    key = digest((digest(source)+'ship-strong-dark-recess-v1').encode())[:32]+'.dds'
    assert key!=OLD and not (CACHE/key).exists()
    assert digest((CACHE/OLD).read_bytes())=='f31ed72e4dcd415aa5b8bfd7d8333256342e86aaeff8af0411b4471e43d96d97'
    raw, _, packed = generate.derive(source)
    with tempfile.TemporaryDirectory(dir=OUT) as work:
        directory=Path(work)
        queue=directory/'src/obj/ship_normals/compression.txt'
        queue.parent.mkdir(parents=True)
        src=directory/'raw.dds'
        dst=directory/key
        src.write_bytes(raw)
        queue.write_text(f'{src}|{dst}|DXT5\n',encoding='ascii')
        subprocess.run([str(COMPRESS)],cwd=directory,check=True)
        compressed=dst.read_bytes()
    target=packed[:,:,[3,1]]
    # Emblem occupies rows 19..216 of the 1024 px diffuse atlas.
    def errors(blob):
        error=abs(decode(blob)-target)
        return dict(all=float(error.mean()),logo=float(error[10:107,18:366].mean()))
    before=errors((CACHE/OLD).read_bytes())
    after=errors(compressed)
    assert after['logo'] < .025 and after['logo'] < before['logo']
    profile=INDEX.read_bytes()
    rows=profile.splitlines(keepends=True)
    keys=[]
    for i,line in enumerate(rows):
        name,identity=line.rstrip().decode('latin1').split(' ',1)
        if identity.lower().endswith('|'+TEXTURE):
            assert name==OLD
            keys.append(identity)
            rows[i]=key.encode()+line[len(OLD):]
    assert len(keys)==6 and 'pir_elite_256|pir_elite_256.tga' in keys
    updated=b''.join(rows)
    report=dict(mat=digest(MAT.read_bytes()),texture=digest(source),previous=OLD,normal=key,
                file=digest(compressed),profiles=keys,profile_before=digest(profile),
                profile_after=digest(updated),mae_before=before,mae_after=after,mips=10)
    (OUT/key).write_bytes(compressed)
    (OUT/'normal_plan.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    print(report)


def publish():
    plan=json.loads((OUT/'normal_plan.json').read_text('utf8'))
    assert digest(read_source())==plan['texture'] and digest(MAT.read_bytes())==plan['mat']
    key=digest((plan['texture']+'ship-strong-dark-recess-v1').encode())[:32]+'.dds'
    assert key==plan['normal']
    path=CACHE/key
    for p in (CACHE,INDEX,path):
        assert p.resolve()==p and not p.is_symlink()
    blob=(OUT/key).read_bytes()
    assert digest(blob)==plan['file']
    decode(blob)
    original=INDEX.read_bytes()
    assert digest(original)==plan['profile_before']
    updated=original
    for identity in plan['profiles']:
        row=(OLD+' '+identity).encode('latin1')
        assert updated.count(row)==1
        updated=updated.replace(row,(key+' '+identity).encode('latin1'))
    assert digest(updated)==plan['profile_after']
    assert not path.exists()
    with path.open('xb') as f:
        f.write(blob)
    assert path.read_bytes()==blob and INDEX.read_bytes()==original
    try:
        INDEX.write_bytes(updated)
        assert INDEX.read_bytes()==updated
        assert digest(read_source())==plan['texture']
        assert np.array_equal(decode(path.read_bytes()),decode(blob))
    except BaseException:
        INDEX.write_bytes(original)
        raise
    plan.update(installed=str(path),index=str(INDEX))
    (OUT/'normal_installed.json').write_text(json.dumps(plan,indent=2)+'\n','utf8')
    print('Verified',path,len(plan['profiles']),'profiles')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    if sys.argv[1:]==['--prepare']:
        OUT.mkdir(exist_ok=True)
        prepare()
    elif sys.argv[1:]==['--publish']:
        publish()
    else:
        raise SystemExit('Choose --prepare or --publish')
