"""BF28/06: lower hump and a bevel / flat land / bevel upper flank.

The lid is deferred. Existing lid surfaces only follow the lower envelope;
no new lid pattern, mechanics or textures are authored in this iteration.
"""
import copy
import hashlib
import json
import shutil

import numpy as np

import bw_freighter_bf28_05 as previous

base=previous.base
ROOT=base.ROOT
OUT=base.TOPIC/'prototypes/bf28_06'
SOURCE=base.TOPIC/'prototypes/bf28_05/geometry.json'
DATUM=4.08  # Retain the aft deck, engine collar and all lower side levels.
OLD_TOP=6.90
NEW_TOP=5.80
SCALE=(NEW_TOP-DATUM)/(OLD_TOP-DATUM)


def lowered(y):
    return np.minimum(y,DATUM)+np.maximum(y-DATUM,0)*SCALE


def split_triangle(corners):
    """Split at the deformation plane so neighboring boundaries stay joined."""
    if corners[:,1].min()>=DATUM-1e-9 or corners[:,1].max()<=DATUM+1e-9:
        return [corners]
    polygons=[]
    for high in (False,True):
        poly=[]
        for a,b in zip(corners,np.roll(corners,-1,axis=0)):
            da,db=a[1]-DATUM,b[1]-DATUM
            inside_a=da>=0 if high else da<=0
            inside_b=db>=0 if high else db<=0
            if inside_a:
                poly.append(a)
            if inside_a!=inside_b:
                poly.append(a+(b-a)*(da/(da-db)))
        for i in range(1,len(poly)-1):
            tri=np.array([poly[0],poly[i],poly[i+1]])
            if np.linalg.norm(np.cross(tri[1,:3]-tri[0,:3],tri[2,:3]-tri[0,:3]))>1e-10:
                polygons.append(tri)
    return polygons


def lower_lid(entry):
    result=copy.deepcopy(entry)
    for group in result['groups']:
        triangles=[]
        for old in np.array(group['corners'],float):
            for corners in split_triangle(old):
                corners=corners.copy()
                old_y=corners[:,1].copy()
                corners[:,1]=lowered(old_y)
                normal=np.cross(corners[1,:3]-corners[0,:3],corners[2,:3]-corners[0,:3])
                normal/=np.linalg.norm(normal)
                corners[:,3:6]=normal
                triangles.append(corners)
        group['corners']=np.array(triangles)
    if entry['name'].startswith('Lid |'):
        result['category']='Deferred lid | envelope only'
    return result


def shoulder_profiles():
    stations=np.array(previous.CAP_STATIONS)
    zvalues=list(stations[:,0])
    # Both the inner and outer boundaries bend where they cross the datum.
    for ys in (stations[:,1],):
        for za,zb,ya,yb in zip(stations[:-1,0],stations[1:,0],ys[:-1],ys[1:]):
            if min(ya,yb)<DATUM<max(ya,yb):
                zvalues.append(za+(zb-za)*(DATUM-ya)/(yb-ya))
    inner_widths=[previous.cap_half_profile(z,h)[0,0] for z,h in stations]
    profiles=[]
    for z in sorted(set(zvalues)):
        old_top=np.interp(z,stations[:,0],stations[:,1])
        top=float(lowered(old_top))
        outer_y=np.interp(z,base.SECTIONS[:,0],lowered(base.SECTIONS[:,4]))
        outer_x=base.at(z,3)-base.SIDE_SLOPE*(outer_y-base.at(z,5))
        inner_x=np.interp(z,stations[:,0],inner_widths)
        span=outer_x-inner_x
        land_y=top-(top-outer_y)*.50
        ring=np.array([[inner_x,top,z],
                       [inner_x+span*.28,land_y,z],
                       [inner_x+span*.68,land_y,z],
                       [outer_x,outer_y,z]])
        if z in (stations[0,0],stations[-1,0]):
            # Fade into the retained end section instead of leaving a slit.
            ring[:,1]=top+(ring[:,0]-inner_x)*(outer_y-top)/span
        profiles.append(ring)
    return profiles


def main():
    free=shutil.disk_usage(ROOT).free
    assert free>2*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    data=json.loads(SOURCE.read_text('utf8'))
    objects=[];unchanged=[];lowered_names=[]
    for entry in data['objects']:
        if entry['category']=='Cargo flank':
            continue
        if 'Crown chamfer broad shoulder and lower bevel' in entry['name']:
            continue
        affected=entry['name'].startswith('Lid |')
        above=any(np.array(g['corners'])[:,:,1].max()>DATUM+1e-9 for g in entry['groups'])
        if affected and above:
            objects.append(lower_lid(entry));lowered_names.append(entry['name'])
        else:
            objects.append(copy.deepcopy(entry));unchanged.append(entry['name'])
    # Rebuild the side contours from their lowered control corners. A pointwise
    # warp would introduce a kink in each formerly straight diagonal boundary.
    def emit_flank(name,builder,category):
        objects.append(dict(name=name,groups=builder.groups(),category=category))
    previous.flanks(adjust_height=lowered,emit=emit_flank)
    profiles=shoulder_profiles()
    for sign,label in ((-1,'Port'),(1,'Starboard')):
        for index,part in enumerate(('Inner bevel','Flat intermediate land','Outer bevel into flank')):
            builder=base.B()
            for a,b in zip(profiles,profiles[1:]):
                corners=np.array([a[index],a[index+1],b[index+1],b[index]])
                corners[:,0]*=sign
                builder.face(corners,base.P,normal=(sign,1,0))
            objects.append(dict(name=label+' | Upper shoulder | '+part,
                                category='Upper shoulder',groups=builder.groups()))
    old_lookup={o['name']:o for o in data['objects']}
    assert all(old_lookup[o['name']]==o for o in objects if o['name'] in unchanged)
    positions=np.concatenate([np.array(g['corners'])[:,:,:3] for o in objects for g in o['groups']])
    areas=np.linalg.norm(np.cross(positions[:,1]-positions[:,0],positions[:,2]-positions[:,0]),axis=1)/2
    assert np.isfinite(positions).all() and (areas>1e-9).all()
    data.update(objects=objects,triangles=len(positions),unchanged_objects=unchanged,
                lowered_objects=lowered_names,shoulder_profiles=profiles,
                source_geometry_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                scope='Upper shoulder bevel / flat land / bevel and lower hump. Lid deferred.',
                hump_height=dict(previous=OLD_TOP,current=NEW_TOP,fixed_datum=DATUM),
                analysis=(OUT/'README.md').as_posix())
    base.mesh.dump(OUT/'geometry.json',data)
    shutil.copyfile(SOURCE.parent/'authoring_controls.json',OUT/'authoring_controls.json')
    base.mesh.dump(OUT/'geometry_check.json',dict(source=str(SOURCE),
        unchanged_objects=unchanged,minimum_triangle_area=float(areas.min()),
        triangles=len(positions),free_bytes_before=free,
        mid_profile=profiles[next(i for i,r in enumerate(profiles) if r[0,2]==-3.5)]))
    print(json.dumps(dict(output=str(OUT),triangles=len(positions),unchanged_objects=len(unchanged),height=NEW_TOP)))


if __name__=='__main__':
    main()
