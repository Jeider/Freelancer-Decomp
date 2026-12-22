"""Preview a brighter Walker stroke on only the four Omega-15 fields, without installing."""
from pathlib import Path
import tempfile
import subprocess
import json
import shutil

from PIL import Image
import numpy as np
import exterior_world as world
import sigma8_exterior as gpu

OUT = world.OUT / 'om15'
TRIAL = """
    FRibbons omega = {"walker",{1.29f,.74f,.17f,1.05f},
                      {.342f,.228f,.112f,4.2f},{.16f,.093f,.066f,6.6f},0,0};
    RibbonConstants(omega,P);
"""

def main():
    OUT.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        work = Path(folder)
        cases = [c for c in world.cases(work)['cases'] if c['system']=='om15']
        assert len(cases)==4 and all(c['style']=='walker' for c in cases)
        inputs = work / 'cases.inl'
        rows = [r for r in inputs.read_text().splitlines() if r.startswith('{"om15",')]
        assert len(rows)==len(cases)
        inputs.write_text('\n'.join(rows))
        src = Path(world.__file__).with_suffix('.cpp')
        test = work / 'trial.cpp'
        shutil.copyfile(src.with_name('sigma8_exterior.cpp'),work/'sigma8_exterior.cpp')
        code = src.read_text().replace('RibbonConstants(*profile,P);',TRIAL)
        test.write_text(code,encoding='utf-8')
        env=gpu.build(work,test)
        subprocess.run([work/'trial.exe',gpu.SHADER,OUT,world.REFRACTION],cwd=work,env=env,
                       creationflags=subprocess.CREATE_NO_WINDOW,check=True)
    report = {}
    for c in cases:
        name = c['name']
        def pixels(folder,suffix):
            return np.asarray(Image.open(folder/f'{name}_{suffix}.png').convert('RGB'),dtype='f')
        art=pixels(world.OUT,'original')
        assert np.array_equal(art,pixels(OUT,'original'))
        mask=np.max(abs(art-[5,9,17]),axis=2)>12
        for key,source in [('installed',world.OUT),('trial',OUT)]:
            now=pixels(source,'shader')
            later=pixels(source,'later')
            motion=abs(now-later).max(axis=2)[mask]
            report.setdefault(name,{})[key]=dict(mean=float(motion.mean()),
               over4=float(np.mean(motion>4)),clipped=int(((now==255)&(art!=255)).sum()))
    print(json.dumps(report,indent=2))
    (OUT/'motion.json').write_text(json.dumps(report,indent=2))
    html=Path(world.__file__).with_suffix('.html').read_text(encoding='utf-8')
    html=html.replace('/*CASES*/',json.dumps(cases)).replace("f.name+'_original.png'","'../'+f.name+'_shader.png'")
    html=html.replace("scene.selectedIndex=fields.findIndex(f=>f.style==='refraction');","scene.selectedIndex=0;")
    html=html.replace('Оригинал','В игре').replace('Эффект','Проба').replace('Туманности · Вид снаружи','Омега-15 · Полосы Walker')
    (OUT/'index.html').write_text(html,encoding='utf-8')

if __name__=='__main__':
    main()
