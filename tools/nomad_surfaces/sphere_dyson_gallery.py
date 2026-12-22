"""Self-contained WebGL preview of the saved 3DBs and their shared diffuse maps."""
import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from sphere_dyson import DATA, OUT, WALL, RIB, crc, sha, unpack, utf


def gallery(version):
    out = OUT/f'v{version:02d}'
    report = json.loads((out/'manifest.json').read_text())
    mat = DATA/report['library']
    assert sha(mat) == report['library_sha256']
    _, (library,) = utf.read_tree(mat.read_bytes())
    textures = utf.child(library, 'texture library')
    images = []
    with tempfile.TemporaryDirectory(dir=out) as folder:
        for material in (WALL, RIB):
            name = material.removeprefix('detailmap_')
            dds = utf.child(utf.child(textures, name+'.tga'), 'MIPS').blob
            src = Path(folder)/(name+'.dds')
            src.write_bytes(dds)
            jpeg = subprocess.check_output(['ffmpeg','-loglevel','error','-i',str(src),'-frames:v','1',
                '-q:v','2','-f','mjpeg','pipe:1'])
            images.append('data:image/jpeg;base64,'+base64.b64encode(jpeg).decode())
    models = []
    for model in report['models'].values():
        file = out/model['output']
        assert sha(file) == model['model_sha256']
        _, (root,) = utf.read_tree(file.read_bytes())
        _, faces, _ = unpack(root)
        parts = []
        for material in (WALL, RIB):
            raw = b''.join(face.tobytes() for m,face in faces if m == crc(material))
            parts.append(base64.b64encode(raw).decode())
        models.append(dict(file=file.name, parts=parts, count=len(faces), total=len(model['placements'])))
    template = Path(__file__).with_name('sphere_dyson.html').read_text(encoding='utf8')
    content = json.dumps(dict(models=models, images=images), separators=(',',':'))
    (out/'index.html').write_text(template.replace('/*MODELS*/',content), encoding='utf8')


if __name__ == '__main__':
    gallery(int(sys.argv[1]))
