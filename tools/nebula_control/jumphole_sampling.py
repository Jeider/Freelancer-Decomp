"""Isolate the volumetric jumphole wall and compare depth strides on D3D9."""
from pathlib import Path
import tempfile
import shutil
import subprocess
import numpy as np
from PIL import Image
from build_asf_hq import compiler_env

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/jumphole/sampling'
SHADERS = Path('D:/Games/FL_MOD/DATA_EXTRA/SHADERS')

SHOTS = """
    Size(1366,768);
    WarpEnabled=false;
    for(int view=0;view<3;++view) {
        Camera(view==0?0.f:view==1?.8f:1.55f,0,710);
        Params(0,3);
        float colours[]={.34f,.78f,.85f,0,.62f,.96f,.9f,0};
        Check(Dev->SetPixelShaderConstantF(7,colours,2));
        for(int steps:{24,40,64}) {
            float target[]={1.f/W,1.f/H,.008f,float(steps)};
            Check(Dev->SetPixelShaderConstantF(1,target,1));
            char name[64];sprintf_s(name,"wall%d_%d",view,steps);
            Render(name);
        }
    }
    return 0;
}
"""

def main():
    OUT.mkdir(exist_ok=True,parents=True)
    compiler,env=compiler_env()
    sdk=Path('C:/DXSDK_Jun10')
    env['INCLUDE']=str(sdk/'Include')+';'+env['INCLUDE']
    env['LIB']=str(sdk/'Lib/x86')+';'+env['LIB']
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        work=Path(folder)
        shaders=work/'DATA_EXTRA/SHADERS'
        shaders.mkdir(parents=True)
        for file in ('jumphole_lens.hlsl','jumphole_optics.hlsl'):
            shutil.copyfile(SHADERS/file,shaders/file)
        code=(ROOT/'tools/check_jumphole_render.cpp').read_text(encoding='utf-8')
        code=code[:code.index('    if(exterior) {',code.index('int main('))]+SHOTS
        code=code.replace('src/obj/jumphole_check/','./')
        (work/'test.cpp').write_text(code,encoding='utf-8')
        def run(args):
            subprocess.run(args,cwd=work,env=env,check=True,timeout=300,creationflags=subprocess.CREATE_NO_WINDOW)
        run([compiler/'cl.exe','/nologo','/std:c++17','/O2','/MT','/EHsc','/utf-8','/D_CRT_SECURE_NO_WARNINGS',
             '/I'+str(ROOT/'tools'),'test.cpp','/link','d3d9.lib','d3dx9.lib','user32.lib'])
        run([work/'test.exe'])
        for file in work.glob('wall*.png'):
            shutil.copyfile(file,OUT/file.name)
        lens=shaders/'jumphole_lens.hlsl'
        text=lens.read_text()
        # Densify only the offline reference, retaining the exact camera and field.
        text=text.replace('float Stride=2/Steps;', 'Steps*=4;float Stride=2/Steps;')
        text=text.replace('I<64;++I','I<256;++I')
        lens.write_text(text)
        run([work/'test.exe'])
        for view in range(3):
            def read(f):
                return np.asarray(Image.open(f).convert('L'),dtype='f')
            name=f'wall{view}_64.png'
            ref=read(work/name)
            mask=ref>12
            assert np.count_nonzero(mask)>5000
            shutil.copyfile(work/name,OUT/f'wall{view}_reference.png')
            for n in (24,40,64):
                test=read(OUT/f'wall{view}_{n}.png')
                diff=abs(test-ref)[mask]
                print('wall',view,n,'mean/p95',float(diff.mean()),np.percentile(diff,95))

if __name__=='__main__':
    main()
