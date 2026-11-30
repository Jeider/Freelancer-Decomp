import sys
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from blender_workspace import configure

configure('character_rounding')
path = ROOT / 'out/character_rounding/higa/kaitlyn_arms/higa_fit_v2.blend'
bpy.ops.wm.open_mainfile(filepath=str(path))
configure('character_rounding')
rig = bpy.data.objects['RIG - br_kaitlyn_body']
print('rig loc', tuple(round(x, 3) for x in rig.location))
for bone in rig.data.bones:
    head = bone.head_local
    tail = bone.tail_local
    print(f'{bone.name:16} head {head.x:7.3f} {head.y:7.3f} {head.z:7.3f}  len {bone.length:.3f} parent {bone.parent.name if bone.parent else "-"}')
