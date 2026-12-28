"""Afina la cara del leñador sobre la revisión del brazo libre con la espalda reparada."""
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector, noise
from mathutils.bvhtree import BVHTree

SOURCE = "Lenador-Trellis-Brazo-Libre-Espalda.blend"
OUTPUT = "Lenador-Trellis-Rostro-Tetrico.blend"
BODY = "Leñador · malla depurada"
FACE_COLLECTION = "02 · Rostro, párpados y pelo"
BACKUP = "Reserva oculta · antes del rostro tétrico"
MASK = "Rostro · piel, ojeras, labios y cicatriz"
RIGHT_EYE = (-.036, .391)
LEFT_EYE = (.0324, .3885)
JAW_PIVOT = Vector((0, -.132, .301))
JAW_ROTATION = Quaternion((0, 0, 1), math.radians(7.5))


def ease(start, end, value):
    t = min(1., max(0., (value - start) / (end - start)))
    return t * t * (3 - 2 * t)


def band(a, b, c, d, v):
    return ease(a, b, v) * (1 - ease(c, d, v))


def oval(x, z, cx, cz, rx, rz):
    distance = math.hypot((x - cx) / rx, (z - cz) / rz)
    return 1 - ease(.05, 1., distance)


def coordinates(p):
    x, y, z = p
    front = 1 - ease(-.159, -.109, y)
    head = (1 - ease(.088, .108, abs(x))) * ease(.265, .298, z)
    head *= 1 - ease(.012, .071, y)
    return front, head


def brow_height(side, u):
    if side == "derecho":
        return .4035 + .0032 * u + .0011 * (1 - u * u)
    return .4047 - .0022 * u + .0060 * (1 - u * u)


def scar_x(z):
    t = (z - .322) / .046
    return .044 + .012 * t + .0016 * math.sin(5 * t)


def warp(p):
    x, y, z = p
    if z <= .265:
        return p.copy()
    front, head = coordinates(p)
    face = front * head
    chin = head * (1 - ease(.310, .356, z)) * (1 - ease(-.139, -.077, y))
    offset = p - JAW_PIVOT
    q = p + (JAW_ROTATION @ offset - offset) * chin
    q.x += .0035 * face * oval(x, z, .0, .299, .045, .054)
    q.y += .0062 * face * oval(x, z, -.0355, .391, .032, .024)
    q.y += .0018 * face * oval(x, z, .0328, .389, .026, .021)

    right_brow = oval(x, z, -.036, .406, .032, .015)
    left_brow = oval(x, z, .034, .407, .028, .016)
    q.z += face * (-.0063 * right_brow + .0045 * left_brow)
    q.y -= face * (.0019 * right_brow + .0030 * left_brow)
    q.y -= face * (.0044 * oval(x, z, -.038, .373, .028, .014)
                   + .0028 * oval(x, z, .034, .373, .025, .013))

    bridge = oval(x, z, .001, .369, .033, .043)
    q.x -= .0100 * face * bridge
    q.y -= .0026 * face * oval(x, z, -.009, .372, .020, .032)

    ear = band(.061, .078, .090, .103, x) * band(.328, .360, .395, .430, z)
    ear *= band(-.186, -.145, -.088, -.045, y)
    q.z -= .0140 * ear
    q.x += .0040 * ear

    corners = (oval(x, z, -.022, .332, .017, .018)
               + 1.12 * oval(x, z, .023, .332, .018, .017))
    q.z -= .0054 * corners * face
    q.y += .0014 * face * oval(x, z, .001, .331, .027, .007)
    cheek_scar = (1 - ease(.001, .008, abs(x - scar_x(z))))
    cheek_scar *= band(.321, .333, .357, .369, z)
    q.y += .0023 * cheek_scar * face
    return q


def masks(p):
    x, _, z = p
    front, head = coordinates(p)
    skin = head * (.48 + .52 * front)
    skin *= band(.272, .304, .485, .514, z)
    orbital = max(
        .96 * oval(x, z, -.037, .381, .037, .025),
        .78 * oval(x, z, .033, .381, .032, .023),
    ) * front
    lip_center = .3315 - .0030 * min(1., abs(x) / .027) ** 1.7
    lips = oval(x, z, .002, lip_center, .037, .0135) * front
    scar = (1 - ease(.001, .012, abs(x - scar_x(z))))
    scar *= band(.321, .333, .356, .369, z) * front
    return skin, orbital, lips, scar


def math_channel(nodes, links, operation, inputs, label):
    node = nodes.new("ShaderNodeMath")
    node.operation = operation
    node.label = label
    for socket, value in zip(node.inputs, inputs):
        if isinstance(value, (int, float)):
            socket.default_value = value
        else:
            links.new(value, socket)
    return node.outputs[0]


def mix(nodes, links, strength, base, tone, label):
    node = nodes.new("ShaderNodeMixRGB")
    node.label = label
    links.new(strength, node.inputs[0])
    links.new(base, node.inputs[1])
    if isinstance(tone, tuple):
        node.inputs[2].default_value = tone
    else:
        links.new(tone, node.inputs[2])
    return node.outputs[0]


def palette(nodes, links, value, stops, label):
    node = nodes.new("ShaderNodeValToRGB")
    node.label = label
    colors = node.color_ramp.elements
    slots = [colors[0], colors[1]]
    for i, (position, color) in enumerate(stops):
        element = slots[i] if i < 2 else colors.new(position)
        element.position = position
        element.color = color
    links.new(value, node.inputs[0])
    return node.outputs[0]


def face_material(original):
    material = original.copy()
    material.name = "Leñador · piel ceniza con ojeras y cicatrices"
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    base = shader.inputs["Base Color"].links[0].from_socket
    base_normal = shader.inputs["Normal"].links[0].from_socket
    wear = nodes.new("ShaderNodeVertexColor")
    wear.layer_name = MASK
    split = nodes.new("ShaderNodeSeparateColor")
    links.new(wear.outputs["Color"], split.inputs[0])
    skin, orbital, lips = (split.outputs[key] for key in ("Red", "Green", "Blue"))

    coords = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    blotch = nodes.new("ShaderNodeTexNoise")
    blotch.inputs["Scale"].default_value = 47
    blotch.inputs["Detail"].default_value = 3
    links.new(coords, blotch.inputs["Vector"])
    pallor = palette(nodes, links, blotch.outputs["Fac"], (
        (.26, (.178, .144, .156, 1)), (.73, (.475, .453, .420, 1)),
    ), "Piel ceniza con manchas violáceas")
    intensity = math_channel(nodes, links, "MULTIPLY", (skin, .34), "Pálido local")
    tone = mix(nodes, links, intensity, base, pallor, "Conservar la textura de TRELLIS")

    stretch = nodes.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (2.1, 3.2, .79)
    links.new(coords, stretch.inputs[0])
    meander = nodes.new("ShaderNodeTexNoise")
    meander.label = "Desviar las venas con variación orgánica"
    meander.inputs["Scale"].default_value = 61
    meander.inputs["Detail"].default_value = 2.4
    meander.inputs["Distortion"].default_value = .72
    links.new(coords, meander.inputs["Vector"])
    offset = nodes.new("ShaderNodeVectorMath")
    offset.operation = "SCALE"
    offset.inputs["Scale"].default_value = .040
    links.new(meander.outputs["Color"], offset.inputs[0])
    distorted = nodes.new("ShaderNodeVectorMath")
    distorted.operation = "ADD"
    links.new(stretch.outputs[0], distorted.inputs[0])
    links.new(offset.outputs[0], distorted.inputs[1])
    vessels = nodes.new("ShaderNodeTexVoronoi")
    vessels.feature = "DISTANCE_TO_EDGE"
    vessels.inputs["Scale"].default_value = 33
    links.new(distorted.outputs[0], vessels.inputs["Vector"])
    veins = palette(nodes, links, vessels.outputs["Distance"], (
        (.009, (1, 1, 1, 1)), (.055, (0, 0, 0, 1)),
    ), "Venas finas y difusas")
    vein_mask = math_channel(nodes, links, "MULTIPLY", (veins, skin), "Venas en la piel")
    interrupted = palette(nodes, links, blotch.outputs["Fac"], (
        (.49, (0, 0, 0, 1)), (.69, (1, 1, 1, 1)),
    ), "Visibilidad irregular de las venas")
    vein_mask = math_channel(nodes, links, "MULTIPLY", (vein_mask, interrupted), "Evitar líneas continuas")
    vein_mask = math_channel(nodes, links, "MULTIPLY", (vein_mask, .21), "Venas bajo la piel")
    tone = mix(nodes, links, vein_mask, tone, (.105, .107, .130, 1), "Venas gris azuladas")
    bruise = math_channel(nodes, links, "MULTIPLY", (orbital, .49), "Sombra de la cuenca")
    tone = mix(nodes, links, bruise, tone, (.088, .060, .077, 1), "Ojeras profundas y desiguales")
    mouth = math_channel(nodes, links, "MULTIPLY", (lips, .59), "Pigmento de los labios")
    tone = mix(nodes, links, mouth, tone, (.063, .034, .033, 1), "Labios resecos")
    local = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coords, local.inputs[0])
    x = math_channel(nodes, links, "SUBTRACT", (local.outputs["X"], .006), "Centro de la boca")
    x = math_channel(nodes, links, "DIVIDE", (x, .024), "Anchura del labio")
    arch = math_channel(nodes, links, "MULTIPLY", (x, x), "Caída de las comisuras")
    seam_z = math_channel(nodes, links, "MULTIPLY_ADD", (arch, -.0051, .3345), "Pliegue del labio")
    distance = math_channel(nodes, links, "SUBTRACT", (local.outputs["Z"], seam_z), "Distancia al pliegue")
    distance = math_channel(nodes, links, "ABSOLUTE", (distance,), "Borde difuso de la boca")
    crease = palette(nodes, links, distance, (
        (0., (1, 1, 1, 1)), (.003, (0, 0, 0, 1)),
    ), "Sombra fina dentro de los labios")
    mouth_edge = palette(nodes, links, arch, (
        (.13, (1, 1, 1, 1)), (.97, (0, 0, 0, 1)),
    ), "Desvanecer hacia las comisuras")
    crease = math_channel(nodes, links, "MULTIPLY", (crease, mouth_edge), "Sombra localizada")
    crease = math_channel(nodes, links, "MULTIPLY", (crease, mouth), "Sombra integrada en la piel")
    tone = mix(nodes, links, crease, tone, (.027, .017, .017, 1), "Cierre irregular de los labios")
    scar = math_channel(nodes, links, "MULTIPLY", (wear.outputs["Alpha"], .35), "Cicatriz irregular")
    tone = mix(nodes, links, scar, tone, (.165, .108, .106, 1), "Marca de la mejilla")
    links.new(tone, shader.inputs["Base Color"])

    pores = nodes.new("ShaderNodeTexNoise")
    pores.inputs["Scale"].default_value = 292
    pores.inputs["Detail"].default_value = 2.7
    links.new(coords, pores.inputs["Vector"])
    lip_cracks = math_channel(nodes, links, "MULTIPLY", (lips, veins), "Grietas labiales")
    relief = math_channel(nodes, links, "SUBTRACT", (pores.outputs["Fac"], lip_cracks), "Poros y grietas")
    bump = nodes.new("ShaderNodeBump")
    bump.label = "Relieve cutáneo sin brillo plástico"
    bump.inputs["Distance"].default_value = .0011
    strength = math_channel(nodes, links, "MULTIPLY", (skin, .42), "Relieve limitado al rostro")
    links.new(strength, bump.inputs["Strength"])
    links.new(relief, bump.inputs["Height"])
    links.new(base_normal, bump.inputs["Normal"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return material


def srgb(hex_color):
    values = [int(hex_color[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple((v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for v in values)


def front_surface(tree, x, z, fallback=None):
    location, _, _, _ = tree.ray_cast(Vector((x, -.68, z)), Vector((0, 1, 0)), .79)
    if location is not None:
        return location.y
    assert fallback is not None, (x, z)
    return fallback


def evaluated_tree(obj):
    bpy.context.view_layer.update()
    return BVHTree.FromObject(obj, bpy.context.evaluated_depsgraph_get())


def eye_finish(scene, side, center, factor, tree, material):
    eye = scene.objects["Ojo " + side + " · iris bajo el párpado"]
    lid = scene.objects["Párpado superior " + side]
    fold = scene.objects["Pliegue superior · " + side]
    cx, cz = center
    closed = side == "derecho"
    half_width = max(abs(vertex.co.x - cx) for vertex in eye.data.vertices)
    eye.data = eye.data.copy()
    lid.data = lid.data.copy()
    fold.data = fold.data.copy()
    pigment = eye.data.color_attributes["Pigmento ocular"]
    slate = Vector(srgb("554b4e" if closed else "6e6667"))
    cloudy = Vector(srgb("202226" if closed else "313639"))
    for vertex in eye.data.vertices:
        dx = vertex.co.x - cx
        dz = vertex.co.z - cz
        x = cx + dx * factor
        u = min(1., abs(dx) / half_width)
        z = cz + dz * factor * (1.0 if closed else 1.24)
        z += (.09 if closed else -.05) * dx - (.0015 if closed else 0.)
        z += .00077 * (1 - u*u) - .00044 * u
        y = front_surface(tree, x, z) - .00047
        vertex.co = (x, y, z)
        radius = math.hypot(dx + .0007, dz * 1.18)
        tint = slate.lerp(cloudy, 1 - ease(.0025, .0079, radius))
        tint *= .88 + .15 * noise.noise(Vector((dx * 510, dz * 650, .2)))
        pigment.data[vertex.index].color = (*tint, 1)
    eye.data.materials[0] = material
    for face in eye.data.polygons:
        face.use_smooth = True

    upper = [v.co.copy() for v in eye.data.vertices][-29:]
    for i, point in enumerate(upper):
        taper = math.sin(math.pi * i / 28) ** .68
        rim = point + Vector((0, -.00020 * taper, 0))
        z = point.z + .00030 + (.00165 if closed else .00142) * taper
        outer = Vector((point.x, front_surface(tree, point.x, z) - .00012, z))
        lid.data.vertices[2*i].co = rim
        lid.data.vertices[2*i+1].co = outer
    for face in lid.data.polygons:
        face.use_smooth = True
    for p, position in zip(fold.data.splines[0].points, upper[3:-3]):
        x, _, z = position
        z += .0018 if closed else .0021
        p.co = (x, front_surface(tree, x, z) - .00016, z, 1)
    eye.data.update()
    lid.data.update()


def strands(group, parent, name, paths, material, thickness):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = thickness
    curve.bevel_resolution = 2
    curve.use_fill_caps = True
    curve.materials.append(material)
    obj = bpy.data.objects.new(name, curve)
    group.objects.link(obj)
    obj.parent = parent
    for path in paths:
        spline = curve.splines.new("POLY")
        spline.points.add(len(path) - 1)
        for point, (position, radius) in zip(spline.points, path):
            point.co = (*position, 1)
            point.radius = radius
    return obj


def features(body, group, tree):
    rng = random.Random(819)
    brown = bpy.data.materials.new("Cejas · pelo ceniza mate")
    brown.diffuse_color = (*srgb("463a34"), 1)
    brown.use_nodes = True
    shader = brown.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = brown.diffuse_color
    shader.inputs["Roughness"].default_value = .88

    strokes = []
    for side, center, sign in (("derecho", -.036, -1), ("izquierdo", .0324, 1)):
        for i in range(42):
            u = -1 + 2 * i / 41
            x = center + sign * .018 * u + rng.uniform(-.00062, .00062)
            z = brow_height(side, u) + rng.uniform(-.0011, .0011)
            length = rng.uniform(.0013, .0048) * (1 - .38 * abs(u))
            path = []
            for f, radius in ((0., .87), (.42, 1.), (1., .12)):
                xx = x + sign * length * f * .65
                zz = z + length * f * (.78 - .45 * u)
                path.append(((xx, front_surface(tree, xx, zz) - .00017, zz), radius))
            strokes.append(path)
    strands(group, body.parent, "Cejas · arco elevado y caída lateral", strokes, brown, .00020)

    tissue = bpy.data.materials.new("Cicatriz · piel seca y mate")
    tissue.diffuse_color = (*srgb("9b7c72"), 1)
    tissue.use_nodes = True
    shader = tissue.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = tissue.diffuse_color
    shader.inputs["Roughness"].default_value = .91
    taper = []
    for i in range(36):
        t = i / 35
        z = .330 + .032 * t
        x = scar_x(z) + .0008 * math.sin(19 * t)
        radius = .12 + .77 * math.sin(math.pi * t) ** .55
        taper.append(((x, front_surface(tree, x, z) - .00012, z), radius))
    strands(group, body.parent, "Cicatriz fina · mejilla", [taper], tissue, .00037)


def smooth_face(mesh, active):
    edge_normals = defaultdict(list)
    for polygon in mesh.polygons:
        if not all(index in active for index in polygon.vertices):
            continue
        polygon.use_smooth = True
        for key in polygon.edge_keys:
            edge_normals[tuple(sorted(key))].append(polygon.normal.copy())
    for edge in mesh.edges:
        normals = edge_normals[tuple(sorted(edge.vertices))]
        if len(normals) == 2:
            edge.use_edge_sharp = normals[0].dot(normals[1]) < math.cos(math.radians(62))


path = Path(bpy.data.filepath)
assert path.name == SOURCE and not bpy.data.is_dirty
destination = path.with_name(OUTPUT)
assert not destination.exists()
scene = bpy.context.scene
body = scene.objects[BODY]
group = bpy.data.collections[FACE_COLLECTION]
assert body.mode == "OBJECT" and bpy.data.collections.get(BACKUP) is None
original = body.data
positions = [vertex.co.copy() for vertex in original.vertices]
topology = Counter(tuple(sorted(key)) for poly in original.polygons for key in poly.edge_keys)
assert set(topology.values()) == {2}
previous_tree = evaluated_tree(body)

# Copias independientes del cuerpo y de los detalles existentes de la cara.
reserve = bpy.data.collections.new(BACKUP)
scene.collection.children.link(reserve)
for obj in (body, *group.objects):
    backup = obj.copy()
    backup.name = obj.name + "_rostro_backup"
    backup.data = obj.data.copy()
    reserve.objects.link(backup)
reserve.hide_viewport = True
reserve.hide_render = True

body.data = original.copy()
attribute = body.data.color_attributes.new(name=MASK, type="FLOAT_COLOR", domain="POINT")
skin_group = body.vertex_groups.new(name="Rostro · microrelieve de piel")
active = set()
for vertex, point in zip(body.data.vertices, positions):
    weights = masks(point)
    attribute.data[vertex.index].color = weights
    vertex.co = warp(point)
    if weights[0] > .001:
        skin_group.add([vertex.index], weights[0], "REPLACE")
    if weights[0] > .10 or (vertex.co - point).length > .000001:
        active.add(vertex.index)
body.data.update()
smooth_face(body.data, active)
body.data.materials[0] = face_material(original.materials[0])

cloud = bpy.data.textures.new("Microrelieve facial · CLOUDS", type="CLOUDS")
cloud.noise_scale = .012
cloud.noise_depth = 2
detail = body.modifiers.new("Microrelieve del rostro", "DISPLACE")
detail.texture = cloud
detail.texture_coords = "LOCAL"
detail.vertex_group = skin_group.name
detail.strength = .0016 / body.matrix_world.to_scale().x
bpy.context.view_layer.objects.active = body
body.select_set(True)
bpy.ops.object.modifier_move_to_index(modifier=detail.name, index=0)
bpy.ops.object.modifier_apply(modifier=detail.name)
tree = evaluated_tree(body)

eyes = scene.objects["Ojo derecho · iris bajo el párpado"].data.materials[0].copy()
eyes.name = "Ojos · gris turbio sin pupila definida"
shader = eyes.node_tree.nodes["Principled BSDF"]
shader.inputs["Roughness"].default_value = .49
shader.inputs["Specular IOR Level"].default_value = .31
eye_finish(scene, "derecho", RIGHT_EYE, .83, tree, eyes)
eye_finish(scene, "izquierdo", LEFT_EYE, 1.0, tree, eyes)

beard = scene.objects["Barba irregular y pelo húmedo muy corto"]
beard.data = beard.data.copy()
for spline in beard.data.splines:
    for p in spline.points:
        x, y, z = p.co.to_3d()
        if z >= .354 or y > -.135:
            continue
        new = warp(p.co.to_3d())
        original_depth = front_surface(previous_tree, x, z, fallback=y)
        new.y = front_surface(tree, new.x, new.z, fallback=new.y) + max(-.00110, min(-.00008, y - original_depth))
        p.co = (*new, 1)
features(body, group, tree)

assert len(body.data.vertices) == len(positions)
assert all(v.co == point for v, point in zip(body.data.vertices, positions)
           if point.z <= .265 or abs(point.x) >= .108 or point.y >= .071)
assert Counter(tuple(sorted(e)) for p in body.data.polygons for e in p.edge_keys) == topology
assert all(mod.type != "DISPLACE" for mod in body.modifiers)

review = scene.objects["Trellis · Rostro"]
bpy.context.view_layer.update()
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            region = area.spaces.active.region_3d
            region.view_rotation = review.matrix_world.to_quaternion()
            region.view_location = (.005, -.37, 2.32)
            region.view_distance = 1.12
            region.view_perspective = "ORTHO"
            area.tag_redraw()

bpy.ops.wm.save_as_mainfile(filepath=str(destination), compress=True)
result = dict(file=bpy.data.filepath, body=body.name, backup=reserve.name,
              facial_vertices=len(active), right_eye_scale=.83, jaw_angle=7.5,
              surface_closed=True)
