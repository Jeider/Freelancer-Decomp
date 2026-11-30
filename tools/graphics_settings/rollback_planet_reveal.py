"""Remove the rejected planet dithering experiment; restore the preceding renderer."""
from pathlib import Path
import argparse, json, sys
import planet_reveal as task
ROOT=task.ROOT
OUT=ROOT/'out/graphics_settings/space_depth/planet_reveal/rollback'
task.OUT=OUT;task.BUILD=OUT/'build';task.PROBE=OUT/'probe'
task.base.OUT,task.base.BUILD=OUT,task.BUILD
task.SOURCES=tuple(n for n in task.SOURCES if n!='src/freelancer/Client/planet_nebula_reveal.h')+(
 'tools/graphics_settings/rollback_planet_reveal.py','tools/graphics_settings/check_atmosphere_stability.py')

def verify_restoration():
 expected={}
 reports={
  'out/graphics_settings/nebula_object_fog/pythonlancer/build.json':
   ('src/freelancer/Client/space_scene_obj_draw.cpp',),
  'out/graphics_settings/space_depth/atmosphere_stability/after.json':
   ('src/RP9/RP9Ex.cpp','src/RP9/RP9Ex.h','src/RP9/RP9.h','src/RP9/RP9.cpp'),
  'out/graphics_settings/space_depth/build.json':
   ('src/include/render/IRPPlanetAtmosphere.h','src/include/dacom_iids.h')}
 for report,names in reports.items():
  record=json.loads((ROOT/report).read_text())
  for n in names:expected[n]=record['sources'][n]
 previous=json.loads((OUT.parent/'install.json').read_text())
 for n in task.SHADERS:
  expected['DATA_EXTRA/SHADERS/'+n]=previous['files'][str(task.GAME/'DATA_EXTRA/SHADERS'/n)]['before']
 for n,h in expected.items():assert task.base.digest(ROOT/n)==h,('Not exact pre-experiment source',n)
 assert not (ROOT/'src/freelancer/Client/planet_nebula_reveal.h').exists()
 return expected

def build():
 verify_restoration();task.build()

def check():
 restored=verify_restoration();built=task.read('build.json');task.verify_build_sources(built)
 for n,h in built['binaries'].items():assert task.base.digest(task.BUILD/'bin'/n)==h
 import check_atmosphere_stability as gpu
 gpu.OUT,gpu.BUILD,gpu.PROBE=OUT,task.BUILD,task.PROBE
 gpu.SOURCES=task.SOURCES
 gpu.main()
 task.save('checks.json',{'passed':True,'sources':task.hashes(),'binaries':built['binaries'],
  'logs':{'after':task.base.digest(OUT/'after.log')},'game_launched':False,
  'restored_exact_sources':restored,'surface_shader_restored_exactly':True})
 print('PASS exact preceding client/RP9 sources and both shaders; atmosphere GPU regression passed')

def prepare():
 verify_restoration();task.prepare()

def install():
 verify_restoration();task.install()

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('action',choices=('build','check','prepare','install'))
 globals()[parser.parse_args().action]()
