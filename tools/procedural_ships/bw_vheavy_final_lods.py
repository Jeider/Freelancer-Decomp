"""Existing elite atlas on unchanged parts; native UVs on new ELITE2 geometry."""
import sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure
configure('ship_design');sys.path.insert(0,str(HERE))
import bpy,numpy as np
from mathutils import Vector
import bw_elite_final_blender as helper
from rh_concept_b_final_blender import mesh_object,groups_from_mesh
from types import SimpleNamespace
ROOT=HERE.parents[1]
OUT=ROOT/'out/ship_design/bw_family/vheavy_fighter/bw_pir_vheavy_fighter'
ELITE=ROOT/'out/ship_design/bw_family/elite/bw_pir_elite'
def read(name):return json.loads((OUT/name).read_text('utf8'))
def dump(path,data):path.write_text(json.dumps(data,default=lambda x:x.tolist() if hasattr(x,'tolist') else float(x),separators=(',',':')),encoding='utf8')
def packed(gs):return [dict(g,corners=np.array(g['corners'],float)) for g in gs]
def project(gs,key):
    views=json.loads((ELITE/'projectors.json').read_text('utf8'))[key];result=[]
    for g in gs:
        for t in np.array(g['corners'],float):
            n=np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]);p=max(views,key=lambda q:n@q['normal'])
            co=t[:,:3]-p['center'];x,y=p['tile'];t[:,6]=(x+co@p['u']/p['scale']+.5)/8;t[:,7]=(y+.5-co@p['v']/p['scale'])/8;result.append(t)
    return [dict(material=0,corners=np.array(result),unused=204)]
d=SimpleNamespace(OUT=OUT,read=read,dump=dump,packed=packed,count=lambda parts:sum(len(g['corners']) for gs in parts.values() for g in gs),
    NEW_ZONES=('port_wing02','star_wing02'),elite=SimpleNamespace(read=lambda name:json.loads((ELITE/name).read_text('utf8'))),eb=SimpleNamespace(project=project))

def simplify(entry,ratio):
    ob,slots=mesh_object(entry,entry['name']);ob.data.validate(verbose=False,clean_customdata=False)
    mod=ob.modifiers.new('Distant silhouette','DECIMATE');mod.ratio=ratio;mod.use_collapse_triangulate=True
    ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get());me=ev.to_mesh()
    gs=groups_from_mesh(me,slots);ev.to_mesh_clear();bpy.data.objects.remove(ob,do_unlink=True)
    return gs

def native_skin(gs,source):
    """Project a minimal convex proxy onto the nearest matching native face chart."""
    triangles=[]
    for g in source:
        for t in np.array(g['corners'],float):
            n=np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]);size=np.linalg.norm(n)
            if size>1e-9:triangles.append((g['material'],t,n/size,t[:,:3].mean(0)))
    result={}
    for g in gs:
        for tri in np.array(g['corners'],float):
            n=tri[0,3:6];c=tri[:,:3].mean(0)
            mid,t,_,_=min(triangles,key=lambda q:np.linalg.norm(c-q[3])+8*(1-n@q[2]))
            edges=(t[1:,:3]-t[0,:3]).T
            weights=np.linalg.lstsq(edges,(tri[:,:3]-t[0,:3]).T,rcond=None)[0].T
            tri[:,6:8]=t[0,6:8]+weights@(t[1:,6:8]-t[0,6:8])
            result.setdefault(mid,[]).append(tri)
    return [dict(material=mid,corners=np.array(ts),unused=204) for mid,ts in result.items()]

def lods():
    data=d.read('input.json');helper.DATA=data;helper.clear();helper.materials()
    unchanged=set(data['unchanged_objects']);oldmedium=d.elite.read('medium_world.json');oldfar=d.elite.read('minimum_world.json')
    medium={name:d.packed(gs) for name,gs in oldmedium.items() if name in data['parts'] and name!='Root'}
    far={name:d.packed(gs) for name,gs in oldfar.items() if name in data['parts'] and name!='Root'}
    medium['Root']=[];far['Root']=[];stats=[]
    for ob in data['objects']:
        owner=ob['owner'];native=ob['name'] not in unchanged
        if owner!='Root' and not native:continue
        key=helper.projection_owner(ob)
        if ob['name']=='Native_cockpit_shell_and_frame':gs=d.packed(ob['groups'])
        else:
            gs=simplify(ob,.44 if native else .27)
            if not native:gs=d.eb.project(gs,key)
        if owner=='Root':medium['Root']+=gs
        else:medium.setdefault(owner,[]).extend(gs) if owner not in oldmedium else None
        if native and owner!='Root':
            # Replace an old lower blade wholesale; append its existing small pylon below.
            if 'Lower_wide_ribbed_wing' in ob['name'] or 'sidebar' in owner:medium[owner]=gs
            elif 'pylon' in ob['name']:medium.setdefault(owner,[]).extend(gs)
        stats.append(dict(object=ob['name'],medium_triangles=sum(len(g['corners']) for g in gs),native_uv=native))
    obs={o['name']:o for o in data['objects']};proxies=read('far_proxies.json')
    for name,limit in [('Native_cockpit_shell_and_frame',12),('Canopy_seat_and_forward_belly',10),
        ('Spear_nose_paired_intakes',12),('Octagonal_upper_fuselage_oblique_cheek_grilles',18),
        ('Detailed_native_profile_keel',9),('Compact_lower_gondola_without_oversized_base',14)]:
        ob=obs[name];far['Root']+=d.eb.project(proxies[name],helper.projection_owner(ob))
    for label in ('Port','Starboard'):
        for suffix,limit in [('_Short_B04_arch',9),('_Wing_receiver_local_land',8),('_Lower_local_wing_land',10)]:
            ob=obs[label+suffix];gs=proxies[label+suffix]
            far['Root']+=native_skin(gs,ob['groups']) if ob['name'] not in unchanged else d.eb.project(gs,helper.projection_owner(ob))
    for ob in data['objects']:
        if 'Lower_wide_ribbed_wing' in ob['name']:
            far[ob['owner']]=native_skin(proxies[ob['name']],ob['groups'])
        elif 'sidebar' in ob['owner']:
            # Preserve the actual bent shape rather than convex-filling its empty frame.
            far[ob['owner']]=simplify(ob,.18)
    assert set(medium)==set(far)==set(data['parts'])
    assert d.count(far)<700,d.count(far)
    d.dump(d.OUT/'medium_world.json',medium);d.dump(d.OUT/'minimum_world.json',far)
    d.dump(d.OUT/'lod_check.json',dict(medium_triangles=d.count(medium),minimum_triangles=d.count(far),
        native_uv_new_parts=True,new_atlas=False,unchanged_parts_use_existing_shared_atlas=True,objects=stats))
    print('LODS',d.count(medium),d.count(far),flush=True)

def damage():
    helper.OUT=d.OUT;helper.DATA=d.read('input.json');helper.DM=helper.DATA['damage_material'];helper.EQ=helper.DATA['equipment_material']
    helper.damage(d.NEW_ZONES);helper.damage_lods()

if __name__=='__main__':
    if '--lods' in sys.argv:lods()
    if '--damage' in sys.argv:damage()
