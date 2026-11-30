"""Reopened animated final source with all LODs and survivor damage."""
import sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure
configure('ship_design');sys.path.insert(0,str(HERE))
import bw_elite_final_review as r
NAME='bw_pir_vheavy_fighter'
r.OUT=HERE.parents[1]/'out/ship_design/bw_family/vheavy_fighter'/NAME
r.DATA=json.loads((r.OUT/'review.json').read_text('utf8'))
r.helper.OUT=r.OUT;r.helper.DATA=r.DATA
if __name__=='__main__':r.main(NAME,2)
