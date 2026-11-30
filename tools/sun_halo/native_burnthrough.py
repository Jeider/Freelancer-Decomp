"""Replay captured rh_mnh sun routing and build its native burn-through correction."""
from pathlib import Path
import argparse,json,struct,subprocess,sys
import early_disc as task
ROOT=task.ROOT;OUT=ROOT/'out/graphics_settings/sun_halo/boundary_capture/fix'
task.OUT=OUT;task.BUILD=OUT/'build';task.PROBE=OUT/'probe';task.base.OUT=OUT;task.base.BUILD=task.BUILD
CAPTURE=OUT.parent/'runtime.json'
task.SOURCES=('src/freelancer/Client/star_sphere.cpp','src/freelancer/Client/space_scene_obj_draw.cpp',
 'src/freelancer/Client/nebula_volume.cpp','src/freelancer/Client/solar_nebula_transition.h',
 'tools/sun_halo/early_disc.py','tools/sun_halo/native_burnthrough.py',
 'tools/sun_halo/native_burnthrough_cases.inl','tools/sun_halo/native_burnthrough_gpu.inl',
 'tools/sun_halo/native_visibility_stub.inl','tools/sun_halo/early_disc_cases.inl',
 'tools/nebula_control/check_omega15_volume.cpp','DATA_EXTRA/SHADERS/nebula_volume.hlsl',
 'DATA_EXTRA/SHADERS/nebula_volume.hlsli','DATA_EXTRA/SHADERS/nebula_composite.hlsl')

def run(name,args,env):
 with (OUT/(name+'.log')).open('wb') as f:
  r=subprocess.run([str(x) for x in args],cwd=task.PROBE,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
 print((OUT/(name+'.log')).read_text(errors='replace')[-4500:],flush=True);r.check_returncode()

def check():
 task.PROBE.mkdir(parents=True,exist_ok=True)
 before=(OUT/'baseline_source.cpp').read_text(encoding='utf-8');after=(ROOT/task.SOURCES[0]).read_text(encoding='utf-8')
 preserved=('float SolarNebulaThrough(','float SolarVisualImmersion(','float SolarStructuredStrength(',
  'void FStarSphere::Draw(','void FStarSphere::DrawFlare(','float StarSphereAttachedEffectVisibility(',
  'void FStarSphere::DrawSimple(','void StarSphereDrawNebulaBillboard(')
 for name in preserved:assert task.function(before,name)==task.function(after,name),name
 head=(ROOT/'tools/sun_halo/native_visibility_stub.inl').read_text()
 head=head.replace('void Win3DTexCoord2f(float,float){}','float uv[2]={};void Win3DTexCoord2f(float u,float v){uv[0]=u;uv[1]=v;}\nstruct Vertex{float x,y,z,r,g,b,a,u,v;};std::vector<Vertex> vertices;')
 head=head.replace('if(firstVertex){firstVertex=false;', 'vertices.push_back({x,y,z,rgba[0],rgba[1],rgba[2],rgba[3],uv[0],uv[1]});\n if(firstVertex){firstVertex=false;')
 model='''
struct FStarSphere {OwnerType* Owner=&owner;FStarGlowDesc* StarGlow=&glow;FStarGlowDesc* StarCenter=&disc;void* SunBody=(void*)1;float Radius=3000;void DrawSimple(void*);void DrawBillboard(void*,float,float);};
struct FStarSphereListNode {FStarSphereListNode* Next;FStarSphereListNode* Prev;FStarSphere* Sphere;};
struct FStarSphereList {FStarSphereListNode* Sentinel;};
FStarSphereListNode sentinel{},node{};FStarSphereList list{&sentinel};
FStarSphereList* StarSphereList(){return &list;}void SetSun(FStarSphere*s){sentinel.Next=&node;node.Next=&sentinel;node.Sphere=s;}
'''
 code=head
 for name,source in [('Before',before),('After',after)]:
  code+='\nnamespace '+name+' {\n'+model+task.block(source)
  code+='\nfloat GSolarGlowFade=1;bool GSolarPostHalo=false,GbSolarPostBurnthrough=false,GbNebulaSolarBillboardPass=false,GbSolarBasicSpritePass=false,GbSolarPostNativeBurnthrough=false;\n'
  for fn in ('bool SolarDiscBehindRetainedFog(','void DrawBasicSolarBillboard(','float SolarOpticsStrength(',
   'void StarGlowDrawBillboard(','void FStarSphere::DrawBillboard(','void FStarSphere::DrawSimple(',
   'void StarSphereDrawNebulaBillboard(','void StarSphereDrawNebulaHalo('):code+='\n'+task.function(source,fn)
  code+='\n}\n'
 live=json.loads(CAPTURE.read_text());c=live['GCompositeConstants'];sun=live['suns'][0]
 setup='void Captured(FSpaceCamera&cam){\n'
 for i,v in enumerate(live['GFrameCamPos']):setup+=f'cam.position[{i}]={v:.9g}f;\n'
 for i,v in zip((1,4,7),c[28:31]):setup+=f'cam.orientation[{i}]={v:.9g}f;\n'
 setup+='owner.position={0,0,0};glow.Scale=8;disc.Scale=2;glow.Field4C=disc.Field4C=1;\n'
 for key,var in [('StarCenter','disc'),('StarGlow','glow')]:
  for color in ('InnerColor','OuterColor'):
   for i,v in enumerate(sun[key][color]):setup+=f'{var}.{color}[{i}]={float(v):.9f}f;\n'
 setup+=f'immersion={live["controller"]["immersion_294"]:.9f}f;length=3340;blocked=true;}}\n'
 code+=setup+(ROOT/'tools/sun_halo/native_burnthrough_cases.inl').read_text()
 (task.PROBE/'routes.cpp').write_text(code)
 response=head+'struct FStarSphere{OwnerType* Owner=&owner;};\nnamespace Before{'+task.block(before)+'}\nnamespace After{'+task.block(after)+'}\n'
 response+=(ROOT/'tools/sun_halo/early_disc_cases.inl').read_text();(task.PROBE/'response.cpp').write_text(response)
 compiler,env=task.base.compiler_env()
 for n in ('routes','response'):
  run(n+'_compile',[compiler/'cl.exe','/nologo','/EHsc','/MT','/O2','/std:c++17','/I'+str(ROOT/'src/freelancer/Client'),n+'.cpp','/Fe'+n+'.exe'],env)
 run('result',[task.PROBE/'routes.exe'],env);run('response',[task.PROBE/'response.exe'],env);run('zero_delay',[task.PROBE/'response.exe','zero'],env)
 task.save('checks.json',{'passed':True,'sources':task.hashes(),'game_launched':False,'capture':task.base.digest(CAPTURE),
  'preserved':preserved,'log':task.base.digest(OUT/'result.log'),'zero_delay_log':task.base.digest(OUT/'zero_delay.log')})

def gpu():
 checks=task.read('checks.json');assert checks['sources']==task.hashes()
 live=json.loads(CAPTURE.read_text());c=live['GCompositeConstants'];p=task.PROBE
 (p/'constants.bin').write_bytes(struct.pack('<556f',*live['GRaymarchConstants'],*c))
 w,h=round(.5/c[8]),round(.5/c[9]);lw,lh=round(c[4]),round(c[5])
 source=(ROOT/'tools/nebula_control/check_omega15_volume.cpp').read_text().split(' double previous=1;')[0]
 source=source.replace('const unsigned W=1920,H=1080,LW=W/2,LH=H/2;',f'const unsigned W={w},H={h},LW={lw},LH={lh};')
 source=source.replace('float c[112][4]={},tone[4]={};','float c[112][4]={},capturedComposite[27][4]={};').replace('fread(tone,sizeof(tone),1,f)','fread(capturedComposite,sizeof(capturedComposite),1,f)')
 a=source.index(' if(quality==2)');b=source.index(' auto*api=',a);source=source[:a]+source[b:]
 a=source.index(' const float coverage=');b=source.index(' IDirect3DVolumeTexture9*volume=',a);source=source[:a]+source[b:]
 a=source.index('  else {float p[26]');b=source.index('  Check(d->DrawPrimitiveUP',a)
 source=source[:a]+'''  else {Check(d->SetPixelShaderConstantF(0,&capturedComposite[0][0],27));Check(d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_ONE));Check(d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_SRCALPHA));}
'''+source[b:]
 source+= (ROOT/'tools/sun_halo/native_burnthrough_gpu.inl').read_text().replace('IMMERSION',str(live['controller']['immersion_294']))
 (p/'volume.cpp').write_text(source)
 prod=(ROOT/'src/freelancer/Client/nebula_volume.cpp').read_text(encoding='utf-8-sig')
 noise=prod[prod.index('    unsigned int Hash(unsigned int X)'):prod.index('    // Coverage (the fraction')]
 (p/'nebula_noise_fixture.h').write_text('const unsigned long kNoiseSize=64;\nfloat Clamp(float x,float a,float b){return std::max(a,std::min(b,x));}\n'+noise)
 sys.path.insert(0,str(ROOT/'tools'));from generate_station_lods import read_tree,child
 txm=task.GAME/'DATA/FX/sun.txm';lib=child(read_tree(txm.read_bytes())[1][0],'texture library')
 for name in ('LensGlowSpike','glow2'):(p/(name+'.tga')).write_bytes(child(child(lib,name),'MIP0').blob)
 compiler,env=task.base.compiler_env();env['INCLUDE']=';'.join(x for x in env['INCLUDE'].split(';') if 'DXSDK' not in x.upper())+';C:/DXSDK_Jun10/Include'
 env['PATH']=str(ROOT/'bin')+';'+str(task.GAME/'bin')+';'+env['PATH']
 run('gpu_compile',[compiler/'cl.exe','/nologo','/EHsc','/MD','/O2','/std:c++17','/DNOMINMAX','/D_CRT_SECURE_NO_WARNINGS',
  '/I'+str(ROOT/'src/RP9'),'/I'+str(p),'volume.cpp','/Fegpu.exe','/link','d3d9.lib','user32.lib','C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'],env)
 run('gpu_result',[p/'gpu.exe',p/'constants.bin',str(ROOT/'DATA_EXTRA/SHADERS')+'/',p/'cache',OUT/'after.png','1'],env)
 checks.update(gpu_log=task.base.digest(OUT/'gpu_result.log'),sun_texture=task.base.digest(txm))
 task.save('checks.json',checks)

def prepare():
 c=task.read('checks.json');assert c['gpu_log']==task.base.digest(OUT/'gpu_result.log');task.prepare()

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('check','gpu','build','prepare','install'));a=p.parse_args().action
 globals()[a]() if a in ('check','gpu','prepare') else getattr(task,a)()
