"""Layered rock look development for the Space Arch 1A study."""
import bpy


def reference(images):
    mat=bpy.data.materials.new('Original • rock3c')
    tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image=images['rock3c.tga']
    tex.location=(-500,240)
    bsdf=mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Roughness'].default_value=.82
    mat.node_tree.links.new(tex.outputs['Color'],bsdf.inputs['Base Color'])
    return mat


def layered(images, bed_attribute=None):
    mat=bpy.data.materials.new('1A • Layered slate and split basalt')
    mat.diffuse_color=(.17,.20,.25,1)
    tree=mat.node_tree
    tree.nodes.clear()
    link=tree.links.new

    def node(kind,label,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.label=label
        n.location=x,y
        return n

    def feed(value,socket):
        if isinstance(value,(tuple,int,float)):
            socket.default_value=value
        else:
            link(value,socket)

    def math(op,x,y,a,b,title=''):
        n=node('Math',title,x,y)
        n.operation=op
        feed(a,n.inputs[0])
        feed(b,n.inputs[1])
        return n.outputs[0]

    def vector(op,x,y,a,b,title=''):
        n=node('VectorMath',title,x,y)
        n.operation=op
        feed(a,n.inputs[0])
        feed(b,n.inputs[1])
        return n.outputs['Value' if op=='DOT_PRODUCT' else 'Vector']

    def mix(op,x,y,fac,a,b,title):
        n=node('MixRGB',title,x,y)
        n.blend_type=op
        feed(fac,n.inputs[0])
        feed(a,n.inputs[1])
        feed(b,n.inputs[2])
        return n.outputs[0]

    def ramp(x,y,title,fac,stops):
        n=node('ValToRGB',title,x,y)
        r=n.color_ramp
        r.elements.remove(r.elements[1])
        for i,(t,value) in enumerate(stops):
            p=r.elements.new(t) if i else r.elements[0]
            p.position=t
            p.color=(*value,1) if isinstance(value,tuple) else (value,value,value,1)
        link(fac,n.inputs[0])
        return n.outputs[0]

    def noise(x,y,name,coords,scale,detail=5):
        n=node('TexNoise',name,x,y)
        link(coords,n.inputs[0])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.62
        return n.outputs['Fac']

    def tex(x,y,name,coords,scale):
        uv=vector('MULTIPLY',x-210,y,coords,scale,'Texture scale')
        n=node('TexImage',name,x,y)
        n.projection='BOX'
        n.projection_blend=.28
        n.image=images[name]
        link(uv,n.inputs['Vector'])
        return n.outputs['Color']

    local=node('TexCoord','Local rock coordinates',-3000,350).outputs['Generated']
    if bed_attribute:
        # The sculpt records the height of each vertex relative to the fault.
        n=node('Attribute','Escarpment beds',-1940,1690)
        n.attribute_name=bed_attribute
        beds=n.outputs['Fac']
    else:
        level=vector('DOT_PRODUCT',-2690,1750,local,(-.29,-.075,1),'Bedding slope')
        level=math('ADD',-2460,1750,level,.150,'Datum')
        ridges=vector('DOT_PRODUCT',-2700,1390,local,(1,.22,-.11),'Shoulder')
        boundary=ramp(-2470,1420,'Fault displacement',ridges,[(.442,0),(.466,1),(.706,1),(.723,.44)])
        shift=math('MULTIPLY',-2130,1430,boundary,.065)
        beds=math('ADD',-1900,1690,level,shift)
    coarse=noise(-2660,920,'Bent strata',local,3.8,3)
    wobble=math('SUBTRACT',-2460,920,coarse,.5)
    warp=math('MULTIPLY',-2230,970,wobble,.054)
    height=math('ADD',-1660,1640,beds,warp,'Layer height')
    columns=vector('MULTIPLY',-2670,2190,local,(1.6,1.3,.52),'Tall plates')
    disturbed=vector('ADD',-2460,2190,columns,warp,'Vertical faults')
    fracture=node('TexVoronoi','Offsets across joints',-2230,2200)
    fracture.inputs['Scale'].default_value=7.6
    link(disturbed,fracture.inputs['Vector'])
    slip=math('SUBTRACT',-1980,2180,fracture.outputs['Color'],.5)
    slip=math('MULTIPLY',-1750,2180,slip,.021 if bed_attribute else .062)
    chips=noise(-2520,2650,'Surface erosion',local,22,6)
    broken=math('SUBTRACT',-2280,2650,chips,.5)
    broken=math('MULTIPLY',-2040,2650,broken,.061)
    offset=math('ADD',-1460,2310,slip,broken)
    surface=math('ADD',-1170,2270,height,offset,'Faulted bed')
    pale=ramp(-880,1950,'Strata • pale slate',surface,[
        (.171,0),(.181,.60),(.222,.72),(.229,0),
        (.342,0),(.351,.89),(.429,1),(.439,0),
        (.551,0),(.565,.88),(.653,1),(.660,0),(.707,0),(.714,.3),(.727,0)])
    oxide=ramp(-880,1580,'Iron inclusions',surface,[
        (.223,0),(.230,.55),(.234,0),(.435,0),(.441,.76),(.448,0),
        (.656,0),(.661,1),(.668,.90),(.672,0)])
    plate=ramp(-880,1210,'Recesses and lips',surface,[
        (.169,.05),(.19,.62),(.226,.70),(.239,.25),
        (.333,.06),(.357,.77),(.436,.90),(.449,.25),
        (.544,.02),(.565,.87),(.652,1),(.669,.20),(.683,.52),(.73,.24),(.89,.73)])

    # A row of irregular vertical joints crosses the bedding planes.
    vor=node('TexVoronoi','Basalt joints',-1740,510)
    vor.feature='DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value=7.6
    link(disturbed,vor.inputs['Vector'])
    incisions=math('MULTIPLY',-1740,850,wobble,.164)
    lines=math('ADD',-1470,710,vor.outputs['Distance'],incisions)
    joints=ramp(-1150,660,'Fractured edges',lines,[(.0,.245),(.009,.48),(.022,.94),(.067,.84),(.27,.80)])
    bare=ramp(-900,2660,'Exposed mineral',coarse,[(.33,.35 if bed_attribute else .08),(.50,.95),(.67,1)])
    iron=math('MULTIPLY',-410,1560,bare,oxide,'Iron pockets')
    quartz=math('MULTIPLY',-410,1930,bare,pale,'Fresh breaks')

    band=node('CombineXYZ','Inclined strata coordinates',-1460,120)
    axes=node('SeparateXYZ','Plan',-1750,120)
    link(local,axes.inputs[0])
    link(axes.outputs[0],band.inputs[0])
    link(axes.outputs[1],band.inputs[1])
    link(height,band.inputs[2])
    stack=vector('MULTIPLY',-1140,100,band.outputs[0],(.70,.56,8.2),'Thin beds')
    split=noise(-910,110,'Spalling',stack,8,4)
    lamina=ramp(-650,40,'Slate steps',split,[
        (.26,.22),(.39,.73),(.42,.13),(.47,.56),(.52,.92),(.54,.18),(.68,.95)])

    dark=tex(-1590,-540,'rock_dark.tga',band.outputs[0],(1.7,1.4,4.6))
    light=tex(-1590,-970,'rock3c.tga',local,(1.48,1.12,1.62))
    red=tex(-1590,-1400,'asteroid_rock_01.tga',local,(1.6,1.23,1.74))
    grain=tex(-1590,-1830,'rock_detail.tga2',local,(7.7,5.7,8.2))
    graphite=mix('MIX',-1130,-560,.64,dark,(.125,.144,.172,1),'Graphite')
    ash=mix('MIX',-1130,-995,.57,light,(.395,.448,.53,1),'Fresh broken face')
    rust=mix('MIX',-1130,-1430,.53,red,(.40,.119,.036,1),'Iron oxide')
    exposed=mix('MIX',-520,-680,quartz,graphite,ash,'Dark and light strata')
    rock=mix('MIX',-250,-740,iron,exposed,rust,'Rust between strata')
    split_weight=math('SUBTRACT',-250,-255,.73,pale,'Resistant pale rock')
    weight=math('MAXIMUM',-40,-280,split_weight,.14)
    weather=mix('MULTIPLY',30,-740,weight,rock,lamina,'Thin lips')
    face=mix('MULTIPLY',285,-715,.44,weather,joints,'Deep cuts')
    base=mix('MULTIPLY',550,-750,.31,face,grain,'Crumbling stone')
    broad=mix('ADD',-325,1080,.67,plate,joints,'Broad relief')
    flakes=mix('ADD',0,630,weight,grain,lamina,'Small relief')
    main=node('Bump','Geological steps',240,1100)
    main.inputs['Strength'].default_value=.23 if bed_attribute else .67
    main.inputs['Distance'].default_value=156
    link(broad,main.inputs['Height'])
    small=node('Bump','Rough surfaces',534,570)
    small.inputs['Strength'].default_value=.58
    small.inputs['Distance'].default_value=35
    link(flakes,small.inputs['Height'])
    link(main.outputs[0],small.inputs['Normal'])
    bsdf=node('BsdfPrincipled','Layered rock',890,440)
    bsdf.inputs['Roughness'].default_value=.73
    link(base,bsdf.inputs['Base Color'])
    link(small.outputs[0],bsdf.inputs['Normal'])
    link(bsdf.outputs[0],node('OutputMaterial','Surface',1230,460).inputs['Surface'])
    return mat

