import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bw_elite_b04_blender as review
review.OUT=review.OUT.parent/'b04_uv_02'
review.FORM_ONLY=True
review.REAR_PRIORITY=True
review.TEXTURED=True
review.main()
