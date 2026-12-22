"""Space Arch 1A. Use the same physical texture scale on all four meshes."""
import bpy


def asteroid_material(images, key):
    mat = bpy.data.materials.new('1A • Asteroid')
    mat.diffuse_color = (.081,.096,.117,1)
    tree = mat.node_tree
    tree.nodes.clear()
    link = tree.links.new

    def node(kind, label, x, y):
        n = tree.nodes.new('ShaderNode'+kind)
        n.label = label
        n.location = x, y
        return n

    def mix(kind, name, x, y, factor, a, b):
        n = node('MixRGB', name, x, y)
        n.blend_type = kind
        for socket, value in zip(n.inputs, (factor,a,b)):
            if isinstance(value, (tuple,float)):
                socket.default_value = value
            else:
                link(value, socket)
        return n.outputs[0]

    local = node('TexCoord','Local metres',-2010,90).outputs['Object']
    offset = node('VectorMath','Tile origin',-1770,90)
    offset.operation = 'ADD'
    link(local,offset.inputs[0])
    if key == 'F':
        offset.inputs[1].default_value = (2000,2210,3980)
    else:
        offset.inputs[1].default_value = (1740,1950,3370)
    position = offset.outputs[0]

    def rock(name, metres, y, vector=position):
        scale = node('VectorMath',str(metres)+' m per tile',-1120,y)
        scale.operation = 'SCALE'
        scale.inputs['Scale'].default_value = 1/metres
        link(vector,scale.inputs[0])
        tex = node('TexImage',name,-885,y)
        tex.image = images[name]
        tex.projection = 'BOX'
        tex.projection_blend = .30
        tex.extension = 'MIRROR'
        link(scale.outputs[0],tex.inputs[0])
        return tex.outputs['Color']

    shader = node('BsdfPrincipled','Space-weathered rock',600,330)
    shader.inputs['Roughness'].default_value = .88
    shader.inputs['Specular IOR Level'].default_value = .22
    base = rock('rock3c.tga',2070,750)
    if key == 'K':
        # The original diffuse under the same light as the other treatments.
        face = mix('MIX','Soften bright grains',-480,640,.57,base,(.048,.059,.074,1))
    elif key == 'P':
        dark = rock('rock_dark.tga',1920,300)
        craters = rock('detailmap_crater_mid.tga',4420,-180)
        substrate = mix('MIX','Dark matrix',-520,700,.40,base,dark)
        dust = mix('MIX','Regolith',-285,700,.81,substrate,(.092,.096,.106,1))
        # This game map already has lit rims. It is not a height field.
        face = mix('MULTIPLY','Crater floors',-20,700,.96,dust,craters)
        face = mix('MULTIPLY','Albedo',210,700,1.,face,(4.95,5.24,5.68,1))
        relief = substrate
        strength = .27
        distance = 5.
    elif key == 'F':
        # Cross two scales of breccia. Vary their influence across the body
        # without referencing a particular shelf or axis on the mesh.
        # Keep the box projection axes aligned with the object normals.
        matrix = rock('impact_breccia.png',4630,300)
        chips = rock('impact_breccia.png',1310,-140,local)
        grit = rock('rock_detail.tga2',610,-580)
        mask = node('TexNoise','Fragment clusters',-1400,920)
        mask.inputs['Scale'].default_value = 1/920
        mask.inputs['Detail'].default_value = 3
        link(position,mask.inputs['Vector'])
        patches = node('MapRange','Small fragments',-490,-180)
        patches.inputs['From Min'].default_value = .37
        patches.inputs['From Max'].default_value = .68
        patches.inputs['To Min'].default_value = .08
        patches.inputs['To Max'].default_value = .59
        link(mask.outputs['Fac'],patches.inputs[0])
        relief = mix('MIX','Impact breccia',-215,270,patches.outputs[0],matrix,chips)
        face = mix('MIX','Ku Tgk inclusions',-210,660,.045,relief,base)
        face = mix('MULTIPLY','Fine grit',25,660,.16,face,grit)
        face = mix('MULTIPLY','Fresh chips',280,660,1.,face,(.81,.92,1.08,1))
        relief = mix('MIX','Crushed rock',30,-120,.035,relief,grit)
        strength = .34
        distance = 34.
    else:
        raise ValueError(key)
    if key != 'K':
        bump = node('Bump','Surface detail',325,-70)
        bump.inputs['Strength'].default_value = strength
        bump.inputs['Distance'].default_value = distance
        link(relief,bump.inputs['Height'])
        link(bump.outputs[0],shader.inputs['Normal'])
    link(face,shader.inputs['Base Color'])
    link(shader.outputs[0],node('OutputMaterial','Surface',920,330).inputs['Surface'])
    return mat

