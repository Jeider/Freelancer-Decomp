"""Assemble the Blender input directly from staged game files and their declared materials."""
import json
import numpy as np
from arch_crown import OUT, STAGE, MODELS, DATA, MAT, DETAIL, sha, lod_mesh, materials, stone

SOURCE = OUT/'editing'


def prepare():
    SOURCE.mkdir(exist_ok=True)
    records = json.loads((OUT/'export.json').read_text())
    shared = {**materials(MAT), **materials(DATA/'solar/solar_mat_dockable01.mat')}
    scene,arrays = {},{}
    for key,rel in MODELS.items():
        path = STAGE/'DATA'/rel
        recipe = records[key]
        assert sha(path.read_bytes())==recipe['after']
        mats = {**shared,**materials(path)}
        for lod in range(len(recipe['lods'])):
            groups = lod_mesh(path,lod)[0]
            rock = stone(groups,key)
            for family,block in [('rock',rock),('hardware',[g for g in groups if not any(g is q for q in rock)])]:
                if not block:
                    continue
                stem = key+'_'+str(lod)+'_'+family
                binding = []
                for i,g in enumerate(block):
                    arrays[stem+str(i)] = g['corners'].astype('<f4')
                    if family=='hardware':
                        binding.append(['Reference %08x'%g['material'],None,0])
                        continue
                    m = mats[g['material']]
                    name = m['name']
                    file = sha(m['blob'])+'.dds'
                    dds = SOURCE/file
                    if not dds.exists():
                        dds.write_bytes(m['blob'])
                    assert sha(dds.read_bytes())==file[:-4]
                    binding.append([name,file,recipe['rates'].get(name,0)])
                scene[stem] = binding
    np.savez_compressed(SOURCE/'corners.npz',**arrays)
    (SOURCE/'scene.json').write_text(json.dumps(scene,indent=2))
    print(len(scene),'editable objects,',len(arrays),'groups')


if __name__=='__main__':
    prepare()

