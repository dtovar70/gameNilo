import bpy
import math
import os
from collections import defaultdict
from pathlib import Path
from mathutils import Vector, Quaternion, noise

SOURCE = "Lenador-Trellis-Pulido.blend"
OUTPUT = "Lenador-Trellis-Brazo-Libre.blend"
ARMOR = "Leñador · malla depurada"
ATTRIBUTE = "Piel del antebrazo izquierdo"
MASK_GROUP = "Brazo libre · influencia"
BACKUP_GROUP = "Reserva oculta · brazo libre"
ORIGIN = bpy.context.scene
PATH = Path(bpy.data.filepath)
assert PATH.name == SOURCE, str(PATH)
body = ORIGIN.objects[ARMOR]
assert body.type == "MESH" and body.mode == "OBJECT"
assert not bpy.data.collections.get(BACKUP_GROUP), "Ya existe un respaldo de este retoque."

# Los puntos se midieron sobre las secciones de la malla en coordenadas locales.
shoulder = Vector((.174,.057,.339))
elbow = Vector((.264,.059,.136))
wrist = Vector((.334,-.012,-.014))
other_shoulder = Vector((-.176,.057,.341))
other_wrist = Vector((-.344,-.019,-.018))
forearm = wrist-elbow
drop = other_shoulder.z-other_wrist.z
wrist_z = shoulder.z-drop
new_z = wrist_z-elbow.z
horizontal = math.sqrt(max(0,forearm.length_squared-new_z*new_z))
azimuth = math.atan2(forearm.y,forearm.x)+math.radians(19)
pose_axis = Vector((horizontal*math.cos(azimuth),horizontal*math.sin(azimuth),new_z))
bend = forearm.rotation_difference(pose_axis)
wrist_after = elbow+bend@forearm
assert abs((elbow-shoulder).length+(wrist_after-elbow).length
           -((elbow-shoulder).length+forearm.length)) < 1e-6
assert 5 < math.degrees(bend.angle) < 15
assert abs(shoulder.z-wrist_after.z-drop)<1e-6

# Eje de la manga y del antebrazo entre el hombro y la mano.
TRACK = tuple(Vector(q) for q in (
    (.169,.067,.349),(.191,.066,.303),(.221,.060,.253),
    (.239,.059,.209),(.251,.057,.157),(.264,.058,.136),
    (.276,.053,.117),(.287,.047,.093),(.294,.037,.068),
    (.306,.024,.038),(.318,.005,.019),(.329,-.008,.000),
    (.336,-.019,-.024),(.338,-.027,-.055),(.346,-.041,-.095),
))


def eased(a,b,value):
    t=max(0.,min(1.,(value-a)/(b-a)))
    return t*t*(3.-2.*t)


def dense_track():
    points=[]
    for i,(a,b) in enumerate(zip(TRACK,TRACK[1:])):
        previous=TRACK[max(i-1,0)]
        following=TRACK[min(i+2,len(TRACK)-1)]
        m=(b-previous)*.5
        n=(following-a)*.5
        for step in range(6):
            t=step/6
            points.append((2*t**3-3*t*t+1)*a+(t**3-2*t*t+t)*m+
                          (-2*t**3+3*t*t)*b+(t**3-t*t)*n)
    points.append(TRACK[-1])
    return points


guide=dense_track()
sections=[]
for a,b in zip(guide,guide[1:]):
    d=b-a
    sections.append((a,d,d.length_squared))


def nearest_axis(p):
    best=1e8
    for a,d,length in sections:
        t=max(0.,min(1.,(p-a).dot(d)/length))
        foot=a+d*t
        distance=(p-foot).length_squared
        if distance<best:
            best=distance
            origin=foot
            tangent=d.normalized()
    return origin,tangent


def shape(point, scale):
    # Conservar el torso, la pierna y todo el lado del hacha.
    if point.x<=.168 or point.z>=.359 or point.z<-.268:
        return point, 0., 0., None
    x,y,z=point
    lo=.170+.040*(1.-eased(.076,.132,z))
    hi=lo+.017+.062*eased(.151,.245,z)
    lateral=eased(lo,hi,x)
    shoulder_blend=1.-eased(.204,.348,z)
    influence=lateral*shoulder_blend
    if influence<=.000001:
        return point, 0., 0., None
    skin=lateral*(1.-eased(.034,.066,z))*eased(-.088,-.051,z)
    thumb_guard=eased(.294,.325,x)
    curl=thumb_guard*eased(.117,.213,-z)
    palm=eased(-.067,-.014,z)

    p=point.copy()
    ratio=None
    if palm>0:
        center,tangent=nearest_axis(point)
        offset=point-center
        axial=tangent*offset.dot(tangent)
        radial=offset-axial
        front=Vector((0,-1,0))
        front=(front-tangent*front.dot(tangent)).normalized()
        across=front.cross(tangent).normalized()
        rx=radial.dot(across)
        ry=radial.dot(front)
        wrist_line=1.-eased(-.016,.069,z)
        wx=1.-influence*palm*(.43+.059*wrist_line)
        wy=1.-influence*palm*(.37+.100*wrist_line)
        squash=across*(rx*wx)+front*(ry*wy)
        theta=math.atan2(ry,rx)
        bone_zone=lateral*palm*eased(-.014,.031,z)*(1.-eased(.132,.198,z))
        if radial.length>.00001:
            # Relieve transversal. Su amplitud está expresada en metros de escena.
            cloud=noise.fractal(point*62.,1.09,2.08,2.0,noise_basis="BLENDER")
            cloud=max(-.55,min(.55,cloud))
            ridges=math.cos(3.*theta+z*6.5)*.58+math.cos(5.*theta-z*4.0)*.26
            detail=bone_zone*(.008*cloud+.0036*ridges)/scale
            taper=eased(.022,.073,z)
            tendon=max(0.,math.cos(theta-.77+5.4*z))**18
            groove=max(0.,math.cos(theta-1.19+4.8*z))**26
            detail+=skin*palm*(1.-taper)*(.0032*tendon-.0024*groove)/scale
            squash+=radial.normalized()*detail
        if influence>.90 and palm>.96 and radial.length > .007 and .027<z<.149:
            ratio=squash.length/radial.length
        assert abs((squash-radial).dot(tangent)) < 1.0e-6
        p=center+axial+squash

    # Rotar el antebrazo alrededor del codo sin escalarlo.
    rotation_weight=lateral*(1.-eased(.111,.177,z))
    if rotation_weight>0:
        p=elbow+Quaternion().slerp(bend,rotation_weight)@(p-elbow)
    if curl>0:
        joints=Vector((.345,-.050,-.116))
        pivot=elbow+bend@(joints-elbow)
        flex=bend@Vector((1,0,0))
        angle=math.radians(-5.0)*curl*lateral
        p=pivot+Quaternion(flex,angle)@(p-pivot)
    return p,influence,skin,ratio


def geometry_report(data):
    edges=defaultdict(int)
    for face in data.polygons:
        for key in face.edge_keys:
            edges[tuple(sorted(key))]+=1
    return len(data.vertices),len(data.polygons),sum(n!=2 for n in edges.values())


def math_node(nodes,links,op,*values):
    node=nodes.new("ShaderNodeMath")
    node.operation=op
    for slot,value in zip(node.inputs,values):
        if isinstance(value,(int,float)):
            slot.default_value=value
        else:
            links.new(value,slot)
    return node.outputs[0]


def mix(nodes,links,left,right,factor):
    node=nodes.new("ShaderNodeMixRGB")
    for slot,value in zip(node.inputs,(factor,left,right)):
        if isinstance(value,tuple):
            slot.default_value=value
        else:
            links.new(value,slot)
    return node.outputs[0]


def skin_finish(original_material):
    material=original_material.copy()
    material.name="Leñador · piel gris y venas del brazo libre"
    mat=material.node_tree
    n,link=mat.nodes,mat.links
    bs=next(node for node in n if node.type=="BSDF_PRINCIPLED")
    original_color=bs.inputs["Base Color"].links[0].from_socket
    base_normal=bs.inputs["Normal"].links[0].from_socket

    mask=n.new("ShaderNodeVertexColor")
    mask.label="Solo la piel del antebrazo libre"
    mask.layer_name=ATTRIBUTE
    mask.location=(120,60)
    weight=mask.outputs["Color"]
    coords=n.new("ShaderNodeTexCoord")
    coords.location=(-810,-410)
    channel=n.new("ShaderNodeVectorMath")
    channel.operation="MULTIPLY"
    channel.inputs[1].default_value=(1.7,1.8,.48)
    channel.location=(-620,-410)
    link.new(coords.outputs["Object"],channel.inputs[0])

    variation=n.new("ShaderNodeTexNoise")
    variation.label="Palidez y manchas de la piel"
    variation.inputs["Scale"].default_value=35.
    variation.inputs["Detail"].default_value=3.3
    variation.inputs["Roughness"].default_value=.68
    variation.location=(-430,-310)
    link.new(channel.outputs["Vector"],variation.inputs["Vector"])
    tint=n.new("ShaderNodeValToRGB")
    tint.label="Manchas grises frías, con riego tenue"
    tint.location=(-200,-230)
    colors=tint.color_ramp.elements
    for stop,color in (
        ((.26, (.17,.150,.149,1.)),colors[0]),
        ((.54, (.30,.281,.271,1.)),colors.new(.54)),
        ((.81, (.44,.418,.398,1.)),colors[-1]),
    ):
        color.position,color.color=stop
    link.new(variation.outputs["Fac"],tint.inputs[0])

    veins=n.new("ShaderNodeTexNoise")
    veins.label="Venas algo verticales bajo la piel"
    veins.inputs["Scale"].default_value=54
    veins.inputs["Detail"].default_value=2.6
    veins.inputs["Distortion"].default_value=1.65
    veins.location=(-410,-655)
    link.new(channel.outputs["Vector"],veins.inputs["Vector"])
    pattern=n.new("ShaderNodeValToRGB")
    pattern.label="Vena gris apagada"
    pattern.location=(-190,-570)
    pattern.color_ramp.elements[0].position=.461
    pattern.color_ramp.elements[0].color=(1,1,1,1)
    pattern.color_ramp.elements[1].position=.528
    pattern.color_ramp.elements[1].color=(0,0,0,1)
    link.new(veins.outputs["Fac"],pattern.inputs[0])

    col=mix(n,link,original_color,tint.outputs["Color"],math_node(n,link,"MULTIPLY",.34,weight))
    vein_weight=math_node(n,link,"MULTIPLY",.14,
                          math_node(n,link,"MULTIPLY",weight,pattern.outputs[0]))
    color=mix(n,link,col,(.076,.088,.088,1.),vein_weight)
    link.new(color,bs.inputs["Base Color"])
    bump=n.new("ShaderNodeBump")
    bump.label="Relieve de venas controlado por la máscara de piel"
    bump.inputs["Distance"].default_value=.0014
    link.new(pattern.outputs["Color"], bump.inputs["Height"])
    link.new(base_normal, bump.inputs["Normal"])
    link.new(math_node(n,link,"MULTIPLY",.19,weight),bump.inputs["Strength"])
    link.new(bump.outputs["Normal"],bs.inputs["Normal"])
    return material


# Verificar los cambios propuestos antes de tocar la malla activa.
base=body.data
source_coords=[v.co.copy() for v in base.vertices]
scale=body.matrix_world.to_scale().x
edits=[shape(p,scale) for p in source_coords]
selected=[i for i,(pos,w,_,_) in enumerate(edits) if w>0 and (pos-source_coords[i]).length>1e-8]
assert 500<len(selected)<2100, len(selected)
assert all(source_coords[i].x > .168 for i in selected)
ratios=sorted(r for _,_,_,r in edits if r is not None)
assert len(ratios)>35
base_report=geometry_report(base)
assert base_report[-1]==0
assert not base.color_attributes.get(ATTRIBUTE)

backup_collection=bpy.data.collections.new(BACKUP_GROUP)
ORIGIN.collection.children.link(backup_collection)
backup=body.copy()
backup.data=base.copy()
backup.name=body.name+"_backup"
backup.data.name=base.name+"_backup"
backup_collection.objects.link(backup)
backup_collection.hide_viewport=backup_collection.hide_render=True

body.data=base.copy()
mesh=body.data
group=body.vertex_groups.new(name=MASK_GROUP)
attribute=mesh.color_attributes.new(name=ATTRIBUTE,type="FLOAT_COLOR",domain="POINT")
for i,(position,weight,skin,_) in enumerate(edits):
    attribute.data[i].color=(skin,skin,skin,1)
    if weight>0:
        mesh.vertices[i].co=position
        group.add([i],weight,"REPLACE")
mesh.update()
for face in mesh.polygons:
    if any(edits[i][1]>.20 for i in face.vertices):
        face.use_smooth=True

# Equivalente local de Smooth by Angle en la versión actual de Blender.
edge_normals=defaultdict(list)
for face in mesh.polygons:
    for k in face.edge_keys:
        edge_normals[tuple(sorted(k))].append(face.normal)
for edge in mesh.edges:
    a,b=edge.vertices
    if min(edits[a][1],edits[b][1])<.63:
        continue
    if max(edits[a][2],edits[b][2])>.25:
        continue
    normals=edge_normals[tuple(sorted((a,b)))]
    if len(normals)==2 and normals[0].angle(normals[1],0)>math.radians(58):
        edge.use_edge_sharp=True

mesh.materials[0]=skin_finish(mesh.materials[0])
assert geometry_report(mesh)==base_report
assert all(mesh.vertices[i].co == p for i,p in enumerate(source_coords) if edits[i][1]==0)
assert all(backup.data.vertices[i].co == p for i,p in enumerate(source_coords))
assert all(mesh.vertices[i].co == p for i,p in enumerate(source_coords) if p.x<0)
bpy.context.view_layer.update()

# Guardar una revisión independiente. El archivo original queda en su ruta.
version=bpy.context.preferences.filepaths.save_version
try:
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(PATH.with_name(OUTPUT)), compress=True)
finally:
    bpy.context.preferences.filepaths.save_version=version

median=ratios[len(ratios)//2]
result=dict(file=bpy.data.filepath,modified_vertices=len(selected),
    median_thickness_reduction_percent=round(100*(1-median),1),
    bend_degrees=round(math.degrees(bend.angle),2),
    centerline_m_before=round(scale*((elbow-shoulder).length+forearm.length),4),
    centerline_m_after=round(scale*((elbow-shoulder).length+(wrist_after-elbow).length),4),
    shoulder_to_wrist_drop_m=round(scale*drop,4),mesh=body.name,
    backup=backup.name,topology=base_report)
