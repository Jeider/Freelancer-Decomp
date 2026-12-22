"""Procedural Blender materials. All coordinates stay local to the asteroid."""
import bpy


def material(stem):
    ice = stem.startswith('ast_ice')
    spike = stem.endswith('125')
    mat = bpy.data.materials.new(stem + (' • Glacier' if ice else ' • Iron shale'))
    mat.diffuse_color = (.18,.44,.60,1) if ice else (.21,.12,.08,1)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    link = tree.links.new

    def node(kind,label,x,y):
        n = tree.nodes.new('ShaderNode'+kind)
        n.label = label
        n.location = x,y
        return n

    def noise(label,x,y,coords,scale,detail,roughness):
        n = node('TexNoise',label,x,y)
        link(coords,n.inputs['Vector'])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=roughness
        return n.outputs['Fac']

    def combine(op,x,y,left,right,label=''):
        n = node('Math',label,x,y)
        n.operation=op
        link(left,n.inputs[0])
        if isinstance(right,(int,float)):
            n.inputs[1].default_value=right
        else:
            link(right,n.inputs[1])
        return n.outputs[0]

    def ramp(x,y,label,value,stops):
        n=node('ValToRGB',label,x,y)
        colors=n.color_ramp.elements
        colors.remove(colors[1])
        for i,(t,rgb) in enumerate(stops):
            point=colors.new(t) if i else colors[0]
            point.position=t
            point.color=(*rgb,1)
        link(value,n.inputs[0])
        return n.outputs[0]

    def tint(x,y,label,factor,base,overlay,method='MIX'):
        n=node('MixRGB',label,x,y)
        n.blend_type=method
        if isinstance(factor,float):
            n.inputs[0].default_value=factor
        else:
            link(factor,n.inputs[0])
        link(base,n.inputs[1])
        link(overlay,n.inputs[2])
        return n.outputs[0]

    coords=node('TexCoord','Local coordinates',-2200,100).outputs['Generated']
    stretch=node('VectorMath','Compression lines' if ice else 'Slate flakes',-1940,-370)
    stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=(1,1.9,1) if spike else (1,1,3.8 if ice else 5.3)
    link(coords,stretch.inputs[0])
    strata=stretch.outputs[0]
    coarse=noise('Weathering',-1830,570,coords,4.5,6,.64)
    flakes=noise('Layered grain',-1680,-210,strata,13,6,.61)
    grain=noise('Crystalline grain',-1680,-650,coords,104,4,.65)
    fine=combine('MULTIPLY',-1400,-670,grain,.39)
    relief=combine('ADD',-1200,-400,flakes,fine,'Micro relief')
    # Tilted bed that continues around the front, back and broken side planes.
    dot=node('VectorMath','Bedding angle',-1840,980)
    dot.operation='DOT_PRODUCT'
    link(coords,dot.inputs[0])
    slope = {'ast_rock_30':-.44,'ast_rock_60':-.32,'ast_rock_90':-.23}
    dot.inputs[1].default_value=(slope.get(stem,-.48),.17,1)
    error=combine('SUBTRACT',-1540,580,coarse,.5)
    warp=combine('MULTIPLY',-1350,580,error,.105 if not ice else .39)
    bed=combine('ADD',-1150,940,dot.outputs['Value'],warp,'Broken seam')
    shader=node('BsdfPrincipled','Packed ice' if ice else 'Weathered basalt',1040,480)
    if ice:
        # Frost on the exposed surface. Cut faces and deeper areas reveal blue ice.
        norm=node('NewGeometry','Surface',-1380,130)
        local=node('VectorTransform','Local normal',-1170,100)
        local.vector_type='NORMAL'
        local.convert_from='WORLD'
        local.convert_to='OBJECT'
        link(norm.outputs['Normal'],local.inputs['Vector'])
        top=node('SeparateXYZ','Frost exposure',-950,120)
        link(local.outputs[0],top.inputs[0])
        up=combine('MULTIPLY',-730,140,top.outputs['Z'],.26 if not spike else .14)
        veins=combine('MULTIPLY',-1150,-100,flakes,.42)
        cloudy=combine('ADD',-920,510,coarse,veins)
        density=combine('ADD',-490,400,cloudy,up)
        if stem=='ast_ice_90':
            # Blue exposed band between the two frost banks.
            shell=ramp(-870,950,'Glacier bands',bed,[
                (.12,(.98,.99,1)),(.25,(.79,.88,.94)),(.31,(.11,.42,.50)),
                (.39,(.11,.36,.40)),(.42,(.43,.68,.77)),(.48,(.07,.27,.39)),
                (.56,(.88,.94,.98)),(.74,(.94,.97,.99))])
            dark=(.18,.34,.47)
            middle=(.62,.79,.91)
        else:
            dark=(.009,.055,.12)
            middle=(.052,.26,.43)
        base=ramp(-180,530,'Blue depths and snowy edges',density,[
            (.38,dark),(.66,middle),(.81,(.17,.54,.73)),(.94,(.57,.82,.92)),
            (1,(.94,.97,.99))])
        if stem=='ast_ice_90':
            base=tint(190,710,'Cloudy cap',.58,shell,base,'MULTIPLY')
        cracks=node('TexVoronoi','Ice stress',-830,-400)
        cracks.feature='DISTANCE_TO_EDGE'
        cracks.inputs['Scale'].default_value=8.5
        link(strata,cracks.inputs['Vector'])
        lines=ramp(-500,-290,'White fault lines',cracks.outputs['Distance'],[
            (0,(.72,.87,.98)),(.006,(.12,.26,.32)),(.018,(0,0,0))])
        color=tint(250,300,'Ice inclusions',.20,base,lines,'ADD')
        rim=node('Fresnel','Icy silhouette',30,-155)
        rim.inputs['IOR'].default_value=1.38
        edge=combine('MULTIPLY',245,-120,rim.outputs[0],.57)
        color=tint(560,500,'Clear edge',.64,color,edge,'ADD')
        shader.inputs['Roughness'].default_value=.37 if spike else .45
        shader.inputs['IOR'].default_value=1.31
        shader.inputs['Transmission Weight'].default_value=.08 if stem=='ast_ice_90' else .23
        shader.inputs['Coat Weight'].default_value=.12
    else:
        signal=combine('MULTIPLY',-920,270,relief,.64)
        signal=combine('ADD',-700,410,signal,coarse)
        signal=combine('SUBTRACT',-490,410,signal,.42)
        rock=ramp(-250,460,'Iron oxides and dark shale',signal,[
            (.15,(.018,.017,.024)),(.34,(.044,.034,.033)),(.49,(.124,.079,.062)),
            (.58,(.205,.108,.061)),(.70,(.29,.19,.12)),(.88,(.42,.34,.29))])
        grey=ramp(-260,50,'Fresh fracture',signal,[
            (.18,(.037,.045,.059)),(.36,(.075,.091,.112)),(.54,(.18,.212,.244)),
            (.70,(.42,.42,.41)),(.90,(.65,.60,.49))])
        start,width={'ast_rock_30':(.106,.098),'ast_rock_60':(.447,.038),
                     'ast_rock_90':(.392,.090)}[stem]
        seam=ramp(-720,950,'Mineral layer',bed,[
            (start-.014,(0,0,0)),(start,(1,1,1)),(start+width,(1,1,1)),
            (start+width+.009,(0,0,0))])
        if stem=='ast_rock_60':
            grey=ramp(50,90,'Ochre seam',signal,[(.18,(.11,.04,.018)),(.78,(.65,.27,.078))])
        combined=tint(385,570,'Stratification',seam,rock,grey)
        bed_freq=combine('MULTIPLY',-740,1260,bed,173,'Irregular spacing')
        layer=node('Math','Fine shale',-500,1260)
        layer.operation='SINE'
        link(bed_freq,layer.inputs[0])
        shale=ramp(-250,1260,'Weathered steps',layer.outputs[0],[
            (0,(.58,.60,.63)),(.53,(.94,.95,.98)),(.87,(.73,.72,.72)),
            (.98,(.23,.20,.19))])
        split=node('TexVoronoi','Fracture',-920,-730)
        split.feature='DISTANCE_TO_EDGE'
        split.inputs['Scale'].default_value=7
        link(coords,split.inputs['Vector'])
        chip=combine('MULTIPLY',-710,-1010,error,.23)
        trace=combine('ADD',-495,-760,split.outputs[0],chip)
        cuts=ramp(-270,-760,'Cracked faces',trace,[
            (0,(.08,.07,.07)),(.009,(.29,.31,.33)),(.019,(1,1,1)),
            (.055,(.69,.67,.67)),(.12,(.87,.85,.82))])
        layers=tint(370,1040,'Laminated stone',.49,combined,shale,'MULTIPLY')
        color=tint(690,740,'Fractures',.45,layers,cuts,'MULTIPLY')
        relief=tint(150,-460,'Flakes',.25,relief,shale,'ADD')
        relief=tint(355,-490,'Joints',.24,relief,cuts,'ADD')
        shader.inputs['Roughness'].default_value=.68
    bump=node('Bump','Frost' if ice else 'Thin broken layers',550,-170)
    bump.inputs['Strength'].default_value=.33 if ice else .60
    bump.inputs['Distance'].default_value=.24 if ice else {'ast_rock_30':.39,'ast_rock_60':.72,'ast_rock_90':.87}[stem]
    link(relief,bump.inputs['Height'])
    link(bump.outputs[0],shader.inputs['Normal'])
    link(color,shader.inputs['Base Color'])
    link(shader.outputs[0],node('OutputMaterial','Surface',1370,480).inputs['Surface'])
    return mat

