"""Material layout on the cut shelves of Space Arch 1A, in local metres."""
import bpy
import numpy as np
from field_blender import digest

# These names are existing records in ast_ku_tgk.mat.
ROCK = 'arch_ast1'
DARK = 'ku_tgk_xast_b'
IRON = 'ast_rock_dynamic1'
CROWN = 'mat_ktgk_co'
MAPS = {
    ROCK: ('rock3c.tga','rock_detail.tga2'),
    DARK: ('rock_dark.tga','rock_detail.tga2'),
    IRON: ('asteroid_rock_01.tga',None),
    CROWN: ('rock3c.tga','detailmap_rock01')
}
LIGHT, SHADOW, OXIDE, CAP = range(4)


def load_images(folder, catalog):
    images = bpy.data.images
    for name in ['rock_dark.tga','asteroid_rock_01.tga']:
        record = next(row for row in catalog if row['name']==name)
        path = folder.parent.parent/'15_materials/mips'/record['file']
        assert digest(path)==record['sha256']
        if name not in images:
            image = images.load(str(path))
            image.name = name
            image.pack()
    path = folder/'detailmap_rock01.dds'
    assert digest(path)=='9030e8b1befa9b5642788c01403d44d7c944fa08f7cc46bc1e223c23663f9103'
    image = images.load(str(path))
    image.name = 'detailmap_rock01'
    image.pack()


def assign(ob, basis):
    me = ob.data
    xyz = np.array([v.co[:] for v in me.vertices])
    faces = np.array([p.vertices[:] for p in me.polygons])
    # Undo the final fit before finding the original joint planes.
    low = np.array(ob['Pre-fit min'])
    high = np.array(ob['Pre-fit max'])
    local = low + (xyz-xyz.min(0))*(high-low)/np.ptp(xyz,axis=0)
    x,y,z = (local @ basis.T).T
    joint = x + .16*y - .079*z
    bed = np.array([v.value for v in me.attributes['Bed height'].data])
    normals = np.array([p.normal[:] for p in me.polygons]) @ basis.T
    results = []
    for i,face in enumerate(faces):
        h = bed[face].mean()
        s = joint[face].mean()
        front = y[face].mean()<0
        up = normals[i,2]
        width = np.ptp(bed[face])
        # Each bank breaks off at a different joint. The main vertical
        # rift and the returns below projecting shelves stay in shadow.
        material = SHADOW
        if h > -190:
            material = CAP if up>.17 else LIGHT
        elif -957 < h < -540:
            if -1510<s<47 or 186<s<1350:
                material = LIGHT
        elif -1805 < h < -1450:
            if -1030<s<-167 or 84<s<973:
                material = LIGHT
        elif -2150<h<-2025 and (s<47 or s>830):
            material = LIGHT
        elif -2690<h<-2440 and s>552:
            material = LIGHT
        elif -3150<h<-2950 and s<302:
            material = LIGHT

        # A few broken faces retain iron staining along the exposed edges.
        # Avoid colouring a whole simplified wall if it spans a thin seam.
        if width<115 and up>-.64:
            if -540<h<-503 and (-1260<s<-394 or 302<s<830 or 888<s<973):
                material = OXIDE
            if -1450<h<-1410 and (-632<s<-167 or 186<s<830):
                material = OXIDE
            if -2150<h<-2070 and -1030<s<-632:
                material = OXIDE
            if -412<h<-234 and 830<s<888 and front:
                material = OXIDE
            if -1360<h<-1320 and -167<s<-70 and not front:
                material = OXIDE
        if s>1350 and -897<h<-540:
            material = CAP
        if -300<h<-234 and -1260<s<-632:
            material = LIGHT
        if -1320<h<-1288 and 888<s<1350:
            material = LIGHT
        if -2690<h<-2660 and s<-394:
            material = LIGHT
        if -192<h<-155 and s<-394:
            material = SHADOW
        if front and 47<s<149 and h<100:
            material = SHADOW
        if up<-.56 and h>-2450:
            material = SHADOW
        if not front and -412<h<-262 and s<-167:
            material = LIGHT
        if material==OXIDE and len(faces)<=1150:
            material = SHADOW
        results.append(material)
        me.polygons[i].material_index = material

    # Align side charts with the dip. Keep identical phase on adjacent faces.
    tilt = np.array([-.219,-.031,1.])
    tilt /= np.linalg.norm(tilt)
    u = np.cross([0,1,0],tilt)
    u /= np.linalg.norm(u)
    axes = np.stack([u,np.cross(tilt,u),tilt]) @ basis
    points = xyz @ axes.T
    uv = me.uv_layers.active
    for face in me.polygons:
        normal = np.array(face.normal) @ axes.T
        axis = np.argmax(abs(normal))
        size = [515.,335.,640.,725.][results[face.index]]
        for k in face.loop_indices:
            x,y,z = points[me.loops[k].vertex_index]
            a = y if axis==0 else x
            b = y if axis==2 else z
            uv.data[k].uv = (a/size+2.348, b/size-3.886)
    me.update()
    weights = np.array([p.area for p in me.polygons])
    print(ob.name,'area %', np.bincount(results,weights)*100/weights.sum(),flush=True)

