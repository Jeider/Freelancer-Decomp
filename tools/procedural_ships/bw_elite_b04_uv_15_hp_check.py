"""Check saved Blender hardpoint guides against exported animated CMP poses."""
import sys, json, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import blender_workspace
blender_workspace.configure('ship_design')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import numpy as np
from rh_concept_b_final_blender import C

OUT = Path(__file__).resolve().parents[2]/'out/ship_design/bw_family/elite/prototypes/b04_uv_15'
path = OUT/'bw_pir_elite_b04_animated.blend'
targets = json.loads((OUT/'cmp_motion_targets.json').read_text(encoding='utf8'))
assert targets['cmp_sha256'] == hashlib.sha256((OUT/'bw_pir_elite_b04_animated.cmp').read_bytes()).hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(path))
guides = {o['Hardpoint name']: o for o in bpy.context.scene.objects if o.get('Hardpoint name')}
assert len(guides) == 57
coord = np.array(C); errors = []
for sample in targets['samples']:
    bpy.context.scene.frame_set(sample['frame']); bpy.context.view_layer.update()
    max_p, max_r = 0., 0.
    for hp in sample['hardpoints']:
        obj = guides[hp['name']]; assert obj['Semantic owner'] == hp['owner']
        p = coord.T@np.array(obj.matrix_world.translation)
        r = coord.T@np.array(obj.matrix_world.to_3x3())@coord
        error = float(np.max(abs(p-hp['position'])))
        if error > max_p:
            worst = dict(name=hp['name'], actual=p.tolist(), expected=hp['position'],
                         actual_r=r.tolist(), expected_r=hp['orientation'])
        max_p = max(max_p, error)
        max_r = max(max_r, float(np.max(abs(r-hp['orientation']))))
    assert max_p < 3e-6 and max_r < 3e-6, (sample['frame'], max_p, max_r, worst)
    errors.append(dict(frame=sample['frame'], maximum_position_error=max_p, maximum_orientation_error=max_r))
report = dict(status='passed', blend_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    cmp_sha256=targets['cmp_sha256'], hardpoint_count=57, samples=errors,
    checks=57*len(errors), original_cmp_world_coordinates_preserved=True)
(OUT/'hardpoint_blender_validation.json').write_text(json.dumps(report, indent=2), encoding='utf8')
print('Saved Blender/CMP hardpoints passed:', report['checks'], 'pose checks', flush=True)
