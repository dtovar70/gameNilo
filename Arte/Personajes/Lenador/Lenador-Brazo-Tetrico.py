import bpy
import math
from pathlib import Path
from collections import Counter
from mathutils import Vector, Quaternion

SOURCE = "Lenador-Trellis-Brazo-Libre.blend"
OUTPUT = "Lenador-Trellis-Brazo-Tetrico.blend"
BODY = "Leñador · malla depurada"
RESERVE = "Reserva oculta · antes del brazo tétrico"
ARM = "Brazo libre · influencia"
SKIN = "Piel del antebrazo izquierdo"
BRUISE = "Piel · manchas y tendones del brazo libre"
RELIEF = "Brazo libre · relieve de la muñeca"

scene = bpy.context.scene
file = Path(bpy.data.filepath)
assert file.name == SOURCE
figure = scene.objects[BODY]
assert figure.mode == "OBJECT"
assert not bpy.data.collections.get(RESERVE)
assert figure.data.color_attributes.get(SKIN)
assert figure.vertex_groups.get(ARM)
base = figure.data
source = [v.co.copy() for v in base.vertices]
scale = figure.matrix_world.to_scale().x

shoulder = Vector((.174,.057,.339))
elbow = Vector((.264,.059,.136))
wrist = Vector((.34463,.01896,-.020))
roll = Quaternion((0,1,0), math.radians(7))
torso = Vector((.071,.056,.341))
shoulder_after = torso + roll @ (shoulder-torso)
translation = shoulder_after-shoulder
hinge = (elbow-shoulder).cross(wrist-elbow).normalized()
flex = Quaternion(hinge, math.radians(7))
forearm = wrist-elbow
assert abs((flex@forearm).length-forearm.length)<1e-6
identity = Quaternion()


def ease(a,b,value):
    t=max(0.,min(1.,(value-a)/(b-a)))
    return t*t*(3-2*t)


def bell(a,b,c,d,x):
    return ease(a,b,x)*(1-ease(c,d,x))


def arm_weight(v):
    group=figure.vertex_groups[ARM].index
    return next((g.weight for g in v.groups if g.group==group),0.)


arms = [arm_weight(v) for v in base.vertices]
neighbors=[set() for _ in source]
for e in base.edges:
    a,b=e.vertices
    neighbors[a].add(b)
    neighbors[b].add(a)
topology=Counter(tuple(sorted(edge)) for face in base.polygons for edge in face.edge_keys)
assert set(topology.values())=={2}

# Suavizar solamente la franja que une la manga al hombro.
def seam_weight(p):
    return bell(.116,.171,.261,.320,p.x)*bell(.176,.234,.314,.396,p.z)


positions = [p.copy() for p in source]
for strength in (.27,.24,-.083):
    updated=[]
    for i,p in enumerate(positions):
        weight=seam_weight(source[i])
        adjacent=neighbors[i]
        if weight and adjacent:
            center=sum((positions[j] for j in adjacent),Vector())/len(adjacent)
            correction=center-p
            if correction.length>.013:
                correction=correction.normalized()*.013
            updated.append(p+correction*weight*strength)
        else:
            updated.append(p)
    positions=updated

tendons=[]
skin_masks=[]
hump_areas=[]
for i, p in enumerate(positions):
    x,y,z=source[i]
    original_skin=base.color_attributes[SKIN].data[i].color[0]
    near_shoulder=bell(.127,.193,.300,.348,x)*bell(.178,.250,.354,.405,z)
    affected=max(arms[i],.88*near_shoulder)

    # Trasladar el hombro siguiendo un arco de siete grados. El punto del codo
    # acompaña esa traslación, mientras el antebrazo gira alrededor de su propio codo.
    p+=translation*affected
    p+=((roll @ (source[i]-shoulder))-(source[i]-shoulder))*(.31*near_shoulder)

    # Reservar el abultamiento para la espalda alta del lado libre.
    hump=bell(.027,.074,.101,.199,x)*bell(.208,.270,.323,.379,z)*ease(.123,.177,y)
    p+=Vector((.0012,.0205,.0073))*hump
    hump_areas.append(hump)

    bend_weight=arms[i]*(1-ease(.102,.171,z))
    if bend_weight:
        joint=elbow+translation*affected
        p=joint+identity.slerp(flex,bend_weight)@(p-joint)

    # Flexionar los dedos en dos zonas y conservar el pulgar y la palma.
    finger=arms[i]*ease(.290,.321,x)*ease(.114,.207,-z)
    if finger:
        knuckles=elbow+translation+flex@(Vector((.349,-.043,-.117))-elbow)
        axis=flex@Vector((1,0,0))
        angle=math.radians(-10.0)*finger
        p=knuckles+Quaternion(axis,angle)@(p-knuckles)

    # Relieve longitudinal de dos tendones y la cresta de la muñeca.
    fore=original_skin*bell(-.061,-.032,.024,.052,z)
    line1=math.exp(-((x-(.352+.37*z))/.0063)**2)
    line2=math.exp(-((x-(.339+.31*z))/.0050)**2)
    valley=math.exp(-((x-(.346+.34*z))/.0047)**2)
    front=1-ease(-.033,.018,y)
    p.y-=fore*front*(.00114*line1+.00091*line2-.00083*valley)
    tendons.append(fore*.94)
    hand=arms[i]*bell(-.237,-.161,-.061,-.034,z)*.21
    skin_masks.append(min(1.,original_skin*.95+hand))
    positions[i]=p

moved=[i for i,p in enumerate(positions) if (p-source[i]).length>1e-7]
assert 950<len(moved)<2400 and all(source[i].x>.025 for i in moved)
assert sum(g>.15 for g in tendons)>40
assert sum(w>.16 for w in hump_areas)>12

# El respaldo lleva su propia malla y queda oculto en la vista y el render.
reserve=bpy.data.collections.new(RESERVE)
scene.collection.children.link(reserve)
backup=figure.copy()
backup.data=base.copy()
backup.name=figure.name+"_tetrico_backup"
backup.data.name=backup.name
reserve.objects.link(backup)
reserve.hide_viewport=reserve.hide_render=True

figure.data=base.copy()
data=figure.data
attribute=data.color_attributes.new(name=BRUISE,type="FLOAT_COLOR",domain="POINT")
weight_group=figure.vertex_groups.new(name=RELIEF)
for i,v in enumerate(data.vertices):
    v.co=positions[i]
    m=skin_masks[i]
    attribute.data[i].color=(m,m,m,1.)
    if tendons[i]>.0001:
        weight_group.add([i],tendons[i],"REPLACE")
data.update()

def math_node(n,link,mode,*values):
    node=n.new("ShaderNodeMath")
    node.operation=mode
    for slot,value in zip(node.inputs,values):
        if isinstance(value,(float,int)): slot.default_value=value
        else: link(value,slot)
    return node.outputs[0]


def cooler_skin(material):
    mat=material.copy()
    mat.name="Leñador · piel amoratada del brazo libre"
    n,link=mat.node_tree.nodes,mat.node_tree.links.new
    bs=next(node for node in n if node.type=="BSDF_PRINCIPLED")
    base_tone=bs.inputs["Base Color"].links[0].from_socket
    base_normal=bs.inputs["Normal"].links[0].from_socket
    weight=n.new("ShaderNodeVertexColor")
    weight.layer_name=BRUISE
    weight.label="Solo piel expuesta del brazo libre"
    weight.location=(-620,-260)
    matte=weight.outputs["Color"]
    coords=n.new("ShaderNodeTexCoord")
    coords.location=(-1460,-370)
    stretch=n.new("ShaderNodeVectorMath")
    stretch.operation="MULTIPLY"
    stretch.inputs[1].default_value=(2.8,2.5,.53)
    stretch.location=(-1240,-370)
    link(coords.outputs["Object"],stretch.inputs[0])
    volumes=n.new("ShaderNodeTexNoise")
    volumes.label="Manchas irregulares"
    volumes.inputs["Scale"].default_value=25.
    volumes.inputs["Detail"].default_value=3.0
    volumes.inputs["Roughness"].default_value=.72
    volumes.location=(-1000,-70)
    link(stretch.outputs[0],volumes.inputs["Vector"])

    discolor=n.new("ShaderNodeValToRGB")
    discolor.label="Mezcla de piel ceniza y morados apagados"
    discolor.location=(-750,40)
    ramp=discolor.color_ramp.elements
    shadow,clear=ramp[0],ramp[1]
    middle=ramp.new(.58)
    for elem,value,tone in (
        (shadow,.29,(.145,.098,.133,1.)),
        (middle,.58,(.305,.276,.294,1.)),
        (clear,.80,(.415,.387,.370,1.)),
    ):
        elem.position=value
        elem.color=tone
    link(volumes.outputs["Fac"],discolor.inputs[0])

    lines=n.new("ShaderNodeTexVoronoi")
    lines.feature="DISTANCE_TO_EDGE"
    lines.inputs["Scale"].default_value=39
    lines.label="Ramificación tenue bajo la piel"
    lines.location=(-1000,-530)
    link(stretch.outputs[0],lines.inputs["Vector"])
    thin=n.new("ShaderNodeValToRGB")
    thin.label="Venas apagadas de borde suave"
    thin.location=(-750,-530)
    thin.color_ramp.elements[0].position=.014
    thin.color_ramp.elements[0].color=(1,1,1,1)
    thin.color_ramp.elements[1].position=.074
    thin.color_ramp.elements[1].color=(0,0,0,1)
    link(lines.outputs["Distance"],thin.inputs[0])

    blend=n.new("ShaderNodeMixRGB")
    blend.label="Matiz pálido integrado en el atlas original"
    blend.location=(-370,-20)
    link(math_node(n,link,"MULTIPLY",matte,.27),blend.inputs[0])
    link(base_tone,blend.inputs[1])
    link(discolor.outputs[0],blend.inputs[2])
    show=math_node(n,link,"MULTIPLY",thin.outputs[0],volumes.outputs["Fac"])
    show=math_node(n,link,"MULTIPLY",show,matte)
    vein=n.new("ShaderNodeMixRGB")
    vein.label="Manchas y venas azul gris"
    vein.location=(-100,-20)
    link(math_node(n,link,"MULTIPLY",show,.31),vein.inputs[0])
    link(blend.outputs[0],vein.inputs[1])
    vein.inputs[2].default_value=(.079,.090,.114,1.)
    link(vein.outputs[0],bs.inputs["Base Color"])

    bump=n.new("ShaderNodeBump")
    bump.label="Relieve tenue sobre la normal anterior"
    bump.location=(-350,-510)
    bump.inputs["Distance"].default_value=.0012
    link(math_node(n,link,"MULTIPLY",matte,.23),bump.inputs["Strength"])
    link(thin.outputs[0],bump.inputs["Height"])
    link(base_normal,bump.inputs["Normal"])
    link(bump.outputs["Normal"],bs.inputs["Normal"])
    return mat


data.materials[0]=cooler_skin(data.materials[0])
cloud=bpy.data.textures.new("Relieve fino · CLOUDS del antebrazo",type="CLOUDS")
cloud.noise_scale=.030
cloud.noise_depth=2
modifier=figure.modifiers.new("Brazo libre · Displace aplicado","DISPLACE")
modifier.texture=cloud
modifier.texture_coords="LOCAL"
modifier.vertex_group=weight_group.name
modifier.mid_level=.50
modifier.strength=.0076/scale
bpy.context.view_layer.objects.active=figure
figure.select_set(True)
bpy.ops.object.modifier_move_to_index(modifier=modifier.name,index=0)
bpy.ops.object.modifier_apply(modifier=modifier.name)
assert figure.data.color_attributes.get(BRUISE)
assert all(figure.data.vertices[i].co==p for i,p in enumerate(source) if p.x<=.025)
assert all(backup.data.vertices[i].co==p for i,p in enumerate(source))
assert Counter(tuple(sorted(edge)) for face in figure.data.polygons for edge in face.edge_keys)==topology
assert all(m.type!="DISPLACE" for m in figure.modifiers)

version=bpy.context.preferences.filepaths.save_version
try:
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(file.with_name(OUTPUT)),compress=True)
finally:
    bpy.context.preferences.filepaths.save_version=version
result=dict(file=bpy.data.filepath,object=figure.name,backup=backup.name,
            moved_vertices=len(moved),shoulder_drop_cm=round(-translation.z*scale*100,2),
            shoulder_angle=7,elbow_angle=7,back_relief_cm=round(max(hump_areas)*.0205*scale*100,2),
            displace_strength_m=.0076,closed_mesh=True)
