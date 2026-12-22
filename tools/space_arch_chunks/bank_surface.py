"""Sedimentary rock in Blender. The bed coordinate follows the cut faces."""
import bpy


def bank_material(images, variant='15'):
    mat = bpy.data.materials.new('1A • River bluff')
    mat.diffuse_color = (.21, .22, .24, 1)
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

    def ramp(name, x, y, field, stops):
        n = node('ValToRGB', name, x, y)
        elements = n.color_ramp.elements
        elements.remove(elements[1])
        for i, (t,value) in enumerate(stops):
            p = elements.new(t) if i else elements[0]
            p.position = t
            p.color = (value,value,value,1)
        link(field,n.inputs[0])
        return n.outputs[0]

    position = node('TexCoord','Local position',-2450,10).outputs['Generated']
    coord = node('Attribute','Cut height in metres',-2450,790)
    coord.attribute_name = 'Bed height'
    scale = node('MapRange','Datum',-2250,790)
    scale.inputs['From Min'].default_value = -4000
    scale.inputs['From Max'].default_value = 1000
    link(coord.outputs['Fac'],scale.inputs[0])
    axes = node('SeparateXYZ','Plan',-2220,455)
    link(position,axes.inputs[0])
    bedding = node('CombineXYZ','Inclined strata',-1890,460)
    link(axes.outputs[0],bedding.inputs[0])
    link(axes.outputs[1],bedding.inputs[1])
    link(scale.outputs[0],bedding.inputs[2])

    def noise(name, x, y, vector, stretch, detail):
        axis = node('VectorMath',name+' • grain',x-190,y)
        axis.operation = 'MULTIPLY'
        axis.inputs[1].default_value = stretch
        link(vector,axis.inputs[0])
        n = node('TexNoise',name,x,y)
        n.inputs['Scale'].default_value = 1
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = .58
        link(axis.outputs[0],n.inputs[0])
        return n.outputs['Fac']

    bedding = bedding.outputs[0]
    seam = noise('Thin-bedded shale',-1400,440,bedding,(5.2,5.6,130),5)
    wear = noise('Mineral pockets',-1400,940,position,(5,5,6),4)
    ripple = noise('Sedimentation',-1400,1440,bedding,(9,8,19),5)
    height = node('Math','Irregular contact',-1130,1470)
    height.operation = 'MULTIPLY_ADD'
    link(ripple,height.inputs[0])
    height.inputs[1].default_value = .022
    link(scale.outputs[0],height.inputs[2])
    offset = node('Math','Bed position',-910,1460)
    offset.operation = 'SUBTRACT'
    link(height.outputs[0],offset.inputs[0])
    offset.inputs[1].default_value = .011
    level = offset.outputs[0]

    # Large light beds stop at the two real undercuts. Small outcrops at
    # the base and the cap carry the same minerals, but with less contrast.
    pale = ramp('Resistant beds',-660,1640,level,[
        (.168,.09),(.172,.35),(.20,.33),(.21,.08),(.268,.04),(.271,.44),(.307,.42),
        (.314,.08),(.365,.07),(.373,.28),(.389,.15),(.435,.21),(.443,.65),
        (.501,.81),(.513,.67),(.518,.1),(.589,.04),(.609,.06),(.615,.68),
        (.688,.91),(.698,.75),(.704,.16),(.739,.12),(.766,.34),(.81,.17),(.93,.39)])
    oxide = ramp('Narrow iron deposits',-660,1280,level,[
        (.307,.0),(.31,.37),(.313,0.),(.511,0.),(.515,.65),(.52,.25),(.522,0.),
        (.694,0.),(.700,.80),(.706,.71),(.710,0.),(.792,0.),(.795,.22),(.798,0.)])
    patches = [(.32,.08),(.50,.83),(.68,1.)]
    if variant != '15':
        patches = [(.38,.01),(.455,.13),(.55,.95),(.68,1.)]
    weather = ramp('Exposed patches',-1020,975,wear,patches)
    iron = mix('MULTIPLY','Ochre fragments',-315,1230,1.,oxide,weather)
    lamina = ramp('Narrow laminae',-1020,430,seam,[
        (.285,.46),(.37,.84),(.409,.33),(.44,.82),(.51,.96),(.54,.44),(.562,.94),(.69,1.)])

    def rock(name, x, y, vector, stretch, tint, amount):
        mapping = node('VectorMath',name+' • scale',x-200,y)
        mapping.operation = 'MULTIPLY'
        mapping.inputs[1].default_value = stretch
        link(vector,mapping.inputs[0])
        n = node('TexImage',name,x,y)
        n.image = images[name]
        n.projection = 'BOX'
        n.projection_blend = .23
        if name == 'limestone.png':
            n.extension = 'MIRROR'
        link(mapping.outputs[0],n.inputs[0])
        return mix('MIX',name+' • tint',x+305,y,amount,n.outputs[0],tint)

    if variant == 'A':
        dark = rock('rock_dark.tga',-1480,-100,bedding,(1.5,1.5,4.2),(.071,.087,.114,1),.57)
        light = rock('mat_t37_d.tga',-1480,-580,bedding,(1.7,1.6,2.6),(.29,.335,.415,1),.31)
        rust = rock('mat_o15_a.tga',-1480,-1060,bedding,(1.6,1.4,3.8),(.38,.119,.036,1),.55)
        grains = rock('tau_detail.tga',-1480,-1540,position,(6.8,5.2,7.1),(.6,.62,.65,1),.2)
    elif variant == 'B':
        dark = rock('mat_lcal_b.tga',-1480,-100,bedding,(1.3,1.1,4.2),(.14,.099,.075,1),.37)
        light = rock('mat_t29_a.tga',-1480,-580,bedding,(1.4,1.3,2.75),(.445,.37,.277,1),.42)
        rust = rock('mat_o15_a.tga',-1480,-1060,bedding,(2.,1.7,3.1),(.5,.163,.044,1),.62)
        grains = rock('rock_detail.tga2',-1480,-1540,position,(6.4,5.8,7.6),(.63,.59,.53,1),.33)
    elif variant == 'C':
        # Map shale along the actual bed elevations. Very shallow changes
        # of phase keep the fine laminations from aligning across a split.
        layer = node('CombineXYZ','Stone along the ledges',-2000,-610)
        link(axes.outputs[0],layer.inputs[0])
        link(axes.outputs[1],layer.inputs[1])
        link(level,layer.inputs[2])
        dark = rock('rock_dark.tga',-1480,-100,bedding,(1.6,1.45,5.),(.072,.083,.101,1),.61)
        light = rock('limestone.png',-1480,-580,layer.outputs[0],(3.2,2.5,6.6),(.33,.344,.354,1),.07)
        rust = rock('asteroid_rock_01.tga',-1480,-1060,bedding,(1.75,1.6,3.3),(.405,.124,.05,1),.55)
        grains = rock('rock_detail.tga2',-1480,-1540,position,(7.,6.1,8.4),(.6,.62,.65,1),.31)
    else:
        dark = rock('rock_dark.tga',-1480,-100,bedding,(1.9,1.9,5.2),(.119,.132,.153,1),.64)
        light = rock('rock3c.tga',-1480,-580,position,(1.9,1.7,2.1),(.354,.375,.385,1),.66)
        rust = rock('asteroid_rock_01.tga',-1480,-1060,position,(1.5,1.5,2.3),(.37,.135,.044,1),.62)
        grains = rock('rock_detail.tga2',-1480,-1540,position,(7.5,7.2,7.9),(.6,.62,.65,1),.18)
    shale = mix('MULTIPLY','Fine bedding on shale',-710,54,.67,dark,lamina)
    limestone = mix('MULTIPLY','Pale faces',-716,-340,.26,light,lamina)
    stone = mix('MIX','Broad strata',-243,95,pale,shale,limestone)
    mineral = mix('MIX','Mineral seams',18,140,iron,stone,rust)
    face = mix('MULTIPLY','Grain',268,120,.32,mineral,grains)
    height_detail = mix('MIX','Eroded edges',-330,-588,.46,lamina,grains)
    if variant == 'C':
        height_detail = mix('MIX','Limestone cleavage',-40,-495,pale,height_detail,light)
    bump = node('Bump','Fine grain only',278,-366)
    bump.inputs['Strength'].default_value = .29
    bump.inputs['Distance'].default_value = 12.
    link(height_detail,bump.inputs['Height'])
    shader = node('BsdfPrincipled','Cut shale and pale beds',570,60)
    shader.inputs['Roughness'].default_value = .8
    link(face,shader.inputs['Base Color'])
    link(bump.outputs[0],shader.inputs['Normal'])
    link(shader.outputs[0],node('OutputMaterial','Surface',900,60).inputs['Surface'])
    return mat

