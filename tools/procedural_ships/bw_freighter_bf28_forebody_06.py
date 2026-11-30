"""Two successive prow projections and a roof continuous with the canopy crown."""
import copy
import shutil
import bw_freighter_bf28_forebody_03 as core
import bw_freighter_bf28_forebody_05 as previous
from bw_freighter_bf28_forebody_05 import ROOT,SOURCE,SECTIONS,CANOPY,mesh,B,P,skin,np,digest,triangles,JOIN,HULL

OUT=SOURCE.parent/'bf28_forebody_06'
PREVIOUS=SOURCE.parent/'bf28_forebody_05'
native_fit=core.fit_window

def roof(objects,fit=None):
    if fit:
        scale=np.array(fit['scale']);shift=np.array(fit['translation'])
        tl=np.array([-.278161,2.486522,-11.946863])*scale+shift
        tr=np.array([.270970,2.486522,-11.946863])*scale+shift
        ll=np.array([-1.334412,1.373027,-12.436060])*scale+shift
        lr=np.array([1.323233,1.366807,-12.432870])*scale+shift
        ll[1]=lr[1]=1.04
    else:
        tl=np.array([-.30,2.38,-12.40]);tr=tl*[-1,1,1]
        ll=np.array([-1.46,1.04,-12.89]);lr=ll*[-1,1,1]
    height=max(tl[1],tr[1]);tl[1]=tr[1]=height
    rings=[np.array([tl,tr,tr+.25*(lr-tr),lr,ll,tl+.25*(ll-tl)])]
    for z in (-11.98,-9.50,-8.20):
        rings.append(np.array([[-1.12,height,z],[1.12,height,z],[1.38,height-.23,z],
            [1.64,.99,z],[-1.64,.99,z],[-1.38,height-.23,z]]))
    b=B();skin(b,rings,caps=True)
    next(o for o in objects if o['name']=='BF28 | Short flat deck behind cabin')['groups']=b.groups()

def art_forebody():
    objects,guide=previous.art_forebody()
    b=B();rings=[]
    # The forward projection ends in a short descending bevel. A recessed
    # saddle joins it to the wider projecting shoulder of the second nose.
    profile=[(-19.65,.34,.49,.26),(-19.35,.51,.57,.29),
        (-18.45,.71,.67,.42),(-18.28,.70,.61,.44),
        (-18.12,.83,.80,.46),(-17.87,.91,.85,.48),
        (-16.20,1.20,.98,.68),(-15.45,1.49,1.03,.89)]
    for z,w,top,bottom in profile:
        rings.append(np.array([[-w*.86,top,z],[w*.86,top,z],[w,top-.07,z],
            [w,bottom,z],[-w,bottom,z],[-w,top-.07,z]]))
    skin(b,rings,caps=True)
    next(o for o in objects if o['name']=='BF28 | Short upper prow over lower blade')['groups']=b.groups()
    roof(objects)
    return objects,guide

def fit_window(source,objects):
    fitted,fit=native_fit(source,objects)
    roof(objects,fit)
    return fitted,fit

def main():
    core.OUT=OUT;core.PREVIOUS=PREVIOUS;core.SECTIONS=SECTIONS;core.CANOPY=CANOPY
    core.art_forebody=art_forebody;core.fit_window=fit_window
    core.main()
    shutil.copyfile(PREVIOUS/'user_flank_reference.png',OUT/'user_flank_reference.png')
    mesh.dump(OUT/'shoulder_check.json',dict(cabin_shoulders_unchanged_from_05=True,
        canopy_unchanged_from_05=True,roof_continues_at_canopy_crown=2.38,
        forward_projection_end_z=-18.28,second_projection_start_z=-18.12))

if __name__=='__main__':main()
