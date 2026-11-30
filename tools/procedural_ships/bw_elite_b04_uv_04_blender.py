import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bw_elite_b04_blender as review
review.OUT=review.OUT.parent/'b04_uv_04'
review.FORM_ONLY=True
review.REAR_PRIORITY=True
review.TEXTURED=True
review.main()
import bpy
from mathutils import Vector
from rh_concept_b_final_blender import C
scene=bpy.context.scene;cam=scene.camera
for name,center,direction,scale in [
    ('front_outlet_close',(-2.1,.3,-2.6),(-1,.7,-1.4),6),
    ('arch_close',(-2.8,.5,.1),(-1,.3,.1),6),
    ('belly_close',(0,-1,-1),(-.6,-1,-.3),10)]:
    center=C@Vector(center)
    cam.location=center+(C@Vector(direction)).normalized()*18
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=scale
    scene.render.filepath=str(review.OUT/(name+'.png'))
    bpy.ops.render.render(write_still=True)
