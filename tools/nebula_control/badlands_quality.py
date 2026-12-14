"""Compare the installed Walker budget with Badlands on an isolated GPU, never the game."""
from pathlib import Path
import json
import os
import shutil
import struct
import sys

import badlands as task

ROOT, GAME = task.ROOT, task.GAME
OUT = task.OUT/'quality'
sys.path.insert(0,str(ROOT/'tools'))
import exclusion_volume_all as reference


def inputs(sweep=False):
    reference.OUT = OUT
    for folder in ('inputs','textures'):
        (OUT/folder).mkdir(parents=True,exist_ok=True)
    configs = reference.sections(reference.read(GAME/task.CONFIG))
    common = {**reference.defaults(),**next(v for n,v in configs if n=='nebula')}
    styles = {v['name']:v for n,v in configs if n=='nebulastyle'}
    overrides = {v['file'].lower():v for n,v in configs if n=='nebulaoverride'}
    authored = reference.sections(reference.read(ROOT/task.CONFIG))
    proposed = next(v for n,v in authored if n=='nebulastyle' and v.get('name')=='badlands')
    assert proposed['minimum_quality']=='2', 'Low must retain the retail renderer'
    cases = []
    stars = {v['nickname'].lower():v for n,v in reference.sections(reference.read(GAME/'DATA/SOLAR/stararch.ini')) if 'nickname' in v}
    variants = [
            ('walker','gen_om15_neb1_nebula','OMEGA15/om15.ini',styles['walker']),
            ('badlands_before','gen_rh_mnh_neb1_nebula','RH_MUNCHEN/RH_MNH.ini',styles['badlands']),
            ('badlands_candidate','gen_rh_mnh_neb1_nebula','RH_MUNCHEN/RH_MNH.ini',proposed)]
    if sweep:
        variants = variants[:2]
        for scale,steps in (('0.42','72'),('0.45','64'),('0.4','80')):
            candidate = {**proposed,'resolution_scale':scale,'step_count':steps,'upsample_blur':'1.15'}
            variants.append(('badlands_'+scale.replace('.','')+'_'+steps,
                'gen_rh_mnh_neb1_nebula','RH_MUNCHEN/RH_MNH.ini',candidate))
        # A final control exposes clock or competing-workload drift during the sweep.
        variants.append(('walker_control','gen_om15_neb1_nebula','OMEGA15/om15.ini',styles['walker']))
    for name,nebula,system,style in variants:
        system_sections = reference.sections(reference.read(GAME/'DATA/UNIVERSE/SYSTEMS_MOD'/system))
        star = next((v['star'] for n,v in system_sections if n=='object' and 'star' in v),'')
        case = dict(id=name,basename=nebula,context=dict(volumetric=True,star=star),
                    text=reference.read(GAME/'DATA/SOLAR/NEBULA_MOD/GENERATED'/(nebula+'.ini')))
        family = 'walker' if name.startswith('walker') else 'badlands'
        reference.constants(case,common,{**styles,family:style},{**overrides,nebula:{'style':family}},stars)
        assert case['status']=='ready'
        path = OUT/'inputs'/(name+'.bin')
        values = list(struct.unpack('<452f',path.read_bytes()))
        if family=='badlands':
            # The older reference builder predates the new palette and density field.
            # Use the exact same field histogram in the GPU fixture, and the authored colours.
            a = [float(v) for v in style['cloud_colour_a'].split(',')]
            b = [float(v) for v in style['cloud_colour_b'].split(',')]
            brightness = float(style['cloud_brightness'])
            values[21*4:21*4+3] = [v*brightness for v in a]
            values[22*4:22*4+3] = [v*brightness for v in b]
            values[87*4:87*4+3] = [(y-x)*brightness for x,y in zip(a,b)]
            values[103*4:104*4] = [0,0,0,0]
            if float(style.get('key_light_source',0))<.5 and star:
                strength = max(0,min(1,float(style.get('sun_scatter_strength',0))))
                tint = [float(v) for v in style.get('sun_scatter_colour','1,1,1').split(',')]
                key = values[26*4:26*4+3]
                intensity = max(key)
                values[26*4:26*4+3] = [v+((.8+.2*max(0,min(1,c)))*intensity-v)*strength
                                           for v,c in zip(key,tint)]
            path.write_bytes(struct.pack('<452f',*values))
        case['shader'] = 'nebula_volume.hlsl' if family=='walker' else 'nebula_badlands.hlsl'
        case['constants'] = str(path)
        cases.append(case)
    return cases


def build_probe():
    source = (ROOT/'tools/nebula_control/check_omega15_volume.cpp').read_text()
    source = source[:source.index(' double previous=1;')]
    replace = task.preview.replace
    source = replace(source, 'static void Check(HRESULT h){if(FAILED(h)){printf("HRESULT %08lx\\n",h);exit(2);}}',
                     'static void CheckAt(HRESULT h,int line){if(FAILED(h)){printf("HRESULT %08lx at %d\\n",h,line);exit(2);}}\n#define Check(x) CheckAt((x),__LINE__)')
    source = replace(source,'Require(argc==6,','Require(argc==10,')
    source = replace(source,'const unsigned W=1920,H=1080,LW=W/2,LH=H/2;',
        'const unsigned W=1360,H=768,LW=unsigned(W*atof(argv[6])),LH=unsigned(H*atof(argv[6]));')
    source = replace(source,'c[78][1]=4.f/H;','c[78][1]=2*c[2][1]/LH;')
    source = source.replace('job.Name=="nebula_volume.hlsl"','job.Name==argv[7]')
    source = replace(source,' const float coverage=', '''
 IDirect3DTexture9* puff=nullptr;
 Check(D3DXCreateTextureFromFileA(d,argv[8],&puff));Check(d->SetTexture(2,puff));
 for(auto state:{D3DSAMP_MINFILTER,D3DSAMP_MAGFILTER,D3DSAMP_MIPFILTER})
  Check(d->SetSamplerState(2,state,D3DTEXF_LINEAR));
 for(auto state:{D3DSAMP_ADDRESSU,D3DSAMP_ADDRESSV})Check(d->SetSamplerState(2,state,D3DTADDRESS_CLAMP));
 size_t histogramCount=noise.size();
 if(!strcmp(argv[7],"nebula_badlands.hlsl")){
  std::vector<unsigned long> field(128*128*128);FILE* file=fopen(argv[9],"rb");
  Require(file!=nullptr,"Badlands density");Require(fseek(file,16,SEEK_SET)==0,"density header");
  Require(fread(field.data(),field.size()*4,1,file)==1,"density payload");fclose(file);
  memset(hist,0,sizeof(hist));for(auto pixel:field)++hist[(pixel>>16)&255];histogramCount=field.size();
  IDirect3DVolumeTexture9* density=nullptr;D3DLOCKED_BOX lock;
  Check(d->CreateVolumeTexture(128,128,128,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&density,nullptr));
  Check(density->LockBox(0,&lock,nullptr,0));
  for(int z=0;z<128;++z)for(int y=0;y<128;++y)
   memcpy((char*)lock.pBits+z*lock.SlicePitch+y*lock.RowPitch,&field[(z*128+y)*128],128*4);
  Check(density->UnlockBox(0));Check(d->SetTexture(3,density));
  for(auto state:{D3DSAMP_MINFILTER,D3DSAMP_MAGFILTER})Check(d->SetSamplerState(3,state,D3DTEXF_LINEAR));
  for(auto state:{D3DSAMP_ADDRESSU,D3DSAMP_ADDRESSV,D3DSAMP_ADDRESSW})Check(d->SetSamplerState(3,state,D3DTADDRESS_WRAP));
 }
 const float coverage=''')
    source = source.replace('*noise.size()','*histogramCount')
    source += (ROOT/'tools/nebula_control/badlands_quality.inl').read_text()+'\n}\n'
    (OUT/'gpu.cpp').write_text(source)
    production = (ROOT/'src/freelancer/Client/nebula_volume.cpp').read_text(encoding='utf-8-sig')
    noise = production[production.index('    unsigned int Hash(unsigned int X)'):production.index('    // Coverage (the fraction')]
    (OUT/'nebula_noise_fixture.h').write_text('const unsigned long kNoiseSize=64;\n'
        'float Clamp(float x,float a,float b){return std::max(a,std::min(b,x));}\n'+noise)
    compiler,env = task.base.compiler_env()
    env['INCLUDE'] = ';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper()) + ';C:/DXSDK_Jun10/Include'
    env['PATH'] = str(ROOT/'bin')+os.pathsep+env['PATH']
    task.run('quality_compile',[compiler/'cl.exe','/nologo','/EHsc','/MT','/O2','/std:c++17',
        '/DNOMINMAX','/D_CRT_SECURE_NO_WARNINGS','/I'+str(ROOT/'src/RP9'),'/I'+str(OUT),
        OUT/'gpu.cpp','/Fo'+str(OUT/'gpu.obj'),'/Fe'+str(OUT/'gpu.exe'),'/link',
        'd3d9.lib','user32.lib','C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'],env)
    return env


def measure(sweep=False):
    assert shutil.disk_usage(ROOT).free>256*1024**2
    OUT.mkdir(parents=True,exist_ok=True)
    cases = inputs(sweep)
    env = build_probe()
    results = []
    for case in cases:
        task.run('quality_'+case['id'],[OUT/'gpu.exe',case['constants'],str(ROOT/'DATA_EXTRA/SHADERS')+'/',
            OUT/'cache',OUT/(case['id']+'.csv'),'3',case['settings']['resolution_scale'],
            case['shader'],case['texture'],ROOT/task.ASSETS[-1]],env)
        results.append(dict(id=case['id'],settings=case['settings'],
            constants_sha256=task.base.digest(Path(case['constants'])),
            csv=(OUT/(case['id']+'.csv')).read_text()))
    report = dict(config_sha256=task.base.digest(ROOT/task.CONFIG),resolution=[1360,768],
        scope='Isolated production raymarch + composite; installed Walker in om15 and Badlands in rh_mnh. '
              'Synthetic camera/depth; no objects, lightning, retail overlays or whole-game GPU timing.',
        game_launched=False,cases=results)
    report_path = OUT/('sweep.json' if sweep else 'measurement.json')
    if report_path.exists():
        history = OUT/(report_path.stem+'_'+task.base.digest(report_path)[:12]+'.json')
        if not history.exists():
            history.write_bytes(report_path.read_bytes())
    report_path.write_text(json.dumps(report,indent=2)+'\n')
    # Only disposable binaries and timing inputs created by this probe.
    for directory in (OUT,OUT/'inputs',OUT/'cache'):
        for path in directory.iterdir():
            if path.is_file() and path.suffix in ('.exe','.obj','.pdb','.ilk','.bin'):
                task.base.safe(path,OUT).unlink()

