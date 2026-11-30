"""Revert the rejected native burn-through change to the exact preceding sun source."""
import argparse,json
import early_disc as task
ROOT=task.ROOT;PREVIOUS=ROOT/'out/graphics_settings/sun_halo/boundary_capture/fix'
OUT=PREVIOUS.parent/'rollback'
task.OUT=OUT;task.BUILD=OUT/'build';task.PROBE=OUT/'probe';task.base.OUT=OUT;task.base.BUILD=task.BUILD
SOURCE='src/freelancer/Client/star_sphere.cpp'
task.SOURCES=(SOURCE,'src/freelancer/Client/space_scene_obj_draw.cpp','src/freelancer/Client/nebula_volume.cpp',
 'src/freelancer/Client/solar_nebula_transition.h','tools/sun_halo/early_disc.py','tools/sun_halo/restore_wide_halo.py')

def expected():
 record=json.loads((ROOT/'out/graphics_settings/sun_halo/native_visibility/install.json').read_text())
 assert record['installed']
 return record['sources'][SOURCE]

def restore():
 original=PREVIOUS/'baseline_source.cpp'
 assert task.base.digest(original)==expected()
 current=task.base.digest(ROOT/SOURCE)
 rejected=json.loads((PREVIOUS/'install.json').read_text())
 assert current in (expected(),rejected['sources'][SOURCE]),'Source has other edits; do not overwrite them'
 (ROOT/SOURCE).write_bytes(original.read_bytes())
 check()

def check():
 task.PROBE.mkdir(parents=True,exist_ok=True)
 assert task.base.digest(ROOT/SOURCE)==expected()
 rejected=json.loads((PREVIOUS/'install.json').read_text())
 for n in task.SOURCES[1:4]:assert task.base.digest(ROOT/n)==rejected['sources'][n],n
 old=ROOT/'out/graphics_settings/sun_halo/native_visibility'
 oldchecks=json.loads((old/'checks.json').read_text())
 assert task.base.digest(old/'zero_delay.log')==oldchecks['zero_delay_log']
 (OUT/'zero_delay.log').write_bytes((old/'zero_delay.log').read_bytes())
 (OUT/'result.log').write_text('PASS exact pre-change sun source SHA256 '+expected()+'\n'
  'Native late callback, wide halo size/strength and disc behavior restored together.\n'
  'Scene renderer, nebula renderer and optical transition source unchanged.\n')
 task.save('checks.json',{'passed':True,'sources':task.hashes(),'restored_source':expected(),
  'scope':'Exact source rollback, not a claim that the remaining solar visibility bug is fixed',
  'log':task.base.digest(OUT/'result.log'),'zero_delay_log':task.base.digest(OUT/'zero_delay.log'),
  'game_launched':False})
 print((OUT/'result.log').read_text())

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('restore','check','build','prepare','install'))
 a=p.parse_args().action
 if a in ('restore','check'):globals()[a]()
 else:
  assert task.base.digest(ROOT/SOURCE)==expected()
  getattr(task,a)()
