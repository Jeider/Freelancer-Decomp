"""Create a packed authoring copy of Hassler; leave the working scene untouched."""
import hashlib
import json
from pathlib import Path
import bpy
from blender_workspace import configure
from design_archive import ROOT, atomic_json, digest

configure('ship_design')
source = ROOT/'out/character_rounding/hassler/native_upper/step_27/hassler_native_upper.blend'
target = ROOT/'out/character_rounding/hassler/archive_source/hassler_body.blend'
source_sha = digest(source)
bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
configure('ship_design')


def signatures(names):
    result = {}
    for name in sorted(names):
        ob = bpy.data.objects[name]
        data = dict(type=ob.type, matrix=[list(row) for row in ob.matrix_world],
                    parent=ob.parent.name if ob.parent else None)
        if ob.type == 'MESH':
            mesh = ob.data
            data.update(vertices=[list(v.co) for v in mesh.vertices],
                        faces=[list(p.vertices) for p in mesh.polygons],
                        materials=[m.name if m else None for m in mesh.materials],
                        face_materials=[p.material_index for p in mesh.polygons],
                        uvs={uv.name:[list(item.uv) for item in uv.data] for uv in mesh.uv_layers},
                        normals=[list(n.vector) for n in mesh.corner_normals],
                        groups=[g.name for g in ob.vertex_groups],
                        weights=[[(g.group,g.weight) for g in v.groups] for v in mesh.vertices])
        if ob.type == 'ARMATURE':
            data['bones'] = [(b.name, b.parent.name if b.parent else None,
                              [list(row) for row in b.matrix_local]) for b in ob.data.bones]
        result[name] = hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
    return result


keep = {ob.name for c in bpy.data.collections if c.name.startswith(('EDIT ', 'RIG ', 'CONTEXT ')) for ob in c.all_objects}
keep.update(ob.name for ob in bpy.data.objects if ob.type in ('CAMERA','LIGHT'))
before = signatures(keep)
actions = [a.name for a in bpy.data.actions]
removed = [ob.name for ob in bpy.data.objects if ob.name not in keep]
for name in removed: bpy.data.objects.remove(bpy.data.objects[name],do_unlink=True)
for c in list(bpy.data.collections):
    if c.name.startswith(('ARCHIVE ', 'REFERENCE ')): bpy.data.collections.remove(c)
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.file.pack_all()
target.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False,use_scripts=False)
configure('ship_design')
assert signatures(keep) == before, 'Authoring geometry/UV/weights/rig changed'
assert [a.name for a in bpy.data.actions] == actions
external = [im.filepath for im in bpy.data.images if im.source=='FILE' and not im.packed_file]
assert not external, external
assert digest(source) == source_sha
atomic_json(ROOT/'assets/design/hassler_minimal_source.json',dict(
    source=str(source), source_sha256=source_sha, path=target.relative_to(ROOT).as_posix(),
    sha256=digest(target), bytes=target.stat().st_size, kept_objects=len(keep),
    removed_reference_objects=removed, geometry_uv_normals_weights_rig_unchanged=True,
    actions=actions, packed_images=len(bpy.data.images), external_dependencies=external,
    original_working_file_unchanged=True))
print('MINIMAL_HASSLER',str(target),target.stat().st_size,flush=True)
