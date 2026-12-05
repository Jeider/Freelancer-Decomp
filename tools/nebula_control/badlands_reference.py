"""Extract the installed Lines exclusion textures for the rh_mnh Badlands study."""
from pathlib import Path
import hashlib
import io
import json
import sys
from PIL import Image

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from generate_station_lods import read_tree

GAME=Path('D:/Games/FL_MOD')
OUT=ROOT/'out/graphics_settings/nebula_badlands/reference'


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    report=[]
    for model in ('exclusion_lines.3db','exclusion_lines_new.3db'):
        path=GAME/'DATA/SOLAR/NEBULA_MOD'/model
        data=path.read_bytes()
        _,roots=read_tree(data)
        library=next(n for n in roots[0].children if n.name.lower()=='texture library')
        textures=[]
        for texture in library.children:
            leaf=next(n for n in texture.children if n.name.lower() in ('mips','mip0'))
            im=Image.open(io.BytesIO(leaf.blob))
            destination=OUT/(path.stem+'_'+Path(texture.name).stem+'.png')
            im.save(destination)
            textures.append(dict(name=texture.name,size=im.size,mode=im.mode,
                                 preview=str(destination),sha256=hashlib.sha256(leaf.blob).hexdigest()))
        report.append(dict(source=str(path),sha256=hashlib.sha256(data).hexdigest(),textures=textures))
    (OUT/'sources.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
