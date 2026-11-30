"""Build Shading and the unchanged RP9 test dependency in the alpha topic."""
from pathlib import Path
import os, shutil, subprocess, sys
ROOT=Path(__file__).resolve().parents[2]
BUILD=ROOT/'out/graphics_settings/nebula_asteroid_mesh/fog_coverage/alpha/build'
if shutil.disk_usage(ROOT).free<4*1024**3:raise RuntimeError('Insufficient build space')
subprocess.run([sys.executable,'-B',str(ROOT/'tools/shader_startup/build.py'),'--renderer-only','--build-dir',str(BUILD)],check=True)
binary=BUILD/'bin';obj=BUILD/'obj/Shading';obj.mkdir(parents=True,exist_ok=True)
env=dict(os.environ);env['LIB']=str(binary)+';'+env.get('LIB','')
args=['C:/Program Files/Microsoft Visual Studio/18/Community/MSBuild/Current/Bin/MSBuild.exe',
 str(ROOT/'src/Shading/Shading.vcxproj'),'/t:Build','/p:Configuration=Release','/p:Platform=Win32','/p:PlatformToolset=v145',
 '/p:FreelancerRp9=1','/p:FreelancerDlss5=1','/p:FreelancerRpgWorld=1','/p:Dx8SdkDir=C:/DXSDK','/p:Dx9SdkDir=C:/DXSDK_Jun10',
 '/p:BuildProjectReferences=false','/p:FlASanOutDir='+str(binary),'/p:OutDir='+str(binary)+'/',
 '/p:IntDir='+str(obj)+'/', '/m:4','/nr:false','/v:minimal','/nologo']
with (obj/'build.log').open('wb') as log:result=subprocess.run(args,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
if result.returncode:print((obj/'build.log').read_text(errors='replace')[-8000:])
result.check_returncode();print('PASS Shading')
