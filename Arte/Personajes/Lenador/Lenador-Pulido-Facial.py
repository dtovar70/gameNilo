"""Pulido localizado de ojos, boca y frente del leñador."""
import math
import tempfile
from collections import Counter
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SOURCE = "Lenador-Trellis-Rostro-Tetrico.blend"
OUTPUT = "Lenador-Trellis-Rostro-Final.blend"
BODY = "Leñador · malla depurada"
FACE_GROUP = "02 · Rostro, párpados y pelo"
BACKUP = "Reserva oculta · antes del pulido facial"
CUT_GROUP = "Rostro · corte editable de la boca"
MAX_GAP_METERS = .0037
MOUTH_X = .004
MOUTH_HALF_WIDTH = .024
EYE_PARTS = {
    "derecho": ("Ojo derecho · iris bajo el párpado", "Párpado superior derecho", "Pliegue superior · derecho", -.036, .3897),
    "izquierdo": ("Ojo izquierdo · iris bajo el párpado", "Párpado superior izquierdo", "Pliegue superior · izquierdo", .0324, .3888),
}


def ease(a, b, value):
    t = max(0., min(1., (value - a) / (b - a)))
    return t*t*(3-2*t)


def srgb(hex_color):
    rgb = [int(hex_color[i:i+2], 16)/255 for i in (0, 2, 4)]
    return tuple(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in rgb)


def pigment(name, color, roughness, coat=0.):
    result = bpy.data.materials.new(name)
    result.use_nodes = True
    result.diffuse_color = (*srgb(color), 1)
    bsdf = result.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = result.diffuse_color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = .15
    return result


def evaluated_surface(obj):
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    return BVHTree.FromObject(obj, graph)


def skin_at(tree, x, z):
    p, _, _, _ = tree.ray_cast(Vector((x, -.66, z)), Vector((0, 1, 0)), .78)
    assert p is not None, (x, z)
    return p.y


def scar_axis(z):
    return .033 + .48*(z-.447) + .0015*math.sin((z-.434)*126)


def sculpt(position):
    x, y, z = position
    if y > -.165 or not .365 < z < .483 or abs(x) > .079:
        return position.copy()
    depth = 0.
    for _, _, _, cx, cz in EYE_PARTS.values():
        r = math.hypot((x-cx)/.022, (z-cz)/.013)
        depth += .00145 * (1-ease(.12, 1., r))
    arc = ease(.432, .439, z)*(1-ease(.466, .475, z))
    depth += .00068*arc*(1-ease(.0006,.0042,abs(x-scar_axis(z))))
    return Vector((x, y+depth, z))


def math_node(graph, operation, values, title):
    node = graph.nodes.new("ShaderNodeMath")
    node.operation = operation
    node.label = title
    for socket, value in zip(node.inputs, values):
        if isinstance(value, (int, float)):
            socket.default_value = value
        else:
            graph.links.new(value, socket)
    return node.outputs[0]


def ramp(graph, value, near, far, title):
    node = graph.nodes.new("ShaderNodeValToRGB")
    node.label = title
    for element, position, gray in zip(node.color_ramp.elements, (near, far), (1., 0.)):
        element.position = position
        element.color = (gray, gray, gray, 1.)
    graph.links.new(value, node.inputs[0])
    return node.outputs[0]


def map_smooth(graph, value, start, end):
    node = graph.nodes.new("ShaderNodeMapRange")
    node.clamp = True
    node.interpolation_type = "SMOOTHERSTEP"
    node.inputs["From Min"].default_value = start
    node.inputs["From Max"].default_value = end
    graph.links.new(value, node.inputs["Value"])
    return node.outputs["Result"]


def skin_material(original):
    copy = original.copy()
    copy.name = "Leñador · cicatriz frontal y labios resecos"
    graph = copy.node_tree
    bsdf = next(n for n in graph.nodes if n.type=="BSDF_PRINCIPLED")
    color = bsdf.inputs["Base Color"].links[0].from_socket
    normal = bsdf.inputs["Normal"].links[0].from_socket
    coords = graph.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    separate = graph.nodes.new("ShaderNodeSeparateXYZ")
    graph.links.new(coords, separate.inputs[0])
    x, y, z = (separate.outputs[key] for key in ("X","Y","Z"))
    lip = next(n for n in graph.nodes if n.type=="MATH" and n.label=="Pigmento de los labios").outputs[0]

    # El eje reproduce la geometría de la marca existente en el atlas.
    phase = math_node(graph,"MULTIPLY_ADD",(z,126.,-.434*126.),"Irregularidad de la cicatriz")
    wiggle = math_node(graph,"SINE",(phase,),"Ondulación de la cicatriz")
    x_axis = math_node(graph,"MULTIPLY_ADD",(z,.48,.033-.48*.447),"Línea de la herida de la frente")
    x_axis = math_node(graph,"MULTIPLY_ADD",(wiggle,.0015,x_axis),"Trazo de la cicatriz")
    distance = math_node(graph,"SUBTRACT",(x,x_axis),"Distancia a la cicatriz")
    distance = math_node(graph,"ABSOLUTE",(distance,),"Ancho de la cicatriz")
    scar = ramp(graph,distance,.00024,.00265,"Hendidura de bordes suaves")
    bottom = map_smooth(graph,z,.430,.438)
    top = map_smooth(graph,z,.475,.463)
    front = map_smooth(graph,y,-.142,-.175)
    limits = math_node(graph,"MULTIPLY",(bottom,top),"Extremos de la cicatriz")
    limits = math_node(graph,"MULTIPLY",(limits,front),"Solo en la frente")
    scar = math_node(graph,"MULTIPLY",(scar,limits),"Cicatriz dentro de la marca roja")
    factor = math_node(graph,"MULTIPLY",(scar,.48),"Pigmento de la cicatriz")
    mix = graph.nodes.new("ShaderNodeMixRGB")
    mix.label = "Integrar la cicatriz con la herida existente"
    graph.links.new(factor,mix.inputs[0])
    graph.links.new(color,mix.inputs[1])
    mix.inputs[2].default_value = (*srgb("704944"),1.)
    graph.links.new(mix.outputs[0],bsdf.inputs["Base Color"])

    stretch = graph.nodes.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (5.9,1.2,.68)
    graph.links.new(coords,stretch.inputs[0])
    wrinkles = graph.nodes.new("ShaderNodeTexNoise")
    wrinkles.label = "Grietas finas en los labios"
    wrinkles.inputs["Scale"].default_value = 87
    wrinkles.inputs["Detail"].default_value = 2.4
    graph.links.new(stretch.outputs[0],wrinkles.inputs["Vector"])
    cracks = ramp(graph,wrinkles.outputs["Fac"],.38,.51,"Surcos resecos")
    cracks = math_node(graph,"MULTIPLY",(cracks,lip),"Relieve localizado en los labios")
    height = math_node(graph,"ADD",(scar,cracks),"Hendiduras en la superficie")
    bump = graph.nodes.new("ShaderNodeBump")
    bump.invert = True
    bump.label = "Hendidura frontal y labios agrietados"
    bump.inputs["Distance"].default_value = .0010
    bump.inputs["Strength"].default_value = .54
    graph.links.new(height,bump.inputs["Height"])
    graph.links.new(normal,bump.inputs["Normal"])
    graph.links.new(bump.outputs["Normal"],bsdf.inputs["Normal"])
    return copy


def wet_eyes(scene, tree):
    original = scene.objects[EYE_PARTS["derecho"][0]].data.materials[0]
    eye_material = original.copy()
    eye_material.name = "Ojos húmedos · córnea oscura con borde ocre"
    shader = eye_material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = .19
    shader.inputs["Specular IOR Level"].default_value = .44
    shader.inputs["Coat Weight"].default_value = .23
    shader.inputs["Coat Roughness"].default_value = .14
    for side, (name, lid_name, fold_name, cx, _) in EYE_PARTS.items():
        eye, lid, fold = (scene.objects[key] for key in (name,lid_name,fold_name))
        eye.data = eye.data.copy()
        lid.data = lid.data.copy()
        fold.data = fold.data.copy()
        eye.data.materials[0] = eye_material
        colors = eye.data.color_attributes["Pigmento ocular"].data
        width = max(abs(v.co.x-cx) for v in eye.data.vertices)
        ochre = Vector(srgb("897358" if side == "izquierdo" else "75634b"))
        rust = Vector(srgb("765247" if side == "izquierdo" else "67463e"))
        lines = 29
        for v in eye.data.vertices:
            x, _, z = v.co
            row = (v.index//lines)/8
            corner = min(1., abs(x-cx)/width)
            dome = math.sqrt(max(0.,1-corner*corner))*math.sin(math.pi*row)
            v.co.y = skin_at(tree,x,z)-.00019-.00039*dome
            edge = max(ease(.14,.0,row),ease(.83,1.,row),ease(.66,1.,corner))
            border = ochre.lerp(rust,.22+.72*row)
            root = Vector(colors[v.index].color[:3])
            amount = .69*edge*(.63+.37*math.sin(11*x/width+3.0)**2)
            colors[v.index].color = (*root.lerp(border,amount),1.)
        top = [v.co.copy() for v in eye.data.vertices][-lines:]
        for i, point in enumerate(top):
            rim, outer = lid.data.vertices[2*i:2*i+2]
            rim.co.y = point.y-.00018*math.sin(math.pi*i/28)
            outer.co.y = skin_at(tree,outer.co.x,outer.co.z)-.00013
        for p in fold.data.splines[0].points:
            p.co.y = skin_at(tree,p.co.x,p.co.z)-.00016
        eye.data.update()
        lid.data.update()


def mouth_height(x):
    u = (x-MOUTH_X)/MOUTH_HALF_WIDTH
    return .33025-.0032*u*u+.0011*u+.00028*math.sin(6*u)


def make_mesh(group,parent,name,verts,faces,materials,slots=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    for material in materials:
        data.materials.append(material)
    for polygon in data.polygons:
        polygon.use_smooth = True
        if slots is not None:
            polygon.material_index = slots[polygon.index]
    work = bmesh.new()
    work.from_mesh(data)
    bmesh.ops.recalc_face_normals(work,faces=list(work.faces))
    assert all(edge.is_manifold for edge in work.edges)
    work.to_mesh(data)
    work.free()
    data.update()
    result = bpy.data.objects.new(name,data)
    group.objects.link(result)
    result.parent = parent
    return result


def opening(group, body, tree):
    skin_scale = body.matrix_world.to_scale().z
    vertices, faces = [], []
    stations, sides = 41, 14
    for i in range(stations):
        u = 2*i/(stations-1)-1
        x = MOUTH_X+u*MOUTH_HALF_WIDTH
        z = mouth_height(x)
        taper = max(.048,(1-u*u)**.58)
        y = skin_at(tree,x,z)+.0015
        radius_z = MAX_GAP_METERS*taper/(2*skin_scale)
        for j in range(sides):
            angle = math.tau*j/sides
            vertices.append((x,y+.0073*math.cos(angle),z+radius_z*math.sin(angle)))
    faces.append(tuple(reversed(range(sides))))
    for i in range(stations-1):
        for j in range(sides):
            n = (j+1)%sides
            faces.append((i*sides+j,(i+1)*sides+j,(i+1)*sides+n,i*sides+n))
    faces.append(tuple(range((stations-1)*sides,stations*sides)))
    inside = pigment("Boca · sombra interior borgoña", "231417",.68,.04)
    cutter = make_mesh(group,body.parent,"Cortador cerrado · abertura de 3,7 mm",vertices,faces,[inside])
    cutter.display_type = "WIRE"
    cutter.hide_render = True
    bpy.context.view_layer.update()
    cutter.hide_set(True)
    operation = body.modifiers.new("Boca · abertura superficial editable","BOOLEAN")
    operation.object = cutter
    operation.operation = "DIFFERENCE"
    operation.solver = "EXACT"
    operation.material_mode = "TRANSFER"
    return cutter


def worn_teeth(group, body, tree):
    enamels = [pigment("Diente · "+label,shade,.38,.11)
               for label, shade in (("marfil gastado","b6a981"),("amarillo opaco","9c8a5f"),("marfil gris","a59a7b"))]
    points, faces, slots = [], [], []
    offsets = (-.0143,-.0096,-.0048,.0000,.00455,.0091,.0136)
    lower_edges = (.00033,.00014,-.00010,.00007,-.00018,.00018,.00029)
    for i,(offset,low) in enumerate(zip(offsets,lower_edges)):
        x = MOUTH_X+offset
        z = mouth_height(x)
        height = .00145+.00016*(i%3)
        y = skin_at(tree,x,z)+.00187+.00040*(i%2)
        center = Vector((x,y,z+low+height))
        rotation = math.radians((i%4-1.5)*6)
        indices = len(points)
        sides, rows = 12,5
        for j in range(rows):
            pitch = -1.30+2.60*j/(rows-1)
            for k in range(sides):
                a = math.tau*k/sides
                ring = math.cos(pitch)**.65
                dx = (.00188+.00014*(i%3))*ring*math.copysign(abs(math.cos(a))**.60,math.cos(a))
                dy = .00087*ring*math.sin(a)
                dz = height*math.copysign(abs(math.sin(pitch))**.68,math.sin(pitch))
                points.append(tuple(center+Vector((dx*math.cos(rotation)+dz*math.sin(rotation),dy,
                                                    dz*math.cos(rotation)-dx*math.sin(rotation)))))
        faces.append(tuple(indices+k for k in range(sides-1,-1,-1)))
        slots.append(i%len(enamels))
        for j in range(rows-1):
            for k in range(sides):
                n = (k+1)%sides
                faces.append(tuple(indices+a for a in (j*sides+k,j*sides+n,(j+1)*sides+n,(j+1)*sides+k)))
                slots.append(i%len(enamels))
        faces.append(tuple(indices+(rows-1)*sides+k for k in range(sides)))
        slots.append(i%len(enamels))
    return make_mesh(group,body.parent,"Dientes superiores · bordes gastados",points,faces,enamels,slots)


def moisture(group, body, tree):
    wet = pigment("Saliva · reflejo húmedo tenue","8c716a",.16,.34)
    shader = wet.node_tree.nodes["Principled BSDF"]
    shader.inputs["Transmission Weight"].default_value = .21
    curve = bpy.data.curves.new("Humedad · comisuras","CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = .00018
    curve.bevel_resolution = 3
    curve.use_fill_caps = True
    curve.materials.append(wet)
    for side, length in ((-1,.0025),(1,.0017)):
        spline = curve.splines.new("POLY")
        spline.points.add(8)
        for i, point in enumerate(spline.points):
            t = i/8
            x = MOUTH_X+side*(.0224+.0021*t)
            z = mouth_height(x)-length*t+.00038*math.sin(math.pi*t)
            y = skin_at(tree,x,z)-.00013-.00018*math.sin(math.pi*t)
            point.co = (x,y,z,1)
            point.radius = .16+.84*math.sin(math.pi*t)**.68
    obj = bpy.data.objects.new(curve.name,curve)
    group.objects.link(obj)
    obj.parent = body.parent
    return obj


source = Path(bpy.data.filepath)
assert source.name == SOURCE
destination = source.with_name(OUTPUT)
assert not destination.exists()
scene = bpy.context.scene
body = scene.objects[BODY]
group = bpy.data.collections[FACE_GROUP]
assert body.mode == "OBJECT" and len(body.data.vertices) == 8751
original = body.data
positions = [v.co.copy() for v in original.vertices]
topology = Counter(tuple(sorted(e)) for face in original.polygons for e in face.edge_keys)
assert all(n == 2 for n in topology.values())
assert bpy.data.collections.get(BACKUP) is None
if bpy.data.is_dirty:
    checkpoint = Path(tempfile.mkdtemp(prefix="Lenador-antes-del-pulido-")) / source.name
    bpy.ops.wm.save_as_mainfile(filepath=str(checkpoint),copy=True,relative_remap=False,compress=True)

# Respaldar el estado abierto, incluyendo los retoques que aún estén sin guardar.
stash = bpy.data.collections.new(BACKUP)
scene.collection.children.link(stash)
for obj in (body, *(scene.objects[name] for eye in EYE_PARTS.values() for name in eye[:3])):
    backup = obj.copy()
    backup.name = obj.name + "_pulido_backup"
    backup.data = obj.data.copy()
    stash.objects.link(backup)
stash.hide_viewport = True
stash.hide_render = True

body.data = original.copy()
for v, before in zip(body.data.vertices,positions):
    v.co = sculpt(before)
body.data.update()
body.data.materials[0] = skin_material(original.materials[0])
tree = evaluated_surface(body)
wet_eyes(scene,tree)
cutter_group = bpy.data.collections.new(CUT_GROUP)
scene.collection.children.link(cutter_group)
cutter = opening(cutter_group,body,tree)
teeth = worn_teeth(group,body,tree)
saliva = moisture(group,body,tree)

assert all(v.co == before for v,before in zip(body.data.vertices,positions)
           if before.z <= .365 or abs(before.x) > .079 or before.y >= -.165)
assert Counter(tuple(sorted(e)) for face in body.data.polygons for e in face.edge_keys) == topology
after = evaluated_surface(body)
center_z = mouth_height(MOUTH_X)
depth = skin_at(after,MOUTH_X,center_z)-skin_at(tree,MOUTH_X,center_z)
assert depth*body.matrix_world.to_scale().y > .010, "La abertura no llegó al interior de la boca."

bpy.ops.wm.save_as_mainfile(filepath=str(destination),compress=True)
result = dict(file=bpy.data.filepath, backup=stash.name, opening_mm=MAX_GAP_METERS*1000,
              cavity_depth_mm=round(depth*body.matrix_world.to_scale().y*1000,2),
              teeth=teeth.name,moisture=saliva.name,base_topology_preserved=True)
