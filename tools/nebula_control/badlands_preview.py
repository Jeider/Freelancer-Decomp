"""Offline D3D9 study of rh_mnh's Lines clouds. Never installs or starts the game."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import shutil
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/graphics_settings/nebula_badlands'
sys.path.insert(0, str(ROOT / 'tools'))
from graphics_settings import audit_render


def replace(source, old, new):
    if source.count(old) != 1:
        raise RuntimeError('Preview fixture changed: ' + old[:80])
    return source.replace(old, new)


def shaders():
    target = OUT / 'shaders'
    target.mkdir(exist_ok=True)
    for path in (ROOT / 'DATA_EXTRA/SHADERS').glob('nebula*'):
        shutil.copy2(path, target / path.name)
    for path in (ROOT / 'DATA_EXTRA/SHADERS').glob('rp_ex*'):
        shutil.copy2(path, target / path.name)
    shutil.copy2(ROOT / 'DATA_EXTRA/SHADERS/common.hlsli', target / 'common.hlsli')
    # The experiment is now a production shader variant; test that exact source.


def build():
    if shutil.disk_usage(ROOT).free < 256 * 1024 * 1024:
        raise RuntimeError('Not enough space for the isolated preview')
    OUT.mkdir(parents=True, exist_ok=True)
    shaders()
    source = (ROOT / 'tools/check_nebula_ice.cpp').read_text()
    source = replace(source,
        'static void Check(HRESULT hr) { if(FAILED(hr)){printf("HRESULT %08lx\\n",hr);exit(2);} }',
        'static void CheckAt(HRESULT hr,int line) { if(FAILED(hr)){printf("HRESULT %08lx at line %d\\n",hr,line);exit(2);} }\n#define Check(x) CheckAt((x),__LINE__)')
    source = replace(source, 'Check(Rp9ShaderCache::Compile(', 'HRESULT compiled=Rp9ShaderCache::Compile(')
    source = replace(source, '0,&code,&msg,&hit,&stored));',
                            '0,&code,&msg,&hit,&stored);if(!msg.empty())puts(msg.c_str());Check(compiled);')
    source = source.replace('std::string("DATA_EXTRA/SHADERS/")',
                            'std::string("out/graphics_settings/nebula_badlands/shaders/")')
    source = source.replace('"../src/freelancer/Client/nebula_faceted_noise.h"',
                            '"' + (ROOT / 'src/freelancer/Client/nebula_faceted_noise.h').as_posix() + '"')
    source = replace(source,
        '{"nebula_volume.hlsl","nebula_ice.hlsl","nebula_walker_ice.hlsl","nebula_composite.hlsl"}',
        '{(const char*)argv[1],"nebula_composite.hlsl"}')
    source = replace(source, 'walker?"nebula_walker_ice.hlsl":"nebula_ice.hlsl"', 'argv[1]')
    source = replace(source, '"src/obj/tau37_ice_reference/white_circle_rgb.png"', 'argv[4]')
    source = replace(source, 'float c[109][4]', 'float c[112][4]')
    source = replace(source, '    if(walker){\n        std::vector<unsigned long> faceted;', '''    {
        std::vector<unsigned long> lines(128*128*128);
        FILE* file=fopen("out/graphics_settings/nebula_badlands/lines_volume.bin","rb");
        if(!file || fread(lines.data(),lines.size()*4,1,file)!=1)return 10;
        fclose(file);
        IDirect3DVolumeTexture9* density=nullptr;
        Check(d->CreateVolumeTexture(128,128,128,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&density,nullptr));
        Check(density->LockBox(0,&box,nullptr,0));
        for(int z=0;z<128;++z)for(int y=0;y<128;++y)
            memcpy((char*)box.pBits+z*box.SlicePitch+y*box.RowPitch,&lines[(z*128+y)*128],128*4);
        density->UnlockBox(0);d->SetTexture(3,density);
        d->SetSamplerState(3,D3DSAMP_MINFILTER,D3DTEXF_LINEAR);d->SetSamplerState(3,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR);
        for(auto address:{D3DSAMP_ADDRESSU,D3DSAMP_ADDRESSV,D3DSAMP_ADDRESSW})d->SetSamplerState(3,address,D3DTADDRESS_WRAP);
    }
    if(walker){
        std::vector<unsigned long> faceted;''')
    begin = source.index('    // Same scale/palette')
    end = source.index('    const float quad[4][5]', begin)
    source = source[:begin] + '''    FILE* input=fopen(argv[2],"rb");if(!input)return 8;
    if(fread(c,sizeof(c),1,input)!=1)return 9;fclose(input);
    // Generic uses the production histogram; Lines has a measured RGB density range.
    if(!strcmp(argv[1],"nebula_volume.hlsl")){
        double above=0;int lo=0,hi=255;bool got=false;
        for(int b=255;b>=0;--b){above+=hist[b];
            if(!got&&above>=.48*(1-.60)*noise.size()){hi=b;got=true;}
            if(above>=.48*noise.size()){lo=b;break;}}
        C(16,lo/255.f,1.f/std::max((hi-lo)/255.f,.01f),.30f,.15f);
        c[91][3]=c[16][0]+.5f/c[16][1];
    }
''' + source[end:]
    begin = source.index('    double previousTransmission=1;')
    end = source.index('        Check(d->SetTexture(1,vol))', begin)
    source = source[:begin] + '''    for(int frame=0;frame<4;++frame) {
        const float kz=frame%2 ? -.9f : .45f;
        const float ky=sqrtf(1-kz*kz);
        C(25,0,ky,kz,.35f);C(27,0,ky*(1+c[12][3]),kz,.20f);
        C(92,0,ky/40000,kz/40000,1.f/(40000.f*40000.f));
        if(frame==2){
            // Same physical camera translation for macro noise and texture; no screen anchoring.
            const float dx=1200;
            c[13][0]+=dx*c[13][3];c[14][0]+=dx*c[14][3];c[15][0]+=dx*c[15][3];
            c[105][0]+=dx*c[103][2];
        }
''' + source[end:]
    source = source.replace('W/2', 'W/4').replace('H/2', 'H/4')
    source = replace(source, 'Check(d->SetPixelShaderConstantF(0,&c[0][0],109))',
                            'Check(d->SetPixelShaderConstantF(0,&c[0][0],112))')
    source = replace(source, 'float size[4]={W/4,H/4,2.f/W,2.f/H}',
                            'float size[4]={W/4,H/4,4.f/W,4.f/H}')
    source = replace(source, 'q[0]-=1.f/W;q[1]+=1.f/H;', 'q[0]-=3.f/W;q[1]+=3.f/H;')
    source = replace(source, 'if(walker){cc[3][0]=1.1f;cc[3][3]=1;cc[18][1]=0;cc[23][3]=0;}',
                            'cc[3][0]=c[35][3];cc[3][3]=1;cc[18][1]=0;cc[23][3]=0;')
    begin = source.index('        std::vector<DWORD> first(W*H);')
    source = source[:begin] + '''        Check(d->Clear(0,nullptr,D3DCLEAR_TARGET,0xff03020b,1,0));
        Check(d->BeginScene());Check(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,quad,sizeof(quad[0])));Check(d->EndScene());
        char path[512];sprintf(path,"%s_%d.png",argv[3],frame);
        Check(D3DXSaveSurfaceToFileA(path,D3DXIFF_PNG,back,nullptr,nullptr));
        printf("Rendered %s\\n",path);
    }
    return 0;
}
'''
    (OUT / 'preview.cpp').write_text(source)
    client = (ROOT / 'src/freelancer/Client/nebula_volume.cpp').read_text(encoding='utf-8-sig')
    noise = client[client.index('    unsigned int Hash(unsigned int X)'):client.index('    // Coverage (the fraction')]
    (OUT / 'nebula_noise_fixture.h').write_text(
        'const unsigned long kNoiseSize=64;\nfloat Clamp(float x,float a,float b){return std::max(a,std::min(b,x));}\n' + noise)
    vc = Path('C:/Program Files/Microsoft Visual Studio/18/Community/VC/Auxiliary/Build/vcvars32.bat')
    script = OUT / 'build.cmd'
    script.write_text(f'@echo off\ncall "{vc}" > nul\nif errorlevel 1 exit /b 1\n'
        'cl /nologo /EHsc /O2 /std:c++17 /D_CRT_SECURE_NO_WARNINGS /DNOMINMAX '
        f'/I"{ROOT}/src/RP9" /IC:/DXSDK_Jun10/Include "{OUT}/preview.cpp" '
        f'/Fo"{OUT}/preview.obj" /Fe"{OUT}/preview.exe" '
        '/link d3d9.lib C:/DXSDK_Jun10/Lib/x86/d3dx9.lib user32.lib\n')
    subprocess.run(['cmd', '/c', str(script)], cwd=ROOT, check=True)


def bake(reference):
    import numpy as np
    from PIL import Image
    # Prefilter the painted stars below density-voxel resolution. Only RGB luminance is
    # used: no stars, opaque alpha or painted lighting is emitted by the volume shader.
    rgb = np.asarray(Image.open(reference).convert('RGB').resize((256,256), Image.Resampling.BOX), dtype=np.float32)/255
    luminance = rgb @ np.array([.2126,.7152,.0722], dtype=np.float32)
    coords = (np.arange(128,dtype=np.float32)+.5)/128
    def sample(u,v):
        u=np.abs((u%1)*2-1)*255; v=np.abs((v%1)*2-1)*255
        x=u.astype(int); y=v.astype(int); fx=u-x; fy=v-y
        x1=np.minimum(x+1,255); y1=np.minimum(y+1,255)
        return (luminance[y,x]*(1-fx)+luminance[y,x1]*fx)*(1-fy)+(luminance[y1,x]*(1-fx)+luminance[y1,x1]*fx)*fy
    field=np.zeros((128,128,128,4),dtype=np.uint8)
    field[:,:,:,0:2]=128
    for z in range(128):
        # Integer cross-axis coordinates preserve periodicity and avoid a stack of XY
        # images extending straight down the viewing axis.
        x,y=coords[None,:],coords[:,None]
        fold=np.clip((sample(x+coords[z],y-coords[z])-.055)*3.5,0,1)
        breakup=np.clip((sample(y+x+.25,coords[z]-x+.25)-.035)*4,0,1)
        field[z,:,:,2]=np.rint(fold*(.25+.75*breakup)*255).astype(np.uint8)
        field[z,:,:,3]=np.rint(fold*255).astype(np.uint8)
    (OUT/'lines_volume.bin').write_bytes(field.tobytes())


def constants(badlands):
    # Keep rh_mnh's fog distances/extinction and the generic march budget. The candidate
    # changes cloud shape/density, palette and haze albedo. Lighting is shared study lighting.
    c = [[0.] * 4 for _ in range(112)]
    def C(index, *values): c[index][:len(values)] = values
    sigma = 2 * .85 / 3000
    scale, detail, stretch = 3000, 350, 1.6
    f = [10/255, 7/255, 30/255]
    a, b = [45/255, 40/255, 160/255], [55/255, 10/255, 20/255]
    if badlands:
        a, b = [.13, .12, .24], [.40, .36, .55]
        stretch = 1.15
        sigma *= 2.5
    C(0,1.00001,-1.00001,1); C(1,0,0,1,1); C(2,1,.625,.5/768,.5/480)
    C(3,1); C(4,0,1); C(5,0,0,1); C(7,1/40000); C(8,0,1/40000); C(9,0,0,1/40000)
    C(10,56,10000,1.4,1); C(11,-math.log(.18)*.85/3000,sigma,200)
    C(12,0,1,0,stretch-1); C(13,.31,.42,.17,1/(scale*4))
    C(14,.6,.1,.4,1/(detail*8)); C(15,.23,.7,.5,1/(scale*2))
    C(16,.30,1/.30,.12,.10); C(17,scale*.3,120,1500,0)
    C(18,*[x/max(f)*(.35 if badlands else .9) for x in f],1); C(19,*[x*.12 for x in f],1/200)
    C(20,*[x*.004 for x in f],.3); C(21,*[x*.9 for x in a],sigma*2*detail)
    C(22,*[x*.9 for x in b],1/1380); C(87,*[(y-x)*.9 for x,y in zip(a,b)])
    # Neutral study illumination makes the shape readable without the game's sky/fog overlay.
    ao=.5*scale/stretch; C(23,.25,.24,.35,sigma*ao*.5); C(24,0,ao*stretch)
    C(26,1.20,1.15,1.30,.2); C(28,0,.35,.5,.35**2)
    segment=scale/3
    C(29,.5*segment,sigma*segment); C(30,2*segment,sigma*2*segment)
    C(35,0,0,0,.85); C(36,192,120,2); C(77,10000,1/60000,.5,.7)
    C(78,1,4/480); C(79,650 if badlands else 600,16,64535); C(80,0,1/4000)
    C(88,1/.35,.04,.61,1); C(89,1.02,50,.005,1.1236); C(90,.3,.6,.1,3)
    C(91,0,.8,.2,.45)
    for index in range(93,97): C(index,0,0,0,1e30)
    C(100,-1,-1,-1)
    # Lines density is already baked in sampler 3. w=0 disables the generic puff overlay:
    # never mask the new field a second time with the original opaque sprite alpha.
    C(103,0,0,1/6000,0); C(104,0,0,1,1); C(105,.2,.4,.6,0 if badlands else .2)
    C(106,1000,1/7000)
    path = OUT / ('badlands.bin' if badlands else 'generic.bin')
    path.write_bytes(struct.pack('<448f', *(value for row in c for value in row)))
    return path


def render():
    build()
    reference = OUT / 'reference/exclusion_lines_new_exclusion_LNSsideA.png'
    if not reference.is_file():
        raise RuntimeError('Run badlands_reference.py first')
    bake(reference)
    env = dict(os.environ, FREELANCER_SHADER_CACHE_DIR=str(OUT / 'cache'))
    env['PATH'] = str(ROOT / 'bin') + os.pathsep + env.get('PATH', '')
    for name in ('generic', 'badlands'):
        shader = 'nebula_volume.hlsl' if name == 'generic' else 'nebula_badlands.hlsl'
        subprocess.run([str(OUT/'preview.exe'), shader, str(constants(name=='badlands')),
                        str(OUT/name), str(reference)], cwd=ROOT, env=env, check=True)
    report = dict(status='offline prototype, not installed',
        reference=str(reference), source='exclusion_lines_new.3db / exclusion_LNSsideA.tga',
        resolution=[768,480], march_resolution=[192,120], steps=56, shadow_steps=2,
        illumination='shared neutral study lighting, not a captured rh_mnh frame',
        density_volume_bytes=128*128*128*4,
        cameras=['origin, front light','origin, back light','x +1200m, front light','x +1200m, back light'],
        omitted=['game background','sun halo','objects','retail fog overlay','hybrid puffs','lightning','exclusions'],
        hashes={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (Path(__file__), ROOT/'DATA_EXTRA/SHADERS/nebula_badlands.hlsl', reference,
                          OUT/'lines_volume.bin', OUT/'generic.bin', OUT/'badlands.bin',
                          ROOT/'DATA_EXTRA/SHADERS/nebula_volume.hlsl',
                          ROOT/'DATA_EXTRA/SHADERS/nebula_composite.hlsl')})
    (OUT/'preview.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    html = '<!doctype html><meta charset="utf-8"><title>Badlands — GPU study</title>'
    html += '<style>body{background:#12101c;color:#ddd;font:17px sans-serif;margin:24px}img{width:100%}.row{display:grid;grid-template-columns:1fr 1fr;gap:12px}figure{margin:0 0 22px}p{max-width:1000px}</style>'
    html += '<h1>Badlands: исходный Lines → объём</h1><p>Проба настоящего D3D9 ray marcher, не скриншот игры. Слева Generic, справа Lines. Одинаковые камера, контрольный свет, дальности и бюджет. У Lines изменены форма, плотность облаков и палитра. Здесь нет звёзд, объектов, ореола солнца и штатной пелены.</p><p>Это первая проба, не финальный стиль. Мелкие складки пока слишком мягкие; контровой свет требует настройки. В игру не установлено. Карта плотности 128³, 8 МиБ; 56 шагов, 2 теневых пробы, разрешение объёма ¼ по каждой оси. Время GPU не измерялось.</p>'
    for index,label in enumerate(('Первая позиция, свет спереди','Первая позиция, свет сзади','Смещение камеры на 1200 м, свет спереди','Смещение камеры на 1200 м, свет сзади')):
        html += f'<h2>{label}</h2><div class="row">'
        for name in ('generic','badlands'):
            html += f'<figure><figcaption>{name}</figcaption><a href="{name}_{index}.png"><img src="{name}_{index}.png"></a></figure>'
        html += '</div>'
    html += '<h2>Исходная текстура exclusion</h2><img style="max-width:800px" src="reference/exclusion_lines_new_exclusion_LNSsideA.png">'
    (OUT/'index.html').write_text(html,encoding='utf-8')
    print(OUT/'index.html')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('render',))
    args = parser.parse_args()
    audit_render.OUT = OUT
    audit_render.run_hidden(args.action, __file__)
    render()
