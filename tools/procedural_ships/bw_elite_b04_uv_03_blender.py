import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bw_elite_b04_blender as review
review.OUT=review.OUT.parent/'b04_uv_03'
review.FORM_ONLY=True
review.REAR_PRIORITY=True
review.TEXTURED=True
review.main()
import bpy
from mathutils import Vector
from rh_concept_b_final_blender import C
scene=bpy.context.scene;cam=scene.camera
for name,direction in [('front_outlet_close',(-1,.7,-1.4)),('front_outlet_under',(-1,-.7,-1.2))]:
    center=C@Vector((-2.1,-.05,-2.6))
    cam.location=center+(C@Vector(direction)).normalized()*15
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=5.0
    scene.render.filepath=str(review.OUT/(name+'.png'))
    bpy.ops.render.render(write_still=True)
