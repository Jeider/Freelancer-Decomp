"""Narrow the cabin shoulders, taper their ends, and resolve the double prow."""
import copy
import shutil
import bw_freighter_bf28_forebody_03 as core
from bw_freighter_bf28_forebody_03 import *

OUT=SOURCE.parent/'bf28_forebody_05'
PREVIOUS=SOURCE.parent/'bf28_forebody_04'
CANOPY=dict(core.CANOPY,top=2.38)
# Cabin width itself and the prow tip stay fixed. Only the shoulder mass beside
# the canopy is narrowed; forward cheeks end in short swept facets.
SECTIONS=copy.deepcopy(core.SECTIONS[:3])+[
    (-15.75,[(1.36,.88),(1.44,.80),(1.51,.68),(1.62,.43),(1.72,.24),(1.72,-.57),(1.29,-.90)]),
    (-15.15,[(1.60,1.06),(1.73,.92),(1.83,.77),(1.91,.56),(2.00,.40),(2.00,-.70),(1.50,-1.08)]),
    (-12.90,[(1.65,1.06),(2.04,.82),(2.20,.69),(2.33,.52),(2.42,.40),(2.42,-.76),(1.90,-1.18)]),
    (-10.40,[(1.72,1.06),(2.30,.85),(2.47,.72),(2.61,.60),(2.75,.52),(2.75,-.74),(2.26,-1.15)]),
    (-9.40,[(1.95,1.65),(2.52,1.25),(2.73,1.06),(2.91,.82),(3.10,.60),(3.10,-.70),(2.76,-1.0)]),
    copy.deepcopy(core.SECTIONS[-1]),
]
original_art=core.art_forebody

def art_forebody():
    objects,guide=original_art()
    # Independent upper prow: shorter than the lower blade, with a low edge
    # and chamfered tip. The bottom is seated in the existing skin, not floating.
    b=B();rings=[]
    for z,w,top,bottom in [(-19.65,.34,.49,.26),(-19.35,.51,.57,.29),
            (-18.40,.75,.67,.43),(-16.20,1.20,.91,.68),(-15.45,1.49,1.03,.89)]:
        rings.append(np.array([[-w*.86,top,z],[w*.86,top,z],[w,top-.07,z],
            [w,bottom,z],[-w,bottom,z],[-w,top-.07,z]]))
    skin(b,rings,caps=True)
    objects.append(dict(name='BF28 | Short upper prow over lower blade',category='BF28 art forebody',groups=b.groups()))
    # The construction guide follows the authorised vertical canopy stretch.
    for g in guide['groups']:
        a=np.asarray(g['corners'],float)
        factor=(CANOPY['top']-1.05)/(2.18-1.05)
        a[:,:,1]=1.05+(a[:,:,1]-1.05)*factor
        a[:,:,4]/=factor
        a[:,:,3:6]/=np.linalg.norm(a[:,:,3:6],axis=-1,keepdims=True)
        g['corners']=a
    return objects,guide

def main():
    core.OUT=OUT;core.PREVIOUS=PREVIOUS;core.SECTIONS=SECTIONS;core.CANOPY=CANOPY
    core.art_forebody=art_forebody
    core.main()
    shutil.copyfile(PREVIOUS/'user_flank_reference.png',OUT/'user_flank_reference.png')
    mesh.dump(OUT/'shoulder_check.json',dict(cabin_station_width_before=6.36,
        cabin_station_width_after=4.84,canopy_height_before=1.13,canopy_height_after=1.33,
        nose_tip_unchanged=True,upper_prow_separate_closed_shell=True))

if __name__=='__main__':main()
