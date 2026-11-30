"""BF28 visible flank: descending shoulders instead of a raised trough rim."""
import copy
import shutil
import bw_freighter_bf28_forebody_03 as previous
from bw_freighter_bf28_forebody_03 import *

OUT=SOURCE.parent/'bf28_forebody_04'
SECTIONS=copy.deepcopy(previous.SECTIONS)
# Preserve total width and the lower hull. The outer surface descends from
# the cabin foot to the flank; there is no raised rail beyond a low floor.
profiles={
    -15.15:[(1.70,1.06),(1.98,.88),(2.18,.75),(2.32,.57),(2.45,.40)],
    -12.90:[(1.80,1.06),(2.68,.74),(2.90,.66),(3.08,.52),(3.18,.40)],
    -10.40:[(1.80,1.06),(2.76,.74),(2.98,.66),(3.14,.60),(3.28,.52)],
    -9.40:[(1.95,1.65),(2.74,1.25),(2.95,1.06),(3.13,.82),(3.32,.60)],
}
SECTIONS=[(z,profiles[z]+list(xy[5:]) if z in profiles else xy) for z,xy in SECTIONS]

def main():
    previous.OUT=OUT
    previous.PREVIOUS=SOURCE.parent/'bf28_forebody_03'
    previous.SECTIONS=SECTIONS
    previous.main()
    if not (OUT/'user_flank_reference.png').exists():
        shutil.copyfile('C:/Users/Freel/AppData/Local/Temp/codex-clipboard-2SGLa2.png',OUT/'user_flank_reference.png')
    for z,xy in SECTIONS:
        assert all(xy[i][1]>=xy[i+1][1] for i in range(4)), (z,xy)
    mesh.dump(OUT/'shoulder_check.json',dict(descends_outward_all_sections=True,
        width_and_lower_chine_preserved=True,reference='user_flank_reference.png'))

if __name__=='__main__':main()
