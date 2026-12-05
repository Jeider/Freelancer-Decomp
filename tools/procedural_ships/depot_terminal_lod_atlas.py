"""Pack native colour projections; emit DDS and a shared-MAT import recipe."""
import json
import subprocess
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from depot_terminal_lod_reference import ROOT,write

OUT=ROOT/'out/ship_design/depot_terminal/prototypes/dt16_lod_01'
NAME='depot_terminal_lod'


def main():
    canvas=Image.new('RGB',(2048,2048),(125,133,135))
    projectors=json.loads((OUT/'projectors.json').read_text('utf8'))
    for views in projectors.values():
        for view in views:
            a=np.array(Image.open(OUT/view['image']).convert('RGBA'));mask=a[:,:,3]>100
            assert mask.any(),view['image']
            nearest=distance_transform_edt(~mask,return_distances=False,return_indices=True)
            padded=Image.fromarray(a[nearest[0],nearest[1],:3])
            x,y,size=view['tile'];canvas.paste(padded.resize((size,size),Image.Resampling.LANCZOS),(x,y))
    (OUT/'textures').mkdir(exist_ok=True)
    png=OUT/'textures'/f'{NAME}.png';dds=png.with_suffix('.dds');canvas.save(png)
    converter=ROOT/'out/ship_design/tool_cache/lod_materials/lod_dds.exe'
    if '--dds-ready' not in sys.argv:
        result=subprocess.run([str(converter),str(png),str(dds)],capture_output=True,check=True)
        (OUT/'dds_check.log').write_bytes(result.stdout+result.stderr)
    assert dds.read_bytes()[:4]==b'DDS '
    write(OUT/'lod_material.json',dict(material=NAME,type='DcDt',Dc=[1,1,1],
        Dt_name=NAME+'.tga',Dt_flags=64,texture_node=NAME+'.tga',texture_leaf='MIPS',
        texture_payload=str(dds),size=[2048,2048],format='DXT1',mips=12,
        target_library='solar/solar_mat_dockable02.mat',shared_mat_modified=False,
        note='Add this one material and DDS/MIPS texture to the shared solar MAT before game integration. No separate MAT library.'))
    print(dds)


if __name__=='__main__':main()
